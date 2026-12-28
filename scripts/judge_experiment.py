"""Judge baseline vs enhanced answers with reference points using qwen-max."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.llm_client import LLMClient, extract_json, load_llm_config  # noqa: E402

JUDGE_SYSTEM = (
    "你是一名严谨的颐和园历史文化与讲解文本评阅专家。"
    "你只依据给定的参考要点、问题、史实常识和两个讲解版本进行评分。"
    "只输出 JSON，不要输出 markdown 代码块，也不要输出额外解释。"
)

JUDGE_TEMPLATE = """问题：__QUESTION__

参考要点（共 __N__ 条，编号从 1 开始；一个要点可能由同义表述覆盖，不要求逐字相同）：
__POINTS__

请评价下面两个讲解版本：

【A】
__A__

【B】
__B__

评价要求：
1. 分别评价 A 和 B，不要互相参考后打分；不要因为篇幅长就认为更好。
2. covered_points 填写该版本覆盖到的参考要点编号（1-based）；没有覆盖到就写 1。
3. 参考要点之外但确属公开史实、且不与参考要点矛盾的内容不视为错误；明显违背史实、无依据的编造、错误引文或错误归属应列入 errors。
4. 评分均为 1-5 整数，5 分最好：
   - accuracy：史实准确性；
   - completeness：参考要点覆盖完整度；
   - groundedness：是否克制、避免无依据细节和外部编造；
   - naturalness：中文讲解是否自然、适合伴游场景；
   - overall：综合分。
5. 只输出如下 JSON，不要输出其他文字：
{
  "A": {
    "covered_points": [1, 3],
    "errors": [],
    "accuracy": 4,
    "completeness": 4,
    "groundedness": 4,
    "naturalness": 4,
    "overall": 4
  },
  "B": {
    "covered_points": [1, 2],
    "errors": ["..."],
    "accuracy": 4,
    "completeness": 3,
    "groundedness": 3,
    "naturalness": 4,
    "overall": 4
  },
  "winner": "A",
  "reason": "..."
}
"""


def call_judge(client: LLMClient, messages: list[dict[str, str]]):
    """Prefer qwen-max; fall back to the configured chat model on failure."""
    try:
        return "qwen-max", client.chat(
            messages, model="qwen-max", temperature=0.0, max_tokens=1600, retries=2
        )
    except Exception as exc:  # noqa: BLE001
        print("  qwen-max failed, falling back:", str(exc)[:160], flush=True)
        return client.config.chat_model, client.chat(
            messages, temperature=0.0, max_tokens=1600, retries=2
        )


def normalize_side(side: dict, reference_count: int) -> dict:
    side = side or {}
    raw_points = side.get("covered_points") or []
    points: list[int] = []
    for item in raw_points:
        match = re.search(r"\d+", str(item))
        if match:
            value = int(match.group())
            if 1 <= value <= reference_count and value not in points:
                points.append(value)
    errors = side.get("errors") or []
    if isinstance(errors, str):
        errors = [errors] if errors.strip() else []
    errors = [str(err).strip() for err in errors if str(err).strip()]

    result = {"covered_points": points, "errors": errors}
    for key in ["accuracy", "completeness", "groundedness", "naturalness", "overall"]:
        value = side.get(key)
        if value is None:
            raise ValueError(f"judge missing {key}")
        result[key] = int(round(float(value)))
    return result


def normalize_result(parsed, order: str, reference_count: int) -> dict:
    if not isinstance(parsed, dict):
        raise ValueError("judge result is not a JSON object")
    a = parsed.get("A") or parsed.get("a")
    b = parsed.get("B") or parsed.get("b")
    if a is None or b is None:
        # tolerate alternate key names
        baseline = parsed.get("baseline")
        enhanced = parsed.get("enhanced")
        if baseline is None or enhanced is None:
            raise ValueError("judge result missing A/B")
        if order == "baseline_first":
            a, b = baseline, enhanced
        else:
            a, b = enhanced, baseline
    if order == "baseline_first":
        baseline_side, enhanced_side = a, b
        winner_map = {"A": "baseline", "B": "enhanced", "tie": "tie"}
    else:
        baseline_side, enhanced_side = b, a
        winner_map = {"A": "enhanced", "B": "baseline", "tie": "tie"}

    winner_raw = str(parsed.get("winner", "")).strip()
    winner = winner_map.get(winner_raw, winner_raw)
    return {
        "reference_count": reference_count,
        "baseline": normalize_side(baseline_side, reference_count),
        "enhanced": normalize_side(enhanced_side, reference_count),
        "winner": winner,
        "reason": str(parsed.get("reason", "")).strip(),
    }


def evaluate_one(client: LLMClient, item: dict, record: dict, baseline_first: bool) -> dict:
    reference_points = item["reference_points"]
    points_text = "\n".join(
        f"{index}. {point}" for index, point in enumerate(reference_points, 1)
    )
    baseline_answer = record.get("baseline", "")
    enhanced_answer = record.get("enhanced", "")
    if baseline_first:
        a_text, b_text = baseline_answer, enhanced_answer
        order = "baseline_first"
    else:
        a_text, b_text = enhanced_answer, baseline_answer
        order = "enhanced_first"

    user_prompt = (
        JUDGE_TEMPLATE.replace("__QUESTION__", item["question"])
        .replace("__N__", str(len(reference_points)))
        .replace("__POINTS__", points_text)
        .replace("__A__", a_text)
        .replace("__B__", b_text)
    )
    messages = [
        {"role": "system", "content": JUDGE_SYSTEM},
        {"role": "user", "content": user_prompt},
    ]

    last_error = ""
    for attempt in range(2):
        model_name, raw = call_judge(client, messages)
        try:
            parsed = extract_json(raw)
            normalized = normalize_result(parsed, order, len(reference_points))
            return {
                "id": item["id"],
                "question": item["question"],
                "order": order,
                "judge_model": model_name,
                "attempt": attempt + 1,
                "raw": raw,
                **normalized,
            }
        except Exception as exc:  # noqa: BLE001
            last_error = f"{type(exc).__name__}: {exc}"
            print("  judge parse failed:", last_error[:200], flush=True)
    return {
        "id": item["id"],
        "question": item["question"],
        "order": order,
        "judge_model": "failed",
        "raw": "",
        "error": last_error,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=None)
    args = parser.parse_args()

    qa = {
        item["id"]: item
        for item in json.loads(
            (ROOT / "data" / "eval" / "qa_set.json").read_text(encoding="utf-8")
        )
    }
    generation = json.loads(
        (ROOT / "outputs" / "experiment_generation.json").read_text(encoding="utf-8")
    )
    output_path = ROOT / "outputs" / "experiment_judged.json"
    existing: list[dict] = []
    if output_path.exists():
        existing = json.loads(output_path.read_text(encoding="utf-8"))
    judged_ids = {item["id"] for item in existing}

    client = LLMClient(load_llm_config())
    records = generation[: args.limit] if args.limit else generation
    results = existing[:]
    for index, record in enumerate(records):
        if record["id"] in judged_ids:
            continue
        if record.get("error") or not record.get("baseline") or not record.get("enhanced"):
            print("skip missing answers:", record["id"], flush=True)
            continue
        print(f"[judge] {record['id']} {record['question']}", flush=True)
        judged = evaluate_one(
            client, qa[record["id"]], record, baseline_first=(index % 2 == 0)
        )
        results.append(judged)
        output_path.write_text(
            json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    print("DONE", len(results), flush=True)


if __name__ == "__main__":
    main()
