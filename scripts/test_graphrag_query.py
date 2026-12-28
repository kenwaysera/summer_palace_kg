"""Smoke-test the GraphRAG local-search baseline."""
from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.graphrag_baseline import GraphRAGBaseline  # noqa: E402


async def main() -> None:
    baseline = GraphRAGBaseline()
    queries = ["介绍一下佛香阁", "王国维在哪里投湖"]
    for query in queries:
        print("=" * 60)
        print("QUERY:", query)
        result = await baseline.search(query)
        print("ANSWER:")
        print(result["answer"])
        print("CONTEXT KEYS:", list(result["context"].keys()) if isinstance(result["context"], dict) else type(result["context"]))
        print("CONTEXT PREVIEW:", json.dumps(result["context"], ensure_ascii=False, default=str)[:1000])


if __name__ == "__main__":
    asyncio.run(main())
