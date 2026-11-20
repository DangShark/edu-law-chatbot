"""F21.2 router V9: one LLM call reads the question and the Hybrid retrieval, then the code derives
the branch from the reasoning type, the Articles it needs and whether it must calculate."""

from __future__ import annotations

import asyncio
import json

import pytest
from edu_law_rag.providers.output_schema import current_output_schema
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod
from edu_law_rag.workflow.contracts import QuestionContext, ReasoningType, Route, RouteDecision
from edu_law_rag.workflow.router_evidence import RouterArticle, article_digest
from edu_law_rag.workflow.routing import TAXONOMY_PROFILES, RouterProfile, RoutingAgent


def unit(node: str, text: str, score: float, document: str = "vnu_qd_3626_2022") -> Evidence:
    return Evidence(node_id=node, document_id=document, text=text,
                    hierarchy_path=("3626/QĐ-ĐHQGHN", "Chương II", node.split(":")[-1]),
                    page_start=1, page_end=1, retrieval_methods=(RetrievalMethod.DENSE,),
                    score=score)


ARTICLES = (RouterArticle(id="A1", document_id="d", location="Điều 1", text="Một"),
            RouterArticle(id="A2", document_id="d", location="Điều 2", text="Hai"))


def payload(kind: str, needed: tuple[str, ...] = (), calculation: bool = False,
            confidence: float = 0.9) -> str:
    return json.dumps({"neededArticles": list(needed), "needsCalculation": calculation,
                       "reasoningType": kind, "confidence": confidence})


def route(content: str, articles: tuple[RouterArticle, ...] = ARTICLES) -> RouteDecision:
    agent = RoutingAgent(FakeJsonChatProvider(model="router", responses=(content,)),
                         profile=RouterProfile.V9)
    return asyncio.run(agent.route("Học phí là bao nhiêu?", QuestionContext(), evidence=articles))


def test_the_digest_groups_units_by_article_best_score_first() -> None:
    digest = article_digest((
        unit("node:d:attached_regulation:article_2:clause_1", "hai một", 0.1),
        unit("node:d:attached_regulation:article_5:clause_1", "năm một", 0.3),
        unit("node:d:attached_regulation:article_2:clause_2", "hai hai", 0.2),
    ))
    assert [a.id for a in digest] == ["A1", "A2"]
    assert "năm một" in digest[0].text
    assert digest[1].text == "hai hai\nhai một"


def test_the_same_article_number_in_two_regulations_stays_apart() -> None:
    digest = article_digest((unit("node:a:attached_regulation:article_2", "x", 0.2, "a"),
                             unit("node:b:attached_regulation:article_2", "y", 0.1, "b")))
    assert [a.document_id for a in digest] == ["a", "b"]


def test_the_digest_respects_both_byte_budgets_without_splitting_a_character() -> None:
    evidence = tuple(unit(f"node:d:attached_regulation:article_{i}", "điều " * 400, 1.0 / (i + 1))
                     for i in range(30))
    digest = article_digest(evidence, total_bytes=3000, article_bytes=1000)
    assert 1 <= len(digest) <= 3
    assert all(len(a.text.encode("utf-8")) <= 1000 for a in digest)
    assert sum(len(a.text.encode("utf-8")) for a in digest) <= 3000
    assert all(not a.text.endswith("�") for a in digest)


def test_the_digest_of_nothing_is_empty_and_invalid_budgets_are_rejected() -> None:
    assert article_digest(()) == ()
    with pytest.raises(ValueError, match="positive"):
        article_digest((), article_bytes=0)


@pytest.mark.parametrize(("content", "branch"), [
    (payload("L1_LOOKUP", ("A1",)), Route.HYBRID_RAG),
    (payload("L2_LIGHT_REASONING", ()), Route.HYBRID_RAG),
    (payload("L1_LOOKUP", ("A1", "A2")), Route.HIERARCHICAL_RAG),
    (payload("L2_LIGHT_REASONING", ("A1",), calculation=True), Route.HIERARCHICAL_RAG),
    (payload("R3_MULTI_HOP_CHAIN", ("A1",)), Route.HIERARCHICAL_RAG),
    (payload("OUT_OF_SCOPE", ("A1", "A2"), calculation=True), Route.GENERAL_LLM),
])
def test_the_code_derives_the_branch(content: str, branch: Route) -> None:
    assert route(content).route is branch


