"""A small, self-contained TransE implementation for the Summer Palace KG.

The model follows the classic translation assumption: h + r ≈ t.
It is intentionally lightweight so it runs on CPU.
"""
from __future__ import annotations

import json
import random
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

Triple = tuple[str, str, str]


class TransE(nn.Module):
    def __init__(self, num_entities: int, num_relations: int, dim: int = 64):
        super().__init__()
        self.num_entities = num_entities
        self.num_relations = num_relations
        self.dim = dim
        self.entity_embedding = nn.Embedding(num_entities, dim)
        self.relation_embedding = nn.Embedding(num_relations, dim)
        bound = 6.0 / np.sqrt(dim)
        nn.init.uniform_(self.entity_embedding.weight, -bound, bound)
        nn.init.uniform_(self.relation_embedding.weight, -bound, bound)
        with torch.no_grad():
            self.entity_embedding.weight.copy_(
                F.normalize(self.entity_embedding.weight, p=2, dim=1)
            )

    def distance(
        self,
        heads: torch.Tensor,
        relations: torch.Tensor,
        tails: torch.Tensor,
    ) -> torch.Tensor:
        h = self.entity_embedding(heads)
        r = self.relation_embedding(relations)
        t = self.entity_embedding(tails)
        return torch.norm(h + r - t, p=2, dim=1)

    def normalize_entities(self) -> None:
        with torch.no_grad():
            self.entity_embedding.weight.copy_(
                F.normalize(self.entity_embedding.weight, p=2, dim=1)
            )


@dataclass
class TrainingResult:
    model: TransE
    loss_history: list[float]
    entity2id: dict[str, int]
    relation2id: dict[str, int]
    id2entity: list[str]
    id2relation: list[str]


def load_triples(path: Path) -> list[Triple]:
    import pandas as pd

    df = pd.read_csv(path)
    return [
        (str(row.head), str(row.relation), str(row.tail))
        for row in df.itertuples()
    ]


def build_index(
    triples: Iterable[Triple],
) -> tuple[dict[str, int], dict[str, int], list[str], list[str]]:
    entity_names = sorted({e for h, _, t in triples for e in (h, t)})
    relation_names = sorted({r for _, r, _ in triples})
    entity2id = {name: i for i, name in enumerate(entity_names)}
    relation2id = {name: i for i, name in enumerate(relation_names)}
    return entity2id, relation2id, entity_names, relation_names


def split_train_test(
    triples: list[Triple], max_test: int = 20, seed: int = 42
) -> tuple[list[Triple], list[Triple]]:
    """Hold out at most one triple per relation, keeping entity coverage in train.

    Relations with only one triple cannot be evaluated with filtered link
    prediction; they remain entirely in the training set.
    """
    rng = random.Random(seed)
    by_relation: dict[str, list[Triple]] = defaultdict(list)
    for triple in triples:
        by_relation[triple[1]].append(triple)

    candidates: list[Triple] = []
    for relation, group in by_relation.items():
        if len(group) >= 2:
            candidates.append(rng.choice(group))
    rng.shuffle(candidates)

    test: list[Triple] = []
    all_set = set(triples)
    for candidate in candidates:
        if len(test) >= max_test:
            break
        tentative_test = set(test) | {candidate}
        train = all_set - tentative_test
        train_entities = {entity for h, _, t in train for entity in (h, t)}
        if candidate[0] in train_entities and candidate[2] in train_entities:
            test.append(candidate)

    # Final safety pass: move back any test triple whose entities disappeared.
    changed = True
    while changed:
        changed = False
        train = all_set - set(test)
        train_entities = {entity for h, _, t in train for entity in (h, t)}
        for triple in list(test):
            if triple[0] not in train_entities or triple[2] not in train_entities:
                test.remove(triple)
                changed = True

    train = [triple for triple in triples if triple not in set(test)]
    return train, test


