"""Inspect the structure of GraphRAG local-search context data."""
from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

ROOT = Path(r"D:\rag_project\summer_palace_kg")
sys.path.insert(0, str(ROOT))

import pandas as pd

from src.graphrag_baseline import GraphRAGBaseline


async def main() -> None:
    baseline = GraphRAGBaseline()
    result = await baseline.search("介绍一下佛香阁")
    ctx = result["context"]
    print("context type:", type(ctx))
    if isinstance(ctx, dict):
        for key, value in ctx.items():
            print("=" * 40)
            print("key:", key, "type:", type(value))
            if isinstance(value, pd.DataFrame):
                print("columns:", list(value.columns), "shape:", value.shape)
                print(value.head(2).to_dict("records"))
            else:
                print(json.dumps(value, ensure_ascii=False, default=str)[:1800])


if __name__ == "__main__":
    asyncio.run(main())