def test_the_decision_keeps_what_it_was_derived_from() -> None:
    decision = route(payload("L1_LOOKUP", ("A1", "A2", "A1"), calculation=True))
    assert decision.reasoning_type is ReasoningType.L1_LOOKUP
    assert decision.needed_article_count == 2  # a repeated id counts once
    assert decision.needs_calculation is True


@pytest.mark.parametrize("content", [
    payload("L1_LOOKUP", ("A9",)),  # not an Article the router was shown
    json.dumps({"reasoningType": "L1_LOOKUP", "confidence": 0.9}),
    json.dumps({"neededArticles": "A1", "needsCalculation": False, "reasoningType": "L1_LOOKUP",
                "confidence": 0.9}),
    json.dumps({"neededArticles": [], "needsCalculation": "no", "reasoningType": "L1_LOOKUP",
                "confidence": 0.9}),
    payload("R9"),
])
def test_an_invalid_decision_falls_back_to_hybrid(content: str) -> None:
    decision = route(content)
    assert decision.route is Route.HYBRID_RAG
    assert decision.fallback_cause == "INVALID_SCHEMA"
    assert decision.reasoning_type is None


def test_low_confidence_and_broken_json_fall_back_to_hybrid() -> None:
    assert route(payload("R3_MULTI_HOP_CHAIN", confidence=0.3)).fallback_cause == "LOW_CONFIDENCE"
    assert route(payload("R3_MULTI_HOP_CHAIN", confidence=0.3)).route is Route.HYBRID_RAG
    assert route("not json").fallback_cause == "INVALID_JSON"


def test_the_router_is_shown_the_articles_and_can_only_name_them() -> None:
    seen: list[object] = []

    class Recording(FakeJsonChatProvider):
        async def complete_json(self, messages):  # type: ignore[no-untyped-def]
            seen.extend((messages, current_output_schema()))
            return await super().complete_json(messages)

    agent = RoutingAgent(Recording(model="r", responses=(payload("L1_LOOKUP"),)),
                         profile=RouterProfile.V9)
    asyncio.run(agent.route("Hỏi?", QuestionContext(), evidence=ARTICLES))
    messages, schema = seen
    body = json.loads(messages[-1].content)  # type: ignore[index]
    assert [a["id"] for a in body["retrievedArticles"]] == ["A1", "A2"]
    assert body["retrievedArticles"][0]["text"] == "Một"
    properties = schema["properties"]  # type: ignore[index]
    assert properties["neededArticles"]["items"]["enum"] == ["A1", "A2"]
    assert list(properties) == ["neededArticles", "needsCalculation", "reasoningType",
                                "confidence"]


def test_with_nothing_retrieved_the_router_can_name_no_article() -> None:
    seen: list[object] = []

    class Recording(FakeJsonChatProvider):
        async def complete_json(self, messages):  # type: ignore[no-untyped-def]
            seen.append(current_output_schema())
            return await super().complete_json(messages)

    agent = RoutingAgent(Recording(model="r", responses=(payload("L1_LOOKUP"),)),
                         profile=RouterProfile.V9)
    decision = asyncio.run(agent.route("Hỏi?", QuestionContext()))
    assert decision.route is Route.HYBRID_RAG
    assert seen[0]["properties"]["neededArticles"]["maxItems"] == 0  # type: ignore[index]


def test_other_profiles_send_the_same_request_as_before() -> None:
    seen: list[object] = []

    class Recording(FakeJsonChatProvider):
        async def complete_json(self, messages):  # type: ignore[no-untyped-def]
            seen.append(messages)
            return await super().complete_json(messages)

    agent = RoutingAgent(
        Recording(model="r", responses=(json.dumps(
            {"reasoningType": "L1_LOOKUP", "confidence": 0.9}),)),
        profile=RouterProfile.V7)
    assert not agent.reads_evidence
    decision = asyncio.run(agent.route("Hỏi?", QuestionContext(), evidence=ARTICLES))
    assert set(json.loads(seen[0][-1].content)) == {  # type: ignore[index]
        "question", "context", "documentScope"}
    dumped = decision.model_dump(by_alias=True)
    assert "neededArticleCount" not in dumped and "needsCalculation" not in dumped


