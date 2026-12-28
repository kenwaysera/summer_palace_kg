"""Download local copies of the JavaScript graph libraries for the demo UI."""
from __future__ import annotations

import urllib.request
from pathlib import Path

VENDOR = Path(r"D:\rag_project\summer_palace_kg\web\vendor")
LIBRARIES = {
    "vis-network.min.js": "https://unpkg.com/vis-network@9.1.9/standalone/umd/vis-network.min.js",
    "vis-network.min.css": "https://unpkg.com/vis-network@9.1.9/styles/vis-network.min.css",
    "3d-force-graph.min.js": "https://unpkg.com/3d-force-graph@1/dist/3d-force-graph.min.js",
}


def main() -> None:
    VENDOR.mkdir(parents=True, exist_ok=True)
    for filename, url in LIBRARIES.items():
        target = VENDOR / filename
        if target.exists() and target.stat().st_size > 1000:
            print("exists", filename, target.stat().st_size)
            continue
        print("downloading", url)
        request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        data = urllib.request.urlopen(request, timeout=60).read()
        target.write_bytes(data)
        print("saved", filename, len(data))


if __name__ == "__main__":
    main()
