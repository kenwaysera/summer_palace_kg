"""FastAPI demo server for the Summer Palace KG guide system."""
from __future__ import annotations

import json
import logging

import pandas as pd
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .config import (
    EMBEDDINGS_DIR,
    GRAPHRAG_DIR,
    OUTPUTS_DIR,
    ROOT,
    TRIPLES_DIR,
    graphrag_env,
)
from .graphrag_baseline import GraphRAGBaseline
from .guide_generator import ENTITY_LIKE_TYPES, GuideGenerator
from .kg_retrieval import KnowledgeGraphRetriever
from .llm_client import LLMClient, load_llm_config
from .trans_retriever import TransERetriever

logger = logging.getLogger("summer_palace")
WEB_DIR = ROOT / "web"


class State:
    def __init__(self) -> None:
        self.kg: KnowledgeGraphRetriever | None = None
        self.transe: TransERetriever | None = None
        self.llm: LLMClient | None = None
        self.baseline: GraphRAGBaseline | None = None
        self.generator: GuideGenerator | None = None
        self.baseline_error: str | None = None

    def ready_error(self) -> str | None:
        if self.generator is None or self.kg is None or self.transe is None:
            return "系统组件尚未初始化"
        return None


state = State()


@asynccontextmanager
async def lifespan(app: FastAPI):
    logging.basicConfig(level=logging.INFO)
    state.kg = KnowledgeGraphRetriever()
    state.transe = TransERetriever(EMBEDDINGS_DIR)
    state.llm = LLMClient(load_llm_config())
    try:
        state.baseline = GraphRAGBaseline()
        state.generator = GuideGenerator(
            baseline=state.baseline,
            kg=state.kg,
            transe=state.transe,
            llm=state.llm,
        )
        logger.info("GraphRAG baseline ready")
    except Exception as exc:  # noqa: BLE001
        state.baseline_error = str(exc)
        logger.exception("GraphRAG baseline failed to initialize")
    yield
    if state.kg:
        state.kg.close()


app = FastAPI(
    title="颐和园轻量化知识图谱伴游讲解系统",
    version="1.0.0",
    lifespan=lifespan,
)
app.mount("/static", StaticFiles(directory=str(WEB_DIR)), name="static")


class GuideRequest(BaseModel):
    query: str = Field(min_length=1, max_length=500)
    mode: Literal["compare", "baseline", "enhanced"] = "compare"