def train_transe(
    train_triples: list[Triple],
    entity2id: dict[str, int],
    relation2id: dict[str, int],
    all_true_triples: list[Triple],
    *,
    dim: int = 64,
    epochs: int = 1000,
    batch_size: int = 128,
    lr: float = 0.01,
    margin: float = 1.0,
    seed: int = 42,
) -> TrainingResult:
    torch.manual_seed(seed)
    random.seed(seed)
    np.random.seed(seed)

    num_entities = len(entity2id)
    num_relations = len(relation2id)
    model = TransE(num_entities, num_relations, dim=dim)
    optimizer = torch.optim.Adam(model.parameters(), lr=lr)

    train_ids = [
        (entity2id[h], relation2id[r], entity2id[t]) for h, r, t in train_triples
    ]
    true_ids = {
        (entity2id[h], relation2id[r], entity2id[t])
        for h, r, t in all_true_triples
    }
    rng = random.Random(seed)
    loss_history: list[float] = []

    for epoch in range(epochs):
        model.train()
        rng.shuffle(train_ids)
        epoch_loss = 0.0
        steps = 0
        for start in range(0, len(train_ids), batch_size):
            batch = train_ids[start : start + batch_size]
            pos_heads = torch.tensor([x[0] for x in batch], dtype=torch.long)
            pos_rels = torch.tensor([x[1] for x in batch], dtype=torch.long)
            pos_tails = torch.tensor([x[2] for x in batch], dtype=torch.long)

            neg_heads: list[int] = []
            neg_tails: list[int] = []
            for h, r, t in batch:
                while True:
                    corrupt_head = rng.random() < 0.5
                    if corrupt_head:
                        nh = rng.randrange(num_entities)
                        nt = t
                    else:
                        nh = h
                        nt = rng.randrange(num_entities)
                    if (nh, r, nt) not in true_ids:
                        break
                neg_heads.append(nh)
                neg_tails.append(nt)
            neg_heads_t = torch.tensor(neg_heads, dtype=torch.long)
            neg_tails_t = torch.tensor(neg_tails, dtype=torch.long)

            pos_dist = model.distance(pos_heads, pos_rels, pos_tails)
            neg_dist = model.distance(neg_heads_t, pos_rels, neg_tails_t)
            loss = torch.clamp(margin + pos_dist - neg_dist, min=0).mean()

            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
            model.normalize_entities()
            epoch_loss += float(loss.item())
            steps += 1
        loss_history.append(epoch_loss / max(steps, 1))
        if epoch == 0 or (epoch + 1) % 200 == 0:
            print(
                f"epoch {epoch + 1}/{epochs} loss={loss_history[-1]:.4f}",
                flush=True,
            )

    return TrainingResult(
        model=model,
        loss_history=loss_history,
        entity2id=entity2id,
        relation2id=relation2id,
        id2entity=sorted(entity2id, key=entity2id.get),
        id2relation=sorted(relation2id, key=relation2id.get),
    )


def _filtered_rank(
    scores: torch.Tensor,
    target: int,
    forbidden: set[int],
) -> int:
    target_score = scores[target].item()
    higher_ranked = 0
    for idx in range(scores.numel()):
        if idx == target or idx in forbidden:
            continue
        if scores[idx].item() < target_score:
            higher_ranked += 1
    return higher_ranked + 1


