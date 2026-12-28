"""Apply manual proofreading corrections and additions to the cleaned KG.

The legacy graph has several gaps and a couple of known factual errors.  This
script records the corrections explicitly and can be re-run from the base files
produced by ``build_kg_dataset.py``.
"""
from __future__ import annotations

import json
import shutil
import sys
from collections import Counter
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

TRIPLES_DIR = ROOT / "data" / "triples"
BASE_TRIPLES = TRIPLES_DIR / "triples_clean_base.csv"
BASE_ENTITIES = TRIPLES_DIR / "entities_clean_base.csv"
FINAL_TRIPLES = TRIPLES_DIR / "triples_clean.csv"
FINAL_ENTITIES = TRIPLES_DIR / "entities_clean.csv"

# ---------------------------------------------------------------------------
# Corrections
# ---------------------------------------------------------------------------
REMOVALS = [
    # The 8 source texts give 佛香阁 height as 41m. The legacy graph reused
    # 清晏舫's 36m as 佛香阁's height.
    ("佛香阁", "高度", "36米"),
]

ENTITY_UPDATES: dict[str, dict] = {
    "佛香阁": {
        "summary": "万寿山前山标志性建筑，高41米，八面三层四重檐，全园体量最大，内供接引佛。",
        "properties": {"function": "礼佛、全园制高点观景", "height": "41米"},
    },
    "长廊": {
        "properties": {"rebuilt_year": "1886"},
    },
    "万寿山": {
        "aliases_add": ["瓮山"],
        "summary": "燕山余脉，高58.59米，颐和园主山；前山为宫廷建筑与佛香阁所在，后山分布四大部洲等建筑。",
        "properties": {"height": "58.59米"},
    },
    "昆明湖": {
        "aliases_add": ["西湖", "瓮山泊"],
        "summary": "清代皇家园林中最大的湖泊，原名西湖、瓮山泊，湖中有南湖岛、藻鉴堂岛、治镜阁岛。",
    },
    "颐和园": {
        "summary": "清代皇家园林，前身为清漪园，位于北京西北郊，1998年列入世界文化遗产。",
    },
    "清漪园": {
        "summary": "颐和园前身，始建于乾隆十五年（1750年），1860年遭英法联军焚毁，1888年重建后改名颐和园。",
    },
    "智慧海": {
        "aliases_add": ["无量殿"],
    },
    "苏州街": {
        "aliases_add": ["买卖街"],
    },
    "万寿山前山": {
        "aliases_add": ["前山"],
    },
    "万寿山后山": {
        "aliases_add": ["后山"],
    },
    "多宝琉璃塔": {
        "aliases_add": ["多宝塔"],
    },
    "排云殿": {
        "summary": "万寿山前山中轴线上的重要殿宇，原址为大报恩延寿寺，慈禧重建后改为排云殿，用作祝寿受贺场所。",
    },
}

# ---------------------------------------------------------------------------
# New entities
# ---------------------------------------------------------------------------
NEW_ENTITIES: dict[str, dict] = {}


def add_new(name: str, label: str, summary: str, source: str, aliases=None, properties=None):
    NEW_ENTITIES[name] = {
        "labels": [label],
        "primary_label": label,
        "aliases": aliases or [],
        "summary": summary,
        "source": source,
        "properties": properties or {},
    }


# Areas
add_new("宫廷生活区", "Area", "颐和园宫廷区，以仁寿殿为核心，包括乐寿堂、玉澜堂、宜芸馆、德和园等建筑。", "颐和园名胜古迹.txt", ["宫廷区"])
add_new("风景游览区", "Area", "颐和园苑林区，主体为万寿山与昆明湖。", "颐和园名胜古迹.txt", ["苑林区"])
add_new("北京西北郊", "Area", "颐和园所在区域，西山余脉环抱，玉泉山、万寿山分布其间。", "颐和园的历史.txt")
add_new("万寿山山顶", "Area", "万寿山顶部，智慧海所在地。", "颐和园名胜古迹.txt")
add_new("后溪河", "Area", "万寿山北麓河道，苏州街位于其两岸。", "颐和园名胜古迹.txt", ["后湖"])
add_new("藻鉴堂岛", "Area", "昆明湖湖心三岛之一。", "颐和园的历史.txt")
add_new("治镜阁岛", "Area", "昆明湖湖心三岛之一。", "颐和园的历史.txt")
add_new("浙江海宁", "Area", "王国维的籍贯。", "名人踪迹.txt")
add_new("燕山余脉", "Concept", "万寿山所属山脉。", "颐和园名胜古迹.txt")
add_new("北京", "Area", "颐和园所在城市。", "颐和园的历史.txt")

