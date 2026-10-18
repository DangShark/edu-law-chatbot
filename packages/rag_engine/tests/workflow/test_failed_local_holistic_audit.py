"""A valid negative local verdict must not hide uncited decisive sources."""

import asyncio
import json

import pytest
from edu_law_rag.providers.chat import ProviderResponseError
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.workflow.contracts import QuestionContext, VerificationStatus
from edu_law_rag.workflow.engine import AdaptiveWorkflow
from edu_law_rag.workflow.verification import CitationVerifier, VerificationResult
from test_failure_diagnostics import DRAFT, QUESTION, Retriever
from test_failure_diagnostics import Sources as WorkflowSources
from test_server_owned_rule_verification import Sources, materials, review


class ExceptionSources(Sources):
    def resolve(self, node_id):
        source = super().resolve(node_id)
        if node_id == "second":
            return source.model_copy(update={
                "excerpt": "Exception: a late request is ineligible for review.",
            })
        return source


def inputs():
    evidence, _ = materials(two_claims=True)
    _, draft = materials()
    evidence = tuple(item.model_copy(update={
        "text": ExceptionSources().resolve(item.node_id).excerpt,
    }) for item in evidence)
    return evidence, draft


def audit(*, relevant=True, covered=False, consistent=True, applicable=True):
    return {
        "evidenceAudit": [
            {"evidenceId": "E1", "relevant": True, "covered": True},
            {"evidenceId": "E2", "relevant": relevant, "covered": covered},
        ],
        "consistent": consistent,
        "applicable": applicable,
    }


def verify(provider, *, prepared=None, isolated=True):
    evidence, draft = prepared or inputs()
    return asyncio.run(CitationVerifier(
        provider, ExceptionSources(), rule_bound_review=True,
        server_owned_rule_witnesses=True, isolated_rule_review=isolated,
    ).verify("A late signed request was submitted. Can review be requested?",
             QuestionContext(), evidence, draft))


@pytest.mark.parametrize("local", [review(supported=False), review(rule_matches=False)])
def test_holistic_pass_cannot_rescue_failed_local_support(local):
    provider = FakeJsonChatProvider(model="fake", responses=(
        json.dumps(local), json.dumps(audit(relevant=False)),
    ))
    result = verify(provider)
    assert result.status is VerificationStatus.FAIL
    assert result.deterministic_pass is True
    assert result.semantic_pass is False
    assert result.issues == ("UNSUPPORTED_CLAIM_1",)
    assert len(provider.calls) == 2


@pytest.mark.parametrize("flag,issue", [
    ("complete", "INCOMPLETE_EVIDENCE"),
    ("applicable", "APPLICABILITY"),
    ("granular", "GRANULARITY"),
])
def test_local_global_failure_still_collects_uncited_exception(flag, issue):
    local = review()
    local[flag] = False
    provider = FakeJsonChatProvider(model="fake", responses=(
        json.dumps(local), json.dumps(audit()),
    ))
    result = verify(provider)
    assert result.status is VerificationStatus.FAIL
    assert issue in result.issues
    assert "INCOMPLETE_EVIDENCE" in result.issues
    assert "UNCOVERED_RELEVANT_EVIDENCE:E2" in result.issues
    assert len(provider.calls) == 2
    assert any("E2" in feedback for feedback in result.review_feedback)


def test_all_holistic_failures_are_added_without_erasing_local_failure():
    provider = FakeJsonChatProvider(model="fake", responses=(
        json.dumps(review(rule_matches=False)),
        json.dumps(audit(consistent=False, applicable=False)),
    ))
    result = verify(provider)
    assert set(result.issues) == {
        "UNSUPPORTED_CLAIM_1", "INTERNAL_CONTRADICTION", "INCOMPLETE_EVIDENCE",
        "UNCOVERED_RELEVANT_EVIDENCE:E2", "APPLICABILITY",
    }
    assert result.status is VerificationStatus.FAIL
    assert result.review_feedback
    assert len(result.review_feedback) <= 80
    assert all(0 < len(feedback) <= 900 for feedback in result.review_feedback)
    assert any("E2" in feedback for feedback in result.review_feedback)


