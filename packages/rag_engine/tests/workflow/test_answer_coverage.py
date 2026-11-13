"""T164-R P1/P2: deterministic answer coverage (question parts, structure-scan Articles)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from edu_law_rag.providers.chat import ProviderSettingsError
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod
from edu_law_rag.workflow.answer_coverage import (
    SCAN_ISSUE,
    coordinated_parts,
    missing_scan_articles,
    scan_articles,
)
from edu_law_rag.workflow.contracts import Route
from edu_law_rag.workflow.engine import AdaptiveWorkflow
from edu_law_rag.workflow.grounded import ClaimReference, GroundedClaim, GroundedDraft
from edu_law_rag.workflow.question_scope import extract_question_facets
from edu_law_rag.workflow.runtime import build_workflow_runtime
from edu_law_rag.workflow.verification import VerificationResult, VerificationStatus
from test_grounded import FakeSources

DOC = "vnu_qd_3079_2010"
CHAPTER = f"node:{DOC}:attached_regulation:chapter_x"


def unit(article: int, chapter: str = "Chương X", document: str = DOC) -> Evidence:
    return Evidence(
        node_id=f"node:{document}:attached_regulation:article_{article}:clause_1",
        document_id=document, text=f"Điều {article}. Nội dung.",
        hierarchy_path=("3079/QĐ-ĐHQGHN", "Quy chế đính kèm", chapter, f"Điều {article}"),
        page_start=1, page_end=1, retrieval_methods=(RetrievalMethod.DENSE,), score=0.5)


def draft(text: str) -> GroundedDraft:
    claim = GroundedClaim(text=text, references=(ClaimReference(
        evidence_id="E1", node_id=f"node:{DOC}:attached_regulation:article_54:clause_1"),))
    return GroundedDraft(answer=text, claims=(claim,))


def test_two_asks_joined_by_va_become_two_answer_parts() -> None:
    question = ("Em khóa 2021 đã được công nhận 10 tín chỉ tiếng Anh. Số tín chỉ này có được "
                "tính vào khối lượng tích lũy không, và điểm tiếng Anh có được tính vào điểm "
                "trung bình không?")

    assert extract_question_facets(question) == ()  # retrieval keeps one query
    assert coordinated_parts(question) == (
        "Số tín chỉ này có được tính vào khối lượng tích lũy không",
        "điểm tiếng Anh có được tính vào điểm trung bình không?",
    )


@pytest.mark.parametrize("question", (
    "Điều kiện học vượt và điều kiện học lại là gì?",  # one ask about two things
    "Bạn bị điểm 0 cho bài thi hay tự động điểm F cho cả học phần?",  # alternatives
    "Em không đăng ký học và không rút học phần thì bị xử lý thế nào?",  # "không" is a fact
))
def test_a_single_ask_is_not_split(question: str) -> None:
    assert coordinated_parts(question) == extract_question_facets(question)


def test_parts_never_exceed_four_question_ids() -> None:
    asks = ", và ".join(f"học phần số {n} có được tính vào tích lũy không" for n in range(5))
    assert coordinated_parts(asks + "?") == extract_question_facets(asks + "?")


def test_a_chapter_scan_requires_every_packed_article_of_that_chapter_by_name() -> None:
    plan = {"intent": "STRUCTURE", "sections": [CHAPTER]}
    pack = (unit(54), unit(55), unit(56), unit(13, chapter="Chương III"))

    required = scan_articles(plan, pack)
    assert [(item.article, item.evidence_labels) for item in required] == [
        (54, ("E1",)), (55, ("E2",)), (56, ("E3",))]
    missing = missing_scan_articles(draft("Chương X gồm Điều 54 và Điều 55."), required)
    assert [item.article for item in missing] == [56]
    assert scan_articles({"intent": "LOOKUP", "sections": [CHAPTER]}, pack) == ()


def test_a_planned_single_article_is_not_required() -> None:  # bench-329
    plan = {"intent": "ENUMERATE", "sections": [f"node:{DOC}:attached_regulation:article_41"]}
    assert scan_articles(plan, (unit(41),)) == ()


def test_engine_sends_an_incomplete_scan_answer_to_repair_on_the_hierarchical_branch_only() -> None:
    class NoRetrieval:
        async def retrieve(self, request: Any) -> tuple[Evidence, ...]:
            return ()

    passed = VerificationResult(status=VerificationStatus.PASS, deterministic_pass=True,
                                semantic_pass=True)
    plan = {"intent": "STRUCTURE", "sections": [CHAPTER]}
    pack = (unit(54), unit(55), unit(56))
    incomplete = draft("Chương X gồm Điều 54 và Điều 55.")
    engine = AdaptiveWorkflow(provider=FakeJsonChatProvider(model="fake", responses=()),
                              retriever=NoRetrieval(), sources=FakeSources(),
                              scan_coverage="TREE_V1")

    flipped = engine._scan_coverage_result(Route.HIERARCHICAL_RAG, plan, pack, incomplete, passed)
    assert flipped.status is VerificationStatus.FAIL and SCAN_ISSUE in flipped.issues
    assert flipped.deterministic_pass  # a still-incomplete repair keeps the cited draft
    assert "Điều 56 (E3)" in flipped.review_feedback[-1]
    assert engine._scan_coverage_result(Route.HYBRID_RAG, plan, pack, incomplete, passed) == passed
    off = AdaptiveWorkflow(provider=FakeJsonChatProvider(model="fake", responses=()),
                           retriever=NoRetrieval(), sources=FakeSources())
    assert off._scan_coverage_result(Route.HIERARCHICAL_RAG, plan, pack, incomplete,
                                     passed) == passed


def test_the_coverage_flags_are_validated(tmp_path: Path) -> None:
    with pytest.raises(ProviderSettingsError, match="Invalid ADAPTIVE_QUESTION_PARTS"):
        build_workflow_runtime(tmp_path, {"ADAPTIVE_QUESTION_PARTS": "LLM_V1"})
    with pytest.raises(ProviderSettingsError, match="Invalid ADAPTIVE_SCAN_COVERAGE"):
        build_workflow_runtime(tmp_path, {"ADAPTIVE_SCAN_COVERAGE": "ALL"})
