from __future__ import annotations

import asyncio
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from edu_law_rag.providers.telemetry import measure_stage
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod, RetrievalRequest
from edu_law_rag.retrieval.evidence_reranking import EvidenceReranker, RerankMode
from edu_law_rag.retrieval.hierarchical_rag.article_selection import ArticleSelector
from edu_law_rag.retrieval.hierarchical_rag.attribute_selection import AttributeSelector
from edu_law_rag.retrieval.hierarchical_rag.bookindex_operators import BookIndexOperators
from edu_law_rag.retrieval.hierarchical_rag.concept_selection import ConceptSelector
from edu_law_rag.retrieval.hierarchical_rag.operators import PaperStyleRetriever
from edu_law_rag.retrieval.hierarchical_rag.planner import (
    BookIndexPlan,
    BookIndexPlanner,
    QueryPlanner,
    RetrievalPlan,
)
from edu_law_rag.retrieval.hierarchical_rag.selection import HierarchyOrder
from edu_law_rag.retrieval.hierarchical_rag.vectors import query_variants
from edu_law_rag.retrieval.requirement_support import (
    RequirementPlan,
    RequirementPlanner,
    SupportSelector,
)
from edu_law_rag.retrieval.sources import SourceResolver

# BookIndex v3 relation step: (question, plan, evidence, documentIds) -> (evidence, origins).
Relations = Callable[
    [str, Mapping[str, Any], tuple[Evidence, ...], Sequence[str]],
    tuple[tuple[Evidence, ...], dict[str, str]],
]


@dataclass(frozen=True)
class PreparedRetrieval:
    evidence: tuple[Evidence, ...]
    candidate_ids: tuple[str, ...]
    context_bytes: int
    plan_category: str
    diagnostics: dict[str, Any]