def test_full_audit_uses_original_sources_without_rescuing_local_citation():
    evidence, draft = inputs()
    originals = tuple(item.model_dump_json() for item in evidence), draft.model_dump_json()
    provider = FakeJsonChatProvider(model="fake", responses=(
        json.dumps(review(supported=False)), json.dumps(audit()),
    ))
    result = verify(provider, prepared=(evidence, draft))
    assert result.status is VerificationStatus.FAIL
    assert len(provider.calls) == 2
    local_payload = json.loads(provider.calls[0][1].content)
    assert len(local_payload["citedSources"][0]) == 1
    assert local_payload["citedSources"][0][0]["nodeId"] == "first"
    assert "evidence" not in local_payload
    full_payload = json.loads(provider.calls[1][1].content)
    assert full_payload["claims"] == [c.model_dump(mode="json", by_alias=True)
                                      for c in draft.claims]
    assert [(item["evidenceId"], item["nodeId"], item["text"])
            for item in full_payload["evidence"]] == [
        (f"E{index}", item.node_id, item.text) for index, item in enumerate(evidence, 1)
    ]
    after = tuple(item.model_dump_json() for item in evidence), draft.model_dump_json()
    assert after == originals
    assert any("E2" in feedback for feedback in result.review_feedback)


def test_uncited_irrelevant_source_is_not_forced_into_failed_answer():
    provider = FakeJsonChatProvider(model="fake", responses=(
        json.dumps(review(supported=False)), json.dumps(audit(relevant=False)),
    ))
    result = verify(provider)
    assert result.issues == ("UNSUPPORTED_CLAIM_1",)
    assert not any("E2" in feedback for feedback in result.review_feedback)
    assert len(provider.calls) == 2


def test_model_covered_flag_cannot_replace_actual_source_linkage_after_local_fail():
    provider = FakeJsonChatProvider(model="fake", responses=(
        json.dumps(review(supported=False)), json.dumps(audit(covered=True)),
    ))
    result = verify(provider)
    assert "UNSUPPORTED_CLAIM_1" in result.issues
    assert "UNCOVERED_RELEVANT_EVIDENCE:E2" in result.issues
    assert result.status is VerificationStatus.FAIL


def test_invalid_local_output_exhausts_one_correction_before_audit():
    invalid = review()
    invalid["claims"][0]["sourceIndices"] = [1]
    provider = FakeJsonChatProvider(model="fake", responses=(
        json.dumps(invalid), json.dumps(invalid), json.dumps(audit()),
    ))
    with pytest.raises(ProviderResponseError):
        verify(provider)
    assert len(provider.calls) == 2
    assert provider.calls[0][1:] == provider.calls[1][1:]


def test_corrected_local_shape_retains_negative_verdict_and_collects_audit():
    invalid = review()
    invalid["claims"][0]["sourceIndices"] = [1]
    provider = FakeJsonChatProvider(model="fake", responses=(
        json.dumps(invalid), json.dumps(review(supported=False)), json.dumps(audit()),
    ))
    result = verify(provider)
    assert "UNSUPPORTED_CLAIM_1" in result.issues
    assert "UNCOVERED_RELEVANT_EVIDENCE:E2" in result.issues
    assert len(provider.calls) == 3
    assert provider.calls[0][1:] == provider.calls[1][1:]


def test_invalid_holistic_shape_is_not_converted_to_legal_abstention():
    invalid = audit()
    invalid["evidenceAudit"] = list(reversed(invalid["evidenceAudit"]))
    provider = FakeJsonChatProvider(model="fake", responses=(
        json.dumps(review(supported=False)), json.dumps(invalid), json.dumps(invalid),
    ))
    with pytest.raises(ProviderResponseError):
        verify(provider)
    assert len(provider.calls) == 3
    assert provider.calls[1][1:] == provider.calls[2][1:]


