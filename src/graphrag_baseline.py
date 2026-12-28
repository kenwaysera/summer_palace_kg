"""GraphRAG baseline query wrapper around the generated index."""
from __future__ import annotations

from pathlib import Path

import pandas as pd
from dotenv import load_dotenv

from .config import GRAPHRAG_DIR

RESPONSE_TYPE = (
    "用中文写一段约350字的颐和园伴游讲解，语言自然、史实准确，"
    "不要使用列表；可以附上数据引用。"
)


class GraphRAGBaseline:
    def __init__(self, root: Path = GRAPHRAG_DIR, community_level: int = 0) -> None:
        self.root = Path(root)
        self.community_level = community_level
        load_dotenv(self.root / ".env", override=False)

        # Imported lazily so non-GraphRAG tooling still works in other envs.
        from graphrag.config.load_config import load_config
        from graphrag.config.resolve_path import resolve_paths

        self.config = load_config(self.root)
        resolve_paths(self.config)

        output = self.root / "output"
        self.nodes = pd.read_parquet(output / "create_final_nodes.parquet")
        self.entities = pd.read_parquet(output / "create_final_entities.parquet")
        self.relationships = pd.read_parquet(output / "create_final_relationships.parquet")
        self.community_reports = pd.read_parquet(
            output / "create_final_community_reports.parquet"
        )
        # Local search uses ``full_content`` by default. The generated reports
        # are long and would exceed the default community token budget, so the
        # concise summaries are used in the in-memory local-search context while
        # the full reports remain available in the parquet output.
        self.community_reports["full_content"] = self.community_reports["summary"]
        self.text_units = pd.read_parquet(output / "create_final_text_units.parquet")
        covariates_path = output / "create_final_covariates.parquet"
        self.covariates = pd.read_parquet(covariates_path) if covariates_path.exists() else None

    def is_ready(self) -> bool:
        return (self.root / "output" / "create_final_community_reports.parquet").exists()

    async def search(self, query: str, response_type: str = RESPONSE_TYPE) -> dict:
        from graphrag.api import local_search

        answer, context = await local_search(
            config=self.config,
            nodes=self.nodes,
            entities=self.entities,
            community_reports=self.community_reports,
            text_units=self.text_units,
            relationships=self.relationships,
            covariates=self.covariates,
            community_level=self.community_level,
            response_type=response_type,
            query=query,
        )
        return {"answer": answer, "context": context}
