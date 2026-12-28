"""Shared paths and runtime configuration."""
from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
TRIPLES_DIR = DATA_DIR / "triples"
EMBEDDINGS_DIR = DATA_DIR / "embeddings"
INPUT_DIR = DATA_DIR / "input"
GRAPHRAG_DIR = ROOT / "graphrag"
OUTPUTS_DIR = ROOT / "outputs"
LEGACY_GRAPH_DIR = DATA_DIR / "legacy_graph"

NEO4J_URI = os.getenv("NEO4J_URI", "bolt://127.0.0.1:7687")
NEO4J_USER = os.getenv("NEO4J_USER", "neo4j")
NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD", "")

TRIPLES_CSV = TRIPLES_DIR / "triples_clean.csv"
ENTITIES_CSV = TRIPLES_DIR / "entities_clean.csv"


def read_env_file(path: Path) -> dict[str, str]:
    env: dict[str, str] = {}
    if not path.exists():
        return env
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        env[key.strip()] = value.strip()
    return env


def graphrag_env() -> dict[str, str]:
    return read_env_file(GRAPHRAG_DIR / ".env")
