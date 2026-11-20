"""T163F F6: a weakly anchored Hierarchical question goes to the Hybrid branch (ADR-0115)."""

from __future__ import annotations

import asyncio
import json
from typing import Any

from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.retrieval.contracts import RetrievalRequest
from edu_law_rag.retrieval.hierarchical_rag.retriever import (
    HierarchicalRAGRetriever,
    PreparedRetrieval,
)
from edu_law_rag.workflow.contracts import QuestionContext, Route
from edu_law_rag.workflow.engine import AdaptiveWorkflow, weak_anchor
from edu_law_rag.workflow.routing import RouterProfile
from test_adaptive_workflow import (
    DRAFT,
    EVIDENCE,
    NO_CLARIFICATION,
    SUPPORTED,
    FakeRetriever,
    FakeSources,
)


class GraphNative(HierarchicalRAGRetriever):
    """A Hierarchical retriever whose diagnostics carry the anchor verdict."""

    def __init__(self, weak: bool) -> None:  # the fake needs no operators
        self.weak, self.relations, self.calls = weak, None, 0

    async def retrieve_prepared(self, request: RetrievalRequest) -> PreparedRetrieval:
        self.calls += 1
        return PreparedRetrieval(evidence=EVIDENCE, candidate_ids=("node-1",), context_bytes=1,
                                 plan_category="SINGLE_HOP",
                                 diagnostics={"bookIndex": {"anchor": {"weak": self.weak}}})


def run(weak: bool, **options: Any) -> tuple[Any, GraphNative, FakeRetriever]:
    hierarchical, hybrid = GraphNative(weak), FakeRetriever(EVIDENCE)
    router = json.dumps({"reasoningType": "R4_CALCULATION", "confidence": 0.9})
    workflow = AdaptiveWorkflow(
        provider=FakeJsonChatProvider(model="f", responses=(NO_CLARIFICATION, router, DRAFT,
                                                            SUPPORTED)),
        retriever=hierarchical, hybrid_retriever=hybrid, sources=FakeSources(),
        router_profile=RouterProfile.V7)
    result = asyncio.run(workflow.run("Tính điểm?", QuestionContext(
        document_id="vnu_qd_3626_2022"), request_id="r", **options))
    return result, hierarchical, hybrid


def test_weak_anchor_hands_the_question_to_hybrid_and_says_why() -> None:
    result, hierarchical, hybrid = run(weak=True)
    trace = result.response.trace
    assert hierarchical.calls == 1 and len(hybrid.calls) == 1
    assert trace.retrieval_escalation_reason == "HIERARCHICAL_WEAK_ANCHOR"
    assert trace.route_decision.route is Route.HYBRID_RAG
    assert trace.initial_route is Route.HIERARCHICAL_RAG


def test_specific_anchors_and_forced_runs_stay_hierarchical() -> None:
    result, _, hybrid = run(weak=False)
    assert hybrid.calls == [] and result.response.trace.retrieval_escalation_reason is None
    forced, _, hybrid = run(weak=True, retrieval_route=Route.HIERARCHICAL_RAG)
    assert hybrid.calls == [] and forced.response.trace.retrieval_escalation_reason is None


def test_only_a_reported_weak_anchor_counts() -> None:
    assert weak_anchor({"bookIndex": {"anchor": {"weak": True}}})
    assert not weak_anchor({"bookIndex": {"anchor": {"weak": False}}})
    assert not weak_anchor({"bookIndex": {}}) and not weak_anchor({})
