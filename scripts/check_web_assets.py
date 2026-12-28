"""Static consistency checks for the demo UI files."""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(r"D:\rag_project\summer_palace_kg")
WEB = ROOT / "web"
html = (WEB / "index.html").read_text(encoding="utf-8")
js = (WEB / "app.js").read_text(encoding="utf-8")

ids_in_html = set(re.findall(r'id="([^"]+)"', html))
ids_in_js = set(re.findall(r'\$\("#([A-Za-z0-9_-]+)"\)', js))
missing = sorted(ids_in_js - ids_in_html)
print("html ids:", len(ids_in_html), "js ids:", len(ids_in_js), "missing:", missing)

for ref in re.findall(r'(?:src|href)="(/static/[^"]+)"', html):
    target = WEB / ref.removeprefix("/static/")
    print(ref, target.exists(), target.stat().st_size if target.exists() else 0)

print("required ids missing from html:")
for required in ["query-input", "guide-status", "baseline-answer", "enhanced-answer",
                 "similar-results", "graph2d", "graph3d", "health-list", "stats-grid"]:
    print(" ", required, required in ids_in_html)
