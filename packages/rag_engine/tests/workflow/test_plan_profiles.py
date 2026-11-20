"""ADR-0111 E4: router decides where/whether, the HierarchicalRAG planner decides how (VER-005)."""

from __future__ import annotations

import asyncio
import json
from typing import Any

import pytest
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.retrieval.contracts import Evidence, PlannerHint, RetrievalMethod, RetrievalRequest
from edu_law_rag.retrieval.hierarchical_rag.planner import QueryPlanner, RetrievalPlan
from edu_law_rag.retrieval.hierarchical_rag.retriever import HierarchicalRAGRetriever
from edu_law_rag.workflow.contracts import QuestionContext, RouteReason
from edu_law_rag.workflow.engine import AdaptiveWorkflow
from edu_law_rag.workflow.plan_axes import PlanProfile
from edu_law_rag.workflow.routing import RouterProfile, RoutingAgent
from edu_law_rag.workflow.version_plan import VersionMode

ROUTE = {"route": "HIERARCHICAL_RAG", "confidence": 0.9, "reason": "MULTI_PROVISION"}


def _plan_json(subqueries: list[str], entities: list[str] | None = None) -> str:
    return json.dumps({"subqueries": subqueries, "entities": entities or []}, ensure_ascii=False)


# --- planner --------------------------------------------------------------------------------

def test_decompose_keeps_the_given_category_and_omits_it_from_the_prompt() -> None:
    provider = FakeJsonChatProvider(model="t", responses=[_plan_json(["a", "b"], ["học phí"])])
    plan = asyncio.run(QueryPlanner(provider).decompose("Câu hỏi?", "MULTI_HOP"))
    assert plan == RetrievalPlan(category="MULTI_HOP", subqueries=["a", "b"], entities=["học phí"])
    system = provider.calls[0][0].content
    assert "category" not in system and "router" in system


def test_decompose_rejects_a_planner_that_classifies_anyway() -> None:
    classified = json.dumps({"category": "SINGLE_HOP", "subqueries": ["a"], "entities": []})
    provider = FakeJsonChatProvider(model="t", responses=[classified, classified])
    with pytest.raises(Exception, match="decomposition"):
        asyncio.run(QueryPlanner(provider).decompose("Câu hỏi?", "MULTI_HOP"))


# --- retriever --------------------------------------------------------------------------------

class Planned(HierarchicalRAGRetriever):
    """``retrieve_prepared`` after planning is not under test; only ``_plan``."""

    def __init__(self, planner: Any) -> None:
        self.planner = planner


def _request(hint: PlannerHint | None) -> RetrievalRequest:
    return RetrievalRequest(question="Theo quy chế 2014, học phí?", planner_hint=hint)


def test_retriever_uses_given_subqueries_without_a_call() -> None:
    provider = FakeJsonChatProvider(model="t", responses=[])
    retriever = Planned(QueryPlanner(provider))
    hint = PlannerHint(category="SINGLE_HOP", subqueries=("q",), entities=("e",))
    plan = asyncio.run(retriever._plan(_request(hint)))
    assert plan == RetrievalPlan(category="SINGLE_HOP", subqueries=["q"], entities=["e"])
    assert not provider.calls


def test_retriever_decomposes_with_the_hint_category_or_plans_without_hint() -> None:
    provider = FakeJsonChatProvider(model="t", responses=[
        _plan_json(["x"]),
        json.dumps({"category": "SINGLE_HOP", "subqueries": ["y"], "entities": []})])
    retriever = Planned(QueryPlanner(provider))
    hinted = asyncio.run(retriever._plan(_request(PlannerHint(category="GLOBAL_AGGREGATION"))))
    assert hinted.category == "GLOBAL_AGGREGATION" and hinted.subqueries == ["x"]
    plain = asyncio.run(retriever._plan(_request(None)))
    assert plain.category == "SINGLE_HOP" and plain.subqueries == ["y"]


def test_hints_need_the_default_planner() -> None:
    class Other(QueryPlanner):
        pass

    retriever = Planned(Other(FakeJsonChatProvider(model="t", responses=[])))
    with pytest.raises(ValueError, match="default HierarchicalRAG query planner"):
        asyncio.run(retriever._plan(_request(PlannerHint(category="SINGLE_HOP"))))


# --- router -------------------------------------------------------------------------------------

def _router(*responses: str) -> tuple[RoutingAgent, FakeJsonChatProvider]:
    provider = FakeJsonChatProvider(model="t", responses=list(responses))
    return RoutingAgent(provider, profile=RouterProfile.V4), provider


