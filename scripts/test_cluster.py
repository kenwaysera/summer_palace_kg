"""Reproduce the GraphRAG community clustering step with stack dumps."""
from __future__ import annotations

import faulthandler
import sys
import time
from pathlib import Path

import pandas as pd

OUT = Path(r"D:\rag_project\summer_palace_kg\graphrag\output")
faulthandler.dump_traceback_later(30, repeat=True, file=sys.stderr)

from graphrag.index.operations.cluster_graph import cluster_graph  # noqa: E402
from graphrag.index.operations.create_graph import create_graph  # noqa: E402


def main() -> None:
    edges = pd.read_parquet(OUT / "base_relationship_edges.parquet")
    print("edges", edges.shape, flush=True)
    graph = create_graph(edges)
    print(
        "graph nodes",
        graph.number_of_nodes(),
        "edges",
        graph.number_of_edges(),
        flush=True,
    )
    start = time.time()
    communities = cluster_graph(
        graph, max_cluster_size=10, use_lcc=True, seed=None
    )
    print("communities", len(communities), "seconds", time.time() - start, flush=True)
    for item in communities[:10]:
        print(item[0], item[1], item[2], item[3][:5], flush=True)


if __name__ == "__main__":
    main()
