"""Offline compatibility for historical Hybrid/v4.2 workflow experiments."""

from __future__ import annotations

from collections import Counter

from edu_law_rag.providers.telemetry import measure_stage
from edu_law_rag.providers.workflow import AsyncJsonChatProvider
from edu_law_rag.retrieval.contracts import Evidence, RetrievalRequest, Retriever
from edu_law_rag.retrieval.ranking import reciprocal_rank_fusion
from edu_law_rag.workflow.contracts import RetrievalStrategy, Route, RouteDecision, RouteReason
from edu_law_rag.workflow.engine import AdaptiveWorkflow as CurrentWorkflow
from edu_law_rag.workflow.evidence_focus import focus_heading_clause_evidence
from edu_law_rag.workflow.evidence_selection import (
    EvidenceSelection,
    ReasoningMode,
    select_answer_evidence,
)
from edu_law_rag.workflow.grounded import SourceLookup

from edu_law_eval.legacy_workflow.routing import RoutingAgent


class AdaptiveWorkflow(CurrentWorkflow):
    def __init__(
        self,
        *,
        provider: AsyncJsonChatProvider,
        reasoning_provider: AsyncJsonChatProvider | None = None,
        deep_reasoning_provider: AsyncJsonChatProvider | None = None,
        hybrid_retriever: Retriever | None = None,
        standard_retriever: Retriever | None = None,
        hierarchical_retriever: Retriever,
        sources: SourceLookup,
    ) -> None:
        super().__init__(
            provider=provider,
            reasoning_provider=reasoning_provider,
            deep_reasoning_provider=deep_reasoning_provider,
            retriever=hierarchical_retriever,
            sources=sources,
        )
        self._routing = RoutingAgent(provider)
        if hybrid_retriever is not None and standard_retriever is not None:
            raise ValueError("provide hybrid_retriever, not legacy standard_retriever")
        resolved_hybrid = hybrid_retriever or standard_retriever
        if resolved_hybrid is None:
            raise ValueError("hybrid_retriever is required")
        self._hybrid: Retriever = resolved_hybrid
        self._hierarchical = hierarchical_retriever

    async def _prepare_evidence(
        self, request: RetrievalRequest, route: RouteDecision, facets: tuple[str, ...],
        *, force_mode: ReasoningMode | None = None,
        defer_source_focus: bool = False,
        compare_documents: tuple[str, ...] = (),  # ADR-0111 EDIFF only; the legacy run has none
    ) -> tuple[EvidenceSelection, tuple[str, ...]]:
        items: list[Evidence] = []
        for document_id in request.document_ids:
            items.extend(
                await self._retrieve_document_evidence(
                    request.model_copy(update={"document_ids": (document_id,)}),
                    route=route.route,
                    strategy=route.retrieval_strategy,
                    facets=facets,
                )
            )
        candidates = self._order_evidence_by_document(tuple(items), request.document_ids)
        with measure_stage('evidence_selection'):
            selection = self._select_and_focus(
                request.question,
                candidates,
                required_document_ids=request.document_ids,
                facets=facets,
                route_reason=route.reason,
                force_mode=force_mode,
            )
        # Offline repair uses the original candidate pool; runtime has no such branch.
        self._legacy_candidates = candidates
        return selection, tuple(item.node_id for item in candidates)

    def _repair_evidence(
        self,
        question: str,
        evidence: tuple[Evidence, ...],
        document_ids: tuple[str, ...],
        facets: tuple[str, ...],
        reason: RouteReason,
    ) -> tuple[Evidence, ...]:
        return (
            self._select_and_focus(
                question,
                self._legacy_candidates,
                required_document_ids=document_ids,
                facets=facets,
                route_reason=reason,
                force_mode=ReasoningMode.DEEP,
            ).evidence
            or evidence
        )

    def _select_and_focus(
        self,
        question: str,
        candidates: tuple[Evidence, ...],
        *,
        required_document_ids: tuple[str, ...],
        facets: tuple[str, ...],
        route_reason: RouteReason,
        force_mode: ReasoningMode | None = None,
    ) -> EvidenceSelection:
        selection = select_answer_evidence(
            question,
            candidates,
            required_document_ids=required_document_ids,
            facets=facets,
            route_reason=route_reason,
            force_mode=force_mode,
        )
        if not selection.evidence:
            return selection
        focused = focus_heading_clause_evidence(
            question,
            selection.evidence,
            self._sources,
            required_document_ids=required_document_ids,
        )
        if focused == selection.evidence:
            return selection
        merged = self._merge_focused_evidence(focused, selection.evidence)
        return selection.model_copy(update={"evidence": merged, "selected_count": len(merged)})

    async def _retrieve_document_evidence(
        self,
        request: RetrievalRequest,
        *,
        route: Route,
        strategy: RetrievalStrategy | None,
        facets: tuple[str, ...],
    ) -> tuple[Evidence, ...]:
        rankings: dict[str, tuple[Evidence, ...]] = {}
        queries = (("FULL_QUESTION", request.question),) + tuple(
            (f"QUESTION_{index}", facet) for index, facet in enumerate(facets, 1)
        )
        allowed_documents = set(request.document_ids)
        for query_name, query in queries:
            scoped_request = request.model_copy(update={"question": query})
            results: tuple[tuple[str, tuple[Evidence, ...]], ...]
            if strategy is RetrievalStrategy.BOTH:
                results = (
                    (f"HYBRID_{query_name}", await self._hybrid.retrieve(scoped_request)),
                    (
                        f"HIERARCHICAL_{query_name}",
                        await self._hierarchical.retrieve(scoped_request),
                    ),
                )
            else:
                retriever = self._hybrid if route is Route.HYBRID_RAG else self._hierarchical
                results = ((query_name, await retriever.retrieve(scoped_request)),)
            for name, items in results:
                rankings[name] = tuple(
                    item for item in items if item.document_id in allowed_documents
                )
        return self._fuse_evidence(
            rankings,
            limit=request.top_k,
            required_document_ids=request.document_ids,
        )

    @staticmethod
    def _fuse_evidence(
        rankings: dict[str, tuple[Evidence, ...]],
        *,
        limit: int,
        required_document_ids: tuple[str, ...] = (),
    ) -> tuple[Evidence, ...]:
        ranked_inputs = {
            name: AdaptiveWorkflow._rank_evidence(items) for name, items in rankings.items()
        }
        fused = reciprocal_rank_fusion(
            {name: tuple(item.node_id for item in items) for name, items in ranked_inputs.items()},
            method_weights={name: 1.0 for name in rankings},
            limit=max(1, sum(map(len, rankings.values()))),
        )
        candidates: dict[str, Evidence] = {}
        for item in (item for items in ranked_inputs.values() for item in items):
            previous = candidates.get(item.node_id)
            if previous is None:
                candidates[item.node_id] = item
                continue
            if previous.document_id != item.document_id:
                raise ValueError("same evidence node resolved to multiple documents")
            candidates[item.node_id] = previous.model_copy(
                update={
                    "covered_node_ids": tuple(
                        dict.fromkeys((*previous.covered_node_ids, *item.covered_node_ids))
                    ),
                    "retrieval_methods": tuple(
                        dict.fromkeys((*previous.retrieval_methods, *item.retrieval_methods))
                    ),
                    "trace": tuple(dict.fromkeys((*previous.trace, *item.trace))),
                }
            )
        selected = list(fused[:limit])
        document_counts = Counter(candidates[hit.node_id].document_id for hit in selected)
        for document_id in required_document_ids:
            if document_counts[document_id]:
                continue
            replacement = next(
                (hit for hit in fused if candidates[hit.node_id].document_id == document_id),
                None,
            )
            if replacement is None:
                continue
            if len(selected) < limit:
                selected.append(replacement)
            else:
                drop_index = next(
                    (
                        index
                        for index in range(len(selected) - 1, -1, -1)
                        if document_counts[candidates[selected[index].node_id].document_id] > 1
                        or candidates[selected[index].node_id].document_id
                        not in required_document_ids
                    ),
                    None,
                )
                if drop_index is None:
                    break
                dropped_document = candidates[selected[drop_index].node_id].document_id
                document_counts[dropped_document] -= 1
                selected[drop_index] = replacement
            document_counts[document_id] += 1
        rank_by_id = {hit.node_id: index for index, hit in enumerate(fused)}
        selected.sort(key=lambda hit: rank_by_id[hit.node_id])
        return tuple(
            candidates[hit.node_id].model_copy(update={"score": hit.score}) for hit in selected
        )

    @staticmethod
    def _rank_evidence(evidence: tuple[Evidence, ...]) -> tuple[Evidence, ...]:
        """Restore relevance order before fusion or runtime evidence selection."""
        return tuple(sorted(evidence, key=lambda item: -item.score))

    @staticmethod
    def _order_evidence_by_document(
        evidence: tuple[Evidence, ...], document_ids: tuple[str, ...]
    ) -> tuple[Evidence, ...]:
        """Keep each regulation contiguous while preserving relevance within it."""
        document_order = {document_id: index for index, document_id in enumerate(document_ids)}
        return tuple(
            sorted(
                evidence,
                key=lambda item: (
                    document_order.get(item.document_id, len(document_order)),
                    -item.score,
                ),
            )
        )

    @staticmethod
    def _merge_focused_evidence(
        focused: tuple[Evidence, ...], evidence: tuple[Evidence, ...]
    ) -> tuple[Evidence, ...]:
        """Put precise clauses first without discarding unrelated retrieved context."""
        focused_node_ids = {item.node_id for item in focused}
        remaining = tuple(
            item
            for item in evidence
            if item.node_id not in focused_node_ids
            and not focused_node_ids.intersection(item.covered_node_ids)
        )
        return (*focused, *remaining)
