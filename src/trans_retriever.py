"""TransE-based semantic entity retrieval."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from .config import EMBEDDINGS_DIR, ENTITIES_CSV


class TransERetriever:
    def __init__(self, embeddings_dir: Path = EMBEDDINGS_DIR) -> None:
        self.entity2id: dict[str, int] = json.loads(
            (embeddings_dir / "entity2id.json").read_text(encoding="utf-8")
        )
        self.id2entity = [name for name, _ in sorted(self.entity2id.items(), key=lambda x: x[1])]
        embeddings = np.load(embeddings_dir / "entity_embeddings.npy")
        norms = np.linalg.norm(embeddings, axis=1, keepdims=True)
        self.embeddings = embeddings / np.maximum(norms, 1e-12)
        entities = pd.read_csv(ENTITIES_CSV).fillna("")
        self.entity_types = {
            str(row.entity_name): str(row.primary_label)
            for row in entities.itertuples()
        }

    def similar(
        self,
        name: str,
        top_k: int = 8,
        allowed_types: set[str] | None = None,
    ) -> list[tuple[str, float]]:
        if name not in self.entity2id:
            return []
        query = self.embeddings[self.entity2id[name]]
        scores = self.embeddings @ query
        order = np.argsort(-scores)
        results: list[tuple[str, float]] = []
        for idx in order:
            candidate = self.id2entity[int(idx)]
            if candidate == name:
                continue
            if allowed_types is not None:
                if self.entity_types.get(candidate) not in allowed_types:
                    continue
            results.append((candidate, float(scores[int(idx)])))
            if len(results) >= top_k:
                break
        return results

    def similar_to_vector(self, vector: np.ndarray, top_k: int = 8) -> list[tuple[str, float]]:
        vector = vector / max(np.linalg.norm(vector), 1e-12)
        scores = self.embeddings @ vector
        order = np.argsort(-scores)
        return [
            (self.id2entity[int(idx)], float(scores[int(idx)]))
            for idx in order[:top_k]
        ]
