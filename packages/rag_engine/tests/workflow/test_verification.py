import asyncio
import json

import pytest
from edu_law_rag.providers.chat import ProviderResponseError
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod
from edu_law_rag.retrieval.sources import CitationMetadata
from edu_law_rag.workflow.contracts import Citation, QuestionContext, VerificationStatus
from edu_law_rag.workflow.grounded import (
    ClaimReference,
    GroundedClaim,
    GroundedDraft,
    GroundedSection,
    GroundedSectionStatus,
    QuestionPart,
)
from edu_law_rag.workflow.verification import CitationVerifier


class FakeSources:
    def resolve(self, node_id: str) -> CitationMetadata:
        if node_id in {"point-d", "point-dd"}:
            return CitationMetadata(
                node_id=node_id,
                document_id="doc-2022",
                document_number="3626/2022",
                document_title="Quy chế",
                hierarchy_path=(
                    "Điều 46",
                    "Khoản 1",
                    "Điểm d" if node_id == "point-d" else "Điểm đ",
                ),
                excerpt=(
                    "Điểm trung bình chung tích lũy đạt từ 2,00 trở lên."
                    if node_id == "point-d"
                    else "Đạt trình độ ngoại ngữ quy định."
                ),
                canonical_path="data/main_data/canonical/3626.pdf",
                canonical_page_start=5,
                canonical_page_end=5,
            )
        if node_id != "node-1":
            raise KeyError(node_id)
        return CitationMetadata(
            node_id="node-1",
            document_id="doc-2022",
            document_number="3626/2022",
            document_title="Quy chế",
            hierarchy_path=("Điều 5",),
            excerpt="Điều kiện X.",
            canonical_path="data/main_data/canonical/3626.pdf",
            canonical_page_start=5,
            canonical_page_end=5,
        )


def test_literal_conversion_cannot_use_an_unrelated_clause_despite_model_pass():
    provider = FakeJsonChatProvider(model="fake", responses=(
        '{"claims":[{"supported":true}],"complete":true,"applicable":true,"granular":true}',
        '{"evidenceAudit":[{"evidenceId":"E1","relevant":true,"covered":true}],'
        '"consistent":true,"applicable":true}',
    ))
    base = _draft(node_id='point-d')
    claim = base.claims[0].model_copy(update={"text": "Điểm C+ tương ứng 2,5 trên thang điểm 4."})
    citation = base.citations[0].model_copy(update={
        'hierarchy_path': FakeSources().resolve('point-d').hierarchy_path,
    })
    draft = base.model_copy(update={
        "claims": (claim,), "answer": claim.text, 'citations': (citation,),
    })
    item = _evidence()[0].model_copy(update={
        'text': 'Bảng điểm C+ | 2,5. ' + FakeSources().resolve('point-d').excerpt,
        'covered_node_ids': ('node-1', 'point-d'),
    })
    result = asyncio.run(CitationVerifier(provider, FakeSources()).verify(
        'Điểm C+ quy đổi sang thang điểm 4 là bao nhiêu?', QuestionContext(),
        (item,), draft,
    ))
    assert result.status is VerificationStatus.FAIL
    assert result.deterministic_pass is False
    assert result.semantic_pass is None
    assert result.issues == ('LITERAL_CITATION_ANCHOR_MISSING:CLAIM_1:doc-2022',)
    assert provider.calls == ()


@pytest.mark.parametrize('supported', [True, False])
def test_literal_anchor_preserves_typographic_grade_and_semantic_verdict(supported):
    provider = FakeJsonChatProvider(model='fake', responses=(json.dumps({
        'claims': [{'supported': supported}], 'complete': True,
        'applicable': True, 'granular': True,
    }),))
    base = _draft()
    claim = base.claims[0].model_copy(update={'text': 'Điểm C+ tương ứng 2,5.'})
    draft = base.model_copy(update={'claims': (claim,), 'answer': claim.text})
    item = _evidence()[0].model_copy(update={'text': 'Bảng điểm: C⁺ | 2,5.'})

    class GradeSources(FakeSources):
        def resolve(self, node_id):
            return super().resolve(node_id).model_copy(update={'excerpt': item.text})

    result = asyncio.run(CitationVerifier(provider, GradeSources()).verify(
        'Điểm C+ quy đổi sang thang điểm 4 là bao nhiêu?', QuestionContext(),
        (item,), draft,
    ))
    assert result.deterministic_pass is True
    assert result.semantic_pass is supported
    assert result.status is (VerificationStatus.PASS if supported else VerificationStatus.FAIL)
    assert len(provider.calls) == 1


