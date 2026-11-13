"""F21.3: V7 + a second tier: a Hybrid answer spanning Articles or calculating moves branch."""

from __future__ import annotations

import asyncio
import json

import pytest
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.workflow.contracts import AnswerResponse, Citation, QuestionContext, Route
from edu_law_rag.workflow.engine import AdaptiveWorkflow
from edu_law_rag.workflow.route_escalation import (
    ESCALATED,
    KEPT_HYBRID,
    RouteEscalationProfile,
    answer_needs_hierarchy,
)
from edu_law_rag.workflow.routing import RouterProfile
from test_adaptive_workflow import EVIDENCE, NO_CLARIFICATION, SUPPORTED, FakeRetriever, FakeSources


def cite(node: str, document: str = "d", evidence: str = "E1") -> Citation:
    return Citation(evidence_id=evidence, node_id=node, document_id=document, document_number="n",
                    hierarchy_path=("p",), canonical_page=1)


def response(answer: str, *citations: Citation) -> AnswerResponse:
    return AnswerResponse(request_id="r", route=Route.HYBRID_RAG, answer=answer,
                          citations=citations or (cite("node:d:reg:article_1"),))


@pytest.mark.parametrize(("citations", "fires"), [
    ((cite("node:d:reg:article_1"),), False),
    ((cite("node:d:reg:article_1:clause_1"), cite("node:d:reg:article_1:clause_2")), False),
    ((cite("node:d:reg:article_1"), cite("node:d:reg:article_2")), True),
    ((cite("node:a:reg:article_1", "a"), cite("node:b:reg:article_1", "b")), True),
])
def test_two_articles_fire_two_clauses_of_one_article_do_not(
        citations: tuple[Citation, ...], fires: bool) -> None:
    assert answer_needs_hierarchy(response("Câu trả lời.", *citations)) is fires


@pytest.mark.parametrize(("answer", "fires"), [
    ("Tổng là 12 + 3 = 15 tín chỉ.", True),
    ("Điểm trung bình 39,1 / 12 = 3,26.", True),
    ("Kết quả = 15 tín chỉ.", True),
    ("Tối thiểu 15 tín chỉ, tối đa 25 tín chỉ.", False),
    ("Khoản 1-2 của Điều 5 quy định như vậy.", False),
])
def test_a_written_calculation_fires_a_plain_number_does_not(answer: str, fires: bool) -> None:
    assert answer_needs_hierarchy(response(answer)) is fires


def draft(text: str = "Điều kiện X.") -> str:
    return json.dumps({"sections": [{"questionId": "Q1", "status": "ANSWERED", "claims": [
        {"text": text, "references": [{"evidenceId": "E1", "nodeId": "node-1"}]}]}]},
        ensure_ascii=False)


ROUTER_HYBRID = json.dumps({"reasoningType": "L1_LOOKUP", "confidence": 0.9})
ROUTER_HIER = json.dumps({"reasoningType": "R3_MULTI_HOP_CHAIN", "confidence": 0.9})
CALCULATES = "Tổng là 12 + 3 = 15 tín chỉ."


def build(responses: tuple[str, ...], *, hierarchy: tuple[object, ...] = EVIDENCE,
          escalation: RouteEscalationProfile = RouteEscalationProfile.ANSWER_EVIDENCE_V1,
          ) -> tuple[AdaptiveWorkflow, FakeRetriever, FakeRetriever, FakeJsonChatProvider]:
    standard, hierarchical = FakeRetriever(EVIDENCE), FakeRetriever(hierarchy)  # type: ignore[arg-type]
    provider = FakeJsonChatProvider(model="fake", responses=responses)
    workflow = AdaptiveWorkflow(provider=provider, hybrid_retriever=standard,
                                retriever=hierarchical, sources=FakeSources(),
                                router_profile=RouterProfile.V7, route_escalation=escalation)
    return workflow, standard, hierarchical, provider


