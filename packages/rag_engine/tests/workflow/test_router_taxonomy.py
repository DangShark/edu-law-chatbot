"""T163C4 router V7: classify the benchmark v2 reasoning type, derive the route (ADR-0114)."""

from __future__ import annotations

import asyncio
import json

import pytest
from edu_law_rag.providers.output_schema import current_output_schema
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.workflow.contracts import QuestionContext, ReasoningType, Route, RouteReason
from edu_law_rag.workflow.routing import TAXONOMY_ROUTES, RouterProfile, RoutingAgent


def decide(*responses: str) -> list[object]:
    schemas: list[object] = []

    class Recording(FakeJsonChatProvider):
        async def complete_json(self, messages):  # type: ignore[no-untyped-def]
            schemas.append(current_output_schema())
            return await super().complete_json(messages)

    agent = RoutingAgent(Recording(model="router", responses=responses), profile=RouterProfile.V7)
    return [asyncio.run(agent.route("Học phí là bao nhiêu?", QuestionContext()))
            for _ in responses] + schemas


def answer(kind: str, confidence: float = 0.9) -> str:
    return json.dumps({"reasoningType": kind, "confidence": confidence})


@pytest.mark.parametrize(("kind", "route"), [
    ("L1_LOOKUP", Route.HYBRID_RAG), ("L2_LIGHT_REASONING", Route.HYBRID_RAG),
    ("R1_CROSS_DOCUMENT", Route.HIERARCHICAL_RAG), ("R3_MULTI_HOP_CHAIN", Route.HIERARCHICAL_RAG),
    ("R4_CALCULATION", Route.HIERARCHICAL_RAG), ("R5_STRUCTURE_AGGREGATE", Route.HIERARCHICAL_RAG),
    ("OUT_OF_SCOPE", Route.GENERAL_LLM),
])
def test_route_is_derived_from_the_reasoning_type(kind: str, route: Route) -> None:
    decision, schema = decide(answer(kind))
    assert decision.route is route  # type: ignore[attr-defined]
    assert decision.reasoning_type is ReasoningType(kind)  # type: ignore[attr-defined]
    assert decision.reason is TAXONOMY_ROUTES[ReasoningType(kind)][1]  # type: ignore[attr-defined]
    assert schema["required"] == ["reasoningType", "confidence"]  # type: ignore[index]


def test_every_reasoning_type_has_one_route_and_out_of_scope_alone_is_general() -> None:
    assert set(TAXONOMY_ROUTES) == set(ReasoningType)
    general = {k for k, (route, _) in TAXONOMY_ROUTES.items() if route is Route.GENERAL_LLM}
    assert general == {ReasoningType.OUT_OF_SCOPE}
    assert TAXONOMY_ROUTES[ReasoningType.OUT_OF_SCOPE][1] is RouteReason.OUTSIDE_DOMAIN


@pytest.mark.parametrize(("content", "cause"), [
    ("not json", "INVALID_JSON"),
    (json.dumps({"reasoningType": "R9", "confidence": 0.9}), "INVALID_SCHEMA"),
    (json.dumps({"route": "HYBRID_RAG", "confidence": 0.9, "reason": "DIRECT_PROVISION"}),
     "INVALID_SCHEMA"),
    (answer("R2_REFERENCE_EXCEPTION", 0.3), "LOW_CONFIDENCE"),
])
def test_invalid_or_unsure_classifications_fall_back_to_hybrid(content: str, cause: str) -> None:
    decision = decide(content)[0]
    assert decision.route is Route.HYBRID_RAG  # type: ignore[attr-defined]
    assert decision.fallback_cause == cause  # type: ignore[attr-defined]
    assert decision.reasoning_type is None  # type: ignore[attr-defined]


def test_a_regulation_lookup_cannot_be_sent_out_of_scope() -> None:
    agent = RoutingAgent(FakeJsonChatProvider(model="r", responses=(answer("OUT_OF_SCOPE"),)),
                         profile=RouterProfile.V7)
    decision = asyncio.run(agent.route("Điều kiện tốt nghiệp theo quy chế 2022 là gì?",
                                       QuestionContext()))
    assert decision.fallback_cause == "ROUTE_REASON_CONFLICT"


def test_reasoning_type_is_serialized_only_when_a_v7_router_assigned_it() -> None:
    from edu_law_rag.workflow.contracts import RouteDecision

    plain = RouteDecision(route=Route.HYBRID_RAG, confidence=0.9,
                          reason=RouteReason.DIRECT_PROVISION)
    assert "reasoningType" not in plain.model_dump(by_alias=True)
    assert "reasoningType" not in json.loads(plain.model_dump_json(by_alias=True))
    typed = plain.model_copy(update={"reasoning_type": ReasoningType.L1_LOOKUP})
    assert typed.model_dump(by_alias=True, mode="json")["reasoningType"] == "L1_LOOKUP"
    assert RouteDecision.model_validate_json(typed.model_dump_json(by_alias=True)) == typed
    assert "properties" in RouteDecision.model_json_schema(by_alias=True)