def test_verifier_repairs_its_own_claim_count_without_rewriting_answer():
    provider = FakeJsonChatProvider(model="fake", responses=(
        '{"claims":[],"complete":true,"applicable":true,"granular":true}',
        '{"claims":[{"supported":false}],"complete":true,"applicable":true,"granular":true}',
    ))
    result = asyncio.run(CitationVerifier(provider, FakeSources()).verify(
        'Điều kiện?', QuestionContext(), _evidence(), _draft(),
    ))
    assert result.issues == ('UNSUPPORTED_CLAIM_1',)
    assert len(provider.calls) == 2
    assert provider.calls[0] != provider.calls[1]
    assert provider.calls[0][1].content == provider.calls[1][1].content


def test_persistent_verifier_schema_failure_is_provider_error_not_legal_abstention():
    invalid = '{"claims":[],"complete":true,"applicable":true,"granular":true}'
    provider = FakeJsonChatProvider(model='fake', responses=(invalid, invalid))
    with pytest.raises(ProviderResponseError):
        asyncio.run(CitationVerifier(provider, FakeSources()).verify(
            'Điều kiện?', QuestionContext(), _evidence(), _draft(),
        ))
    assert len(provider.calls) == 2


def _evidence() -> tuple[Evidence, ...]:
    return (
        Evidence(
            node_id="node-1",
            document_id="doc-2022",
            text="Điều kiện X.",
            hierarchy_path=("Điều 5",),
            page_start=5,
            page_end=5,
            retrieval_methods=(RetrievalMethod.DENSE,),
            score=0.9,
        ),
    )


def _draft(*, node_id: str = "node-1") -> GroundedDraft:
    return GroundedDraft(
        answer="Điều kiện Y.",
        claims=(
            GroundedClaim(
                text="Điều kiện Y.",
                references=(ClaimReference(evidence_id="E1", node_id=node_id),),
            ),
        ),
        citations=(
            Citation(
                evidence_id="E1",
                node_id=node_id,
                document_id="doc-2022",
                document_number="3626/2022",
                hierarchy_path=("Điều 5",),
                canonical_page=5,
            ),
        ),
    )


def test_existing_citation_does_not_prove_semantic_support() -> None:
    provider = FakeJsonChatProvider(
        model="fake",
        responses=(
            '{"claims":[{"supported":false}],"complete":true,"applicable":true,"granular":true}',
        ),
    )
    result = asyncio.run(
        CitationVerifier(provider, FakeSources()).verify(
            "Điều kiện?", QuestionContext(), _evidence(), _draft()
        )
    )
    assert result.status is VerificationStatus.FAIL
    assert result.deterministic_pass is True
    assert result.semantic_pass is False


def test_verifier_prompt_checks_grouped_claims_absence_and_contradictions() -> None:
    provider = FakeJsonChatProvider(
        model="fake",
        responses=(
            '{"claims":[{"supported":true}],"complete":true,'
            '"applicable":true,"granular":true}',
        ),
    )

    asyncio.run(
        CitationVerifier(provider, FakeSources()).verify(
            "So sánh các quy chế?", QuestionContext(), _evidence(), _draft()
        )
    )

    system_prompt = provider.calls[0][0].content
    assert "từng văn bản hoặc chủ thể được gộp" in system_prompt
    assert all(term in system_prompt for term in ("chỉ", "không còn", "loại thêm"))
    assert "căn cứ toàn diện" in system_prompt
    assert "mâu thuẫn với nhận định khác" in system_prompt


def test_multi_claim_answer_gets_separate_adversarial_audit() -> None:
    provider = FakeJsonChatProvider(
        model="fake",
        responses=(
            '{"claims":[{"supported":true},{"supported":true}],"complete":true,'
            '"applicable":true,"granular":true}',
            '{"evidenceAudit":[{"evidenceId":"E1","relevant":true,'
            '"covered":false}],"consistent":false,"applicable":true}',
        ),
    )
    first = _draft().claims[0]
    second = first.model_copy(update={"text": "Nhận định này phủ định nhận định trước."})
    draft = _draft().model_copy(
        update={
            "answer": f"{first.text}\n{second.text}",
            "claims": (first, second),
        }
    )

    result = asyncio.run(
        CitationVerifier(provider, FakeSources()).verify(
            "So sánh các quy định?", QuestionContext(), _evidence(), draft
        )
    )

    assert result.status is VerificationStatus.FAIL
    assert result.issues == (
        "INTERNAL_CONTRADICTION",
        "INCOMPLETE_EVIDENCE",
        "UNCOVERED_RELEVANT_EVIDENCE:E1",
    )
    assert len(provider.calls) == 2
    assert "chủ động tìm lỗi" in provider.calls[1][0].content
    assert "câu hỏi mang nghĩa liệt kê" in provider.calls[1][0].content


