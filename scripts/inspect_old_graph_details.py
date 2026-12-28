"""Inspect the legacy Neo4j graph and its relationship to the 8 source texts."""
from __future__ import annotations

from collections import Counter
from pathlib import Path

from neo4j import GraphDatabase

INPUT_DIR = Path(r"D:\rag_project\summer_palace_kg\data\input")
URI = "bolt://127.0.0.1:7687"


def main() -> None:
    corpus = "\n".join(
        p.read_text(encoding="utf-8", errors="replace")
        for p in sorted(INPUT_DIR.glob("*.txt"))
    )

    driver = GraphDatabase.driver(URI)
    with driver.session() as session:
        print("--- relationship property keys ---")
        for row in session.run(
            "MATCH ()-[r]->() UNWIND keys(r) AS k RETURN k, count(*) AS c ORDER BY c DESC"
        ):
            print(row["k"], row["c"])

        print("--- sample untyped relationships ---")
        for row in session.run(
            "MATCH (a)-[r]->(b) WHERE r.rel_type IS NULL "
            "RETURN a.name AS a, labels(a) AS la, b.name AS b, labels(b) AS lb, "
            "properties(r) AS props LIMIT 15"
        ):
            print(row["a"], list(row["la"]), "->", row["b"], list(row["lb"]), row["props"])

        print("--- all typed relationships ---")
        for row in session.run(
            "MATCH (a)-[r]->(b) WHERE r.rel_type IS NOT NULL "
            "RETURN a.name AS a, r.rel_type AS t, b.name AS b ORDER BY t"
        ):
            print(row["a"], row["t"], row["b"])

        print("--- nodes by labels and corpus presence ---")
        rows = list(
            session.run(
                "MATCH (n) RETURN n.name AS name, labels(n) AS labels, properties(n) AS props"
            )
        )
        counter = Counter()
        missing = []
        for row in rows:
            labels = tuple(sorted(row["labels"])) or ("<none>",)
            name = row["name"] or ""
            present = name in corpus if name else False
            counter[(labels, present)] += 1
            if not present and name:
                missing.append((name, labels))
        for key, count in counter.most_common():
            print(key, count)
        print("--- examples not literally in corpus ---")
        for name, labels in missing[:40]:
            print(name, list(labels))

        print("--- label-less nodes sample ---")
        for row in session.run(
            "MATCH (n) WHERE size(labels(n)) = 0 "
            "RETURN n.name AS name, properties(n) AS props LIMIT 20"
        ):
            print(row["name"], row["props"])

    driver.close()


if __name__ == "__main__":
    main()
