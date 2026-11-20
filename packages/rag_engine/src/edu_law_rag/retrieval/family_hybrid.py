"""Hybrid RAG over tree legal families (ADR-0098 FAMILY_V1).

Units are the clause-level legal families of the reviewed Tree (a clause with
its points, or an article's own body), embedded with the pinned AITeamVN model in
the HierarchicalRAG bundle. Retrieval is dense + BM25 fused by weighted RRF; there is no
graph traversal, so this remains the Hybrid branch, not HierarchicalRAG.
"""

from __future__ import annotations

import asyncio
from collections.abc import Sequence
from enum import StrEnum
from pathlib import Path

import yaml
from pydantic import Field

from edu_law_rag.providers.chat import ProviderRequestError, ProviderResponseError
from edu_law_rag.retrieval.contracts import (
    ContractModel,
    Evidence,
    RetrievalMethod,
    RetrievalRequest,
    RetrievalTraceStep,
)
from edu_law_rag.retrieval.hierarchical_rag.families import EvidenceFamily
from edu_law_rag.retrieval.hierarchical_rag.operators import PaperStyleRetriever
from edu_law_rag.retrieval.hierarchical_rag.planner import QueryPlanner
from edu_law_rag.retrieval.hierarchical_rag.vectors import stable_id
from edu_law_rag.retrieval.ranking import FusedHit, reciprocal_rank_fusion
from edu_law_rag.retrieval.sources import SourceResolver

FAMILY_HYBRID_CONFIG = Path("configs/retrieval/family-hybrid-v1.yaml")


class HybridProfile(StrEnum):
    """ARTICLE_LEGACY is ADR-0008; FAMILY_V1 is ADR-0098 (default OFF until gated)."""

    ARTICLE_LEGACY = "ARTICLE_LEGACY"
    FAMILY_V1 = "FAMILY_V1"


class FamilyHybridSettings(ContractModel):
    dense_rrf_weight: float = Field(gt=0)
    lexical_rrf_weight: float = Field(gt=0)
    candidate_limit: int = Field(ge=1, le=200)
    rank_constant: int = Field(default=60, ge=1)
    selection_receipt: str = Field(min_length=1)

    @classmethod
    def load(cls, root: Path) -> FamilyHybridSettings:
        return cls.model_validate(
            yaml.safe_load((root / FAMILY_HYBRID_CONFIG).read_text(encoding="utf-8"))
        )


class FamilyHybridRetriever:
    def __init__(
        self,
        operators: PaperStyleRetriever,
        sources: SourceResolver,
        *,
        dense_weight: float = 1.0,
        lexical_weight: float = 1.0,
        candidate_limit: int = 50,
        rank_constant: int = 60,
        lock: asyncio.Lock | None = None,
    ) -> None:
        if candidate_limit < 1 or rank_constant < 1 or dense_weight <= 0 or lexical_weight <= 0:
            raise ValueError("Invalid family Hybrid configuration")
        self._operators = operators
        self._sources = sources
        self._weights = {"DENSE": dense_weight, "LEXICAL": lexical_weight}
        self._candidate_limit = candidate_limit
        self._rank_constant = rank_constant
        self._lock = lock or asyncio.Lock()
        index = operators.family_index
        # A bare article title adds no rule text; its clauses remain retrievable.
        self._family_ids = tuple(
            family_id for family_id in operators.family_ids
            if not self._heading_only(index.families[family_id])
        )
        positions = {family_id: i for i, family_id in enumerate(operators.family_ids)}
        self._matrix = operators.family_matrix[[positions[f] for f in self._family_ids]]

    @property
    def rank_constant(self) -> int:
        return self._rank_constant

    @property
    def configuration(self) -> dict[str, object]:
        return {
            "units": "TREE_LEGAL_FAMILY", "unitCount": len(self._family_ids),
            "denseWeight": self._weights["DENSE"], "lexicalWeight": self._weights["LEXICAL"],
            "candidateLimit": self._candidate_limit, "rankConstant": self._rank_constant,
        }

    def _heading_only(self, family: EvidenceFamily) -> bool:
        return self._operators.family_index.is_bare_support_heading(family.family_id)

    async def retrieve(self, request: RetrievalRequest) -> tuple[Evidence, ...]:
        async with self._lock:
            return await asyncio.to_thread(self._retrieve, request)

    def _retrieve(self, request: RetrievalRequest) -> tuple[Evidence, ...]:
        fused, traces = self.rank(request.search_query, request.document_ids, request.top_k)
        return self.evidence(fused, traces)

    def rank(
        self, query: str, document_ids: Sequence[str], limit: int,
    ) -> tuple[tuple[FusedHit, ...], dict[str, tuple[RetrievalTraceStep, ...]]]:
        """Dense + BM25 per document scope, round-robin, weighted RRF (one query)."""
        families = self._operators.family_index.families
        embeddings = self._operators.embeddings
        embeddings.encode_queries([query])
        dense_values = self._matrix @ embeddings.vector("queries", stable_id(query))
        dense_scores = {f: float(v) for f, v in zip(self._family_ids, dense_values, strict=True)}
        _, lexical_scores = self._operators.family_index.index.rank(query)
        scopes: Sequence[str | None] = tuple(document_ids) or (None,)
        dense_groups, lexical_groups = [], []
        for document_id in scopes:
            members = [f for f in self._family_ids
                       if document_id is None or families[f].document_id == document_id]
            dense_groups.append(sorted(members, key=lambda f: (-dense_scores[f], f))
                                [: self._candidate_limit])
            lexical_groups.append(sorted(
                (f for f in members if lexical_scores.get(f, 0.0) > 0),
                key=lambda f: (-lexical_scores[f], f),
            )[: self._candidate_limit])
        dense = _round_robin(dense_groups)
        lexical = _round_robin(lexical_groups)
        fused = reciprocal_rank_fusion(
            {"DENSE": dense, "LEXICAL": lexical}, limit=limit,
            rank_constant=self._rank_constant, method_weights=self._weights,
        )
        dense_rank = {f: i for i, f in enumerate(dense, 1)}
        lexical_rank = {f: i for i, f in enumerate(lexical, 1)}
        traces: dict[str, tuple[RetrievalTraceStep, ...]] = {}
        for hit in fused:
            trace = []
            if hit.node_id in dense_rank:
                trace.append(RetrievalTraceStep(method=RetrievalMethod.DENSE,
                                                rank=dense_rank[hit.node_id],
                                                score=dense_scores[hit.node_id]))
            if hit.node_id in lexical_rank:
                trace.append(RetrievalTraceStep(method=RetrievalMethod.LEXICAL,
                                                rank=lexical_rank[hit.node_id],
                                                score=float(lexical_scores[hit.node_id])))
            traces[hit.node_id] = tuple(trace)
        return fused, traces

    def seed_families(self, query: str, document_ids: Sequence[str],
                      limit: int) -> list[str]:
        """F38.2: the families this branch ranks first for ``query`` (no model call). The
        caller holds the shared encoder lock."""
        fused, _ = self.rank(query, document_ids, limit)
        return [hit.node_id for hit in fused][:limit]

    def evidence(
        self, fused: Sequence[FusedHit], traces: dict[str, tuple[RetrievalTraceStep, ...]],
    ) -> tuple[Evidence, ...]:
        families = self._operators.family_index.families
        evidence = []
        for hit in fused:
            family = families[hit.node_id]
            source = self._sources.resolve_group(family.root_node_id, family.member_node_ids)
            evidence.append(Evidence(
                node_id=family.root_node_id,
                document_id=family.document_id,
                text=source.excerpt,
                covered_node_ids=family.member_node_ids,
                hierarchy_path=tuple(
                    str(item) for item in
                    self._operators.records[family.root_node_id].get("hierarchy_path", ())
                ) or (family.root_node_id,),
                page_start=source.canonical_page_start,
                page_end=source.canonical_page_end,
                retrieval_methods=tuple(
                    RetrievalMethod(m) for m in dict.fromkeys(hit.methods)),
                score=hit.score,
                trace=traces.get(hit.node_id, ()),
            ))
        return tuple(evidence)


