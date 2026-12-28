"""Inspect final GraphRAG community reports and levels."""
from __future__ import annotations

from pathlib import Path

import pandas as pd

OUT = Path(r"D:\rag_project\summer_palace_kg\graphrag\output")

reports = pd.read_parquet(OUT / "create_final_community_reports.parquet")
communities = pd.read_parquet(OUT / "create_final_communities.parquet")
nodes = pd.read_parquet(OUT / "create_final_nodes.parquet")
print("reports", reports.shape, list(reports.columns))
print("level counts:", reports["level"].value_counts().to_dict() if "level" in reports else "no level")
print(reports[["community", "level", "title", "rank"]].head(20).to_string())
print("communities", communities.shape, list(communities.columns))
print("community levels:", communities["level"].value_counts().to_dict() if "level" in communities else "no level")
print("nodes", nodes.shape, ["community", "level"] + [c for c in ["community", "level"] if c in nodes])
if "community" in nodes:
    print("node community counts:", nodes["community"].value_counts().head(20).to_dict())
print("sample node community:", nodes[["title", "community", "level"]].head(10).to_string())
