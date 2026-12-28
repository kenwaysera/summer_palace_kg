"""Generate baseline and enhanced answers for the fixed 10-question test set."""
from __future__ import annotations

import asyncio
import json
import sys
import time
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
    qa = json.loads((ROOT / "data" / "eval" / "qa_set.json").read_text(encoding="utf-8"))
    kg = KnowledgeGraphRetriever()
    transe = TransERetriever()
    llm = LLMClient(load_llm_config())
    baseline = GraphRAGBaseline()
    generator = GuideGenerator(baseline=baseline, kg=kg, transe=transe, llm=llm)

    out_path = ROOT / "outputs" / "experiment_generation.json"
    results: list[dict] = []
    for index, item in enumerate(qa, start=1):
        start = time.time()
        print(f"[{index}/10] {item['id']} {item['question']}", flush=True)
        try:
            result = await generator.compare(item["question"])
            knowledge = result.get("knowledge", {})
            record = {
                "id": item["id"],
                "question": item["question"],
                "baseline": result.get("baseline", {}).get("answer", ""),
                "enhanced": result.get("enhanced", {}).get("answer", ""),
                "knowledge": {
                    key: value
                    for key, value in knowledge.items()
                    if key not in ("nodes", "edges")
                },
                "elapsed_seconds": round(time.time() - start, 2),
                "model": result.get("model", ""),
            }
            print(
                "  baseline chars",
                len(record["baseline"]),
                "enhanced chars",
                len(record["enhanced"]),
                "triples",
                len(record["knowledge"].get("triples", [])),
                flush=True,
            )
        except Exception as exc:  # noqa: BLE001
            record = {
                "id": item["id"],
                "question": item["question"],
                "error": f"{type(exc).__name__}: {exc}",
                "elapsed_seconds": round(time.time() - start, 2),
            }
            print("  FAILED:", record["error"], flush=True)
        results.append(record)
        out_path.write_text(
            json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        await asyncio.sleep(1)

    kg.close()
    print("DONE", len(results), flush=True)


if __name__ == "__main__":
    asyncio.run(main())