# Numeric / temporal values
add_new("41米", "Quantity", "佛香阁建筑高度，约41米。", "颐和园名胜古迹.txt")
add_new("58.59米", "Quantity", "万寿山高度。", "颐和园名胜古迹.txt")
add_new("273间", "Quantity", "长廊的间数。", "颐和园名胜古迹.txt")
add_new("1927年6月2日", "Time", "王国维在颐和园昆明湖投湖自尽的日期。", "名人踪迹.txt")
add_new("1190年", "Time", "耶律楚材出生年份。", "名人踪迹.txt")
add_new("1886年", "Time", "长廊重建年份，即光绪十二年。", "颐和园名胜古迹.txt")
add_new("1948年12月13日", "Time", "人民解放军进驻颐和园日期。", "保护措施.txt")

# Buildings / structures
add_new("鱼藻轩", "Building", "昆明湖畔临水建筑，位于排云殿西侧，1927年王国维在此投湖。", "名人踪迹.txt")
add_new("排云门", "Building", "排云殿建筑群的前导门。", "颐和园名胜古迹.txt")
add_new("二宫门", "Building", "排云殿建筑群的第二道门。", "颐和园名胜古迹.txt")
add_new("德辉殿", "Building", "万寿山前山中轴线建筑。", "颐和园名胜古迹.txt")
add_new("云辉玉宇牌楼", "Building", "万寿山前山中轴线起点的牌楼。", "颐和园名胜古迹.txt")
add_new("五方阁", "Building", "万寿山西侧建筑，宝云阁位于其院落。", "颐和园名胜古迹.txt")
add_new("写秋轩", "Building", "万寿山后山建筑。", "颐和园名胜古迹.txt")
add_new("对鸥舫", "Building", "长廊连接的临水建筑，帝后游览昆明湖的登船码头。", "颐和园名胜古迹.txt")
add_new("石丈亭", "Building", "长廊西端建筑。", "颐和园名胜古迹.txt")
add_new("邀月门", "Building", "长廊东端门。", "颐和园名胜古迹.txt")
add_new("文昌阁", "Building", "昆明湖东堤北端的城关建筑。", "颐和园名胜古迹.txt")
add_new("夕佳楼", "Building", "昆明湖东岸二层小楼，南接玉澜堂，北接宜芸馆。", "颐和园名胜古迹.txt")
add_new("澹宁堂", "Building", "万寿山后山东部建筑，1996年复建。", "保护措施.txt")
add_new("大报恩延寿寺", "Building", "排云殿原址寺院。", "颐和园名胜古迹.txt")
add_new("玉峰塔", "Building", "玉泉山上的塔，颐和园借景对象。", "颐和园名胜古迹.txt")
add_new("接引佛", "Artifact", "佛香阁内供奉的佛像。", "颐和园名胜古迹.txt")

