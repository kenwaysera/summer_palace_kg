"""Inspect the local one-api proxy: available models, channels, and working calls."""
from __future__ import annotations

import json
import sqlite3
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENV_PATH = ROOT / "graphrag" / ".env"
DB_PATH = ROOT.parent / "tools" / "one-api" / "one-api.db"


def load_env(path: Path) -> dict[str, str]:
    env: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            env[key] = value
    return env


def post(base: str, key: str, path: str, payload: dict) -> tuple[int, str]:
    req = urllib.request.Request(
        base + path,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {key}",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            return resp.status, resp.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read().decode("utf-8", "replace")
    except Exception as exc:  # noqa: BLE001
        return -1, f"{type(exc).__name__}: {exc}"


def inspect_db() -> None:
    print("=== one-api database ===")
    if not DB_PATH.exists():
        print("database not found:", DB_PATH)
        return
    con = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    tables = {row[0] for row in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    if "tokens" in tables:
        for row in con.execute("SELECT * FROM tokens"):
            item = dict(row)
            key = item.get("key", "")
            print(
                "TOKEN",
                item.get("id"),
                item.get("name"),
                (key[:4] + "..." + key[-4:]) if key else "",
                "status=",
                item.get("status"),
                "unlimited=",
                item.get("unlimited_quota"),
                "models=",
                str(item.get("models"))[:100],
            )
    if "channels" in tables:
        for row in con.execute("SELECT * FROM channels"):
            item = dict(row)
            print(
                "CHANNEL",
                item.get("id"),
                item.get("name"),
                "type=",
                item.get("type"),
                "status=",
                item.get("status"),
                "models=",
                str(item.get("models"))[:160],
                "base=",
                item.get("base_url"),
                "group=",
                item.get("group"),
            )
    con.close()


def main() -> None:
    env = load_env(ENV_PATH)
    base = env["GRAPHRAG_API_BASE"].rstrip("/")
    key = env["GRAPHRAG_CHAT_API_KEY"]
    print("base:", base)
    print("chat model in env:", env.get("GRAPHRAG_CHAT_MODEL"))
    print("embedding model in env:", env.get("GRAPHRAG_EMBEDDING_MODEL"))

    inspect_db()

    print("=== models endpoint ===")
    req = urllib.request.Request(
        base + "/models", headers={"Authorization": f"Bearer {key}"}
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read())
            for model in data.get("data", []):
                print("MODEL", model.get("id"), model.get("owned_by"))
    except Exception as exc:  # noqa: BLE001
        print("models error:", exc)

    print("=== chat calls ===")
    for model in sys.argv[1:] or ["qwen-turbo", "qwen-plus", "qwen-max", "qwen-max-longcontext"]:
        status, body = post(
            base,
            key,
            "/chat/completions",
            {
                "model": model,
                "messages": [{"role": "user", "content": "只回答两个字：你好"}],
                "max_tokens": 8,
                "temperature": 0,
            },
        )
        print(f"CHAT {model}: {status} {body[:300]}")

    print("=== embedding calls ===")
    for model in ["text-embedding-v3", "text-embedding-v1", "text-embedding-v2"]:
        status, body = post(base, key, "/embeddings", {"model": model, "input": ["颐和园"]})
        print(f"EMBED {model}: {status} {body[:300]}")


if __name__ == "__main__":
    main()