class HierarchicalRAGRetriever:
    def __init__(
        self,
        operators: PaperStyleRetriever,
        planner: QueryPlanner | RequirementPlanner | BookIndexPlanner,
        context_bytes: int = 36000,
        *,
        lock: asyncio.Lock | None = None,
        sources: SourceResolver | None = None,
        reranker: EvidenceReranker | None = None,
        rerank_mode: RerankMode = RerankMode.DISABLED,
        support_selector: SupportSelector | None = None,
        hierarchy_order: HierarchyOrder = HierarchyOrder.LEGACY,
        relations: Relations | None = None,
        bookindex: BookIndexOperators | None = None,
        concept_selector: ConceptSelector | None = None,
        article_selector: ArticleSelector | None = None,
        attribute_selector: AttributeSelector | None = None,
        text_seeder: Callable[[str, tuple[str, ...]], list[str]] | None = None,
    ) -> None:
        self.operators = operators
        # F38.2 (OFF unless given): the Hybrid ranking's first families seed a BookIndex plan.
        self.text_seeder = text_seeder
        # ADR-0109: BookIndex v3 ranks families; packing and evidence stay on ``operators``.
        self.bookindex = bookindex
        self.relations = relations
        # ADR-0115 A: Qwen chooses the concepts of a GRAPH_NATIVE_V1 plan (OFF unless given).
        self.concept_selector = concept_selector
        # T163F 1a: Qwen chooses Articles from the table of contents (OFF unless given).
        self.article_selector = article_selector
        # T164 P4: Qwen names the rule properties an enumeration lists by (OFF unless given).
        self.attribute_selector = attribute_selector
        self.hierarchy_order = HierarchyOrder(hierarchy_order)
        self.planner = planner
        self.context_bytes = context_bytes
        self._lock = lock or asyncio.Lock()
        self.sources = sources
        self.reranker = reranker
        self.rerank_mode = rerank_mode
        self.support_selector = support_selector
        if rerank_mode is not RerankMode.DISABLED and reranker is None:
            raise ValueError("Enabled HierarchicalRAG reranking requires a configured provider")

    def evidence_for_result(self, result: dict[str, Any]) -> tuple[Evidence, ...]:
        ranking = {key: i for i, key in enumerate(result["rankedNodeIds"])}
        output = []
        visible = {item["nodeId"]: item for item in result["context"]}
        grouped: set[str] = set()
        items = []
        for family_id in result["selectionTrace"]["selectedFamilies"]:
            family = self.operators.family_index.families[family_id]
            members = family.member_node_ids
            if not set(members) <= set(visible):
                raise ValueError("Selected legal family is incomplete")
            root = visible[family.root_node_id]
            grouped.update(members)
            if self.sources:
                source = self.sources.resolve_group(family.root_node_id, members)
                text, start, end = (
                    source.excerpt,
                    source.canonical_page_start,
                    source.canonical_page_end,
                )
            else:
                text = "\n".join(visible[node]["text"] for node in members)
                start = min(visible[node]["provenance"]["canonical_page_start"] for node in members)
                end = max(visible[node]["provenance"]["canonical_page_end"] for node in members)
            items.append({**root, "text": text, "covered": members, "start": start, "end": end})
        if self.hierarchy_order is HierarchyOrder.RELEVANCE_V1:
            # Coverage reservations decide packing; presentation follows merged relevance.
            family_rank = {key: i for i, key in enumerate(result["rankedFamilyIds"])}
            items.sort(key=lambda item: family_rank.get(item["nodeId"], len(family_rank)))
        for item in result["context"]:
            if item["nodeId"] not in grouped:
                items.append({**item, "covered": (item["nodeId"],)})
        used = 0
        for item in items:
            size = len(item["text"].encode("utf-8"))
            if used + size > self.context_bytes:
                continue
            used += size
            record = self.operators.records[item["nodeId"]]
            provenance = record["provenance"]
            output.append(
                Evidence(
                    node_id=item["nodeId"],
                    document_id=record["document_id"],
                    text=item["text"],
                    hierarchy_path=tuple(item["path"]),
                    page_start=item.get("start", provenance["canonical_page_start"]),
                    page_end=item.get("end", provenance["canonical_page_end"]),
                    covered_node_ids=tuple(item["covered"]),
                    retrieval_methods=(
                        RetrievalMethod.DENSE,
                        RetrievalMethod.GRAPH,
                        RetrievalMethod.TREE,
                    ),
                    score=1.0 / (1 + ranking.get(item["nodeId"], len(ranking))),
                )
            )
        return tuple(output)

    async def _plan(self, request: RetrievalRequest) -> RetrievalPlan:
        hint = request.planner_hint
        if hint is None:
            return await (
                self.planner.plan(request.search_query, request.document_ids,
                                  request.reasoning_type)
                if isinstance(self.planner, BookIndexPlanner)
                else self.planner.plan(request.search_query)
            )
        # ADR-0111 E4: the router already classified the question (DERIVED_V1/UNIFIED_V1).
        if type(self.planner) is not QueryPlanner:
            raise ValueError("Planner hints need the default HierarchicalRAG query planner")
        if hint.subqueries is not None:
            return RetrievalPlan(category=hint.category, subqueries=list(hint.subqueries),
                                 entities=list(hint.entities))
        return await self.planner.decompose(request.search_query, hint.category)

    async def retrieve_prepared(self, request: RetrievalRequest) -> PreparedRetrieval:
        with measure_stage("retrieval_planning"):
            plan = await self._plan(request)
        if self.concept_selector is not None and isinstance(plan, BookIndexPlan):
            async with self._lock:  # candidates embed short phrases with the shared encoder
                candidates = await asyncio.to_thread(
                    self.concept_selector.candidates, request.search_query, plan.model_dump())
            with measure_stage("concept_selection"):
                chosen, status = await self.concept_selector.select(
                    request.search_query, plan.model_dump(), candidates)
            plan = plan.model_copy(update={"concepts": chosen, "concept_selection": status.value})
        if self.article_selector is not None and isinstance(plan, BookIndexPlan):
            with measure_stage("article_selection"):
                articles, article_status = await self.article_selector.select(
                    request.search_query, plan.model_dump(), request.document_ids)
            plan = plan.model_copy(update={"articles": articles,
                                           "article_selection": article_status.value})
        if self.attribute_selector is not None and isinstance(plan, BookIndexPlan):
            with measure_stage("facet_selection"):
                facets, topic_only, facet_status = await self.attribute_selector.select(
                    request.search_query, plan.model_dump())
            plan = plan.model_copy(update={"facets": facets, "facet_topic_only": topic_only,
                                           "facet_selection": facet_status.value})
        # Serialize encoder/cache access across concurrent requests to bound RAM/VRAM.
        async with self._lock:
            if self.text_seeder is not None and isinstance(plan, BookIndexPlan):
                with measure_stage("text_seeds"):
                    seeds = await asyncio.to_thread(
                        self.text_seeder, request.search_query, request.document_ids)
                plan = plan.model_copy(update={"text_seeds": seeds})
            with measure_stage("query_embedding"):
                await asyncio.to_thread(
                    self.operators.embeddings.encode_queries,
                    query_variants(request.search_query, plan.model_dump()),
                )
            with measure_stage("graph_family_retrieval"):
                result = await asyncio.to_thread(
                    (self.bookindex or self.operators).retrieve,
                    request.search_query,
                    plan.model_dump(),
                    context_bytes=self.context_bytes,
                    document_ids=request.document_ids,
                )
        evidence = self.evidence_for_result(result)
        if self.relations is not None:
            evidence, added = self.relations(
                request.search_query, plan.model_dump(), evidence, request.document_ids)
            result["bookIndexRelations"] = added
        if self.support_selector is not None:
            support_input_ids = [e.node_id for e in evidence]
            if not isinstance(plan, RequirementPlan):
                raise ValueError("Support selector requires a requirements planner")
            supported = await self.support_selector.select(
                request.search_query,
                plan,
                evidence,
                request.document_ids,
            )
            evidence = supported.evidence
            result["requirementSupport"] = {
                "status": supported.status,
                "inputEvidenceIds": support_input_ids,
                "decision": supported.decision,
                "gapRetrievalExecuted": False,
            }
        if self.reranker is not None and self.rerank_mode is not RerankMode.DISABLED:
            input_evidence_ids = [item.node_id for item in evidence]
            reranked = await self.reranker.rerank(request.search_query, evidence)
            evidence = (
                reranked.coverage_evidence
                if self.rerank_mode is RerankMode.FACET_COVERAGE
                else reranked.relevance_evidence
            )
            result["evidenceReranking"] = {
                "mode": self.rerank_mode.value,
                "status": reranked.status,
                "errorCode": reranked.error_code,
                "decision": reranked.decision,
                "proofAudit": reranked.proof_audit,
                "inputEvidenceIds": input_evidence_ids,
            }
        result["validatedPlan"] = plan.model_dump()
        result["selectedGroupTextBytes"] = sum(len(item.text.encode("utf-8")) for item in evidence)
        result["selectedGroupIds"] = [item.node_id for item in evidence]
        return PreparedRetrieval(
            evidence=evidence,
            candidate_ids=tuple(result["rankedNodeIds"]),
            context_bytes=result["selectedGroupTextBytes"],
            plan_category=plan.category,
            diagnostics=result,
        )

    async def retrieve(self, request: RetrievalRequest) -> tuple[Evidence, ...]:
        return (await self.retrieve_prepared(request)).evidence
