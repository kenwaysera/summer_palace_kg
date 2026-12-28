"""Baseline and TransE-enhanced guide generation."""
from __future__ import annotations

import asyncio
import time
from collections import OrderedDict

from .graphrag_baseline import RESPONSE_TYPE, GraphRAGBaseline
from .kg_retrieval import KnowledgeGraphRetriever
from .llm_client import LLMClient
from .trans_retriever import TransERetriever

ENTITY_LIKE_TYPES = {
    "Person",
    "Building",
    "Area",
    "Event",
    "Artifact",
    "Plant",
    "Route",
    "Couplet",
    "Organization",
    "Work",
}

PROFILE_KEYS = [
    "type",
    "built_year",
    "rebuilt_year",
    "function",
    "area",
    "location",
    "category",
    "dynasty",
    "role",
    "year",
    "description",
    "historical_value",
    "meaning",
    "content",
    "calligrapher",
    "material",
    "size",
]

ENHANCED_SYSTEM_PROMPT = """你是一名颐和园智能伴游讲解助手。你会收到游客问题、一版 GraphRAG 生成的讲解，以及通过 TransE 语义检索补充的知识图谱三元组和实体简介。请在第一版讲解的基础上进行改写和增强，生成最终讲解。

补充知识包括三部分：TransE 语义相近实体、第一版讲解中提及实体的图谱资料，以及相关知识三元组。

这是一次严格的史料核对任务，不是开放写作。每一句史实都必须能在给定资料中找到依据。

要求：
1. 只使用给定资料，不得补充资料之外的历史事实、数字、人物经历、评价或方位细节。
2. 补充知识是经过校对的结构化知识，可信度更高。若与第一版冲突，必须以补充知识为准并改正。
3. 第一版中提到的实体，请优先采用补充知识中的简介和三元组资料；补充知识中没有的说法不要扩写。
4. 不要提及“第一版”“TransE”“检索”等系统术语，直接输出讲解正文。
5. 使用自然、适合现场讲解的中文，篇幅以 300-400 字为宜；如果资料不足可以更短。宁可少写，不要编造。
6. 可以保留第一版中的数据引用（如 [Data: ...]），但不要编造引用。
7. 严格自查：不得出现材料之外的遗书、诗句、名言、引文、评价、具体数字或方位描述。第一版中无法核实的内容请删除或改为有依据的表述。
"""


