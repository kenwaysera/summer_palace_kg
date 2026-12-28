"""End-to-end test of baseline vs TransE-enhanced guide generation."""
from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.graphrag_baseline import GraphRAGBaseline  # noqa: E402
from src.guide_generator import GuideGenerator  # noqa: E402
from src.kg_retrieval import KnowledgeGraphRetriever  # noqa: E402
from src.llm_client import LLMClient, load_llm_config  # noqa: E402
from src.trans_retriever import TransERetriever  # noqa: E402


async def main() -> None:
    kg = KnowledgeGraphRetriever()
    transe = TransERetriever()
    llm = LLMClient(load_llm_config())
    baseline = GraphRAGBaseline()
    generator = GuideGenerator(baseline=baseline, kg=kg, transe=transe, llm=llm)

    queries = ["介绍一下佛香阁", "王国维在哪里投湖", "长廊有什么特点"]
    results = []
    for query in queries:
        print("=" * 80)
        print("QUERY:", query)
        result = await generator.compare(query)
        print("BASELINE ANSWER:\n", result["baseline"]["answer"])
        print("\nENHANCED ANSWER:\n", result["enhanced"]["answer"])
        print("\nKNOWLEDGE:\n", generator._format_knowledge(result["knowledge"])[:3000])
        result["metrics"] = {
            "baseline_chars": len(result["baseline"]["answer"]),
            "enhanced_chars": len(result["enhanced"]["answer"]),
            "similar_entities": len(result["knowledge"]["similar_entities"]),
            "triples": len(result["knowledge"]["triples"]),
            "mentioned_entities": len(result["knowledge"]["mentioned_entities"]),
        }
        results.append(result)
    (ROOT / "outputs" / "part2_guide_test.json").write_text(
        json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    kg.close()


if __name__ == "__main__":
    asyncio.run(main())