def test_unified_router_returns_route_and_plan() -> None:
    router, provider = _router(json.dumps({**ROUTE, "subqueries": ["a"], "entities": ["b"]}))
    decision, plan = asyncio.run(router.route_with_plan("Câu hỏi?", QuestionContext()))
    assert decision.reason is RouteReason.MULTI_PROVISION
    assert plan == {"subqueries": ["a"], "entities": ["b"]}
    assert "KẾ HOẠCH TRUY XUẤT" in provider.calls[0][0].content


def test_unified_router_drops_an_invalid_plan_but_keeps_the_route() -> None:
    router, _ = _router(json.dumps({**ROUTE, "subqueries": [], "entities": []}))
    decision, plan = asyncio.run(router.route_with_plan("Câu hỏi?", QuestionContext()))
    assert decision.route.value == "HIERARCHICAL_RAG" and decision.fallback_cause is None
    assert plan is None


def test_plain_route_prompt_is_unchanged_by_the_unified_option() -> None:
    plain, plain_provider = _router(json.dumps(ROUTE))
    asyncio.run(plain.route("Câu hỏi?", QuestionContext()))
    unified, unified_provider = _router(json.dumps({**ROUTE, "subqueries": ["a"],
                                                    "entities": []}))
    asyncio.run(unified.route_with_plan("Câu hỏi?", QuestionContext()))
    plain_system = plain_provider.calls[0][0].content
    assert "KẾ HOẠCH TRUY XUẤT" not in plain_system
    assert unified_provider.calls[0][0].content.startswith(plain_system)


# --- engine -----------------------------------------------------------------------------------

class Recording:
    def __init__(self) -> None:
        self.requests: list[RetrievalRequest] = []

    async def retrieve(self, request: RetrievalRequest) -> tuple[Evidence, ...]:
        self.requests.append(request)
        return (Evidence(node_id="n", document_id="vnu_qd_5115_2014", text="Căn cứ.",
                         hierarchy_path=("Điều 1",), page_start=1, page_end=1, score=1,
                         retrieval_methods=(RetrievalMethod.DENSE,)),)


class Sources:
    def resolve(self, node_id: str) -> None:
        raise AssertionError("unused")


def _hint(profile: PlanProfile, route: dict[str, Any], question: str) -> PlannerHint | None:
    retriever = Recording()
    workflow = AdaptiveWorkflow(provider=FakeJsonChatProvider(model="t", responses=[
        json.dumps(route, ensure_ascii=False)]), retriever=retriever, hybrid_retriever=retriever,
        sources=Sources(), router_profile=RouterProfile.V4, plan_profile=profile)
    asyncio.run(workflow.retrieve(question, QuestionContext(), request_id="r",
                                  router_only=True))
    return retriever.requests[0].planner_hint


def test_planner_profile_sends_no_hint() -> None:
    assert _hint(PlanProfile.PLANNER_V1, ROUTE, "Theo quy chế 2014, học phí?") is None


def test_derived_profile_skips_the_planner_for_a_direct_lookup() -> None:
    direct = {**ROUTE, "reason": "DIRECT_PROVISION"}
    hint = _hint(PlanProfile.DERIVED_V1, direct, "Theo quy chế 2014, học phí?")
    assert hint == PlannerHint(category="SINGLE_HOP", subqueries=("Theo quy chế 2014, học phí?",))


def test_derived_profile_asks_for_decomposition_with_the_derived_category() -> None:
    hint = _hint(PlanProfile.DERIVED_V1, ROUTE, "Theo quy chế 2014, học phí?")
    assert hint == PlannerHint(category="MULTI_HOP")
    compare = _hint(PlanProfile.DERIVED_V1, {**ROUTE, "reason": "DIRECT_PROVISION"},
                    "So sánh học phí quy chế 2014 và 2022.")
    assert compare == PlannerHint(category="MULTI_HOP")


def test_unified_profile_carries_the_router_plan() -> None:
    hint = _hint(PlanProfile.UNIFIED_V1, {**ROUTE, "subqueries": ["a"], "entities": ["b"]},
                 "Theo quy chế 2014, học phí?")
    assert hint == PlannerHint(category="MULTI_HOP", subqueries=("a",), entities=("b",))


def test_forced_branch_runs_get_no_hint() -> None:
    retriever = Recording()
    workflow = AdaptiveWorkflow(provider=FakeJsonChatProvider(model="t", responses=[]),
                                retriever=retriever, sources=Sources(),
                                plan_profile=PlanProfile.DERIVED_V1)
    asyncio.run(workflow.retrieve("Theo quy chế 2014, học phí?", QuestionContext(),
                                  request_id="r", hierarchical_rag_only=True))
    assert retriever.requests[0].planner_hint is None


def test_version_mode_import_is_consistent() -> None:
    assert VersionMode.COMPARE.value == "COMPARE"