# Organisations / people / works / events / concepts
add_new("清华大学", "Organization", "王国维曾任教的大学。", "名人踪迹.txt")
add_new("联合国教科文组织", "Organization", "1998年认定颐和园为世界文化遗产。", "保护措施.txt")
add_new("人民解放军", "Organization", "1948年进驻颐和园。", "保护措施.txt")
add_new("王国维", "Person", "浙江海宁人，近代学者，曾任清华大学教授，与梁启超、陈寅恪、赵元任并称清华四大导师。1927年6月2日在颐和园昆明湖投湖自尽。", "名人踪迹.txt")
add_new("耶律楚材", "Person", "契丹皇族后代，元代政治家，官至中书令，葬于瓮山（今万寿山）脚下。", "名人踪迹.txt")
add_new("郭守敬", "Person", "元代水利专家，开辟上游水源，导引山泉汇入瓮山泊。", "颐和园的历史.txt")
add_new("傅作义", "Person", "1948年与解放军代表在景福阁谈判，达成和平解放北平协议。", "保护措施.txt")
add_new("成吉思汗", "Person", "耶律楚材于1218年跟随其从军参政。", "名人踪迹.txt")
add_new("陈寅恪", "Person", "与王国维等并称清华四大导师。", "名人踪迹.txt")
add_new("赵元任", "Person", "与王国维等并称清华四大导师。", "名人踪迹.txt")
add_new("静安文集", "Work", "王国维的著作。", "名人踪迹.txt")
add_new("清华四大导师", "Concept", "梁启超、王国维、陈寅恪、赵元任的并称。", "名人踪迹.txt")
add_new("和平解放北平谈判", "Event", "1948年解放军代表与傅作义代表在景福阁谈判，达成和平解放北平协议。", "保护措施.txt")
add_new("近代学者", "Concept", "王国维的身份。", "名人踪迹.txt")
add_new("元代政治家", "Concept", "耶律楚材的身份。", "名人踪迹.txt")
add_new("元代水利专家", "Concept", "郭守敬的身份。", "颐和园的历史.txt")
add_new("契丹", "Concept", "耶律楚材的民族。", "名人踪迹.txt")
add_new("中书令", "Concept", "耶律楚材担任的官职。", "名人踪迹.txt")
add_new("清代皇家最大湖泊", "Concept", "昆明湖是清代皇家最大湖泊。", "颐和园名胜古迹.txt")
add_new("国内最长游廊", "Concept", "长廊是国内最长游廊。", "颐和园名胜古迹.txt")
add_new("帝后登船码头", "Concept", "对鸥舫是帝后游览昆明湖的登船码头。", "颐和园名胜古迹.txt")

