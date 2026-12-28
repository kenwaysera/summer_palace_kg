"""Train the TransE module, evaluate it, and write embeddings back to Neo4j."""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import numpy as np  # noqa: E402
from neo4j import GraphDatabase  # noqa: E402

from src.config import (  # noqa: E402
    EMBEDDINGS_DIR,
    NEO4J_URI,
    OUTPUTS_DIR,
    TRIPLES_CSV,
)
from src.transe_model import (  # noqa: E402
    build_index,
    evaluate_link_prediction,
    load_triples,
    save_artifacts,
    similar_entities,
    split_train_test,
    train_transe,
)

EPOCHS = 1000
DIM = 64
MARGIN = 1.0
LR = 0.01
SEED = 42


def write_embeddings_to_neo4j(
    entity_embeddings: np.ndarray,
    entity2id: dict[str, int],
) -> None:
    print("Writing embeddings to Neo4j ...")
    driver = GraphDatabase.driver(NEO4J_URI)
    rows = [
        {
            "name": name,
            "embedding": [float(x) for x in entity_embeddings[idx]],
        }
        for name, idx in entity2id.items()
    ]
    with driver.session() as session:
        session.run(
            "UNWIND $rows AS row "
            "MATCH (n:Entity {name: row.name}) "
            "SET n.transe_embedding = row.embedding",
            rows=rows,
        ).consume()

        session.run(
            "CREATE VECTOR INDEX entity_transe_index IF NOT EXISTS "
            "FOR (n:Entity) ON (n.transe_embedding) "
            "OPTIONS {indexConfig: {`vector.dimensions`: "
            f"{entity_embeddings.shape[1]}, "
            "`vector.similarity_function`: 'cosine'}}"
        ).consume()

        # Wait for the vector index to become usable.
        for _ in range(60):
            result = session.run(
                "SHOW INDEXES YIELD name, type, state "
                "WHERE name = 'entity_transe_index' RETURN state"
            )
            row = result.single()
            state = row["state"] if row else "MISSING"
            if state == "ONLINE":
                break
            time.sleep(1)
        print("vector index state:", state)

        sample_name = "佛香阁" if "佛香阁" in entity2id else next(iter(entity2id))
        sample_vec = [float(x) for x in entity_embeddings[entity2id[sample_name]]]
        try:
            query = (
                "CALL db.index.vector.queryNodes('entity_transe_index', 5, $vec) "
                "YIELD node, score RETURN node.name AS name, score"
            )
            print(f"vector index query for {sample_name}:")
            for row in session.run(query, vec=sample_vec):
                print(" ", row["name"], round(row["score"], 4))
        except Exception as exc:  # noqa: BLE001
            print("vector index query failed:", exc)

        sample = session.run(
            "MATCH (n:Entity {name: $name}) RETURN size(n.transe_embedding) AS d",
            name=sample_name,
        ).single()
        print("stored embedding dimension:", sample["d"] if sample else None)
    driver.close()


def main() -> None:
    triples = load_triples(TRIPLES_CSV)
    print("triples:", len(triples))
    entity2id, relation2id, id2entity, id2relation = build_index(triples)
    print("entities:", len(entity2id), "relations:", len(relation2id))

    train, test = split_train_test(triples, max_test=20, seed=SEED)
    print("evaluation split: train", len(train), "test", len(test))

    print("Training evaluation model ...")
    eval_result = train_transe(
        train,
        entity2id,
        relation2id,
        triples,
        dim=DIM,
        epochs=EPOCHS,
        margin=MARGIN,
        lr=LR,
        seed=SEED,
    )
    metrics = evaluate_link_prediction(
        eval_result.model, test, triples, entity2id, relation2id
    )
    metrics.update(
        {
            "model": "TransE",
            "dim": DIM,
            "epochs": EPOCHS,
            "margin": MARGIN,
            "learning_rate": LR,
            "seed": SEED,
            "entity_count": len(entity2id),
            "relation_count": len(relation2id),
            "triple_count": len(triples),
            "train_count": len(train),
            "test_count": len(test),
        }
    )
    print("link prediction:", json.dumps(metrics, ensure_ascii=False, indent=2))

    save_artifacts(eval_result, OUTPUTS_DIR / "transe_eval", metrics=metrics)
    (OUTPUTS_DIR / "transe_eval").mkdir(parents=True, exist_ok=True)
    (OUTPUTS_DIR / "transe_eval" / "test_triples.json").write_text(
        json.dumps(test, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (OUTPUTS_DIR / "transe_eval" / "train_triples.json").write_text(
        json.dumps(train, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    print("Training production model on all triples ...")
    prod_result = train_transe(
        triples,
        entity2id,
        relation2id,
        triples,
        dim=DIM,
        epochs=EPOCHS,
        margin=MARGIN,
        lr=LR,
        seed=SEED,
    )
    save_artifacts(prod_result, EMBEDDINGS_DIR, metrics=metrics)

    top_examples: dict[str, list[tuple[str, float]]] = {}
    for name in ["佛香阁", "长廊", "颐和园", "昆明湖", "乾隆皇帝", "慈禧太后"]:
        if name in entity2id:
            top_examples[name] = similar_entities(
                prod_result.model, entity2id, id2entity, name, top_k=8
            )
            print(f"similar to {name}:", top_examples[name])
    (OUTPUTS_DIR / "transe_similar_examples.json").write_text(
        json.dumps(top_examples, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    write_embeddings_to_neo4j(
        prod_result.model.entity_embedding.weight.detach().cpu().numpy(), entity2id
    )
    print("done")


if __name__ == "__main__":
    main()
