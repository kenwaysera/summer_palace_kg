"""Import the cleaned Summer Palace KG into Neo4j and verify it."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
from neo4j import GraphDatabase

ROOT = Path(r"D:\rag_project\summer_palace_kg")
TRIPLES = ROOT / "data" / "triples"
URI = "bolt://127.0.0.1:7687"
BATCH = 100


def chunks(items: list[dict], size: int):
    for i in range(0, len(items), size):
        yield items[i : i + size]


def main() -> None:
    entities = pd.read_csv(TRIPLES / "entities_clean.csv").fillna("")
    triples = pd.read_csv(TRIPLES / "triples_clean.csv").fillna("")

    driver = GraphDatabase.driver(URI)
    with driver.session() as session:
        print("Clearing existing graph...")
        session.run("MATCH (n) DETACH DELETE n").consume()

        session.run(
            "CREATE CONSTRAINT entity_name_unique IF NOT EXISTS "
            "FOR (n:Entity) REQUIRE n.name IS UNIQUE"
        ).consume()
        session.run(
            "CREATE FULLTEXT INDEX entity_fulltext IF NOT EXISTS "
            "FOR (n:Entity) ON EACH [n.name, n.aliases, n.summary]"
        ).consume()

        print("Creating entity nodes...")
        base_rows = []
        labels_by_name = {}
        for row in entities.itertuples():
            props = json.loads(row.properties) if row.properties else {}
            props.pop("name", None)
            base_rows.append(
                {
                    "name": row.entity_name,
                    "type": row.primary_label,
                    "labels": row.labels,
                    "aliases": row.aliases,
                    "summary": row.summary,
                    "source": row.source,
                    "props": props,
                }
            )
            labels_by_name[row.entity_name] = [
                label for label in str(row.labels).split("|") if label
            ]
        for batch in chunks(base_rows, BATCH):
            session.run(
                "UNWIND $rows AS row "
                "MERGE (n:Entity {name: row.name}) "
                "SET n += row.props "
                "SET n.type = row.type, n.labels = row.labels, "
                "n.aliases = row.aliases, n.summary = row.summary, "
                "n.source = row.source",
                rows=batch,
            ).consume()

        # Add type labels. Use one query per distinct label to avoid dynamic label
        # interpolation in Cypher.
        distinct_labels = sorted({label for labels in labels_by_name.values() for label in labels})
        for label in distinct_labels:
            names = [n for n, labels in labels_by_name.items() if label in labels]
            if not names:
                continue
            safe_label = label.replace("`", "``")
            for batch in chunks([{"name": n} for n in names], BATCH):
                session.run(
                    f"UNWIND $rows AS row "
                    f"MATCH (n:Entity {{name: row.name}}) "
                    f"SET n:`{safe_label}`",
                    rows=batch,
                ).consume()
        print("labels added:", distinct_labels)

        print("Creating relationships...")
        rel_rows = triples.to_dict("records")
        for batch in chunks(rel_rows, BATCH):
            session.run(
                "UNWIND $rows AS row "
                "MATCH (a:Entity {name: row.head}) "
                "MATCH (b:Entity {name: row.tail}) "
                "MERGE (a)-[r:RELATED {relation: row.relation}]->(b) "
                "SET r.triple_id = row.triple_id, r.source = row.source, "
                "r.rel_year = row.rel_year",
                rows=batch,
            ).consume()

        print("Verifying...")
        entity_count = session.run(
            "MATCH (n:Entity) RETURN count(n) AS c"
        ).single()["c"]
        rel_count = session.run(
            "MATCH ()-[r:RELATED]->() RETURN count(r) AS c"
        ).single()["c"]
        print("entities", entity_count, "relationships", rel_count)
        print("type counts:")
        for row in session.run(
            "MATCH (n:Entity) RETURN n.type AS t, count(*) AS c ORDER BY c DESC"
        ):
            print(" ", row["t"], row["c"])
        print("top relations:")
        for row in session.run(
            "MATCH ()-[r:RELATED]->() RETURN r.relation AS rel, count(*) AS c "
            "ORDER BY c DESC LIMIT 15"
        ):
            print(" ", row["rel"], row["c"])
        print("sample triples:")
        for row in session.run(
            "MATCH (a:Entity)-[r:RELATED]->(b:Entity) "
            "RETURN a.name AS a, r.relation AS rel, b.name AS b LIMIT 10"
        ):
            print(" ", row["a"], "-", row["rel"], "->", row["b"])

    driver.close()


if __name__ == "__main__":
    main()