def evaluate_link_prediction(
    model: TransE,
    test_triples: list[Triple],
    all_true_triples: list[Triple],
    entity2id: dict[str, int],
    relation2id: dict[str, int],
) -> dict:
    """Filtered link prediction with both head and tail queries."""
    model.eval()
    all_true_ids = {
        (entity2id[h], relation2id[r], entity2id[t])
        for h, r, t in all_true_triples
    }
    tails_by_hr: dict[tuple[int, int], set[int]] = defaultdict(set)
    heads_by_rt: dict[tuple[int, int], set[int]] = defaultdict(set)
    for h, r, t in all_true_ids:
        tails_by_hr[(h, r)].add(t)
        heads_by_rt[(r, t)].add(h)

    ranks: list[int] = []
    with torch.no_grad():
        all_entities = torch.arange(model.num_entities)
        for h_name, r_name, t_name in test_triples:
            h = entity2id[h_name]
            r = relation2id[r_name]
            t = entity2id[t_name]
            h_vec = model.entity_embedding(torch.tensor([h]))
            r_vec = model.relation_embedding(torch.tensor([r]))
            t_vec = model.entity_embedding(torch.tensor([t]))

            # Tail prediction: h + r should be close to t.
            tail_scores = torch.norm(
                h_vec + r_vec - model.entity_embedding(all_entities), p=2, dim=1
            )
            tail_forbidden = set(tails_by_hr[(h, r)]) - {t}
            ranks.append(_filtered_rank(tail_scores, t, tail_forbidden))

            # Head prediction: t - r should be close to h.
            head_scores = torch.norm(
                model.entity_embedding(all_entities) + r_vec - t_vec, p=2, dim=1
            )
            head_forbidden = set(heads_by_rt[(r, t)]) - {h}
            ranks.append(_filtered_rank(head_scores, h, head_forbidden))

    if not ranks:
        return {"count": 0}
    ranks_np = np.asarray(ranks)
    return {
        "count": int(len(ranks)),
        "mrr": float(np.mean(1.0 / ranks_np)),
        "hits@1": float(np.mean(ranks_np <= 1)),
        "hits@3": float(np.mean(ranks_np <= 3)),
        "hits@10": float(np.mean(ranks_np <= 10)),
        "mean_rank": float(np.mean(ranks_np)),
    }


def save_artifacts(
    result: TrainingResult,
    out_dir: Path,
    metrics: dict | None = None,
) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    entities = result.model.entity_embedding.weight.detach().cpu().numpy()
    relations = result.model.relation_embedding.weight.detach().cpu().numpy()
    np.save(out_dir / "entity_embeddings.npy", entities)
    np.save(out_dir / "relation_embeddings.npy", relations)
    (out_dir / "entity2id.json").write_text(
        json.dumps(result.entity2id, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (out_dir / "relation2id.json").write_text(
        json.dumps(result.relation2id, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    torch.save(
        {
            "model_state_dict": result.model.state_dict(),
            "dim": result.model.dim,
            "num_entities": result.model.num_entities,
            "num_relations": result.model.num_relations,
        },
        out_dir / "transe_model.pt",
    )
    (out_dir / "loss_history.json").write_text(
        json.dumps(result.loss_history, indent=2), encoding="utf-8"
    )
    if metrics is not None:
        (out_dir / "metrics.json").write_text(
            json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8"
        )


def load_artifacts(out_dir: Path) -> tuple[TransE, dict[str, int], dict[str, int], list[str], list[str]]:
    entity2id = json.loads((out_dir / "entity2id.json").read_text(encoding="utf-8"))
    relation2id = json.loads(
        (out_dir / "relation2id.json").read_text(encoding="utf-8")
    )
    checkpoint = torch.load(out_dir / "transe_model.pt", map_location="cpu")
    model = TransE(
        checkpoint["num_entities"], checkpoint["num_relations"], checkpoint["dim"]
    )
    model.load_state_dict(checkpoint["model_state_dict"])
    model.eval()
    id2entity = sorted(entity2id, key=entity2id.get)
    id2relation = sorted(relation2id, key=relation2id.get)
    return model, entity2id, relation2id, id2entity, id2relation


def similar_entities(
    model: TransE,
    entity2id: dict[str, int],
    id2entity: list[str],
    query: str,
    top_k: int = 10,
) -> list[tuple[str, float]]:
    if query not in entity2id:
        return []
    with torch.no_grad():
        emb = model.entity_embedding.weight.detach().cpu().numpy()
        q = emb[entity2id[query]]
        q = q / (np.linalg.norm(q) + 1e-12)
        norms = np.linalg.norm(emb, axis=1) + 1e-12
        scores = (emb @ q) / norms
    order = np.argsort(-scores)
    results = []
    for idx in order:
        name = id2entity[int(idx)]
        if name == query:
            continue
        results.append((name, float(scores[int(idx)])))
        if len(results) >= top_k:
            break
    return results
