"""Adaptive dispatch retains both retrievers with opt-in source selection."""

import asyncio
import json

import pytest
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod, RetrievalRequest
from edu_law_rag.retrieval.sources import CitationMetadata
from edu_law_rag.workflow.contracts import QuestionContext, Route, RouteDecision, RouteReason
from edu_law_rag.workflow.engine import AdaptiveWorkflow
from edu_law_rag.workflow.evidence_selection import ReasoningMode
from edu_law_rag.workflow.source_selection import SourceSelector


class FakeRetriever:
    def __init__(self, evidence: tuple[Evidence, ...]) -> None:
        self.evidence = evidence
        self.calls: list[RetrievalRequest] = []

    async def retrieve(self, request: RetrievalRequest) -> tuple[Evidence, ...]:
        self.calls.append(request)
        return self.evidence


class UnusedSources:
    def resolve(self, node_id: str) -> CitationMetadata:
        raise AssertionError("Source selection must not look up or invent new evidence")


def source(node: str, text: str, document: str = "alpha") -> Evidence:
    return Evidence(
        node_id=node, document_id=document, text=text,
        covered_node_ids=(f"{node}-child",),
        hierarchy_path=("Collection", "Provision"),
        page_start=2, page_end=3, score=0.7,
        retrieval_methods=(RetrievalMethod.DENSE, RetrievalMethod.LEXICAL),
    )


def route(value: Route) -> RouteDecision:
    return RouteDecision(
        route=value, confidence=0.9, reason=RouteReason.DIRECT_PROVISION,
        normalized_context=QuestionContext(),
    )


def prepare(workflow: AdaptiveWorkflow, value: Route):
    return asyncio.run(workflow._prepare_evidence(
        RetrievalRequest(question="Which condition applies?", document_ids=("alpha",)),
        route(value), (), force_mode=ReasoningMode.DEEP,
    ))


def test_hybrid_opt_in_selects_lost_rule_and_retains_full_candidate_receipt() -> None:
    first = source("rank-one", "Unrelated introduction. " * 9)
    second = source("rank-two", "Administrative detail. " * 7)
    rule = source("rank-three", "The operative condition and exception apply here.")
    outsider = source("outsider", "Unrequested operative condition.", "outside")
    candidates = (first, second, rule, outsider)
    selector_provider = FakeJsonChatProvider(model="selector", responses=(json.dumps({
        "selections": [{"nodeId": rule.node_id, "quote": "operative condition and exception"}],
    }),))
    hybrid, hierarchy = FakeRetriever(candidates), FakeRetriever(())
    workflow = AdaptiveWorkflow(
        provider=FakeJsonChatProvider(model="router", responses=()),
        retriever=hierarchy, hybrid_retriever=hybrid, sources=UnusedSources(),
        hybrid_context_bytes=len(first.text.encode("utf-8")),
        source_selector=SourceSelector(selector_provider),
        server_owned_document_coverage=True, rule_bound_review=True,
    )

    selection, candidate_ids = prepare(workflow, Route.HYBRID_RAG)

    assert selection.evidence == (rule,)
    assert selection.evidence[0] is rule
    assert selection.evidence[0].model_dump_json() == rule.model_dump_json()
    assert candidate_ids == tuple(item.node_id for item in candidates)
    assert selection.candidate_count == 4 and selection.selected_count == 1
    assert selection.missing_document_ids == ()
    assert len(selector_provider.calls) == 1
    assert len(hybrid.calls) == 1 and not hierarchy.calls


def test_hierarchy_path_does_not_call_hybrid_source_selector() -> None:
    rule = source("hierarchy-rule", "Complete hierarchical operative condition.")
    hierarchy, hybrid = FakeRetriever((rule,)), FakeRetriever(())
    selector_provider = FakeJsonChatProvider(model="selector", responses=())
    workflow = AdaptiveWorkflow(
        provider=FakeJsonChatProvider(model="router", responses=()),
        retriever=hierarchy, hybrid_retriever=hybrid, sources=UnusedSources(),
        source_selector=SourceSelector(selector_provider),
        server_owned_document_coverage=True, rule_bound_review=True,
    )

    selection, candidates = prepare(workflow, Route.HIERARCHICAL_RAG)

    assert selection.evidence == (rule,)
    assert candidates == (rule.node_id,)
    assert len(hierarchy.calls) == 1 and not hybrid.calls
    assert selector_provider.calls == ()


