"""T150K RULE_CHECK_V1: deterministic threshold checks and the contradiction backstop."""

from __future__ import annotations

import asyncio
from typing import Any

import pytest
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod
from edu_law_rag.retrieval.rule_graph.contracts import Concept, ConceptVocabulary, RuleCard
from edu_law_rag.retrieval.rule_graph.release import RuleGraph
from edu_law_rag.workflow import rule_check as rc
from edu_law_rag.workflow.answer_augmentation import AnswerAugmentation
from edu_law_rag.workflow.contracts import QuestionContext, Route
from edu_law_rag.workflow.engine import AdaptiveWorkflow
from edu_law_rag.workflow.grounded import GroundedDraft, GroundedGenerator
from edu_law_rag.workflow.verification import VerificationResult, VerificationStatus
from test_answer_augmentation import answer
from test_grounded import FakeSources, evidence

DOC = "vnu_qd_5115_2014"
NODE = "node:vnu_qd_5115_2014:attached_regulation:article_41:clause_1:point_c"
PROVENANCE = {"model": "deepseek-flash", "promptSha256": "0" * 64, "responseSha256": "1" * 64,
              "ledgerId": "t:1"}
QUESTION = ("QC 2014: tổng số tín chỉ các học phần điểm F còn tồn đọng của sinh viên đúng bằng "
            "24 tín chỉ. Riêng tiêu chí điểm F tại Điều 41, ngưỡng cảnh báo đã bị vượt chưa?")


def quote(text: str) -> dict[str, Any]:
    return {"nodeId": NODE, "text": text, "start": 0, "end": len(text)}


def card(comparator: str, value: float, unit: str, text: str, quantity: str,
         value_max: float | None = None) -> RuleCard:
    extra = {} if value_max is None else {"valueMax": value_max}
    return RuleCard.model_validate({
        "ruleId": f"rule:t:{comparator}{value}", "provision": {"nodeId": NODE, "documentId": DOC},
        "familyNodeId": NODE, "ruleType": "THRESHOLD", "statement": quote(text),
        "thresholds": [{"quantity": quantity, "comparator": comparator, "value": value,
                        "unit": unit, "quote": quote(text), **extra}],
        "provenance": PROVENANCE})


def graph(*cards: RuleCard) -> RuleGraph:
    vocabulary = ConceptVocabulary(concepts=(
        Concept(concept_id="total_credits", label="tổng số tín chỉ", category="METRIC"),
        Concept(concept_id="cumulative_gpa", label="điểm trung bình chung tích lũy",
                category="METRIC")))
    return RuleGraph("t", vocabulary, {NODE: cards}, {}, {})


F_BACKLOG = card("GT", 24, "CREDIT", "đã quá 24 tín chỉ", "total_credits")
ITEM = Evidence(node_id=NODE, covered_node_ids=(NODE,), document_id=DOC, text="x",
                hierarchy_path=(NODE,), page_start=1, page_end=1,
                retrieval_methods=(RetrievalMethod.DENSE,), score=1.0)


def draft(*claims: str) -> GroundedDraft:
    return GroundedDraft.model_validate({"claims": [
        {"text": c, "references": [{"evidenceId": "E1", "nodeId": NODE}]} for c in claims]})


def test_question_values_keep_units_and_scores_but_not_years_or_article_numbers() -> None:
    values = rc.question_values("Em khóa 2023, Điều 41: đã tích lũy 40 tín chỉ, GPA 2,35, "
                                "nghỉ 3 tuần, 15% khối lượng")
    assert [(v.value, v.family) for v in values] == [
        (40.0, "CREDIT"), (2.35, "SCORE"), (3.0, "WEEK"), (15.0, "PERCENT")]


def test_numbers_restating_the_rule_are_not_facts() -> None:
    """pilot-242 (T150I baseline): "mức tối thiểu 14 tín chỉ" is the rule, not the student."""
    question = ("Em chỉ còn chín tín chỉ. Em có tự động được miễn mức tối thiểu 14 tín chỉ "
                "không? Học phí không quá 5 tháng, nghỉ 2 tuần.")
    assert [v.text for v in rc.question_values(question)] == ["2 tuần"]
    minimum = card("GTE", 14, "CREDIT", "Tối thiểu 14 tín chỉ", "total_credits")
    assert rc.evaluate(question, (ITEM,), graph(minimum)) == []


def test_grade_bands_close_below_the_upper_bound() -> None:
    band = card("RANGE", 0.8, "POINT_4", "từ 0,80 đến dưới 0,85", "cumulative_gpa", 0.85)
    check = rc.evaluate("Điểm trung bình chung tích lũy 0,85.", (ITEM,), graph(band))[0]
    assert check.satisfied is False
    assert "từ 0,8 đến dưới 0,85 thang 4" in check.describe()
    assert rc.holds(0.84, band.thresholds[0])


