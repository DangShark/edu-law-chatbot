"""Preserve fitting discovery sources; hierarchy remains a separate retrieval branch."""

import asyncio
import json

import pytest
from edu_law_rag.providers.chat import ProviderResponseError
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod, RetrievalRequest
from edu_law_rag.retrieval.hierarchical_rag.retriever import (
    HierarchicalRAGRetriever,
    PreparedRetrieval,
)
from edu_law_rag.retrieval.sources import CitationMetadata
from edu_law_rag.workflow.contracts import QuestionContext, Route, RouteDecision, RouteReason
from edu_law_rag.workflow.engine import AdaptiveWorkflow
from edu_law_rag.workflow.evidence_selection import ReasoningMode
from edu_law_rag.workflow.source_selection import SourceSelector


def source(index: int, *, text: str | None = None) -> Evidence:
    return Evidence(
        node_id=f"synthetic-{index}", document_id="alpha",
        text=text or f"Source {index}: operative condition.\nĐịnh nghĩa và ngoại lệ giữ nguyên.",
        covered_node_ids=(f"synthetic-{index}-child",),
        hierarchy_path=("Collection", "Rule"), page_start=3, page_end=4,
        score=0.5, retrieval_methods=(RetrievalMethod.DENSE, RetrievalMethod.TREE),
    )


def reply(*ids: str) -> str:
    return json.dumps({"nodeIds": list(ids)})


def preserve(provider: FakeJsonChatProvider, items: tuple[Evidence, ...], budget: int):
    return asyncio.run(SourceSelector(
        provider, server_owned_selection=True, scan_batch_size=8,
        preserve_fitting_nominations=True,
    ).select("Which operative rule and exception govern the request?", items, ("alpha",), budget))


@pytest.mark.parametrize("extra_bytes", [0, 1, 100])
def test_fitting_scan_nominations_are_all_kept_without_consolidation(extra_bytes: int):
    items = tuple(source(index) for index in range(9))
    decisive = (items[1], items[8])
    budget = sum(len(item.text.encode("utf-8")) for item in decisive) + extra_bytes
    provider = FakeJsonChatProvider(model="offline", responses=[
        reply(decisive[0].node_id), reply(decisive[1].node_id),
    ])

    selected = preserve(provider, items, budget)

    assert selected == decisive
    assert selected[0] is decisive[0] and selected[1] is decisive[1]
    assert [item.model_dump_json() for item in selected] == [
        item.model_dump_json() for item in decisive
    ]
    assert len(provider.calls) == 2


def test_fitting_nominee_union_can_preserve_more_than_twelve_whole_sources():
    items = tuple(source(index) for index in range(13))
    provider = FakeJsonChatProvider(model="offline", responses=[
        reply(*(item.node_id for item in items[:8])),
        reply(*(item.node_id for item in items[8:])),
    ])

    selected = preserve(provider, items, sum(len(item.text.encode("utf-8")) for item in items))

    assert selected == items
    assert len(provider.calls) == 2


def test_fitting_guard_uses_utf8_bytes_not_character_count_and_consolidates_if_needed():
    first, second = source(0, text="Rule " + "á" * 100), source(1, text="Exception " + "é" * 100)
    budget = sum(len(item.text) for item in (first, second)) + 10
    assert max(len(item.text.encode("utf-8")) for item in (first, second)) <= budget
    assert sum(len(item.text.encode("utf-8")) for item in (first, second)) > budget
    provider = FakeJsonChatProvider(model="offline", responses=[
        reply(first.node_id, second.node_id), reply(second.node_id),
    ])

    assert preserve(provider, (first, second), budget) == (second,)
    assert len(provider.calls) == 2


def test_oversized_nominee_union_cannot_bypass_strict_consolidation_quota():
    first, second = source(0), source(1)
    budget = max(len(item.text.encode("utf-8")) for item in (first, second)) + 1
    ids = reply(first.node_id, second.node_id)
    provider = FakeJsonChatProvider(model="offline", responses=[ids, ids, ids])

    with pytest.raises(ProviderResponseError):
        preserve(provider, (first, second), budget)

    assert len(provider.calls) == 3


def test_preserving_nominees_requires_a_configured_scan_contract():
    provider = FakeJsonChatProvider(model="offline", responses=[])

    with pytest.raises(ValueError):
        SourceSelector(provider, server_owned_selection=True, preserve_fitting_nominations=True)

    assert not provider.calls