def ask(workflow: AdaptiveWorkflow, **options: object):  # type: ignore[no-untyped-def]
    return asyncio.run(workflow.run("Tính điểm?",
                                    QuestionContext(document_id="vnu_qd_3626_2022"),
                                    request_id="r", **options))  # type: ignore[arg-type]


def test_a_calculating_hybrid_answer_moves_to_hierarchical_without_routing_again() -> None:
    workflow, standard, hierarchical, _ = build((
        NO_CLARIFICATION, ROUTER_HYBRID, draft(CALCULATES), SUPPORTED,
        draft("Theo căn cứ, cần 15 tín chỉ."), SUPPORTED))
    run = ask(workflow)
    assert len(standard.calls) == 1 and len(hierarchical.calls) == 1
    assert run.response.route is Route.HIERARCHICAL_RAG
    assert run.response.answer.startswith("Theo căn cứ")
    trace = run.response.trace
    assert trace.initial_route is Route.HYBRID_RAG  # V7's choice stays reported
    assert trace.retrieval_escalation_reason == ESCALATED
    assert trace.route_decision.reasoning_type.value == "L1_LOOKUP"


def test_a_plain_hybrid_answer_stays() -> None:
    workflow, standard, hierarchical, _ = build((
        NO_CLARIFICATION, ROUTER_HYBRID, draft(), SUPPORTED))
    run = ask(workflow)
    assert run.response.route is Route.HYBRID_RAG
    assert run.response.trace.retrieval_escalation_reason is None
    assert len(standard.calls) == 1 and hierarchical.calls == []


def test_off_is_the_old_behaviour() -> None:
    workflow, _, hierarchical, _ = build(
        (NO_CLARIFICATION, ROUTER_HYBRID, draft(CALCULATES), SUPPORTED),
        escalation=RouteEscalationProfile.OFF)
    run = ask(workflow)
    assert run.response.route is Route.HYBRID_RAG
    assert run.response.trace.retrieval_escalation_reason is None
    assert hierarchical.calls == []


def test_the_default_is_off() -> None:
    standard, hierarchical = FakeRetriever(EVIDENCE), FakeRetriever(EVIDENCE)
    workflow = AdaptiveWorkflow(
        provider=FakeJsonChatProvider(model="f", responses=(
            NO_CLARIFICATION, ROUTER_HYBRID, draft(CALCULATES), SUPPORTED)),
        hybrid_retriever=standard, retriever=hierarchical, sources=FakeSources(),
        router_profile=RouterProfile.V7)
    assert ask(workflow).response.route is Route.HYBRID_RAG


def test_when_hierarchical_gives_no_answer_the_hybrid_answer_is_kept_with_its_context() -> None:
    workflow, _, hierarchical, _ = build(
        (NO_CLARIFICATION, ROUTER_HYBRID, draft(CALCULATES), SUPPORTED), hierarchy=())
    run = ask(workflow)
    assert len(hierarchical.calls) == 1
    assert run.response.route is Route.HYBRID_RAG
    assert run.response.answer.startswith(CALCULATES)
    assert run.response.trace.retrieval_escalation_reason == KEPT_HYBRID
    assert all(item.node_id == "node-1" for shot in run.context_snapshots
               for item in shot.evidence)


def test_a_hierarchical_first_choice_is_never_answered_twice() -> None:
    workflow, standard, hierarchical, _ = build((
        NO_CLARIFICATION, ROUTER_HIER, draft(CALCULATES), SUPPORTED))
    run = ask(workflow)
    assert run.response.route is Route.HIERARCHICAL_RAG
    assert standard.calls == [] and len(hierarchical.calls) == 1
    assert run.response.trace.retrieval_escalation_reason is None


def test_a_forced_branch_is_measured_as_forced() -> None:
    workflow, _, hierarchical, _ = build(
        (NO_CLARIFICATION, ROUTER_HYBRID, draft(CALCULATES), SUPPORTED))
    run = ask(workflow, retrieval_route=Route.HYBRID_RAG)
    assert run.response.route is Route.HYBRID_RAG
    assert hierarchical.calls == []
