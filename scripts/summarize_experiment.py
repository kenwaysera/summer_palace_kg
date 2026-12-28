"""Summarize the judged baseline / enhanced experiment."""
from __future__ import annotations

import json
import math
import statistics
from pathlib import Path

ROOT = Path(r"D:\rag_project\summer_palace_kg")
METRICS = ["accuracy", "completeness", "groundedness", "naturalness", "overall"]


def sign_test_p(wins: int, losses: int) -> float:
    n = wins + losses
    if n == 0:
        return 1.0
    k = max(wins, losses)
    tail = sum(math.comb(n, i) for i in range(k, n + 1)) / (2**n)
    return min(1.0, 2 * tail)


def main() -> None:
    qa = json.loads((ROOT / "data" / "eval" / "qa_set.json").read_text(encoding="utf-8"))
    generation = json.loads((ROOT / "outputs" / "experiment_generation.json").read_text(encoding="utf-8"))
    judged = json.loads((ROOT / "outputs" / "experiment_judged.json").read_text(encoding="utf-8"))
    gen_by_id = {item["id"]: item for item in generation}
    judge_by_id = {item["id"]: item for item in judged}

    rows: list[dict] = []
    for item in qa:
        judged_item = judge_by_id.get(item["id"])
        gen_item = gen_by_id.get(item["id"], {})
        if not judged_item or judged_item.get("error"):
            continue
        ref_count = len(item["reference_points"])
        row = {
            "id": item["id"],
            "question": item["question"],
            "reference_count": ref_count,
            "winner": judged_item.get("winner", ""),
            "judge_model": judged_item.get("judge_model", ""),
        }
        for system in ["baseline", "enhanced"]:
            side = judged_item[system]
            row[system] = {
                **side,
                "coverage": round(len(side.get("covered_points", [])) / ref_count, 4),
                "error_count": len(side.get("errors", [])),
                "answer_chars": len(gen_item.get(system, "")),
            }
        if row["enhanced"]["overall"] > row["baseline"]["overall"]:
            row["overall_compare"] = "enhanced"
        elif row["enhanced"]["overall"] < row["baseline"]["overall"]:
            row["overall_compare"] = "baseline"
        else:
            row["overall_compare"] = "tie"
        rows.append(row)

    summary: dict = {
        "questions": len(rows),
        "reference_points_total": sum(row["reference_count"] for row in rows),
        "judge_models": {},
        "winner": {"baseline": 0, "enhanced": 0, "tie": 0},
        "overall_compare": {"baseline": 0, "enhanced": 0, "tie": 0},
        "systems": {},
    }
    for row in rows:
        summary["judge_models"][row["judge_model"]] = summary["judge_models"].get(row["judge_model"], 0) + 1
        if row["winner"] in summary["winner"]:
            summary["winner"][row["winner"]] += 1
        summary["overall_compare"][row["overall_compare"]] += 1

    for system in ["baseline", "enhanced"]:
        summary["systems"][system] = {
            "coverage": round(statistics.mean(r[system]["coverage"] for r in rows), 4),
            "error_count": round(statistics.mean(r[system]["error_count"] for r in rows), 3),
            "answer_chars": round(statistics.mean(r[system]["answer_chars"] for r in rows), 1),
        }
        for metric in METRICS:
            summary["systems"][system][metric] = round(
                statistics.mean(r[system][metric] for r in rows), 4
            )

    wins = summary["overall_compare"]["enhanced"]
    losses = summary["overall_compare"]["baseline"]
    summary["sign_test_p"] = round(sign_test_p(wins, losses), 4)
    summary["rows"] = rows
    (ROOT / "outputs" / "experiment_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    lines = [
        "# 实验汇总",
        "",
        f"- 题目数：{summary['questions']}",
        f"- 参考要点总数：{summary['reference_points_total']}",
        f"- 评判模型：{summary['judge_models']}",
        f"- 评判 winner：{summary['winner']}",
        f"- 按 overall 比较：{summary['overall_compare']}（非平局符号检验 p={summary['sign_test_p']}）",
        "",
        "| 系统 | 覆盖率 | 错误数 | 字数 | Accuracy | Completeness | Groundedness | Naturalness | Overall |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for system in ["baseline", "enhanced"]:
        s = summary["systems"][system]
        lines.append(
            f"| {system} | {s['coverage']:.3f} | {s['error_count']:.2f} | {s['answer_chars']:.1f} | "
            f"{s['accuracy']:.2f} | {s['completeness']:.2f} | {s['groundedness']:.2f} | "
            f"{s['naturalness']:.2f} | {s['overall']:.2f} |"
        )
    lines += [
        "",
        "| 题目 | 基线覆盖 | 增强覆盖 | 基线综合 | 增强综合 | winner | overall 比较 |",
        "|---|---:|---:|---:|---:|---|---|",
    ]
    for row in rows:
        lines.append(
            f"| {row['id']} {row['question']} | {row['baseline']['coverage']:.2f} | "
            f"{row['enhanced']['coverage']:.2f} | {row['baseline']['overall']} | "
            f"{row['enhanced']['overall']} | {row['winner']} | {row['overall_compare']} |"
        )
    (ROOT / "outputs" / "experiment_summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    print("\njudge log tail:")
    print("\n".join((ROOT / "outputs" / "experiment_judge.log").read_text(encoding="utf-8", errors="replace").splitlines()[-6:]))


if __name__ == "__main__":
    main()