def test_default_false_still_calls_consolidation_and_may_select_subset():
    first, second = source(0), source(1)
    provider = FakeJsonChatProvider(model="offline", responses=[
        reply(first.node_id, second.node_id), reply(first.node_id),
    ])

    selected = asyncio.run(SourceSelector(
        provider, server_owned_selection=True, scan_batch_size=8,
    ).select("Which source applies?", (first, second), ("alpha",), 5000))

    assert selected == (first,)
    assert len(provider.calls) == 2


class PreparedHierarchicalRAG(HierarchicalRAGRetriever):
    def __init__(self, evidence: tuple[Evidence, ...]) -> None:
        self.calls: list[RetrievalRequest] = []
        self.prepared = PreparedRetrieval(
            evidence=evidence,
            candidate_ids=("original-graph-candidate", *(item.node_id for item in evidence)),
            context_bytes=sum(len(item.text.encode("utf-8")) for item in evidence),
            plan_category="MULTI_HOP",
            diagnostics={"graphTrace": {"originalTraversal": True}},
        )

    async def retrieve_prepared(self, request: RetrievalRequest) -> PreparedRetrieval:
        self.calls.append(request)
        return self.prepared


class UnusedHybrid:
    async def retrieve(self, request: RetrievalRequest) -> tuple[Evidence, ...]:
        raise AssertionError("Hierarchy source selection cannot run a Hybrid fallback")


class UnusedSources:
    def resolve(self, node_id: str) -> CitationMetadata:
        raise AssertionError("Source selection must keep supplied canonical evidence")


def prepare(workflow: AdaptiveWorkflow):
    return asyncio.run(workflow._prepare_evidence(
        RetrievalRequest(question="Which rule applies?", document_ids=("alpha",)),
        RouteDecision(
            route=Route.HIERARCHICAL_RAG, confidence=0.9,
            reason=RouteReason.STRUCTURAL_CONTEXT, normalized_context=QuestionContext(),
        ), (), force_mode=ReasoningMode.DEEP,
    ))


def test_opted_hierarchy_selects_after_hierarchical_rag_and_preserves_native_candidate_trace():
    first, decisive = source(0), source(1)
    hierarchical_rag = PreparedHierarchicalRAG((first, decisive))
    provider = FakeJsonChatProvider(model="offline-selector", responses=[reply(decisive.node_id)])
    workflow = AdaptiveWorkflow(
        provider=FakeJsonChatProvider(model="unused", responses=[]),
        retriever=hierarchical_rag, hybrid_retriever=UnusedHybrid(), sources=UnusedSources(),
        source_selector=SourceSelector(provider, server_owned_selection=True),
        select_hierarchy_sources=True,
    )

    selection, candidate_ids = prepare(workflow)

    assert selection.evidence == (decisive,)
    assert selection.evidence[0] is decisive
    assert selection.evidence[0].model_dump_json() == decisive.model_dump_json()
    assert candidate_ids == hierarchical_rag.prepared.candidate_ids
    assert selection.candidate_count == len(hierarchical_rag.prepared.candidate_ids)
    assert selection.selected_count == 1
    assert selection.diagnostics["graphTrace"] == {"originalTraversal": True}
    assert len(hierarchical_rag.calls) == 1 and len(provider.calls) == 1
    assert workflow.answer_contract_profile == (False, False, False)


def test_hierarchy_selection_requires_an_explicit_source_selector():
    with pytest.raises(ValueError):
        AdaptiveWorkflow(
            provider=FakeJsonChatProvider(model="unused", responses=[]),
            retriever=PreparedHierarchicalRAG((source(0),)), sources=UnusedSources(),
            select_hierarchy_sources=True,
        )


def test_default_hierarchy_policy_preserves_hierarchical_rag_context_without_selector_call():
    items = (source(0), source(1))
    provider = FakeJsonChatProvider(model="unused-selector", responses=[])
    hierarchical_rag = PreparedHierarchicalRAG(items)
    workflow = AdaptiveWorkflow(
        provider=FakeJsonChatProvider(model="unused", responses=[]),
        retriever=hierarchical_rag, hybrid_retriever=UnusedHybrid(), sources=UnusedSources(),
        source_selector=SourceSelector(provider, server_owned_selection=True),
    )

    selection, candidates = prepare(workflow)

    assert selection.evidence == items
    assert candidates == hierarchical_rag.prepared.candidate_ids
    assert not provider.calls
