"""T164-R (user 31/10): a calculation the checker cannot read no longer blocks the answer; a wrong
calculation still does."""

from __future__ import annotations

import asyncio
import json

from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod, RetrievalRequest
from edu_law_rag.retrieval.sources import CitationMetadata
from edu_law_rag.workflow.arithmetic import calculation_format_only
from edu_law_rag.workflow.contracts import QuestionContext, VerificationStatus
from edu_law_rag.workflow.engine import AdaptiveWorkflow

QUESTION = "CTĐT yêu cầu 128 tín chỉ, tôi đã tích lũy 92 tín chỉ; còn thiếu bao nhiêu?"
UNIT = Evidence(
    node_id="node-c", document_id="vnu_qd_3626_2022",
    text="Tín chỉ tích lũy hợp lệ được tính vào chương trình đào tạo.",
    hierarchy_path=("Điều 5",), page_start=5, page_end=5,
    retrieval_methods=(RetrievalMethod.DENSE,), score=1.0,
)
NO_CLARIFICATION = '{"required":false,"missingSlots":[],"question":null}'
HYBRID = '{"route":"HYBRID_RAG","confidence":0.9,"reason":"DIRECT_PROVISION"}'


def draft(*texts: str) -> str:
    return json.dumps({"sections": [{"questionId": "Q1", "status": "ANSWERED", "claims": [
        {"text": text, "references": [{"evidenceId": "E1", "nodeId": "node-c"}]}
        for text in texts]}]}, ensure_ascii=False)


class Retriever:
    async def retrieve(self, request: RetrievalRequest) -> tuple[Evidence, ...]:
        return (UNIT,)


class Sources:
    def resolve(self, node_id: str) -> CitationMetadata:
        return CitationMetadata(
            node_id=node_id, document_id=UNIT.document_id, document_number="3626/2022",
            document_title="Quy chế", hierarchy_path=("Điều 5",), excerpt=UNIT.text,
            canonical_path="data/main_data/canonical/3626.pdf",
            canonical_page_start=5, canonical_page_end=5,
        )


def run(answer: str) -> object:
    provider = FakeJsonChatProvider(
        model="fake", responses=(NO_CLARIFICATION, HYBRID, answer, answer, answer))
    workflow = AdaptiveWorkflow(provider=provider, retriever=Retriever(),
                                hybrid_retriever=Retriever(), sources=Sources())
    return asyncio.run(workflow.answer(
        QUESTION, QuestionContext(document_id="vnu_qd_3626_2022"), request_id="calc"))


def test_only_unreadable_calculations_count_as_format_issues() -> None:
    assert calculation_format_only(("CALCULATION_MISSING",))
    assert calculation_format_only(("CALCULATION_INVALID_2", "CALCULATION_UNSOURCED_INPUT_1"))
    assert not calculation_format_only(())
    assert not calculation_format_only(("CALCULATION_MISMATCH_1",))
    assert not calculation_format_only(("CALCULATION_MISSING", "CITATION_SET_MISMATCH"))
    assert not calculation_format_only(("CALCULATION_ROUNDING_UNSUPPORTED_1",))


def test_an_answer_without_a_readable_calculation_is_shown_with_a_fail_status() -> None:
    response = run(draft("Bạn còn thiếu 36 tín chỉ theo dữ liệu đã cho."))

    assert response.type == "ANSWER"  # type: ignore[attr-defined]
    trace = response.trace  # type: ignore[attr-defined]
    assert trace.final_verification is VerificationStatus.FAIL
    assert "CALCULATION_MISSING" in trace.first_issues


def test_a_wrong_calculation_still_abstains() -> None:
    response = run(draft("Bạn còn thiếu 34 tín chỉ.", "Phép tính: 128 - 92 = 34 tín chỉ."))

    assert response.type == "ABSTENTION"  # type: ignore[attr-defined]
