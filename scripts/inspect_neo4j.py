"""Inspect the existing Neo4j graph schema and sample data."""
from __future__ import annotations

from neo4j import GraphDatabase

URI = "bolt://127.0.0.1:7687"


def main() -> None:
    driver = GraphDatabase.driver(URI)
    with driver.session() as session:
        print("--- rel_type counts ---")
        for row in session.run(
            "MATCH ()-[r]->() RETURN r.rel_type AS t, count(*) AS c ORDER BY c DESC"
        ):
            print(row["t"], row["c"])

        print("--- node labels ---")
        for row in session.run(
            "MATCH (n) RETURN labels(n) AS l, count(*) AS c ORDER BY c DESC"
        ):
            print(list(row["l"]), row["c"])

        print("--- sample triples ---")
        for row in session.run(
            "MATCH (a)-[r]->(b) "
            "RETURN a.name AS a, r.rel_type AS t, b.name AS b LIMIT 20"
        ):
            print(row["a"], row["t"], row["b"])

        print("--- sample labeled node properties ---")
        for label in ["Building", "Person", "Event"]:
            for row in session.run(f"MATCH (n:{label}) RETURN n LIMIT 2"):
                print(label, dict(row["n"]))

        print("--- node property keys ---")
        for row in session.run(
            "MATCH (n) UNWIND keys(n) AS k RETURN k, count(*) AS c ORDER BY c DESC"
        ):
            print(row["k"], row["c"])

    driver.close()


if __name__ == "__main__":
    main()