class GuideGenerator:
    def __init__(
        self,
        baseline: GraphRAGBaseline,
        kg: KnowledgeGraphRetriever,
        transe: TransERetriever,
        llm: LLMClient,
        similar_k: int = 3,
    ) -> None:
        self.baseline = baseline
        self.kg = kg
        self.transe = transe
        self.llm = llm
        self.similar_k = similar_k

    async def generate_baseline(self, query: str) -> dict:
        result = await self.baseline.search(query, response_type=RESPONSE_TYPE)
        return {
            "answer": result["answer"],
            "mode": "graphrag_local",
        }

    def _matched_entities(self, query: str) -> list[str]:
        names = [m.name for m in self.kg.find_entities(query, limit=3)]
        if not names:
            names = self.kg.retrieve_baseline(
                query, max_entities=3, max_triples=1
            )["matched_entities"]
        return names

    def _profile(self, name: str) -> dict:
        props = self.kg.get_entity(name) or {}
        profile = {
            "name": name,
            "type": props.get("type", ""),
            "summary": props.get("summary", ""),
            "aliases": props.get("aliases", ""),
        }
        extra = {
            key: props[key]
            for key in PROFILE_KEYS
            if key in props and props[key] not in (None, "", "None")
        }
        profile["properties"] = extra
        return profile

    def collect_transe_knowledge(
        self, query: str, baseline_answer: str = ""
    ) -> dict:
        seed_names = self._matched_entities(query)
        similar_rows: list[dict] = []
        seen_similar: set[str] = set()
        for seed in seed_names:
            for name, score in self.transe.similar(
                seed,
                top_k=self.similar_k,
                allowed_types=ENTITY_LIKE_TYPES,
            ):
                if name in seed_names or name in seen_similar:
                    continue
                seen_similar.add(name)
                props = self.kg.get_entity(name) or {}
                similar_rows.append(
                    {
                        "name": name,
                        "seed": seed,
                        "score": round(float(score), 4),
                        "type": props.get("type", ""),
                        "summary": props.get("summary", ""),
                    }
                )

        # Use the first GraphRAG answer as an additional entity-linking query.
        # This brings facts about entities mentioned in the draft (e.g. 鱼藻轩 /
        # 对鸥舫) into the corrected knowledge context.
        mentioned_rows: list[dict] = []
        mentioned_names: list[str] = []
        if baseline_answer:
            already = set(seed_names) | {row["name"] for row in similar_rows}
            for match in self.kg.find_entities(baseline_answer, limit=12):
                if match.name in already or match.name in mentioned_names:
                    continue
                props = self.kg.get_entity(match.name) or {}
                mentioned_names.append(match.name)
                mentioned_rows.append(
                    {
                        "name": match.name,
                        "type": props.get("type", ""),
                        "summary": props.get("summary", ""),
                    }
                )
                if len(mentioned_names) >= 8:
                    break

        names_for_profile = list(
            OrderedDict.fromkeys(
                seed_names
                + [row["name"] for row in similar_rows]
                + [row["name"] for row in mentioned_rows]
            )
        )
        profiles = [self._profile(name) for name in names_for_profile]

        triples: dict[tuple[str, str, str], dict] = {}
        for seed in seed_names:
            for row in self.kg.get_neighbors(seed, limit=12):
                triples[(row["head"], row["relation"], row["tail"])] = row
        for row in similar_rows:
            for neighbor in self.kg.get_neighbors(row["name"], limit=6):
                triples.setdefault(
                    (neighbor["head"], neighbor["relation"], neighbor["tail"]),
                    neighbor,
                )
        for row in mentioned_rows:
            for neighbor in self.kg.get_neighbors(row["name"], limit=6):
                triples.setdefault(
                    (neighbor["head"], neighbor["relation"], neighbor["tail"]),
                    neighbor,
                )
        triple_list = list(triples.values())[:60]

        graph_names = (
            seed_names
            + [row["name"] for row in similar_rows]
            + [row["name"] for row in mentioned_rows]
        )
        nodes, edges = self.kg.get_subgraph(graph_names, limit=120)
        return {
            "seed_entities": seed_names,
            "similar_entities": similar_rows,
            "mentioned_entities": mentioned_names,
            "profiles": profiles,
            "triples": triple_list,
            "nodes": nodes,
            "edges": edges,
        }

    @staticmethod
    def _format_knowledge(knowledge: dict) -> str:
        lines: list[str] = []
        if knowledge.get("similar_entities"):
            lines.append("【语义相近实体】")
            for row in knowledge["similar_entities"]:
                lines.append(
                    f"- {row['name']}（与“{row['seed']}”相似度 {row['score']:.2f}，类型：{row['type']}）"
                )
        if knowledge.get("mentioned_entities"):
            lines.append("【第一版讲解中提到的实体】")
            lines.append("、".join(knowledge["mentioned_entities"]))
        if knowledge.get("profiles"):
            lines.append("【实体简介】")
            for profile in knowledge["profiles"]:
                summary = profile.get("summary") or ""
                if not summary:
                    continue
                lines.append(f"- {profile['name']}：{summary}")
        if knowledge.get("triples"):
            lines.append("【知识三元组】")
            for row in knowledge["triples"]:
                year = f"，年份：{row['rel_year']}" if row.get("rel_year") else ""
                lines.append(
                    f"- {row['head']} —{row['relation']}→ {row['tail']}{year}"
                )
        return "\n".join(lines)

    async def generate_enhanced(
        self, query: str, baseline_result: dict | None = None
    ) -> dict:
        if baseline_result is None:
            baseline_result = await self.generate_baseline(query)
        knowledge = self.collect_transe_knowledge(
            query, baseline_result.get("answer", "")
        )
        knowledge_text = self._format_knowledge(knowledge)
        user_prompt = f"""游客问题：{query}

【GraphRAG 第一版讲解】
{baseline_result['answer']}

【补充知识（经校对的结构化知识图谱）】
{knowledge_text}

请生成增强后的最终讲解。"""
        enhanced_answer = await asyncio.to_thread(
            self.llm.chat,
            [
                {"role": "system", "content": ENHANCED_SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.0,
            max_tokens=1000,
        )
        return {
            "answer": enhanced_answer,
            "mode": "graphrag_plus_transe",
            "knowledge": knowledge,
        }

    async def compare(self, query: str) -> dict:
        start = time.time()
        baseline_result = await self.generate_baseline(query)
        enhanced_result = await self.generate_enhanced(query, baseline_result)
        return {
            "query": query,
            "baseline": baseline_result,
            "enhanced": enhanced_result,
            "knowledge": enhanced_result["knowledge"],
            "elapsed_seconds": round(time.time() - start, 2),
            "model": self.llm.config.chat_model,
        }
