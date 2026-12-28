"""Test the API endpoint configured in the inspiration project (may be on LAN)."""
from __future__ import annotations

import json
import urllib.error
import urllib.request
from pathlib import Path

ENV = Path(r"C:\Users\serak\Desktop\gn\.env")


def load_env(path: Path) -> dict[str, str]:
    env: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            env[k] = v
    return env


def post(base: str, key: str, path: str, payload: dict) -> tuple[int, str]:
    req = urllib.request.Request(
        base.rstrip("/") + path,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {key}",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.status, resp.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read().decode("utf-8", "replace")
    except Exception as exc:  # noqa: BLE001
        return -1, f"{type(exc).__name__}: {exc}"


def main() -> None:
    env = load_env(ENV)
    base = env["GRAPHRAG_API_BASE"]
    key = env["GRAPHRAG_CHAT_API_KEY"]
    print("base:", base)
    print("chat model:", env.get("GRAPHRAG_CHAT_MODEL"))
    for model in [env.get("GRAPHRAG_CHAT_MODEL", "qwen-plus"), "qwen-plus", "qwen-max"]:
        print(
            "chat",
            model,
            post(
                base,
                key,
                "/chat/completions",
                {
                    "model": model,
                    "messages": [{"role": "user", "content": "只回答两个字：你好"}],
                    "max_tokens": 8,
                    "temperature": 0,
                },
            ),
        )
    print(
        "embed",
        post(
            base,
            key,
            "/embeddings",
            {
                "model": env.get("GRAPHRAG_EMBEDDING_MODEL", "text-embedding-v1"),
                "input": ["颐和园"],
            },
        )[0],
    )


if __name__ == "__main__":
    main()
