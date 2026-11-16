"""F38.1: retrievers search without applicability phrases the scope analysis consumed."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest
from edu_law_rag.providers.chat import ProviderSettingsError
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod, RetrievalRequest
from edu_law_rag.workflow.contracts import QuestionContext
from edu_law_rag.workflow.engine import AdaptiveWorkflow
from edu_law_rag.workflow.evidence_selection import ReasoningMode
from edu_law_rag.workflow.grounded import GroundedAnswerProfile
from edu_law_rag.workflow.question_scope import analyze_question
from edu_law_rag.workflow.retrieval_query import (
    RetrievalQueryProfile,
    retrieval_search_text,
    search_text,
    strip_subqueries,
)
from edu_law_rag.workflow.runtime import RESEARCH_PROFILE_ENVIRONMENT, build_workflow_runtime

DOC_2010 = "vnu_qd_3079_2010"
DOC_2022 = "vnu_qd_3626_2022"


def analysis(question: str, **context: object):  # type: ignore[no-untyped-def]
    return analyze_question(question, QuestionContext(**context))  # type: ignore[arg-type]


@pytest.mark.parametrize(("question", "year", "expected"), [
    ("Em khóa tuyển sinh 2013, phần cộng thêm vào GPA có ảnh hưởng tới hạng bằng không?", 2013,
     "phần cộng thêm vào GPA có ảnh hưởng tới hạng bằng không?"),
    ("Em khóa 2012, hệ chuẩn, đã có chứng chỉ tin học. Em đáp ứng chưa?", 2012,
     "hệ chuẩn, đã có chứng chỉ tin học. Em đáp ứng chưa?"),
    ("Tôi là sinh viên khóa 2011. Điểm học phần tính thế nào?", 2011,
     "Điểm học phần tính thế nào?"),
    ("Em nhập học năm 2023, học kỳ phụ có bắt buộc không?", 2023,
     "học kỳ phụ có bắt buộc không?"),
])
def test_the_resolved_admission_phrase_is_removed(question: str, year: int,
                                                  expected: str) -> None:
    assert search_text(question, analysis(question, admission_year=year)) == expected


def test_the_single_searched_regulation_is_removed_but_article_numbers_stay() -> None:
    question = "Theo Quy chế 2010, em học hệ chuẩn thì Điều 42 của Quy chế 2010 tính điểm ra sao?"
    result = analysis(question)
    assert result.document_ids == (DOC_2010,)

    assert search_text(question, result) == "em học hệ chuẩn thì Điều 42 tính điểm ra sao?"


def test_a_comparison_keeps_the_regulations_it_compares() -> None:
    question = "Quy chế 2010 và Quy chế 2022 khác nhau thế nào về học cải thiện?"
    result = analysis(question)
    assert len(result.document_ids) == 2

    assert search_text(question, result) is None


def test_a_year_other_than_the_resolved_admission_year_stays() -> None:
    question = "Em khóa 2013, bạn em khóa 2016 thì học phí tính thế nào?"
    assert search_text(question, analysis(question, admission_year=2013)) == (
        "bạn em khóa 2016 thì học phí tính thế nào?")


def test_nothing_removed_or_too_little_left_keeps_the_question() -> None:
    plain = "Điểm trung bình chung học kỳ tính thế nào?"
    assert search_text(plain, analysis(plain)) is None
    short = "Em khóa 2013 thì sao?"
    assert search_text(short, analysis(short, admission_year=2013)) is None


def test_off_profile_changes_nothing() -> None:
    question = "Em khóa 2013, học phần tính thế nào?"
    result = analysis(question, admission_year=2013)
    assert retrieval_search_text(RetrievalQueryProfile.OFF, question, result) is None
    assert strip_subqueries(RetrievalQueryProfile.OFF, (question,), result) == (question,)
    assert strip_subqueries(RetrievalQueryProfile.APPLICABILITY_STRIPPED_V1,
                            (question, "học phần tính thế nào?"), result) == (
        "học phần tính thế nào?",)


def test_the_request_searches_with_the_stripped_text_and_does_not_serialize_it() -> None:
    plain = RetrievalRequest(question="Câu hỏi gốc dài.")
    assert plain.search_query == "Câu hỏi gốc dài."
    stripped = RetrievalRequest(question="Em khóa 2013, câu hỏi.", search_text="câu hỏi.")
    assert stripped.search_query == "câu hỏi."
    assert "search_text" not in stripped.model_dump() and "searchText" not in (
        stripped.model_dump(by_alias=True))


P = f"node:{DOC_2022}:attached_regulation"
PACK = (Evidence(node_id=f"{P}:article_21:clause_1", document_id=DOC_2022,
                 text="1. Đăng ký học tập.", hierarchy_path=("x",), page_start=1, page_end=1,
                 retrieval_methods=(RetrievalMethod.DENSE,), score=1.0),)
QUESTION = "Em khóa tuyển sinh 2023, em có được đăng ký học vượt không?"


class RecordingRetriever:
    def __init__(self) -> None:
        self.requests: list[RetrievalRequest] = []

    async def retrieve(self, request: RetrievalRequest) -> tuple[Evidence, ...]:
        self.requests.append(request)
        return PACK


def draft() -> str:
    return json.dumps({"sections": [{"questionId": "Q1", "status": "ANSWERED", "claims": [
        {"text": "Được.", "references": [{"evidenceId": "E1", "nodeId": PACK[0].node_id}]}],
        "missingInformation": None}]}, ensure_ascii=False)


SUPPORTED = ('{"claims":[{"supported":true}],"complete":true,"applicable":true,'
             '"granular":true}')
ROUTE = '{"route":"HYBRID_RAG","confidence":0.9,"reason":"DIRECT_PROVISION"}'
CLARIFY = '{"required":false,"missingSlots":[],"question":null}'


@pytest.mark.parametrize("profile", list(RetrievalQueryProfile))
def test_the_workflow_strips_only_the_search_and_keeps_the_question(
        profile: RetrievalQueryProfile) -> None:
    from edu_law_rag.retrieval.sources import CitationMetadata

    class Sources:
        def resolve(self, node_id: str) -> CitationMetadata:
            return CitationMetadata(
                node_id=node_id, document_id=DOC_2022, document_number="3626/2022",
                document_title="Quy chế", hierarchy_path=("Điều",), excerpt="1. Đăng ký học tập.",
                canonical_path="data/main_data/canonical/3626.pdf", canonical_page_start=1,
                canonical_page_end=1)

    provider = FakeJsonChatProvider(model="fake", responses=(
        CLARIFY, ROUTE, draft(), SUPPORTED, SUPPORTED))
    hybrid = RecordingRetriever()
    flow = AdaptiveWorkflow(
        provider=provider, retriever=RecordingRetriever(), hybrid_retriever=hybrid,
        sources=Sources(), answer_profile=GroundedAnswerProfile.COMPACT_V2,
        answer_context_bytes=24000, retrieval_query=profile)
    result = asyncio.run(flow.run(
        QUESTION, QuestionContext(document_id=DOC_2022, admission_year=2023),
        request_id="rq", reasoning_mode=ReasoningMode.DEEP))

    assert result.response.type == "ANSWER"
    assert hybrid.requests and all(item.question == QUESTION for item in hybrid.requests)
    expected = ("em có được đăng ký học vượt không?"
                if profile is RetrievalQueryProfile.APPLICABILITY_STRIPPED_V1 else QUESTION)
    assert {item.search_query for item in hybrid.requests} == {expected}
    answer_calls = [call for call in provider.calls if '"repairFeedback"' in call[1].content]
    assert answer_calls and "khóa tuyển sinh 2023" in answer_calls[0][1].content


def test_the_flag_is_validated_and_served_as_adr_0130_sets_it(tmp_path: Path) -> None:
    with pytest.raises(ProviderSettingsError, match="Invalid ADAPTIVE_RETRIEVAL_QUERY"):
        build_workflow_runtime(tmp_path, {"ADAPTIVE_RETRIEVAL_QUERY": "ON"})
    served = RESEARCH_PROFILE_ENVIRONMENT["ADAPTIVE_RETRIEVAL_QUERY"]  # ADR-0130
    assert served == "APPLICABILITY_STRIPPED_V1"
