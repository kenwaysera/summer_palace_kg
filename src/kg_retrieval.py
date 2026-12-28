"""Neo4j-backed retrieval utilities for the Summer Palace knowledge graph."""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import pandas as pd
from neo4j import GraphDatabase

from .config import ENTITIES_CSV, NEO4J_PASSWORD, NEO4J_URI, NEO4J_USER


@dataclass
class EntityMatch:
    name: str
    matched_text: str
    start: int
    end: int


class KnowledgeGraphRetriever:
    """Entity linking and neighbourhood retrieval over the cleaned KG."""

    def __init__(self, uri: str = NEO4J_URI) -> None:
        self.driver = GraphDatabase.driver(uri, auth=(NEO4J_USER, NEO4J_PASSWORD))
        self.entities = self._load_entities()
        self.name_index = self._build_name_index()

    @staticmethod
    def _load_entities() -> pd.DataFrame:
        df = pd.read_csv(ENTITIES_CSV).fillna("")
        return df

    def close(self) -> None:
        self.driver.close()

    def _build_name_index(self) -> list[tuple[str, str]]:
        """Return (surface_form, canonical_name), longest surface first."""
        pairs: list[tuple[str, str]] = []
        for row in self.entities.itertuples():
            pairs.append((str(row.entity_name), str(row.entity_name)))
            for alias in str(row.aliases).split("|"):
                alias = alias.strip()
                if alias:
                    pairs.append((alias, str(row.entity_name)))
        # Longest surface forms first so 仁寿殿 wins over 仁寿.
        pairs.sort(key=lambda item: (-len(item[0]), item[0]))
        return pairs

    def find_entities(self, text: str, limit: int = 8) -> list[EntityMatch]:
        """Find entity names/aliases in free text using longest-match spans."""
        accepted: list[EntityMatch] = []
        occupied: list[tuple[int, int]] = []
        for surface, canonical in self.name_index:
            if not surface or surface not in text:
                continue
            start = 0
            while True:
                idx = text.find(surface, start)
                if idx < 0:
                    break
                end = idx + len(surface)
                overlap = any(not (end <= a or idx >= b) for a, b in occupied)
                if not overlap:
                    accepted.append(EntityMatch(canonical, surface, idx, end))
                    occupied.append((idx, end))
                start = idx + max(len(surface), 1)
            if len(accepted) >= limit:
                break
        accepted.sort(key=lambda m: (m.start, -(m.end - m.start)))
        # De-duplicate canonical names while preserving text order.
        seen = set()
        result: list[EntityMatch] = []
        for match in accepted:
            if match.name in seen:
                continue
            seen.add(match.name)
            result.append(match)
            if len(result) >= limit:
                break
        return result

    def search_entities(self, keyword: str, limit: int = 8) -> list[dict]:
        """Fallback entity search using the Neo4j fulltext index."""
        clean = re.sub(r"[^\w\u4e00-\u9fff]+", " ", keyword).strip()
        if not clean:
            return []
        query = (
            "CALL db.index.fulltext.queryNodes('entity_fulltext', $q) "
            "YIELD node, score RETURN node.name AS name, node.type AS type, "
            "node.summary AS summary, score ORDER BY score DESC LIMIT $limit"
        )
        try:
            with self.driver.session() as session:
                return [dict(row) for row in session.run(query, q=clean, limit=limit)]
        except Exception:
            return []

    def get_entity(self, name: str) -> dict | None:
        query = (
            "MATCH (n:Entity {name: $name}) RETURN properties(n) AS props"
        )
        with self.driver.session() as session:
            row = session.run(query, name=name).single()
            if not row:
                return None
            props = dict(row["props"])
            # Embeddings are an internal index artifact; do not ship them to the UI.
            props.pop("transe_embedding", None)
            return props

    def get_neighbors(self, name: str, limit: int = 30) -> list[dict]:
        query = (
            "MATCH (n:Entity {name: $name})-[r:RELATED]-(m:Entity) "
            "RETURN startNode(r).name AS head, r.relation AS relation, "
            "endNode(r).name AS tail, r.source AS source, r.rel_year AS rel_year "
            "LIMIT $limit"
        )
        with self.driver.session() as session:
            return [dict(row) for row in session.run(query, name=name, limit=limit)]

    def get_subgraph(
        self, names: list[str], limit: int = 80
    ) -> tuple[list[dict], list[dict]]:
        """Collect entities and relationships for a set of seed entity names."""
        triples: dict[tuple[str, str, str], dict] = {}
        for name in names:
            for row in self.get_neighbors(name, limit=limit):
                key = (row["head"], row["relation"], row["tail"])
                triples[key] = row
                if len(triples) >= limit:
                    break
            if len(triples) >= limit:
                break

        node_names = set()
        for head, _, tail in triples:
            node_names.add(head)
            node_names.add(tail)
        node_names.update(names)
        node_rows = []
        with self.driver.session() as session:
            for name in sorted(node_names):
                row = session.run(
                    "MATCH (n:Entity {name: $name}) RETURN n.name AS name, "
                    "n.type AS type, n.labels AS labels, n.summary AS summary",
                    name=name,
                ).single()
                if row:
                    node_rows.append(dict(row))
        edges = [
            {
                "head": head,
                "relation": relation,
                "tail": tail,
                "source": meta.get("source") or "",
                "rel_year": meta.get("rel_year") or "",
            }
            for (head, relation, tail), meta in triples.items()
        ]
        return node_rows, edges

    def retrieve_baseline(
        self,
        query: str,
        max_entities: int = 3,
        max_triples: int = 24,
    ) -> dict:
        """Local entity-linked retrieval used as an offline baseline."""
        matches = self.find_entities(query, limit=max_entities)
        if not matches:
            # Full-text fallback, but keep only candidates with a bigram overlap
            # with the query to avoid matching unrelated entities via one
            # incidental character (e.g. 哪里 -> 公里).
            bigrams = {
                query[i : i + 2]
                for i in range(max(len(query) - 1, 0))
                if query[i : i + 2].strip()
            }
            candidates = self.search_entities(query, limit=max_entities * 3)
            for row in candidates:
                haystack = f"{row.get('name', '')} {row.get('summary', '')}"
                if any(gram in haystack for gram in bigrams):
                    matches.append(
                        EntityMatch(row["name"], row["name"], 0, 0)
                    )
                if len(matches) >= max_entities:
                    break
        names = [m.name for m in matches]
        entities = [self.get_entity(name) for name in names]
        entities = [e for e in entities if e]
        triples: dict[tuple[str, str, str], dict] = {}
        per_entity = max(1, max_triples // max(len(names), 1))
        for name in names:
            for row in self.get_neighbors(name, limit=per_entity):
                triples[(row["head"], row["relation"], row["tail"])] = row
        if len(triples) < max_triples:
            for name in names:
                for row in self.get_neighbors(name, limit=max_triples):
                    triples.setdefault((row["head"], row["relation"], row["tail"]), row)
                    if len(triples) >= max_triples:
                        break
                if len(triples) >= max_triples:
                    break
        return {
            "matched_entities": names,
            "entities": entities,
            "triples": list(triples.values()),
        }
