"""Check which key entities from the 8 source texts exist in the KG."""
from __future__ import annotations

from pathlib import Path

import pandas as pd

ROOT = Path(r"D:\rag_project\summer_palace_kg")
entities = pd.read_csv(ROOT / "data" / "triples" / "entities_clean.csv").fillna("")

print("entities:", len(entities))
print("--- persons ---")
print(", ".join(entities[entities["primary_label"] == "Person"]["entity_name"]))
print("--- events ---")
print(", ".join(entities[entities["primary_label"] == "Event"]["entity_name"]))
print("--- areas ---")
print(", ".join(entities[entities["primary_label"] == "Area"]["entity_name"]))
print("--- routes ---")
print(", ".join(entities[entities["primary_label"] == "Route"]["entity_name"]))

checks = [
    "王国维",
    "耶律楚材",
    "郭守敬",
    "傅作义",
    "康有为",
    "梁启超",
    "李鸿章",
    "光绪皇帝",
    "慈禧太后",
    "乾隆皇帝",
    "鱼藻轩",
    "排云殿",
    "佛香阁",
    "长廊",
    "昆明湖",
    "万寿山",
    "宫廷区",
    "宫廷生活区",
    "风景游览区",
    "苑林区",
    "北京西北郊",
    "清华大学",
    "静安文集",
    "唱和",
    "英法联军",
    "八国联军",
    "联合国教科文组织",
    "世界文化遗产",
]
print("--- coverage ---")
name_set = set(entities["entity_name"])
for name in checks:
    print(("OK  " if name in name_set else "MISS"), name)
