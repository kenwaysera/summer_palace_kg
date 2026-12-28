"""Build ``base_communities`` quickly with NetworkX Louvain.

The installed numba/graspologic stack is pathologically slow on this machine, so
we skip GraphRAG's ``compute_communities`` workflow and provide a compatible
``base_communities.parquet``.  A single hierarchy level (level 0) is enough for
a small domain KG; GraphRAG's community-report and local-search workflows still
consume the file normally.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import networkx as nx
import pandas as pd

ROOT = Path(r"D:\rag_project\summer_palace_kg")
OUT_DIR = ROOT / "graphrag" / "output"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-dir", type=Path, default=OUT_DIR)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    edges = pd.read_parquet(args.base_dir / "base_relationship_edges.parquet")
    print("relationship edges:", edges.shape)
    graph = nx.Graph()
    for row in edges.itertuples():
        graph.add_edge(
            str(row.source),
            str(row.target),
            weight=float(getattr(row, "weight", 1.0) or 1.0),
        )
    print(
        "graph nodes:",
        graph.number_of_nodes(),
        "edges:",
        graph.number_of_edges(),
    )

    communities = nx.algorithms.community.louvain_communities(
        graph, weight="weight", resolution=1.0, seed=args.seed
    )
    communities = [set(c) for c in communities if len(c) >= 2]
    communities.sort(key=lambda c: (-len(c), sorted(c)))
    print("non-singleton communities:", len(communities))
    print("community sizes:", [len(c) for c in communities])

    rows = []
    for community_id, nodes in enumerate(communities):
        for title in sorted(nodes):
            rows.append(
                {
                    "level": 0,
                    "community": community_id,
                    "parent": -1,
                    "title": title,
                }
            )
    base_communities = pd.DataFrame(
        rows, columns=["level", "community", "parent", "title"]
    )
    base_communities.to_parquet(
        args.base_dir / "base_communities.parquet", index=False
    )
    coverage = {
        "total_nodes": graph.number_of_nodes(),
        "covered_nodes": base_communities["title"].nunique(),
        "community_count": len(communities),
        "sizes": [len(c) for c in communities],
    }
    (args.base_dir.parent / "outputs").mkdir(exist_ok=True)
    (ROOT / "outputs" / "community_build_info.json").write_text(
        json.dumps(coverage, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print("coverage:", coverage)
    print("wrote", args.base_dir / "base_communities.parquet")


if __name__ == "__main__":
    main()
