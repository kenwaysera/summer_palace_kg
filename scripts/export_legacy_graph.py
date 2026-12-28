"""Export the legacy Summer Palace graph to CSV files for cleaning."""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

import pandas as pd
from neo4j import GraphDatabase

URI = "bolt://127.0.0.1:7687"
OUT_DIR = Path(r"D:\rag_project\summer_palace_kg\data\legacy_graph")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    driver = GraphDatabase.driver(URI)
    nodes: list[dict] = []
    edges: list[dict] = []
    with driver.session() as session:
        for row in session.run(
            "MATCH (n) RETURN id(n) AS nid, n.name AS name, labels(n) AS labels, "
            "properties(n) AS props ORDER BY nid"
        ):
            nodes.append(
                {
                    "node_id": row["nid"],
                    "name": row["name"] or "",
                    "labels": "|".join(sorted(row["labels"])),
                    "props": json.dumps(row["props"], ensure_ascii=False),
                }
            )
        for row in session.run(
            "MATCH (a)-[r]->(b) RETURN id(a) AS src_id, a.name AS src, "
            "id(b) AS dst_id, b.name AS dst, type(r) AS rel_type, "
            "properties(r) AS props ORDER BY id(r)"
        ):
            edges.append(
                {
                    "src_id": row["src_id"],
                    "src": row["src"] or "",
                    "dst_id": row["dst_id"],
                    "dst": row["dst"] or "",
                    "type": row["rel_type"],
                    "props": json.dumps(row["props"], ensure_ascii=False),
                }
            )
    driver.close()

    nodes_df = pd.DataFrame(nodes)
    edges_df = pd.DataFrame(edges)
    nodes_df.to_csv(OUT_DIR / "nodes.csv", index=False, encoding="utf-8-sig")
    edges_df.to_csv(OUT_DIR / "edges.csv", index=False, encoding="utf-8-sig")

    print("nodes", nodes_df.shape)
    print("edges", edges_df.shape)
    print("--- label counts ---")
    print(nodes_df["labels"].value_counts().to_string())

    rel_labels = []
    for props in edges_df["props"]:
        p = json.loads(props)
        rel_labels.append(p.get("relation") or p.get("rel_type") or "(none)")
    edges_df["relation_label"] = rel_labels
    print("--- relation labels ---")
    print(Counter(rel_labels).most_common())

    print("--- duplicate names ---")
    dupes = nodes_df[nodes_df["name"].duplicated(keep=False)].sort_values("name")
    print(dupes[["node_id", "name", "labels"]].to_string(index=False)[:4000])

    print("--- node prop keys ---")
    keys = Counter()
    for props in nodes_df["props"]:
        keys.update(json.loads(props).keys())
    print(keys.most_common())

    print("--- saved to", OUT_DIR)


if __name__ == "__main__":
    main()
