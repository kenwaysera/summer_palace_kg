"""Analyze legacy graph nodes that need labels or repair."""
from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

import pandas as pd

DATA = Path(r"D:\rag_project\summer_palace_kg\data\legacy_graph")


def main() -> None:
    nodes = pd.read_csv(DATA / "nodes.csv").fillna({"name": "", "labels": "", "props": "{}"})
    edges = pd.read_csv(DATA / "edges.csv").fillna({"src": "", "dst": "", "props": "{}"})

    rel_map = {}
    for _, row in edges.iterrows():
        props = json.loads(row["props"])
        rel_map[(row["src_id"], row["dst_id"], row["type"])] = props

    node_by_id = {int(r.node_id): r for r in nodes.itertuples()}

    print("=== Area nodes ===")
    for row in nodes[nodes["labels"] == "Area"].itertuples():
        incoming = edges[edges["dst_id"] == row.node_id]
        outgoing = edges[edges["src_id"] == row.node_id]
        neighbor_info = []
        for e in incoming.itertuples():
            neighbor_info.append(
                f"IN {node_by_id.get(int(e.src_id), None).name if int(e.src_id) in node_by_id else e.src} "
                f"[{e.type}/{json.loads(e.props).get('relation')}]"
            )
        for e in outgoing.itertuples():
            neighbor_info.append(
                f"OUT {node_by_id.get(int(e.dst_id), None).name if int(e.dst_id) in node_by_id else e.dst} "
                f"[{e.type}/{json.loads(e.props).get('relation')}]"
            )
        print(row.node_id, repr(row.name), row.props[:200])
        print("   ", " ; ".join(neighbor_info[:12]))

    print("\n=== Unlabeled nodes (name, props, incident relations) ===")
    for row in nodes[nodes["labels"] == ""].itertuples():
        incident = []
        for e in edges[(edges["src_id"] == row.node_id) | (edges["dst_id"] == row.node_id)].itertuples():
            props = json.loads(e.props)
            rel = props.get("relation") or props.get("rel_type")
            if e.src_id == row.node_id:
                incident.append(f"OUT->{e.dst}[{rel}]")
            else:
                incident.append(f"IN<-{e.src}[{rel}]")
        print(row.node_id, repr(row.name), "|", "; ".join(incident[:6]))

    print("\n=== Duplicate names ===")
    grouped = defaultdict(list)
    for row in nodes.itertuples():
        grouped[row.name].append(row)
    for name, rows in grouped.items():
        if len(rows) > 1:
            print(name)
            for row in rows:
                print("   ", row.node_id, row.labels, row.props[:160])


if __name__ == "__main__":
    main()