def test_constructor_defaults_keep_legacy_hybrid_whole_article_packing() -> None:
    first = source("rank-one", "Unrelated introduction. " * 9)
    rule = source("rank-two", "The operative condition and exception apply here.")
    provider = FakeJsonChatProvider(model="legacy", responses=())
    workflow = AdaptiveWorkflow(
        provider=provider, retriever=FakeRetriever(()),
        hybrid_retriever=FakeRetriever((first, rule)), sources=UnusedSources(),
        hybrid_context_bytes=len(first.text.encode("utf-8")),
    )

    selection, candidates = prepare(workflow, Route.HYBRID_RAG)

    assert selection.evidence == (first,)
    assert candidates == (first.node_id, rule.node_id)
    assert not provider.calls
    assert not workflow._fast_grounded._server_owned_document_coverage
    assert not workflow._deep_grounded._server_owned_document_coverage
    assert not workflow._fast_verifier._rule_bound_review
    assert not workflow._deep_verifier._rule_bound_review


def test_common_generator_and_verifier_profiles_receive_opt_in_flags() -> None:
    workflow = AdaptiveWorkflow(
        provider=FakeJsonChatProvider(model="fast", responses=()),
        deep_reasoning_provider=FakeJsonChatProvider(model="deep", responses=()),
        retriever=FakeRetriever(()), sources=UnusedSources(),
        server_owned_document_coverage=True, rule_bound_review=True,
    )

    assert workflow._fast_grounded._server_owned_document_coverage
    assert workflow._deep_grounded._server_owned_document_coverage
    assert workflow._fast_verifier._rule_bound_review
    assert workflow._deep_verifier._rule_bound_review


@pytest.mark.parametrize("value", [Route.HYBRID_RAG, Route.HIERARCHICAL_RAG])
def test_backfilled_whole_source_survives_final_context_boundary(value: Route) -> None:
    condition = source("condition", "a" * 60)
    exception = source("exception", "b" * 60)
    beta = source("beta", "c" * 20, "beta")
    original = (condition, exception, beta)
    provider = FakeJsonChatProvider(model="offline-backfill", responses=(
        json.dumps({"nodeIds": ["condition", "exception"]}),
        json.dumps({"nodeIds": ["condition"]}),
        json.dumps({"nodeIds": ["beta"]}),
    ))
    hybrid, hierarchy = FakeRetriever(original), FakeRetriever(original)
    workflow = AdaptiveWorkflow(
        provider=FakeJsonChatProvider(model="router", responses=()),
        retriever=hierarchy, hybrid_retriever=hybrid, sources=UnusedSources(),
        hybrid_context_bytes=200, select_hierarchy_sources=True,
        source_selector=SourceSelector(
            provider, server_owned_selection=True, scan_batch_size=8,
            preserve_fitting_nominations=True, backfill_nominations=True,
        ),
    )

    selection, candidate_ids = asyncio.run(workflow._prepare_evidence(
        RetrievalRequest(question="Which condition applies?", document_ids=("alpha", "beta")),
        route(value), (), force_mode=ReasoningMode.DEEP,
    ))

    assert selection.evidence == (condition, beta, exception)
    assert all(item is original[original.index(item)] for item in selection.evidence)
    assert candidate_ids == tuple(item.node_id for item in original)
    assert selection.candidate_count == 3 and selection.selected_count == 3
    assert selection.missing_document_ids == ()
    assert selection.diagnostics["sourceSelection"]["selectedTextBytes"] == 140
    assert len(provider.calls) == 3
    assert len(hybrid.calls) == (1 if value is Route.HYBRID_RAG else 0)
    assert len(hierarchy.calls) == (1 if value is Route.HIERARCHICAL_RAG else 0)
