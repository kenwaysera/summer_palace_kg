"""Smoke-test the web demo API end to end."""
from __future__ import annotations

import json
from pathlib import Path

import requests

BASE = "http://127.0.0.1:8000"
ROOT = Path(r"D:\rag_project\summer_palace_kg")


def main() -> None:
    session = requests.Session()

    print("=== page / static ===")
    for path in [
        "/",
        "/static/styles.css",
        "/static/app.js",
        "/static/vendor/vis-network.min.js",
        "/static/vendor/3d-force-graph.min.js",
    ]:
        response = session.get(BASE + path, timeout=30)
        print(path, response.status_code, len(response.content))
        if path == "/":
            print("title ok:", "颐和园轻量化知识图谱伴游系统" in response.text)

    print("\n=== health ===")
    health = session.get(BASE + "/api/health", timeout=30).json()
    print(json.dumps(health, ensure_ascii=False, indent=2))

    print("\n=== stats ===")
    stats = session.get(BASE + "/api/stats", timeout=30).json()
    print("KG:", stats.get("kg", {}).get("entity_count"), "entities /", stats.get("kg", {}).get("triple_count"), "triples")
    print("GraphRAG:", stats.get("graphrag"))
    print("TransE MRR/Hits@10:", stats.get("transe", {}).get("mrr"), stats.get("transe", {}).get("hits@10"))

    print("\n=== graph all ===")
    graph_all = session.get(BASE + "/api/graph/all", timeout=30).json()
    print("nodes:", len(graph_all["nodes"]), "edges:", len(graph_all["edges"]))

    print("\n=== similar ===")
    similar = session.post(BASE + "/api/similar", json={"name": "佛香阁", "top_k": 5}, timeout=30).json()
    print("query:", similar["query"])
    print([(row["name"], row["score"]) for row in similar["results"]])
    print("triples:", len(similar["triples"]))

    print("\n=== graph entity ===")
    graph_entity = session.get(BASE + "/api/graph", params={"entity": "佛香阁", "limit": 20}, timeout=30).json()
    print("center:", graph_entity["center"], "nodes:", len(graph_entity["nodes"]), "edges:", len(graph_entity["edges"]))

    print("\n=== guide compare (this may take a minute) ===")
    guide = session.post(
        BASE + "/api/guide",
        json={"query": "介绍一下佛香阁", "mode": "compare"},
        timeout=300,
    )
    print("status:", guide.status_code)
    guide.raise_for_status()
    result = guide.json()
    print("baseline chars:", len(result.get("baseline", {}).get("answer", "")))
    print("enhanced chars:", len(result.get("enhanced", {}).get("answer", "")))
    print("elapsed:", result.get("elapsed_seconds"), "model:", result.get("model"))
    print("similar entities:", [row["name"] for row in result.get("knowledge", {}).get("similar_entities", [])])
    (ROOT / "outputs" / "part3_web_api_test.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    print("\n=== llm ping ===")
    ping = session.get(BASE + "/api/health", params={"check_llm": "true"}, timeout=120).json()
    print("llm_ping:", ping.get("llm_ping"))


if __name__ == "__main__":
    main()