def test_verifier_checks_every_question_part_and_allows_partial_insufficiency() -> None:
    provider = FakeJsonChatProvider(
        model="fake",
        responses=(
            '{"claims":[{"supported":true}],"complete":true,'
            '"applicable":true,"granular":true}',
        ),
    )
    base = _draft()
    sections = (
        GroundedSection(
            question_id="Q1",
            status=GroundedSectionStatus.ANSWERED,
            claims=base.claims,
        ),
        GroundedSection(
            question_id="Q2",
            status=GroundedSectionStatus.INSUFFICIENT_EVIDENCE,
            missing_information="Thiếu mốc thời gian cần đối chiếu.",
        ),
    )
    draft = base.model_copy(update={"sections": sections})
    parts = (
        QuestionPart(question_id="Q1", question="Điều kiện là gì?"),
        QuestionPart(question_id="Q2", question="Thời hạn là bao lâu?"),
    )

    result = asyncio.run(
        CitationVerifier(provider, FakeSources()).verify(
            "Hai vế hỏi.",
            QuestionContext(),
            _evidence(),
            draft,
            question_parts=parts,
        )
    )

    assert result.status is VerificationStatus.PASS
    payload = json.loads(provider.calls[0][1].content)
    assert [item["questionId"] for item in payload["questionParts"]] == ["Q1", "Q2"]
    assert payload["sections"][1] == {
        "questionId": "Q2",
        "status": "INSUFFICIENT_EVIDENCE",
        "claims": [],
        "missingInformation": "Thiếu mốc thời gian cần đối chiếu.",
    }
    assert "thất bại toàn bộ" in provider.calls[0][0].content


def test_verifier_rejects_missing_question_section_before_provider_call() -> None:
    provider = FakeJsonChatProvider(model="fake", responses=())
    base = _draft()
    draft = base.model_copy(
        update={
            "sections": (
                GroundedSection(
                    question_id="Q1",
                    status=GroundedSectionStatus.ANSWERED,
                    claims=base.claims,
                ),
            )
        }
    )
    result = asyncio.run(
        CitationVerifier(provider, FakeSources()).verify(
            "Hai vế hỏi.",
            QuestionContext(),
            _evidence(),
            draft,
            question_parts=(
                QuestionPart(question_id="Q1", question="Vế một?"),
                QuestionPart(question_id="Q2", question="Vế hai?"),
            ),
        )
    )

    assert result.issues == ("QUESTION_SECTION_MISMATCH",)
    assert provider.calls == ()


def test_semantic_verifier_receives_exact_cited_point_not_only_whole_article() -> None:
    provider = FakeJsonChatProvider(
        model="fake",
        responses=(
            '{"claims":[{"supported":false}],"complete":true,'
            '"applicable":true,"granular":true}',
        ),
    )
    evidence = _evidence()[0].model_copy(
        update={
            "node_id": "article-46",
            "covered_node_ids": ("point-d", "point-dd"),
            "text": "\n".join(FakeSources().resolve(node).excerpt
                              for node in ("point-d", "point-dd")),
            "hierarchy_path": ("Điều 46",),
        }
    )
    claim = GroundedClaim(
        text="Chưa đạt chuẩn đầu ra ngoại ngữ nên chưa đủ điều kiện.",
        references=(ClaimReference(evidence_id="E1", node_id="point-d"),),
    )
    citation = Citation(
        evidence_id="E1",
        node_id="point-d",
        document_id="doc-2022",
        document_number="3626/2022",
        hierarchy_path=("Điều 46", "Khoản 1", "Điểm d"),
        canonical_page=5,
    )
    draft = GroundedDraft(answer=claim.text, claims=(claim,), citations=(citation,))

    result = asyncio.run(
        CitationVerifier(provider, FakeSources()).verify(
            "Thiếu ngoại ngữ có tốt nghiệp không?", QuestionContext(), (evidence,), draft
        )
    )

    assert result.issues == ("UNSUPPORTED_CLAIM_1",)
    payload = json.loads(provider.calls[0][1].content)
    assert payload["citedSources"][0][0]["nodeId"] == "point-d"
    assert payload["citedSources"][0][0]["documentId"] == "doc-2022"
    assert "Điểm trung bình" in payload["citedSources"][0][0]["excerpt"]
    assert "ngoại ngữ" not in payload["citedSources"][0][0]["excerpt"]
    assert "đoạn trích của node được dẫn" in provider.calls[0][0].content