def test_exactly_the_bound_does_not_exceed_a_strict_threshold() -> None:
    checks = rc.evaluate(QUESTION, (ITEM,), graph(F_BACKLOG))
    assert len(checks) == 1 and checks[0].satisfied is False
    assert "KHÔNG THỎA" in checks[0].describe() and "> 24" in checks[0].describe()


def test_pilot_180_answer_is_reported_and_the_correct_one_is_not() -> None:
    checks = rc.evaluate(QUESTION, (ITEM,), graph(F_BACKLOG))
    wrong = draft("Ngưỡng cảnh báo học vụ đã bị vượt vì tổng số tín chỉ điểm F đúng bằng 24 tín "
                  "chỉ, trong khi quy định là phải quá 24 tín chỉ.")
    assert rc.contradictions(wrong, checks)
    right = draft("Với 24 tín chỉ điểm F, sinh viên chưa vượt ngưỡng 'quá 24 tín chỉ'.")
    assert rc.contradictions(right, checks) == []


def test_minimum_requirements_and_lower_bounds() -> None:
    minimum = card("GTE", 2.0, "POINT_4", "không dưới 2,00", "cumulative_gpa")
    checks = rc.evaluate("Điểm trung bình chung tích lũy của em là 1,90.", (ITEM,), graph(minimum))
    assert checks and checks[0].satisfied is False
    assert rc.contradictions(draft("Em đã đủ điều kiện vì 1,90 so với mức 2,00."), checks)
    assert rc.contradictions(draft("Em chưa đủ điều kiện: 1,90 dưới 2,00."), checks) == []
    dismissal = card("LT", 1.2, "POINT_4", "dưới 1,20", "cumulative_gpa")
    low = rc.evaluate("Điểm trung bình chung tích lũy 1,10.", (ITEM,), graph(dismissal))
    assert low[0].satisfied is True
    assert rc.contradictions(draft("Điểm 1,10 dưới 1,20 nên bị buộc thôi học."), low) == []


def test_profile_and_prompt_block() -> None:
    selected = AnswerAugmentation.for_profile("RULE_CHECK_V1")
    assert selected == AnswerAugmentation(plan_solve=True, rule_check=True)
    provider = FakeJsonChatProvider(model="fake", responses=(answer(True),))
    asyncio.run(GroundedGenerator(provider, FakeSources(), compact_sources=True).generate(
        "Điều kiện là gì?", QuestionContext(), (evidence(),), augmentation=selected,
        rule_checks=["24 tín chỉ so với ngưỡng > 24 tín chỉ → KHÔNG THỎA"]))
    assert "PHÉP SO SÁNH NGƯỠNG" in provider.calls[0][0].content
    assert "ruleChecks" in provider.calls[0][1].content


def test_engine_turns_a_contradiction_into_one_repair_on_hierarchical_rag_only() -> None:
    class NoRetrieval:
        async def retrieve(self, request: Any) -> tuple[Evidence, ...]:
            return ()

    with pytest.raises(ValueError, match="Legal Rule Graph"):
        AdaptiveWorkflow(provider=FakeJsonChatProvider(model="fake", responses=()),
                         retriever=NoRetrieval(), sources=FakeSources(),
                         hierarchical_rag_answer_profile="RULE_CHECK_V1")
    engine = AdaptiveWorkflow(
        provider=FakeJsonChatProvider(model="fake", responses=()),
        retriever=NoRetrieval(),
        sources=FakeSources(),
        hierarchical_rag_answer_profile="RULE_CHECK_V1",
        rule_graph=graph(F_BACKLOG),
    )
    passed = VerificationResult(status=VerificationStatus.PASS, deterministic_pass=True,
                                semantic_pass=True)
    wrong = draft("Đã vượt ngưỡng vì đúng bằng 24 tín chỉ so với quy định quá 24 tín chỉ.")
    flipped = engine._rule_check_result(Route.HIERARCHICAL_RAG, QUESTION, (ITEM,), wrong, passed)
    assert flipped.status is VerificationStatus.FAIL
    assert "RULE_CHECK_CONTRADICTION" in flipped.issues and flipped.review_feedback
    assert engine._rule_check_result(Route.HYBRID_RAG, QUESTION, (ITEM,), wrong, passed) == passed
    options = engine._augmentation_options(Route.HIERARCHICAL_RAG, (ITEM,), QUESTION)
    assert options["rule_checks"] and "KHÔNG THỎA" in options["rule_checks"][0]
