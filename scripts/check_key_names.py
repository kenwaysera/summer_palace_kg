"""Check coverage of important names mentioned in the 8 source texts."""
from __future__ import annotations

from pathlib import Path

import pandas as pd

ROOT = Path(r"D:\rag_project\summer_palace_kg")
entities = pd.read_csv(ROOT / "data" / "triples" / "entities_clean.csv").fillna("")
names = set(entities["entity_name"])
checks = [
    "宫廷生活区", "风景游览区", "北京西北郊", "鱼藻轩", "王国维", "耶律楚材",
    "郭守敬", "傅作义", "清华大学", "静安文集", "联合国教科文组织", "玉峰塔",
    "后溪河", "排云门", "二宫门", "德辉殿", "云辉玉宇牌楼", "五方阁", "多宝塔",
    "景福阁", "写秋轩", "画中游", "听鹂馆", "对鸥舫", "留佳亭", "寄澜亭",
    "秋水亭", "清遥亭", "石丈亭", "邀月门", "四大部洲", "苏州街", "后山",
    "西堤", "南湖岛", "藻鉴堂岛", "治镜阁岛", "文昌阁", "宝云阁", "排云殿",
    "佛香阁", "智慧海", "十七孔桥", "玉澜堂", "宜芸馆", "乐寿堂", "仁寿殿",
    "德和园", "夕佳楼", "谐趣园", "德和园大戏楼", "清晏舫", "铜牛", "铜牛铭",
    "青芝岫", "介寿堂", "仁寿门", "廓如亭", "知春亭", "玉带桥", "绣漪桥",
    "北宫门", "东宫门", "新建宫门", "益寿堂", "耕织图景区", "澹宁堂", "景明楼",
    "界湖桥", "豳风桥", "镜桥", "练桥", "柳桥", "万寿山前山", "万寿山后山",
    "昆明湖", "万寿山", "长廊", "排云殿", "佛香阁", "智慧海", "石舫", "勤政殿",
    "买卖街", "无量殿", "瓮山", "西湖", "玉泉山", "西山", "前身是", "清华四大导师",
    "陈寅恪", "赵元任", "梁启超", "成吉思汗", "接引佛", "大报恩延寿寺",
]
present = [n for n in checks if n in names]
missing = [n for n in checks if n not in names]
print("present:", len(present), "missing:", len(missing))
print("present:", ", ".join(present))
print("missing:", ", ".join(missing))
