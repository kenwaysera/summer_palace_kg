"""Small OpenAI-compatible client for chat and embedding calls."""
from __future__ import annotations

import json
import os
import re
import time
from dataclasses import dataclass

import requests

from .config import GRAPHRAG_DIR, graphrag_env


class LLMError(RuntimeError):
    pass


@dataclass
class LLMConfig:
    base_url: str
    api_key: str
    chat_model: str
    embedding_model: str


def load_llm_config() -> LLMConfig:
    env = graphrag_env()
    base_url = os.getenv("LLM_API_BASE", env.get("GRAPHRAG_API_BASE", "")).rstrip("/")
    api_key = os.getenv("LLM_API_KEY", env.get("GRAPHRAG_CHAT_API_KEY", ""))
    chat_model = os.getenv("LLM_MODEL", env.get("GRAPHRAG_CHAT_MODEL", "qwen-plus"))
    embedding_model = os.getenv(
        "LLM_EMBEDDING_MODEL", env.get("GRAPHRAG_EMBEDDING_MODEL", "text-embedding-v1")
    )
    if not base_url or not api_key:
        raise LLMError("LLM API base/key is not configured in graphrag/.env")
    return LLMConfig(base_url, api_key, chat_model, embedding_model)


class LLMClient:
    def __init__(self, config: LLMConfig | None = None, timeout: int = 180) -> None:
        self.config = config or load_llm_config()
        self.timeout = timeout
        self.session = requests.Session()

    def _headers(self) -> dict[str, str]:
        return {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.config.api_key}",
        }

    def chat(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float = 0.2,
        max_tokens: int = 1200,
        model: str | None = None,
        retries: int = 3,
    ) -> str:
        url = f"{self.config.base_url}/chat/completions"
        payload = {
            "model": model or self.config.chat_model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        last_error = ""
        for attempt in range(retries):
            try:
                resp = self.session.post(
                    url, headers=self._headers(), json=payload, timeout=self.timeout
                )
                if resp.status_code == 200:
                    data = resp.json()
                    content = data["choices"][0]["message"].get("content")
                    if content is None:
                        raise LLMError(f"LLM returned empty content: {data}")
                    return str(content).strip()
                last_error = f"{resp.status_code}: {resp.text[:500]}"
                if resp.status_code in (429, 500, 502, 503, 504):
                    time.sleep(2 * (attempt + 1))
                    continue
                break
            except requests.RequestException as exc:
                last_error = f"{type(exc).__name__}: {exc}"
                time.sleep(2 * (attempt + 1))
        raise LLMError(last_error or "LLM request failed")

    def embed(self, texts: list[str], model: str | None = None) -> list[list[float]]:
        url = f"{self.config.base_url}/embeddings"
        payload = {
            "model": model or self.config.embedding_model,
            "input": texts,
        }
        resp = self.session.post(
            url, headers=self._headers(), json=payload, timeout=self.timeout
        )
        if resp.status_code != 200:
            raise LLMError(f"{resp.status_code}: {resp.text[:500]}")
        data = resp.json()
        return [item["embedding"] for item in data["data"]]

    def ping(self) -> bool:
        try:
            self.chat(
                [{"role": "user", "content": "你好"}],
                max_tokens=4,
                temperature=0,
                retries=1,
            )
            return True
        except Exception:
            return False


def extract_json(text: str):
    """Best-effort JSON extraction from an LLM response."""
    text = text.strip()
    fence = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    if fence:
        text = fence.group(1).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    # Find the first JSON object/array in the text.
    for start in (text.find("{"), text.find("[")):
        if start < 0:
            continue
        for end in range(len(text), start, -1):
            snippet = text[start:end]
            try:
                return json.loads(snippet)
            except json.JSONDecodeError:
                continue
    raise ValueError(f"Could not parse JSON from LLM response: {text[:300]}")
