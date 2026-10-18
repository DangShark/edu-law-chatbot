import asyncio
import json

import pytest
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.workflow.contracts import QuestionContext, VerificationStatus
from edu_law_rag.workflow.verification import CitationVerifier
from test_verification import FakeSources, _draft, _evidence


def _semantic(supported=True):
    return json.dumps({
        "claims": [{"supported": supported}], "complete": True,
        "applicable": True, "granular": True,
    })


@pytest.mark.parametrize("topic", ["Kết quả", "Quyền đăng ký", "Thời hạn"])
@pytest.mark.parametrize("relevant,covered", [(True, False), (False, False), (True, True)])
def test_one_claim_audits_uncited_evidence_without_assuming_it_is_relevant(
    topic, relevant, covered,
):
    evidence = (
        _evidence()[0].model_copy(update={"text": f"{topic}: áp dụng quy tắc cơ bản."}),
        _evidence()[0].model_copy(update={
            "node_id": "node-2", "text": f"{topic}: có điều kiện làm thay đổi kết luận.",
        }),
    )
    draft = _draft()

    class SelectedSources(FakeSources):
        def resolve(self, node_id):
            return super().resolve(node_id).model_copy(update={"excerpt": evidence[0].text})

    provider = FakeJsonChatProvider(model="fake", responses=(
        _semantic(),
        json.dumps({
            "evidenceAudit": [
                {"evidenceId": "E1", "relevant": True, "covered": True},
                {"evidenceId": "E2", "relevant": relevant, "covered": covered},
            ], "consistent": True, "applicable": True,
        }),
    ))
    result = asyncio.run(CitationVerifier(provider, SelectedSources()).verify(
        f"Cho biết {topic.lower()} của trường hợp này?", QuestionContext(), evidence, draft,
    ))
    # A positive model flag cannot replace an actual citation/source linkage.
    rejected = relevant
    assert result.status is (VerificationStatus.FAIL if rejected else VerificationStatus.PASS)
    assert result.issues == (
        ("INCOMPLETE_EVIDENCE", "UNCOVERED_RELEVANT_EVIDENCE:E2") if rejected else ()
    )
    assert result.deterministic_pass is True
    assert len(provider.calls) == 2
    payload = json.loads(provider.calls[1][1].content)
    assert [item["evidenceId"] for item in payload["evidence"]] == ["E1", "E2"]


def test_semantic_failure_does_not_request_another_audit():
    provider = FakeJsonChatProvider(model="fake", responses=(_semantic(False),))
    evidence = (*_evidence(), _evidence()[0].model_copy(update={"node_id": "node-2"}))
    result = asyncio.run(CitationVerifier(provider, FakeSources()).verify(
        "Điều kiện?", QuestionContext(), evidence, _draft(),
    ))
    assert result.issues == ("UNSUPPORTED_CLAIM_1",)
    assert len(provider.calls) == 1


def test_one_claim_with_one_cited_source_keeps_one_verification_call():
    provider = FakeJsonChatProvider(model="fake", responses=(_semantic(),))
    result = asyncio.run(CitationVerifier(provider, FakeSources()).verify(
        "Điều kiện?", QuestionContext(), _evidence(), _draft(),
    ))
    assert result.status is VerificationStatus.PASS
    assert len(provider.calls) == 1


def test_empty_draft_retains_existing_semantic_answerability_boundary():
    from edu_law_rag.workflow.grounded import GroundedDraft, GroundedSection

    provider = FakeJsonChatProvider(model="fake", responses=(json.dumps({
        "claims": [], "complete": True, "applicable": True, "granular": True,
    }),))
    draft = GroundedDraft(sections=(GroundedSection(
        question_id="Q1", status="INSUFFICIENT_EVIDENCE", claims=(),
        missing_information="Thiếu dữ kiện thiết yếu.",
    ),))
    result = asyncio.run(CitationVerifier(provider, FakeSources()).verify(
        "Điều kiện?", QuestionContext(), _evidence(), draft,
    ))
    assert result.status is VerificationStatus.PASS
    assert len(provider.calls) == 1
