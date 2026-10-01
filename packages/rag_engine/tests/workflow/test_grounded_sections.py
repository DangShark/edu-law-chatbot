import asyncio
import json

import pytest
from edu_law_rag.providers.chat import ProviderResponseError
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod
from edu_law_rag.retrieval.sources import CitationMetadata
from edu_law_rag.workflow.answer_format import render_grounded_sections
from edu_law_rag.workflow.contracts import QuestionContext
from edu_law_rag.workflow.grounded import (
    GroundedGenerator,
    GroundedSectionStatus,
    QuestionPart,
)


class FakeSources:
    def resolve(self, node_id: str) -> CitationMetadata:
        if node_id != "point-1":
            raise KeyError(node_id)
        return CitationMetadata(
            node_id="point-1",
            document_id="vnu_qd_3626_2022",
            document_number="3626/QĐ-ĐHQGHN",
            document_title="Quy chế đào tạo đại học",
            hierarchy_path=("Điều 46", "Khoản 1", "Điểm đ"),
            excerpt="Đạt chuẩn đầu ra ngoại ngữ theo quy định.",
            canonical_path="data/main_data/canonical/3626.pdf",
            canonical_page_start=31,
            canonical_page_end=31,
        )


def _evidence() -> Evidence:
    return Evidence(
        node_id="article-46",
        covered_node_ids=("article-46", "point-1"),
        document_id="vnu_qd_3626_2022",
        text="Điều kiện công nhận tốt nghiệp gồm đạt chuẩn đầu ra ngoại ngữ.",
        hierarchy_path=("Điều 46",),
        page_start=31,
        page_end=31,
        retrieval_methods=(RetrievalMethod.DENSE,),
        score=0.9,
    )


def test_generator_preserves_question_parts_and_partial_insufficient_evidence() -> None:
    provider = FakeJsonChatProvider(
        model="fake",
        responses=(
            '{"sections":['
            '{"questionId":"Q1","status":"ANSWERED","claims":['
            '{"text":"Chưa đủ điều kiện vì còn thiếu chuẩn ngoại ngữ.",'
            '"references":[{"evidenceId":"E1","nodeId":"point-1"}]}]},'
            '{"questionId":"Q2","status":"INSUFFICIENT_EVIDENCE","claims":[],'
            '"missingInformation":"Corpus chưa cung cấp thời hạn cần đối chiếu."}'
            ']}',
        ),
    )
    parts = (
        QuestionPart(question_id="Q1", question="Hiện tại có đủ điều kiện không?"),
        QuestionPart(question_id="Q2", question="Sau đó còn được xét không?"),
    )

    draft = asyncio.run(
        GroundedGenerator(provider, FakeSources()).generate(
            "Một tình huống có hai câu hỏi?",
            QuestionContext(),
            (_evidence(),),
            question_parts=parts,
        )
    )

    assert tuple(section.question_id for section in draft.sections) == ("Q1", "Q2")
    assert draft.sections[1].status is GroundedSectionStatus.INSUFFICIENT_EVIDENCE
    assert draft.claims == draft.sections[0].claims
    assert len(draft.citations) == 1
    prompt = json.loads(provider.calls[0][1].content)
    assert prompt["questionParts"] == [
        {"questionId": "Q1", "question": "Hiện tại có đủ điều kiện không?"},
        {"questionId": "Q2", "question": "Sau đó còn được xét không?"},
    ]
    assert prompt["evidence"][0]["documentDisplayName"] == (
        "Quy chế 3626/QĐ-ĐHQGHN (2022)"
    )

    answer = render_grounded_sections(draft.sections, draft.citations)
    assert answer == (
        "1. Chưa đủ điều kiện vì còn thiếu chuẩn ngoại ngữ. [E1]\n\n"
        "2. Chưa đủ căn cứ: Corpus chưa cung cấp thời hạn cần đối chiếu."
    )


def test_generator_rejects_missing_or_reordered_question_part() -> None:
    provider = FakeJsonChatProvider(
        model="fake",
        responses=(
            '{"sections":[{"questionId":"Q2","status":"ANSWERED","claims":['
            '{"text":"Kết luận.","references":[{"evidenceId":"E1",'
                '"nodeId":"point-1"}]}]}]}'
                ,
        ),
    )
    parts = (
        QuestionPart(question_id="Q1", question="Câu một?"),
        QuestionPart(question_id="Q2", question="Câu hai?"),
    )

    with pytest.raises(ProviderResponseError, match="question sections"):
        asyncio.run(
            GroundedGenerator(provider, FakeSources()).generate(
                "Hai câu hỏi?",
                QuestionContext(),
                (_evidence(),),
                question_parts=parts,
            )
        )


def test_single_question_section_renders_without_redundant_numbering() -> None:
    provider = FakeJsonChatProvider(
        model="fake",
        responses=(
            '{"sections":[{"questionId":"Q1","status":"CONDITIONAL","claims":['
            '{"text":"Có thể được xem xét nếu đáp ứng điều kiện còn lại.",'
                '"references":[{"evidenceId":"E1","nodeId":"point-1"}]}]}]}'
                ,
        ),
    )
    draft = asyncio.run(
        GroundedGenerator(provider, FakeSources()).generate(
            "Có được xét không?", QuestionContext(), (_evidence(),)
        )
    )

    assert render_grounded_sections(draft.sections, draft.citations) == (
        "Có thể được xem xét nếu đáp ứng điều kiện còn lại. [E1]"
    )
