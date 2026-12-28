"""Clean the legacy Summer Palace graph into a typed, deduplicated KG dataset.

The legacy graph is a useful Chinese knowledge base, but it contains:
- duplicate nodes with the same name but different labels,
- isolated Area nodes whose names are corrupted,
- nodes without labels (mostly attribute values),
- relationships whose relation is stored either as ``relation`` or ``rel_type``.

This script normalises those issues and writes:
- entities_clean.csv
- triples_clean.csv
- kg_stats.json
"""
from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from pathlib import Path

import pandas as pd

ROOT = Path(r"D:\rag_project\summer_palace_kg")
DATA = ROOT / "data" / "legacy_graph"
OUT = ROOT / "data" / "triples"

# Nodes whose names are simple aliases of another node. These are merged into the
# canonical entity; the alias is recorded in the canonical entity's ``aliases``
# property. Only merge aliases that have no other independent semantics.
ALIAS_MERGE = {
    "石舫": "清晏舫",
    "铜亭": "宝云阁",
    "勤政殿": "仁寿殿",
    "惠山园": "谐趣园",
    "败家石": "青芝岫",
}

# Some duplicate-name nodes carry both labels. Choose the most useful primary
# label for the KG while keeping the other label as a secondary label.
PRIMARY_OVERRIDE = {
    "铜牛": "Artifact",
    "铜牛铭": "Artifact",
    "万寿山昆明湖石碑": "Artifact",
}

PRIMARY_PRIORITY = [
    "Building",
    "Artifact",
    "Couplet",
    "Plant",
    "Person",
    "Event",
    "Area",
    "Route",
    "Organization",
    "Species",
    "Time",
    "Quantity",
    "Work",
    "Concept",
]

# Manual labels for the legacy graph's unlabeled nodes. Most of these nodes are
# attribute values (dynasty, height, source text, ...) or top-level entities
# (Yiyuan Yuan, Kunming Lake, ...) that were never typed in the old import.
LABELS_BY_NAME: dict[str, str] = {}
for names, label in [
    (
        {
            "颐和园",
            "昆明湖",
            "长河",
            "西堤",
            "西堤六桥",
            "清漪园",
            "万寿山后山",
            "万寿山",
            "昆明湖东堤",
            "长廊西段北岸",
            "万寿山前山山脚",
            "万寿山前山",
            "乐寿堂院内",
            "昆明湖南端",
            "玉泉山",
            "西山",
            "三山五园",
            "南湖岛",
        },
        "Area",
    ),
    (
        {
            "绣漪桥",
            "仁寿门",
            "介寿堂",
            "德和园",
            "界湖桥",
            "豳风桥",
            "镜桥",
            "练桥",
            "柳桥",
            "养云轩",
            "德和园颐乐殿",
            "岳阳楼",
            "杭州宋代法云寺藏经阁",
        },
        "Building",
    ),
    ({"英法联军", "八国联军"}, "Organization"),
    ({"白玉兰", "油松", "桧柏"}, "Species"),
    ({"琉璃无量寿佛", "败家石"}, "Artifact"),
    ({"光绪被软禁"}, "Event"),
    (
        {
            "郭璞神仙排云出诗句",
            "郭璞诗句",
            "万寿山昆明湖",
        },
        "Work",
    ),
    (
        {
            "3月下旬至4月上旬",
            "1755年",
            "10月下旬至11月中旬",
            "7月上旬至8月下旬",
            "4月中旬至5月上旬",
            "1751年",
            "春季",
            "夏季",
            "秋季",
            "冬季",
            "2007年",
            "1860年",
            "1888年",
            "1998年",
        },
        "Time",
    ),
    (
        {
            "约180年",
            "36米",
            "207吨",
            "7.55米",
            "1008尊",
            "14000余幅",
            "544只",
            "150米",
            "17个",
            "约200万立方米",
            "3层",
            "728米",
            "约2.5公里",
            "60余间",
            "3-4小时",
        },
        "Quantity",
    ),
    (
        {
            "龙凤呈祥",
            "连体生长",
            "镇水",
            "河清海晏",
            "中西合璧",
            "青铜",
            "苏式彩绘",
            "三层戏台",
            "福禄寿三台",
            "藏经",
            "小小斗拱工匠",
            "长廊故事寻踪",
            "国家5A级旅游景区",
            "金光穿洞",
            "八角攒尖顶",
            "中国现存最大古戏楼",
            "中国现存最大铜铸建筑",
            "中国现存最大古代铜牛",
            "中国最长画廊",
            "借景",
            "轴线对称",
            "园中园",
            "红色历史纪念地",
            "桑蚕农耕研学",
            "宫廷戏曲演出",
            "慈禧赏月观雨场所",
            "登高观景",
            "如在画中",
            "春日观景",
            "桥头休憩",
            "颐和园正门",
            "后山入口",
            "东堤入口",
            "京剧名家",
            "乾隆皇帝生母",
            "光绪皇帝皇后",
            "玉泉山泉水",
            "皇家水上御道",
            "昆明湖出水口",
            "汉白玉",
            "高拱石拱桥",
            "曼陀罗格局",
            "藏传佛教",
            "无梁殿",
            "佛教建筑",
            "藏经阁",
            "重檐歇山顶",
            "世界文化遗产名录",
            "皇家水上御道",
        },
        "Concept",
    ),
]:
    for name in names:
        LABELS_BY_NAME[name] = label

