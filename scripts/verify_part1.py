"""Acceptance checks for Part 1: cleaned KG + Neo4j + TransE."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pandas as pd  # noqa: E402
from neo4j import GraphDatabase  # noqa: E402

from src.config import EMBEDDINGS_DIR, NEO4J_URI, TRIPLES_DIR  # noqa: E402
from src.trans_retriever import TransERetriever  # noqa: E402

ENTITY_TYPES = {
    "Person", "Building", "Area", "Event", "Artifact", "Plant",
    "Route", "Couplet", "Organization", "Work",
}


def main() -> None:
    print("=== files ===")
    for path in [
        TRIPLES_DIR / "entities_clean.csv",
        TRIPLES_DIR / "triples_clean.csv",
        TRIPLES_DIR / "kg_stats_final.json",
        EMBEDDINGS_DIR / "entity_embeddings.npy",
        EMBEDDINGS_DIR / "metrics.json",
        EMBEDDINGS_DIR / "transe_model.pt",
    ]:
        print(path.name, path.exists(), path.stat().st_size if path.exists() else 0)
    stats = json.loads((TRIPLES_DIR / "kg_stats_final.json").read_text(encoding="utf-8"))
    metrics = json.loads((EMBEDDINGS_DIR / "metrics.json").read_text(encoding="utf-8"))
    print("KG stats:", stats["entity_count"], "entities,", stats["triple_count"], "triples,", stats["relation_count"], "relations")
    print("TransE metrics:", {k: metrics[k] for k in ["mrr", "hits@1", "hits@3", "hits@10", "test_count"]})

    driver = GraphDatabase.driver(NEO4J_URI)
    with driver.session() as session:
        print("\n=== Neo4j ===")
        print("entities:", session.run("MATCH (n:Entity) RETURN count(n) AS c").single()["c"])
        print("relationships:", session.run("MATCH ()-[r:RELATED]->() RETURN count(r) AS c").single()["c"])
        print("indexes:")
        for row in session.run(
            "SHOW INDEXES YIELD name, type, state, labelsOrTypes, properties "
            "WHERE type IN ['VECTOR','FULLTEXT','RANGE'] RETURN name, type, state, labelsOrTypes, properties"
        ):
            print(" ", row["name"], row["type"], row["state"], row["labelsOrTypes"], row["properties"])
        print("constraints:")
        for row in session.run("SHOW CONSTRAINTS YIELD name, type, labelsOrTypes, properties"):
            print(" ", row["name"], row["type"], row["labelsOrTypes"], row["properties"])

        print("\n=== sample Cypher: 佛香阁 ===")
        for row in session.run(
            "MATCH (a:Entity {name:'佛香阁'})-[r:RELATED]-(b:Entity) "
            "RETURN startNode(r).name AS head, r.relation AS relation, "
            "endNode(r).name AS tail LIMIT 12"
        ):
            print(" ", row["head"], "-", row["relation"], "->", row["tail"])

        print("\n=== sample Cypher: 对鸥舫 / 鱼藻轩 ===")
        for row in session.run(
            "MATCH (a:Entity)-[r:RELATED]->(b:Entity) "
            "WHERE a.name IN ['对鸥舫','鱼藻轩'] RETURN a.name AS head, r.relation AS relation, b.name AS tail"
        ):
            print(" ", row["head"], "-", row["relation"], "->", row["tail"])

        print("\n=== vector index query for 佛香阁 ===")
        vec = session.run(
            "MATCH (n:Entity {name:'佛香阁'}) RETURN n.transe_embedding AS v"
        ).single()["v"]
        for row in session.run(
            "CALL db.index.vector.queryNodes('entity_transe_index', 5, $vec) "
            "YIELD node, score RETURN node.name AS name, score",
            vec=vec,
        ):
            print(" ", row["name"], round(row["score"], 4))
    driver.close()

    print("\n=== TransE similar entities ===")
    transe = TransERetriever()
    for name in ["佛香阁", "颐和园", "王国维", "慈禧太后"]:
        print(name, "->", [(n, round(s, 3)) for n, s in transe.similar(name, top_k=5, allowed_types=ENTITY_TYPES)])

    print("\n=== relation counts ===")
    triple_df = pd.read_csv(TRIPLES_DIR / "triples_clean.csv")
    print(triple_df["relation"].value_counts().head(12).to_dict())


if __name__ == "__main__":
    main()
