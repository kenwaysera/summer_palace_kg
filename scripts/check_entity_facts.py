"""Inspect properties and triples for a few entities to catch legacy errors."""
from __future__ import annotations

import json
from pathlib import Path

from neo4j import GraphDatabase

URI = "bolt://127.0.0.1:7687"
NAMES = ["佛香阁", "清晏舫", "长廊", "万寿山", "颐和园", "排云殿", "智慧海", "十七孔桥"]

driver = GraphDatabase.driver(URI)
with driver.session() as session:
    for name in NAMES:
        row = session.run(
            "MATCH (n:Entity {name: $name}) RETURN properties(n) AS props", name=name
        ).single()
        print("=" * 60)
        print(name, json.dumps(row["props"], ensure_ascii=False) if row else None)
        for rel in session.run(
            "MATCH (n:Entity {name: $name})-[r:RELATED]-(m:Entity) "
            "RETURN startNode(r).name AS head, r.relation AS relation, "
            "endNode(r).name AS tail",
            name=name,
        ):
            print("  ", rel["head"], "-", rel["relation"], "->", rel["tail"])
driver.close()