def test_v9_is_a_taxonomy_router_and_keeps_the_scope_guard() -> None:
    assert RouterProfile.V9 in TAXONOMY_PROFILES
    agent = RoutingAgent(FakeJsonChatProvider(model="r", responses=(payload("OUT_OF_SCOPE"),)),
                         profile=RouterProfile.V9)
    decision = asyncio.run(agent.route("Điều kiện tốt nghiệp theo quy chế 2022 là gì?",
                                       QuestionContext(), evidence=ARTICLES))
    assert decision.fallback_cause == "ROUTE_REASON_CONFLICT"
    assert decision.route is Route.HYBRID_RAG


def _workflow(*responses: str) -> tuple[object, object, object]:
    from edu_law_rag.workflow.engine import AdaptiveWorkflow
    from test_adaptive_workflow import EVIDENCE, FakeRetriever, FakeSources

    standard, hierarchical = FakeRetriever(EVIDENCE), FakeRetriever(EVIDENCE)
    workflow = AdaptiveWorkflow(
        provider=FakeJsonChatProvider(model="fake", responses=responses),
        hybrid_retriever=standard, retriever=hierarchical, sources=FakeSources(),
        router_profile=RouterProfile.V9)
    return workflow, standard, hierarchical


def test_the_engine_retrieves_with_hybrid_before_routing_and_then_answers_on_the_chosen_branch(
) -> None:
    from test_adaptive_workflow import DRAFT, NO_CLARIFICATION, SUPPORTED

    workflow, standard, hierarchical = _workflow(
        NO_CLARIFICATION, payload("R4_CALCULATION"), DRAFT, SUPPORTED)
    asyncio.run(workflow.answer(  # type: ignore[attr-defined]
        "Tính điểm?", QuestionContext(document_id="vnu_qd_3626_2022"), request_id="r"))
    assert len(standard.calls) == 1  # type: ignore[attr-defined]
    assert hierarchical.calls[0].reasoning_type == "R4_CALCULATION"  # type: ignore[attr-defined]


def test_a_forced_branch_skips_the_digest_retrieval_of_the_router_only_when_no_router_runs(
) -> None:
    from test_adaptive_workflow import DRAFT, SUPPORTED

    workflow, standard, hierarchical = _workflow(DRAFT, SUPPORTED)
    asyncio.run(workflow.retrieve(  # type: ignore[attr-defined]
        "Tính điểm?", QuestionContext(document_id="vnu_qd_3626_2022"), request_id="r",
        hierarchical_rag_only=True))
    assert standard.calls == []  # type: ignore[attr-defined]
    assert len(hierarchical.calls) == 1  # type: ignore[attr-defined]


def test_route_decision_is_the_evaluation_boundary_of_the_same_router() -> None:
    workflow, standard, hierarchical = _workflow(payload("R1_CROSS_DOCUMENT"))
    decision = asyncio.run(workflow.route_decision(  # type: ignore[attr-defined]
        "So sánh?", QuestionContext()))
    assert decision.route is Route.HIERARCHICAL_RAG
    assert len(standard.calls) == 1  # type: ignore[attr-defined]
    assert hierarchical.calls == []  # type: ignore[attr-defined]


def test_v9_needs_the_hybrid_retriever() -> None:
    from edu_law_rag.workflow.engine import AdaptiveWorkflow
    from test_adaptive_workflow import EVIDENCE, FakeRetriever, FakeSources

    with pytest.raises(ValueError, match="Hybrid retriever"):
        AdaptiveWorkflow(provider=FakeJsonChatProvider(model="f", responses=()),
                         retriever=FakeRetriever(EVIDENCE), sources=FakeSources(),
                         router_profile=RouterProfile.V9)