class HybridQueryProfile(StrEnum):
    """SINGLE is ADR-0098 FAMILY_V1; MULTI_QUERY_V1 is the ADR-0099 experiment."""

    SINGLE = "SINGLE"
    MULTI_QUERY_V1 = "MULTI_QUERY_V1"


class MultiQueryHybridRetriever:
    """Family Hybrid over the question plus planner subqueries, fused by weighted RRF.

    The original question keeps the highest weight. If the planner output is
    unusable, retrieval falls back to the single-question ranking (counted).
    """

    def __init__(
        self, hybrid: FamilyHybridRetriever, planner: QueryPlanner, *,
        question_weight: float = 1.0, subquery_weight: float = 0.5,
        lock: asyncio.Lock | None = None,
    ) -> None:
        if question_weight <= 0 or subquery_weight <= 0:
            raise ValueError("Multi-query weights must be positive")
        self._hybrid, self._planner = hybrid, planner
        self._weights = (question_weight, subquery_weight)
        self._lock = lock or asyncio.Lock()
        self.fallbacks = 0

    async def retrieve(self, request: RetrievalRequest) -> tuple[Evidence, ...]:
        try:
            plan = await self._planner.plan(request.search_query)
            subqueries = [q for q in plan.subqueries if q != request.search_query]
        except (ProviderResponseError, ProviderRequestError):
            self.fallbacks += 1
            subqueries = []
        async with self._lock:
            return await asyncio.to_thread(self._retrieve, request, subqueries)

    def _retrieve(
        self, request: RetrievalRequest, subqueries: Sequence[str],
    ) -> tuple[Evidence, ...]:
        queries = list(dict.fromkeys([request.search_query, *subqueries]))
        rankings: dict[str, Sequence[str]] = {}
        weights: dict[str, float] = {}
        traces: dict[str, tuple[RetrievalTraceStep, ...]] = {}
        methods: dict[str, list[str]] = {}
        for index, query in enumerate(queries):
            fused, query_traces = self._hybrid.rank(query, request.document_ids, request.top_k)
            key = f"Q{index}"
            rankings[key] = [hit.node_id for hit in fused]
            weights[key] = self._weights[0] if index == 0 else self._weights[1]
            for hit in fused:
                traces.setdefault(hit.node_id, query_traces[hit.node_id])
                methods.setdefault(hit.node_id, []).extend(hit.methods)
        merged = reciprocal_rank_fusion(
            rankings, limit=request.top_k, rank_constant=self._hybrid.rank_constant,
            method_weights=weights,
        )
        hits = tuple(FusedHit(node_id=hit.node_id, score=hit.score,
                              methods=tuple(dict.fromkeys(methods[hit.node_id])))
                     for hit in merged)
        return self._hybrid.evidence(hits, traces)


def _round_robin(groups: Sequence[Sequence[str]]) -> tuple[str, ...]:
    merged: list[str] = []
    for index in range(max((len(group) for group in groups), default=0)):
        merged.extend(group[index] for group in groups if index < len(group))
    return tuple(dict.fromkeys(merged))


__all__ = [
    "FAMILY_HYBRID_CONFIG",
    "FamilyHybridRetriever",
    "FamilyHybridSettings",
    "HybridProfile",
    "HybridQueryProfile",
    "MultiQueryHybridRetriever",
]