# 27 relationships used ``rel_type`` instead of the Chinese ``relation`` value.
REL_TYPE_ZH = {
    "DESTROY": "焚毁",
    "PARTICIPATE": "参与",
    "LEADS_TO": "通往",
    "SPONSOR": "主持修建",
    "RESIDENCE_OF": "居住于",
    "NEAR": "邻近",
    "HOST_EVENT": "举办",
    "PERFORM_AT": "演出于",
    "COLLECTOR": "收藏",
    "CONNECT": "连接",
}

SOURCE_KEYS = (
    "description",
    "feature",
    "function",
    "historical_value",
    "meaning",
    "content",
    "cultural_meaning",
    "role",
    "category",
    "type",
    "species",
    "source",
)


def pick_primary(labels: set[str], name: str) -> str:
    if name in PRIMARY_OVERRIDE:
        return PRIMARY_OVERRIDE[name]
    for label in PRIMARY_PRIORITY:
        if label in labels:
            return label
    return sorted(labels)[0] if labels else "Concept"


def make_summary(props: dict) -> str:
    for key in SOURCE_KEYS:
        value = props.get(key)
        if value:
            if isinstance(value, list):
                return "；".join(str(v) for v in value)[:500]
            return str(value)[:500]
    return ""


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    nodes_df = pd.read_csv(DATA / "nodes.csv", dtype={"name": str}).fillna(
        {"name": "", "labels": "", "props": "{}"}
    )
    edges_df = pd.read_csv(DATA / "edges.csv").fillna(
        {"src": "", "dst": "", "type": "", "props": "{}"}
    )

    # Build the node-id -> name mapping and drop corrupted isolated Area nodes.
    raw_nodes: dict[int, dict] = {}
    dropped_ids: set[int] = set()
    for row in nodes_df.itertuples():
        name = str(row.name or "").strip()
        labels = {x for x in str(row.labels or "").split("|") if x}
        props = json.loads(row.props) if row.props else {}
        if "\ufffd" in name:
            dropped_ids.add(int(row.node_id))
            continue
        if name:
            raw_nodes[int(row.node_id)] = {
                "name": name,
                "labels": labels,
                "props": props,
            }

    # Assign labels to unlabeled nodes.
    unresolved = []
    for node in raw_nodes.values():
        if not node["labels"] and node["name"] not in ALIAS_MERGE:
            label = LABELS_BY_NAME.get(node["name"])
            if label is None:
                unresolved.append(node["name"])
                label = "Concept"
            node["labels"].add(label)
    if unresolved:
        print("WARNING unlabeled nodes defaulted to Concept:", unresolved)

    # Final canonical name for every raw node id (duplicate name + alias merge).
    id_to_name = {
        nid: ALIAS_MERGE.get(node["name"], node["name"])
        for nid, node in raw_nodes.items()
    }
    all_names = set(id_to_name.values())

    # Merge nodes that share a canonical name.
    merged: dict[str, dict] = {}
    for nid, node in raw_nodes.items():
        canonical = id_to_name[nid]
        entry = merged.setdefault(
            canonical,
            {"name": canonical, "labels": set(), "props": {}, "aliases": set()},
        )
        if node["name"] == canonical:
            entry["labels"].update(node["labels"])
        for key, value in node["props"].items():
            if key == "name":
                continue
            if key not in entry["props"] or not entry["props"][key]:
                entry["props"][key] = value
        if node["name"] != canonical:
            entry["aliases"].add(node["name"])

    # Build edges, resolving node ids and relation labels.
    triple_map: dict[tuple[str, str, str], dict] = {}
    skipped = Counter()
    for row in edges_df.itertuples():
        src_id = int(row.src_id)
        dst_id = int(row.dst_id)
        if src_id in dropped_ids or dst_id in dropped_ids:
            skipped["dropped_node"] += 1
            continue
        src = id_to_name.get(src_id)
        dst = id_to_name.get(dst_id)
        if not src or not dst:
            skipped["missing_id"] += 1
            continue
        props = json.loads(row.props) if row.props else {}
        relation = str(props.get("relation") or "").strip()
        if not relation:
            rel_type = str(props.get("rel_type") or row.type or "").strip()
            relation = REL_TYPE_ZH.get(rel_type, rel_type)
        if not relation:
            relation = "相关"
        if not src or not dst:
            skipped["empty_name"] += 1
            continue
        if src == dst:
            skipped["self_loop"] += 1
            continue
        key = (src, relation, dst)
        if key not in triple_map:
            triple_map[key] = {
                "source": set(),
                "rel_year": set(),
            }
        if props.get("source"):
            triple_map[key]["source"].add(str(props["source"]))
        if props.get("rel_year"):
            triple_map[key]["rel_year"].add(str(props["rel_year"]))

    # Remove nodes that became isolated and do not create new edges.
    all_names = {
        n
        for n in all_names
        if n in merged
    }
    used_names = set()
    for src, _, dst in triple_map:
        used_names.add(src)
        used_names.add(dst)
    # Keep entities that appear in at least one triple. This removes leftover
    # isolated alias/value nodes and guarantees a connected-enough graph.
    entity_names = sorted(used_names)

    entity_rows = []
    for name in entity_names:
        entry = merged[name]
        labels = sorted(entry["labels"])
        primary = pick_primary(set(labels), name)
        props = entry["props"]
        entity_rows.append(
            {
                "entity_name": name,
                "labels": "|".join(labels),
                "primary_label": primary,
                "aliases": "|".join(sorted(entry["aliases"])),
                "summary": make_summary(props),
                "source": str(props.get("source", "")),
                "properties": json.dumps(props, ensure_ascii=False),
            }
        )
    entities_df = pd.DataFrame(entity_rows)

    triple_rows = []
    for i, ((src, relation, dst), meta) in enumerate(
        sorted(triple_map.items()), start=1
    ):
        triple_rows.append(
            {
                "triple_id": f"T{i:04d}",
                "head": src,
                "head_type": next(
                    (e["primary_label"] for e in entity_rows if e["entity_name"] == src),
                    "Concept",
                ),
                "relation": relation,
                "tail": dst,
                "tail_type": next(
                    (e["primary_label"] for e in entity_rows if e["entity_name"] == dst),
                    "Concept",
                ),
                "source": "；".join(sorted(meta["source"])),
                "rel_year": "；".join(sorted(meta["rel_year"])),
            }
        )
    triples_df = pd.DataFrame(triple_rows)

    entities_df.to_csv(OUT / "entities_clean.csv", index=False, encoding="utf-8-sig")
    triples_df.to_csv(OUT / "triples_clean.csv", index=False, encoding="utf-8-sig")

    # Chinese-column review export for the student / thesis appendix.
    review_df = triples_df.rename(
        columns={
            "triple_id": "编号",
            "head": "头实体",
            "head_type": "头实体类型",
            "relation": "关系",
            "tail": "尾实体",
            "tail_type": "尾实体类型",
            "source": "来源",
            "rel_year": "年份",
        }
    )
    review_df.to_csv(OUT / "triples_review_zh.csv", index=False, encoding="utf-8-sig")

    stats = {
        "entity_count": int(len(entities_df)),
        "triple_count": int(len(triples_df)),
        "relation_count": int(triples_df["relation"].nunique()),
        "entity_type_counts": entities_df["primary_label"].value_counts().to_dict(),
        "relation_top30": triples_df["relation"].value_counts().head(30).to_dict(),
        "skipped": dict(skipped),
        "dropped_node_count": len(dropped_ids),
        "unresolved_unlabeled": unresolved,
        "dropped_ids": sorted(dropped_ids),
    }
    (OUT / "kg_stats.json").write_text(
        json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    print("entities", entities_df.shape)
    print("triples", triples_df.shape)
    print("relations", triples_df["relation"].nunique())
    print("entity types", entities_df["primary_label"].value_counts().to_dict())
    print("skipped", dict(skipped), "dropped", len(dropped_ids))
    print("top relations", triples_df["relation"].value_counts().head(15).to_dict())
    print("saved", OUT)


if __name__ == "__main__":
    main()
