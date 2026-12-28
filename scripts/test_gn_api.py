"""Test the second one-api instance using the token stored in its database."""
from __future__ import annotations

import json
import sqlite3
import sys
import urllib.error
import urllib.request
from pathlib import Path

DB = Path(r"D:\rag_project\tools\one-api-gn\one-api.db")
BASE = "http://127.0.0.1:3001/v1"


def post(path: str, key: str, payload: dict) -> tuple[int, str]:
    req = urllib.request.Request(
        BASE + path,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {key}",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=90) as resp:
            return resp.status, resp.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read().decode("utf-8", "replace")
    except Exception as exc:  # noqa: BLE001
        return -1, f"{type(exc).__name__}: {exc}"


def main() -> None:
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    tokens = [dict(r) for r in con.execute("SELECT * FROM tokens")]
    con.close()
    for token in tokens:
        key = str(token.get("key") or "")
        print(
            "TOKEN",
            token.get("id"),
            token.get("name"),
            key[:4] + "..." + key[-4:],
            "status=",
            token.get("status"),
            flush=True,
        )
        if not key:
            continue
        print("  chat:", post("/chat/completions", key, {
            "model": "qwen-plus",
            "messages": [{"role": "user", "content": "只回答两个字：你好"}],
            "max_tokens": 8,
            "temperature": 0,
        }), flush=True)
        print("  embed:", post("/embeddings", key, {
            "model": "text-embedding-v1",
            "input": ["颐和园"],
        })[0], flush=True)


if __name__ == "__main__":
    main()