def test_holistic_correction_keeps_original_source_input_and_local_failure():
    invalid = audit()
    invalid["evidenceAudit"][1]["evidenceId"] = "E99"
    provider = FakeJsonChatProvider(model="fake", responses=(
        json.dumps(review(rule_matches=False)), json.dumps(invalid), json.dumps(audit()),
    ))
    result = verify(provider)
    assert "UNSUPPORTED_CLAIM_1" in result.issues
    assert "UNCOVERED_RELEVANT_EVIDENCE:E2" in result.issues
    assert len(provider.calls) == 3
    assert provider.calls[1][1:] == provider.calls[2][1:]


def test_deterministic_failure_still_prevents_all_provider_calls():
    evidence, draft = inputs()
    broken = draft.model_copy(update={"answer": draft.answer + " Extra uncited claim."})
    provider = FakeJsonChatProvider(model="fake", responses=())
    result = verify(provider, prepared=(evidence, broken))
    assert result.deterministic_pass is False
    assert result.semantic_pass is None
    assert result.status is VerificationStatus.FAIL
    assert provider.calls == ()
    assert result.review_feedback == ()


def test_legacy_batch_review_retains_negative_verdict_fail_fast():
    provider = FakeJsonChatProvider(model="fake", responses=(
        json.dumps(review(supported=False)),
    ))
    result = verify(provider, isolated=False)
    assert result.issues == ("UNSUPPORTED_CLAIM_1",)
    assert len(provider.calls) == 1


def test_full_feedback_list_keeps_every_local_review_and_source_warning():
    evidence, draft = inputs()
    claims = draft.claims * 80
    draft = draft.model_copy(update={
        "claims": claims, "answer": "\n".join(claim.text for claim in claims),
    })
    local = review(supported=False)
    local["claims"][0]["application"] = "x" * 600
    provider = FakeJsonChatProvider(model="fake", responses=(
        *(json.dumps(local) for _ in range(80)), json.dumps(audit()),
    ))
    result = verify(provider, prepared=(evidence, draft))
    assert len(provider.calls) == 81
    assert len(result.review_feedback) == 80
    for index, feedback in enumerate(result.review_feedback, 1):
        assert f"Nhận định {index}: " + "x" * 600 in feedback
        assert len(feedback) <= 900
    assert "E2" in result.review_feedback[0]
    assert "không tin cậy" in result.review_feedback[0]


def test_real_audit_source_warning_reaches_repair_without_public_leak():
    review_provider = FakeJsonChatProvider(model="fake", responses=(
        json.dumps(review(supported=False)), json.dumps(audit()),
    ))
    failed = verify(review_provider)
    passed = VerificationResult(
        status=VerificationStatus.PASS, deterministic_pass=True, semantic_pass=True,
    )

    class Reviewer:
        def __init__(self):
            self.calls = 0

        async def verify(self, *args, **kwargs):
            self.calls += 1
            return failed if self.calls == 1 else passed

    provider = FakeJsonChatProvider(model="fake", responses=(
        '{"route":"HYBRID_RAG","confidence":0.9,"reason":"DIRECT_PROVISION"}',
        DRAFT, DRAFT,
    ))
    workflow = AdaptiveWorkflow(
        provider=provider, retriever=Retriever(), hybrid_retriever=Retriever(),
        sources=WorkflowSources(),
    )
    reviewer = Reviewer()
    workflow._fast_verifier = reviewer
    workflow._deep_verifier = reviewer
    result = asyncio.run(workflow.run(
        QUESTION, QuestionContext(document_id="vnu_qd_3626_2022"), request_id="audit-feedback",
    ))
    assert result.response.type == "ANSWER"
    repair_payload = json.loads(provider.calls[2][1].content)
    assert repair_payload["reviewFeedback"] == list(failed.review_feedback)
    assert "E2" in repair_payload["reviewFeedback"][0]
    assert "UNCOVERED_RELEVANT_EVIDENCE:E2" in repair_payload["repairFeedback"]
    assert result.audit.first_result == failed
    for feedback in failed.review_feedback:
        assert feedback not in result.response.model_dump_json(by_alias=True)