# ---------------------------------------------------------------------------
# Additions: (head, relation, tail, source)
# ---------------------------------------------------------------------------
ADDITIONS: list[tuple[str, str, str, str]] = [
    # Core corrections / measurements
    ("佛香阁", "高度", "41米", "颐和园名胜古迹.txt"),
    ("佛香阁", "位于", "万寿山前山", "颐和园名胜古迹.txt"),
    ("佛香阁", "供奉", "接引佛", "颐和园名胜古迹.txt"),
    ("万寿山", "高度", "58.59米", "颐和园名胜古迹.txt"),
    ("万寿山", "属于", "燕山余脉", "颐和园名胜古迹.txt"),
    ("万寿山", "包含", "万寿山前山", "颐和园名胜古迹.txt"),
    ("万寿山", "包含", "万寿山后山", "颐和园名胜古迹.txt"),
    ("万寿山", "包含", "万寿山山顶", "颐和园名胜古迹.txt"),
    ("长廊", "间数", "273间", "颐和园名胜古迹.txt"),
    ("长廊", "重建年份", "1886年", "颐和园名胜古迹.txt"),
    ("长廊", "起点", "邀月门", "颐和园名胜古迹.txt"),
    ("长廊", "终点", "石丈亭", "颐和园名胜古迹.txt"),
    ("长廊", "连接", "对鸥舫", "颐和园名胜古迹.txt"),
    ("长廊", "连接", "鱼藻轩", "颐和园名胜古迹.txt"),
    ("长廊", "是", "国内最长游廊", "颐和园名胜古迹.txt"),
    ("长廊", "位于", "万寿山前山", "颐和园名胜古迹.txt"),
    ("长廊", "位于", "昆明湖", "颐和园名胜古迹.txt"),
    ("昆明湖", "是", "清代皇家最大湖泊", "颐和园名胜古迹.txt"),
    # Administrative / location structure
    ("颐和园", "位于", "北京西北郊", "颐和园的历史.txt"),
    ("颐和园", "位于", "北京", "颐和园的历史.txt"),
    ("颐和园", "包含", "万寿山", "颐和园名胜古迹.txt"),
    ("颐和园", "包含", "昆明湖", "颐和园名胜古迹.txt"),
    ("颐和园", "包含", "宫廷生活区", "颐和园名胜古迹.txt"),
    ("颐和园", "包含", "风景游览区", "颐和园名胜古迹.txt"),
    ("颐和园", "借入园内", "玉峰塔", "颐和园名胜古迹.txt"),
    ("玉峰塔", "位于", "玉泉山", "颐和园名胜古迹.txt"),
    ("宫廷生活区", "包含", "仁寿殿", "颐和园名胜古迹.txt"),
    ("宫廷生活区", "包含", "乐寿堂", "颐和园名胜古迹.txt"),
    ("宫廷生活区", "包含", "玉澜堂", "颐和园名胜古迹.txt"),
    ("宫廷生活区", "包含", "宜芸馆", "颐和园名胜古迹.txt"),
    ("宫廷生活区", "包含", "德和园", "颐和园名胜古迹.txt"),
    ("风景游览区", "包含", "万寿山", "颐和园名胜古迹.txt"),
    ("风景游览区", "包含", "昆明湖", "颐和园名胜古迹.txt"),
    ("仁寿殿", "位于", "宫廷生活区", "颐和园名胜古迹.txt"),
    ("乐寿堂", "位于", "宫廷生活区", "颐和园名胜古迹.txt"),
    ("玉澜堂", "位于", "宫廷生活区", "颐和园名胜古迹.txt"),
    ("宜芸馆", "位于", "宫廷生活区", "颐和园名胜古迹.txt"),
    ("德和园", "位于", "宫廷生活区", "颐和园名胜古迹.txt"),
    ("昆明湖", "包含", "南湖岛", "颐和园名胜古迹.txt"),
    ("昆明湖", "包含", "藻鉴堂岛", "颐和园名胜古迹.txt"),
    ("昆明湖", "包含", "治镜阁岛", "颐和园名胜古迹.txt"),
    # Buildings / landscape details
    ("苏州街", "位于", "后溪河", "颐和园名胜古迹.txt"),
    ("后溪河", "位于", "万寿山后山", "颐和园名胜古迹.txt"),
    ("鱼藻轩", "位于", "昆明湖", "名人踪迹.txt"),
    ("鱼藻轩", "邻近", "排云殿", "名人踪迹.txt"),
    ("听鹂馆", "属于", "长廊", "颐和园名胜古迹.txt"),
    ("文昌阁", "位于", "昆明湖东堤", "颐和园名胜古迹.txt"),
    ("夕佳楼", "位于", "昆明湖", "颐和园名胜古迹.txt"),
    ("夕佳楼", "南接", "玉澜堂", "颐和园名胜古迹.txt"),
    ("夕佳楼", "北接", "宜芸馆", "颐和园名胜古迹.txt"),
    ("澹宁堂", "位于", "万寿山后山", "保护措施.txt"),
    ("智慧海", "位于", "万寿山山顶", "颐和园名胜古迹.txt"),
    ("排云门", "位于", "万寿山前山", "颐和园名胜古迹.txt"),
    ("二宫门", "位于", "万寿山前山", "颐和园名胜古迹.txt"),
    ("德辉殿", "位于", "万寿山前山", "颐和园名胜古迹.txt"),
    ("云辉玉宇牌楼", "位于", "万寿山前山", "颐和园名胜古迹.txt"),
    ("五方阁", "位于", "万寿山前山", "颐和园名胜古迹.txt"),
    ("宝云阁", "位于", "五方阁", "颐和园名胜古迹.txt"),
    ("写秋轩", "位于", "万寿山后山", "颐和园名胜古迹.txt"),
    ("对鸥舫", "位于", "昆明湖", "颐和园名胜古迹.txt"),
    ("对鸥舫", "功能是", "帝后登船码头", "颐和园名胜古迹.txt"),
    ("石丈亭", "位于", "昆明湖", "颐和园名胜古迹.txt"),
    ("邀月门", "位于", "万寿山前山", "颐和园名胜古迹.txt"),
    ("排云门", "通往", "排云殿", "颐和园名胜古迹.txt"),
    ("二宫门", "通往", "排云殿", "颐和园名胜古迹.txt"),
    ("排云殿", "原址为", "大报恩延寿寺", "颐和园名胜古迹.txt"),
    ("排云殿", "位于", "万寿山前山", "颐和园名胜古迹.txt"),
    ("光绪被软禁", "发生在", "玉澜堂", "颐和园的历史.txt"),
    # Wang Guowei / Yelü Chucai / Guo Shoujing / Fu Zuoyi
    ("王国维", "身份", "近代学者", "名人踪迹.txt"),
    ("王国维", "籍贯", "浙江海宁", "名人踪迹.txt"),
    ("王国维", "著作", "静安文集", "名人踪迹.txt"),
    ("王国维", "任教于", "清华大学", "名人踪迹.txt"),
    ("王国维", "属于", "清华四大导师", "名人踪迹.txt"),
    ("王国维", "逝世于", "昆明湖", "名人踪迹.txt"),
    ("王国维", "投湖地点", "鱼藻轩", "名人踪迹.txt"),
    ("王国维", "逝世时间", "1927年6月2日", "名人踪迹.txt"),
    ("梁启超", "属于", "清华四大导师", "名人踪迹.txt"),
    ("陈寅恪", "属于", "清华四大导师", "名人踪迹.txt"),
    ("赵元任", "属于", "清华四大导师", "名人踪迹.txt"),
    ("耶律楚材", "身份", "元代政治家", "名人踪迹.txt"),
    ("耶律楚材", "民族", "契丹", "名人踪迹.txt"),
    ("耶律楚材", "官职", "中书令", "名人踪迹.txt"),
    ("耶律楚材", "出生年份", "1190年", "名人踪迹.txt"),
    ("耶律楚材", "跟随", "成吉思汗", "名人踪迹.txt"),
    ("耶律楚材", "葬于", "万寿山", "名人踪迹.txt"),
    ("郭守敬", "身份", "元代水利专家", "颐和园的历史.txt"),
    ("郭守敬", "开辟", "玉泉山泉水", "颐和园的历史.txt"),
    # Modern history / heritage
    ("人民解放军", "进驻", "颐和园", "保护措施.txt"),
    ("人民解放军", "进驻时间", "1948年12月13日", "保护措施.txt"),
    ("人民解放军", "参与", "和平解放北平谈判", "保护措施.txt"),
    ("傅作义", "参与", "和平解放北平谈判", "保护措施.txt"),
    ("傅作义", "谈判于", "景福阁", "保护措施.txt"),
    ("和平解放北平谈判", "举行于", "景福阁", "保护措施.txt"),
    ("联合国教科文组织", "认定", "颐和园", "保护措施.txt"),
]