class SimilarRequest(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    top_k: int = Field(default=8, ge=1, le=20)


@app.get("/")
def index():
    return FileResponse(WEB_DIR / "index.html")


@app.get("/api/health")
def health(check_llm: bool = False) -> dict:
    result: dict = {
        "web": True,
        "neo4j": False,
        "graphrag": state.baseline is not None,
        "graphrag_error": state.baseline_error,
        "llm_model": state.llm.config.chat_model if state.llm else None,
        "llm_api_base": state.llm.config.base_url if state.llm else None,
    }
    if state.kg:
        try:
            with state.kg.driver.session() as session:
                result["entity_count"] = session.run(
                    "MATCH (n:Entity) RETURN count(n) AS c"
                ).single()["c"]
                result["relationship_count"] = session.run(
                    "MATCH ()-[r:RELATED]->() RETURN count(r) AS c"
                ).single()["c"]
            result["neo4j"] = True
        except Exception as exc:  # noqa: BLE001
            result["neo4j_error"] = str(exc)
    if check_llm and state.llm:
        result["llm_ping"] = state.llm.ping()
    return result


def _graphrag_count(name: str) -> int | None:
    path = GRAPHRAG_DIR / "output" / f"{name}.parquet"
    if not path.exists():
        return None
    try:
        return int(len(pd.read_parquet(path)))
    except Exception:  # noqa: BLE001
        return None


@app.get("/api/stats")
def stats() -> dict:
    def read_json(path: Path):
        return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None

    return {
        "kg": read_json(TRIPLES_DIR / "kg_stats_final.json"),
        "transe": read_json(EMBEDDINGS_DIR / "metrics.json"),
        "community": read_json(OUTPUTS_DIR / "community_build_info.json"),
        "graphrag": {
            "entities": _graphrag_count("create_final_entities"),
            "relationships": _graphrag_count("create_final_relationships"),
            "community_reports": _graphrag_count("create_final_community_reports"),
            "text_units": _graphrag_count("create_final_text_units"),
        },
        "graphrag_prompt_tune": {
            "prompts": "graphrag/prompts_zh_clean",
            "model": (graphrag_env() or {}).get("GRAPHRAG_CHAT_MODEL"),
            "embedding_model": (graphrag_env() or {}).get("GRAPHRAG_EMBEDDING_MODEL"),
        },
    }


@app.post("/api/guide")
async def guide(request: GuideRequest) -> dict:
    error = state.ready_error()
    if error:
        raise HTTPException(
            status_code=503,
            detail=f"{error}；GraphRAG 错误：{state.baseline_error}",
        )
    try:
        if request.mode == "baseline":
            baseline = await state.generator.generate_baseline(request.query)
            return {"query": request.query, "baseline": baseline}
        if request.mode == "enhanced":
            baseline = await state.generator.generate_baseline(request.query)
            enhanced = await state.generator.generate_enhanced(
                request.query, baseline
            )
            return {
                "query": request.query,
                "baseline": baseline,
                "enhanced": enhanced,
                "knowledge": enhanced["knowledge"],
            }
        return await state.generator.compare(request.query)
    except Exception as exc:  # noqa: BLE001
        logger.exception("guide generation failed")
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.get("/api/entity")
def entity(name: str = Query(min_length=1, max_length=100)) -> dict:
    if state.kg is None:
        raise HTTPException(status_code=503, detail="KG not ready")
    props = state.kg.get_entity(name)
    if not props:
        matches = state.kg.find_entities(name, limit=1)
        if matches:
            props = state.kg.get_entity(matches[0].name)
    if not props:
        raise HTTPException(status_code=404, detail=f"未找到实体：{name}")
    neighbors = state.kg.get_neighbors(props["name"], limit=40)
    return {"entity": props, "triples": neighbors}


@app.post("/api/similar")
def similar(request: SimilarRequest) -> dict:
    if state.kg is None or state.transe is None:
        raise HTTPException(status_code=503, detail="KG/TransE not ready")
    matches = state.kg.find_entities(request.name, limit=1)
    name = matches[0].name if matches else request.name
    props = state.kg.get_entity(name)
    if not props:
        raise HTTPException(status_code=404, detail=f"未找到实体：{request.name}")
    results = []
    for candidate, score in state.transe.similar(
        name, top_k=request.top_k, allowed_types=ENTITY_LIKE_TYPES
    ):
        info = state.kg.get_entity(candidate) or {}
        results.append(
            {
                "name": candidate,
                "score": round(score, 4),
                "type": info.get("type", ""),
                "summary": info.get("summary", ""),
            }
        )
    return {"query": name, "results": results, "triples": state.kg.get_neighbors(name, limit=60)}


@app.get("/api/graph/all")
def graph_all() -> dict:
    if state.kg is None:
        raise HTTPException(status_code=503, detail="KG not ready")
    with state.kg.driver.session() as session:
        nodes = [
            dict(row)
            for row in session.run(
                "MATCH (n:Entity) RETURN n.name AS name, n.type AS type, "
                "n.labels AS labels, n.summary AS summary ORDER BY n.name"
            )
        ]
        edges = [
            dict(row)
            for row in session.run(
                "MATCH (a:Entity)-[r:RELATED]->(b:Entity) "
                "RETURN a.name AS source, b.name AS target, r.relation AS relation"
            )
        ]
    return {"nodes": nodes, "edges": edges}


@app.get("/api/graph")
def graph(entity: str = Query(min_length=1, max_length=100), limit: int = 80) -> dict:
    if state.kg is None:
        raise HTTPException(status_code=503, detail="KG not ready")
    matches = state.kg.find_entities(entity, limit=1)
    name = matches[0].name if matches else entity
    nodes, edges = state.kg.get_subgraph([name], limit=limit)
    return {"center": name, "nodes": nodes, "edges": edges}


def main() -> None:
    import uvicorn

    uvicorn.run(
        "src.api_server:app",
        host="127.0.0.1",
        port=8000,
        reload=False,
    )


if __name__ == "__main__":
    main()
