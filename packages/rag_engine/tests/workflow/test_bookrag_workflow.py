from __future__ import annotations

import asyncio

from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod, RetrievalRequest
from edu_law_rag.retrieval.sources import CitationMetadata
from edu_law_rag.workflow.contracts import (
    QuestionContext,
    RetrievalStrategy,
    Route,
    RouteDecision,
    RouteReason,
)
from edu_law_rag.workflow.engine import AdaptiveWorkflow
from edu_law_rag.workflow.routing import RoutingAgent


class UnusedSources:
    def resolve(self, node_id: str) -> CitationMetadata:
        raise AssertionError("Context selection must not expand sources behind retrieval")


class PreparedRetriever:
    def __init__(self) -> None:
        self.calls = 0

    async def retrieve(self, request: RetrievalRequest) -> tuple[Evidence, ...]:
        self.calls += 1
        return tuple(
            Evidence(
                node_id=f"node-{index}",
                document_id="vnu_qd_3626_2022",
                text=f"Condition and exception {index}",
                hierarchy_path=(f"Clause {index}",),
                page_start=1,
                page_end=1,
                retrieval_methods=(RetrievalMethod.GRAPH,),
                score=1.0,
            )
            for index in range(20)
        )


def test_new_workflow_keeps_twenty_selected_provisions_and_repair_reuses_them() -> None:
    retriever = PreparedRetriever()
    workflow = AdaptiveWorkflow(
        provider=FakeJsonChatProvider(model="fake", responses=()),
        retriever=retriever,
        sources=UnusedSources(),
    )
    request = RetrievalRequest(question="conditions", document_ids=("vnu_qd_3626_2022",))
    route = RouteDecision(
        route=Route.HIERARCHICAL_RAG, confidence=1.0, reason=RouteReason.MULTI_PROVISION
    )
    selection, candidates = asyncio.run(workflow._prepare_evidence(request, route, ()))
    assert len(selection.evidence) == len(candidates) == 20
    repaired = workflow._repair_evidence(
        request.question, selection.evidence, request.document_ids, (), route.reason
    )
    assert repaired is selection.evidence
    assert retriever.calls == 1


def test_new_routing_never_activates_old_hybrid_on_a_direct_lookup() -> None:
    provider = FakeJsonChatProvider(
        model="fake",
        responses=('{"route":"HYBRID_RAG","confidence":0.9,"reason":"DIRECT_PROVISION"}',),
    )
    route = asyncio.run(
        RoutingAgent(provider).route(
            "Tra cứu quy chế 2022", QuestionContext(document_id="vnu_qd_3626_2022")
        )
    )
    assert route.route is Route.HIERARCHICAL_RAG
    assert route.retrieval_strategy is RetrievalStrategy.HIERARCHICAL_ONLY


def test_low_confidence_routes_to_bookrag_without_running_two_retrievers() -> None:
    provider = FakeJsonChatProvider(model="fake", responses=("{}",))
    route = asyncio.run(RoutingAgent(provider).route("unknown", QuestionContext()))
    assert route.retrieval_strategy is RetrievalStrategy.HIERARCHICAL_ONLY
