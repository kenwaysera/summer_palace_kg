"""Check whether qwen-max is available for the evaluation judge."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(r"D:\rag_project\summer_palace_kg")
sys.path.insert(0, str(ROOT))

from src.llm_client import LLMClient, load_llm_config

client = LLMClient(load_llm_config())
for model in ["qwen-max", "qwen-plus"]:
    try:
        answer = client.chat(
            [{"role": "user", "content": "只回答两个字：你好"}],
            model=model,
            max_tokens=8,
            temperature=0,
            retries=1,
        )
        print(model, "OK:", repr(answer))
    except Exception as exc:  # noqa: BLE001
        print(model, "FAIL:", type(exc).__name__, str(exc)[:200])