def test_unknown_citation_fails_before_semantic_provider_call() -> None:
    provider = FakeJsonChatProvider(model="fake", responses=())
    result = asyncio.run(
        CitationVerifier(provider, FakeSources()).verify(
            "Điều kiện?", QuestionContext(), _evidence(), _draft(node_id="invented")
        )
    )
    assert result.status is VerificationStatus.FAIL
    assert result.deterministic_pass is False
    assert provider.calls == ()


def test_missing_required_document_citation_fails_before_semantic_call() -> None:
    provider = FakeJsonChatProvider(model="fake", responses=())
    result = asyncio.run(
        CitationVerifier(provider, FakeSources()).verify(
            "So sánh ba quy chế?",
            QuestionContext(),
            _evidence(),
            _draft(),
            required_document_ids=("doc-2010", "doc-2014", "doc-2022"),
        )
    )
    assert result.status is VerificationStatus.FAIL
    assert result.deterministic_pass is False
    assert result.issues == (
        "MISSING_DOCUMENT_COVERAGE:doc-2010,doc-2014",
    )
    assert provider.calls == ()


def test_wrong_credit_arithmetic_fails_deterministically_before_llm_call() -> None:
    provider = FakeJsonChatProvider(model="fake", responses=())
    text = "Phép tính: 128 - 92 = 34 tín chỉ."
    draft = _draft().model_copy(
        update={
            "answer": text,
            "claims": (
                GroundedClaim(
                    text=text,
                    references=(ClaimReference(evidence_id="E1", node_id="node-1"),),
                ),
            ),
        }
    )

    result = asyncio.run(
        CitationVerifier(provider, FakeSources()).verify(
            "CTĐT 128 tín chỉ, tôi tích lũy 92 tín chỉ; còn thiếu bao nhiêu?",
            QuestionContext(),
            _evidence(),
            draft,
        )
    )

    assert result.status is VerificationStatus.FAIL
    assert result.issues == ("CALCULATION_MISMATCH_1",)
    assert provider.calls == ()


def test_missing_calculation_in_numeric_answer_requests_repair() -> None:
    provider = FakeJsonChatProvider(model="fake", responses=())
    text = "Bạn còn thiếu 36 tín chỉ."
    draft = _draft().model_copy(
        update={
            "answer": text,
            "claims": (
                GroundedClaim(
                    text=text,
                    references=(ClaimReference(evidence_id="E1", node_id="node-1"),),
                ),
            ),
        }
    )

    result = asyncio.run(
        CitationVerifier(provider, FakeSources()).verify(
            "CTĐT 128 tín chỉ, tôi tích lũy 92 tín chỉ; còn thiếu bao nhiêu?",
            QuestionContext(),
            _evidence(),
            draft,
        )
    )

    assert result.status is VerificationStatus.FAIL
    assert result.issues == ("CALCULATION_MISSING",)
    assert provider.calls == ()


@pytest.mark.parametrize("supported", (True, False))
def test_threshold_lookup_with_gpa_reaches_semantic_verifier(supported: bool) -> None:
    provider = FakeJsonChatProvider(model="fake", responses=(json.dumps({
        "claims": [{"supported": supported}], "complete": True,
        "applicable": True, "granular": True,
    }),))
    result = asyncio.run(CitationVerifier(provider, FakeSources()).verify(
        "GPA học kỳ 1,49, đã đăng ký 23 tín chỉ và có 23 tín chỉ F; "
        "chỉ xét tiêu chí GPA thì bị cảnh báo không?",
        QuestionContext(), _evidence(), _draft(),
    ))
    assert result.deterministic_pass is True
    assert result.semantic_pass is supported
    assert result.status is (VerificationStatus.PASS if supported else VerificationStatus.FAIL)
    assert result.issues == (() if supported else ("UNSUPPORTED_CLAIM_1",))
    assert len(provider.calls) == 1
