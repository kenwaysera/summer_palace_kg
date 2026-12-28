"""Debug why local search excludes community reports."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(r"D:\rag_project\summer_palace_kg")
sys.path.insert(0, str(ROOT))

import pandas as pd
import tiktoken

from graphrag.query.context_builder.community_context import build_community_context
from graphrag.query.indexer_adapters import read_indexer_reports

OUT = ROOT / "graphrag" / "output"
reports_df = pd.read_parquet(OUT / "create_final_community_reports.parquet")
nodes_df = pd.read_parquet(OUT / "create_final_nodes.parquet")

for level in [0, 1, 2]:
    reports = read_indexer_reports(reports_df, nodes_df, community_level=level)
    print("level", level, "reports", len(reports))
    if reports:
        print("first report:", reports[0].short_id, reports[0].title, reports[0].rank)
        print("summary len:", len(reports[0].summary or ""))
        print("attributes:", reports[0].attributes)

reports = read_indexer_reports(reports_df, nodes_df, community_level=0)
encoder = tiktoken.get_encoding("cl100k_base")
for max_tokens in [2000, 4000, 8000, 16000]:
    for single in [True, False]:
        text, data = build_community_context(
            reports,
            entities=None,
            token_encoder=encoder,
            max_tokens=max_tokens,
            single_batch=single,
        )
        print(
            "max_tokens",
            max_tokens,
            "single",
            single,
            "-> text type",
            type(text).__name__,
            "data keys",
            list(data.keys()) if isinstance(data, dict) else data,
        )
