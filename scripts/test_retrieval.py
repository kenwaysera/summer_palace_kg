"""Smoke-test KG and TransE retrieval."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.kg_retrieval import KnowledgeGraphRetriever  # noqa: E402
from src.trans_retriever import TransERetriever  # noqa: E402

queries = [
    "介绍一下佛香阁",
    "颐和园的长廊有什么特点",
    "慈禧太后和颐和园有什么关系",
    "王国维在哪里投湖",
]
allowed = {
    "Person", "Building", "Area", "Event", "Artifact", "Plant",
    "Route", "Organization", "Couplet", "Work",
}


def main() -> None:
    kg = KnowledgeGraphRetriever()
    transe = TransERetriever()
    for query in queries:
        print("=" * 70)
        print("QUERY:", query)
        result = kg.retrieve_baseline(query, max_entities=3, max_triples=10)
        print("matched:", result["matched_entities"])
        print("entities:", [e.get("name") for e in result["entities"]])
        print("triples:")
        for triple in result["triples"][:10]:
            print(" ", triple["head"], "-", triple["relation"], "->", triple["tail"])
        for name in result["matched_entities"][:1]:
            print("TransE similar:", transe.similar(name, top_k=6, allowed_types=allowed))
            nodes, edges = kg.get_subgraph([name], limit=10)
            print("subgraph nodes:", [n["name"] for n in nodes][:10], "edges:", len(edges))
    kg.close()


if __name__ == "__main__":
    main()
