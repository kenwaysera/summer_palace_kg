"""Inspect local one-api databases without printing secrets."""
from __future__ import annotations

import hashlib
import sqlite3
from pathlib import Path

DBS = {
    "project_copy": Path(r"D:\rag_project\tools\one-api\one-api.db"),
    "bysj_original": Path(r"D:\bysj\one-api.db"),
    "gn_original": Path(r"C:\Users\serak\Desktop\gn\one-api.db"),
}
ENVS = {
    "project": Path(r"D:\rag_project\summer_palace_kg\graphrag\.env"),
    "gn": Path(r"C:\Users\serak\Desktop\gn\.env"),
}


def load_env(path: Path) -> dict[str, str]:
    env: dict[str, str] = {}
    if not path.exists():
        return env
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            env[k] = v
    return env


def fingerprint(value: str) -> str:
    if not value:
        return ""
    return f"{value[:4]}...{value[-4:]} sha1={hashlib.sha1(value.encode()).hexdigest()[:10]}"


def inspect_db(name: str, path: Path) -> None:
    print(f"=== {name}: {path} ===")
    if not path.exists():
        print("  missing")
        return
    con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    tables = {
        row[0]
        for row in con.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        )
    }
    if "tokens" in tables:
        for row in con.execute("SELECT * FROM tokens"):
            d = dict(row)
            print(
                "  TOKEN",
                d.get("id"),
                d.get("name"),
                fingerprint(str(d.get("key") or "")),
                "status=",
                d.get("status"),
                "unlimited=",
                d.get("unlimited_quota"),
                "used=",
                d.get("used_quota"),
                "remain=",
                d.get("remain_quota"),
            )
    if "channels" in tables:
        for row in con.execute("SELECT * FROM channels"):
            d = dict(row)
            key = str(d.get("key") or "")
            print(
                "  CHANNEL",
                d.get("id"),
                d.get("name"),
                "type=",
                d.get("type"),
                "status=",
                d.get("status"),
                "base=",
                d.get("base_url"),
                "key_fp=",
                fingerprint(key),
                "models=",
                str(d.get("models"))[:120],
            )
    con.close()


def main() -> None:
    for name, path in DBS.items():
        inspect_db(name, path)
    for name, path in ENVS.items():
        env = load_env(path)
        print(f"=== ENV {name} ===")
        print("  base:", env.get("GRAPHRAG_API_BASE"))
        print("  chat model:", env.get("GRAPHRAG_CHAT_MODEL"))
        print("  embedding model:", env.get("GRAPHRAG_EMBEDDING_MODEL"))
        print("  chat key:", fingerprint(env.get("GRAPHRAG_CHAT_API_KEY", "")))


if __name__ == "__main__":
    main()