def test_the_engine_hands_the_v7_reasoning_type_to_the_retrieval_request() -> None:
    from edu_law_rag.workflow.engine import AdaptiveWorkflow
    from test_adaptive_workflow import (
        DRAFT,
        EVIDENCE,
        NO_CLARIFICATION,
        SUPPORTED,
        FakeRetriever,
        FakeSources,
    )

    standard, hierarchical = FakeRetriever(EVIDENCE), FakeRetriever(EVIDENCE)
    provider = FakeJsonChatProvider(model="fake", responses=(
        NO_CLARIFICATION, answer("R4_CALCULATION"), DRAFT, SUPPORTED))
    workflow = AdaptiveWorkflow(provider=provider, hybrid_retriever=standard,
                                retriever=hierarchical, sources=FakeSources(),
                                router_profile=RouterProfile.V7)
    asyncio.run(workflow.answer("Tính điểm?", QuestionContext(document_id="vnu_qd_3626_2022"),
                                request_id="r"))
    assert standard.calls == []
    assert hierarchical.calls[0].reasoning_type == "R4_CALCULATION"


# T164 Q3 (ADR-0116): router V8 decides the branch first.


def decide_v8(*responses: str) -> list[object]:
    schemas: list[object] = []

    class Recording(FakeJsonChatProvider):
        async def complete_json(self, messages):  # type: ignore[no-untyped-def]
            schemas.append(current_output_schema())
            return await super().complete_json(messages)

    agent = RoutingAgent(Recording(model="router", responses=responses), profile=RouterProfile.V8)
    return [asyncio.run(agent.route("Học phí là bao nhiêu?", QuestionContext()))
            for _ in responses] + schemas


def v8(needs: bool, kind: str, confidence: float = 0.9) -> str:
    return json.dumps({"needsHierarchy": needs, "reasoningType": kind, "confidence": confidence})


@pytest.mark.parametrize(("needs", "kind", "route"), [
    (False, "L1_LOOKUP", Route.HYBRID_RAG), (True, "L2_LIGHT_REASONING", Route.HIERARCHICAL_RAG),
    (False, "R4_CALCULATION", Route.HIERARCHICAL_RAG), (True, "OUT_OF_SCOPE", Route.GENERAL_LLM),
])
def test_v8_sends_a_question_that_needs_a_second_provision_to_hierarchy(
        needs: bool, kind: str, route: Route) -> None:
    decision, schema = decide_v8(v8(needs, kind))
    assert decision.route is route  # type: ignore[attr-defined]
    assert decision.reasoning_type is ReasoningType(kind)  # type: ignore[attr-defined]
    assert schema["required"] == [  # type: ignore[index]
        "needsHierarchy", "reasoningType", "confidence"]


def test_v8_without_the_branch_decision_falls_back_to_hybrid() -> None:
    decision, _ = decide_v8(answer("R3_MULTI_HOP_CHAIN"))
    assert decision.route is Route.HYBRID_RAG  # type: ignore[attr-defined]
    assert decision.fallback_cause == "INVALID_SCHEMA"  # type: ignore[attr-defined]


# T164 Q3 (user 26/10): the L2 policy, measured against plain V7 in the final run.


@pytest.mark.parametrize(("l2_route", "route"), [
    (Route.HYBRID_RAG, Route.HYBRID_RAG), (Route.HIERARCHICAL_RAG, Route.HIERARCHICAL_RAG)])
def test_l2_route_moves_only_light_reasoning(l2_route: Route, route: Route) -> None:
    def routed(kind: str) -> object:
        agent = RoutingAgent(FakeJsonChatProvider(model="router", responses=(answer(kind),)),
                             profile=RouterProfile.V7, l2_route=l2_route)
        return asyncio.run(agent.route("Học phí là bao nhiêu?", QuestionContext()))

    l2 = routed("L2_LIGHT_REASONING")
    assert l2.route is route  # type: ignore[attr-defined]
    assert l2.reasoning_type is ReasoningType.L2_LIGHT_REASONING  # type: ignore[attr-defined]
    assert routed("L1_LOOKUP").route is Route.HYBRID_RAG  # type: ignore[attr-defined]
    assert routed("OUT_OF_SCOPE").route is Route.GENERAL_LLM  # type: ignore[attr-defined]


def test_the_l2_route_needs_a_taxonomy_router() -> None:
    with pytest.raises(ValueError, match="taxonomy"):
        RoutingAgent(FakeJsonChatProvider(model="router", responses=()),
                     profile=RouterProfile.V4, l2_route=Route.HIERARCHICAL_RAG)