def main() -> None:
    # Keep an immutable base copy from the legacy-cleaning step.
    if not BASE_TRIPLES.exists():
        shutil.copy2(FINAL_TRIPLES, BASE_TRIPLES)
        shutil.copy2(FINAL_ENTITIES, BASE_ENTITIES)

    entities = pd.read_csv(BASE_ENTITIES).fillna("")
    triples = pd.read_csv(BASE_TRIPLES).fillna("")

    # Apply updates to existing entities.
    alias_additions = Counter()
    for name, update in ENTITY_UPDATES.items():
        mask = entities["entity_name"] == name
        if not mask.any():
            print("WARNING entity update target not found:", name)
            continue
        idx = entities.index[mask][0]
        if "summary" in update:
            entities.at[idx, "summary"] = update["summary"]
        if "aliases_add" in update:
            existing_aliases = [
                a for a in str(entities.at[idx, "aliases"]).split("|") if a
            ]
            merged = list(dict.fromkeys(existing_aliases + update["aliases_add"]))
            entities.at[idx, "aliases"] = "|".join(merged)
        if "properties" in update:
            props = json.loads(entities.at[idx, "properties"]) if entities.at[idx, "properties"] else {}
            props.update(update["properties"])
            entities.at[idx, "properties"] = json.dumps(props, ensure_ascii=False)
        if "aliases_add" in update:
            alias_additions[name] = len(update["aliases_add"])

    # Add new entities.
    new_rows = []
    for name, data in NEW_ENTITIES.items():
        if name in set(entities["entity_name"]):
            print("note: new entity already exists:", name)
            continue
        new_rows.append(
            {
                "entity_name": name,
                "labels": "|".join(data["labels"]),
                "primary_label": data["primary_label"],
                "aliases": "|".join(data["aliases"]),
                "summary": data["summary"],
                "source": data["source"],
                "properties": json.dumps(
                    {"description": data["summary"], **data["properties"]},
                    ensure_ascii=False,
                ),
            }
        )
    if new_rows:
        entities = pd.concat([entities, pd.DataFrame(new_rows)], ignore_index=True)

    # Remove contradictions.
    removed = 0
    for head, relation, tail in REMOVALS:
        mask = (
            (triples["head"] == head)
            & (triples["relation"] == relation)
            & (triples["tail"] == tail)
        )
        removed += int(mask.sum())
        triples = triples.loc[~mask].copy()

    # Add triples.
    type_by_name = {
        row.entity_name: row.primary_label for row in entities.itertuples()
    }
    existing_keys = {
        (row.head, row.relation, row.tail) for row in triples.itertuples()
    }
    added = 0
    missing_endpoints: set[str] = set()
    new_triple_rows = []
    for head, relation, tail, source in ADDITIONS:
        if head not in type_by_name or tail not in type_by_name:
            missing_endpoints.add(head if head not in type_by_name else tail)
            continue
        if (head, relation, tail) in existing_keys:
            continue
        new_triple_rows.append(
            {
                "head": head,
                "head_type": type_by_name[head],
                "relation": relation,
                "tail": tail,
                "tail_type": type_by_name[tail],
                "source": source,
                "rel_year": "",
            }
        )
        existing_keys.add((head, relation, tail))
        added += 1
    if new_triple_rows:
        triples = pd.concat([triples, pd.DataFrame(new_triple_rows)], ignore_index=True)

    if missing_endpoints:
        raise RuntimeError(f"missing endpoints in additions: {sorted(missing_endpoints)}")

    # Recompute types, deduplicate, and number.
    triples["head_type"] = triples["head"].map(type_by_name)
    triples["tail_type"] = triples["tail"].map(type_by_name)
    triples = triples.drop_duplicates(subset=["head", "relation", "tail"], keep="first")
    triples = triples.drop(columns=["triple_id"], errors="ignore")
    triples.insert(0, "triple_id", [f"T{i:04d}" for i in range(1, len(triples) + 1)])

    # Also write the Chinese review sheet.
    review = triples.rename(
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

    entities.to_csv(FINAL_ENTITIES, index=False, encoding="utf-8-sig")
    triples.to_csv(FINAL_TRIPLES, index=False, encoding="utf-8-sig")
    review.to_csv(TRIPLES_DIR / "triples_review_zh.csv", index=False, encoding="utf-8-sig")

    # Record the manual changes.
    changes = []
    for head, relation, tail in REMOVALS:
        changes.append(("删除矛盾三元组", head, relation, tail, "颐和园名胜古迹.txt"))
    for head, relation, tail, source in ADDITIONS:
        changes.append(("校对补充", head, relation, tail, source))
    pd.DataFrame(
        changes, columns=["操作", "头实体", "关系", "尾实体", "依据"]
    ).to_csv(TRIPLES_DIR / "manual_review_changes.csv", index=False, encoding="utf-8-sig")

    stats = {
        "entity_count": int(len(entities)),
        "triple_count": int(len(triples)),
        "relation_count": int(triples["relation"].nunique()),
        "entity_type_counts": entities["primary_label"].value_counts().to_dict(),
        "added_triples": added,
        "removed_triples": removed,
        "new_entities": len(new_rows),
        "entity_updates": len(ENTITY_UPDATES),
        "missing_endpoints": sorted(missing_endpoints),
    }
    (TRIPLES_DIR / "kg_stats_final.json").write_text(
        json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(stats, ensure_ascii=False, indent=2))
    print("saved", FINAL_ENTITIES, FINAL_TRIPLES)


if __name__ == "__main__":
    main()
