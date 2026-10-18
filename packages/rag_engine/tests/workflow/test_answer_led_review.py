import asyncio
import json

import pytest
from edu_law_rag.providers.chat import ProviderResponseError
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.workflow.answer_led import AnswerLedPayload, compile_draft
from edu_law_rag.workflow.answer_led_review import AnswerLedReviewer
from edu_law_rag.workflow.contracts import QuestionContext, VerificationStatus
from edu_law_rag.workflow.grounded import QuestionPart
from test_answer_led import fact, section
from test_grounded import FakeSources, evidence


def review(*, supported=True, complete=True, issues=(), consistent=True, claims=1):
    return {
        "claims": [{"supported": supported, "applicable": True}] * claims,
        "sections": [
            {
                "questionId": "Q1",
                "statusJustified": True,
                "complete": complete,
                "issues": list(issues),
            }
        ],
        "consistent": consistent,
    }


def run_review(data, responses, question="Điều kiện là gì?"):
    parts = (QuestionPart(question_id="Q1", question=question),)
    draft = compile_draft(
        AnswerLedPayload.model_validate({"sections": [data]}), (evidence(),), FakeSources(), parts
    )
    provider = FakeJsonChatProvider(model="fake", responses=[json.dumps(r) for r in responses])
    result = asyncio.run(
        AnswerLedReviewer(provider, FakeSources()).verify(
            question,
            QuestionContext(),
            (evidence(),),
            draft,
            question_parts=parts,
            caller_context=QuestionContext(),
        )
    )
    return result, provider


@pytest.mark.parametrize(
    "payload",
    [
        review(supported=False),
        review(complete=False),
        review(consistent=False),
        review(
            issues=[
                {
                    "kind": "OMISSION",
                    "summary": "Thiếu ngoại lệ.",
                    "sourceReferences": [{"evidenceId": "E1", "nodeId": "child"}],
                }
            ]
        ),
    ],
)
def test_any_false_flag_or_issue_fails_without_semantic_retry(payload):
    result, provider = run_review(section(), [payload])
    assert result.status is VerificationStatus.FAIL
    assert len(provider.calls) == 1


@pytest.mark.parametrize(
    "payload", [review(supported="true"), review(claims=0), {**review(), "sections": []}]
)
def test_invalid_booleans_counts_and_ids_get_at_most_two_attempts(payload):
    with pytest.raises(ProviderResponseError):
        run_review(section(), [payload, payload])


def test_no_claim_missing_facts_still_requires_review_and_checks_full_question():
    data = section("NEEDS_FACTS", claims=[], missingFacts=[fact()])
    result, provider = run_review(
        data, [review(claims=0, complete=False)], question="Tôi có GPA 3.2, đủ điều kiện chưa?"
    )
    assert result.status is VerificationStatus.FAIL
    payload = json.loads(provider.calls[0][1].content)
    assert "3.2" in payload["question"] and payload["evidence"][0]["text"]
    assert payload["draft"]["sections"][0]["missingFacts"]


def test_correct_answer_and_sourced_missing_decision_pass():
    result, _ = run_review(section(), [review()])
    assert result.status is VerificationStatus.PASS
    result, provider = run_review(
        section("NEEDS_FACTS", claims=[], missingFacts=[fact()]),
        [review(claims=0)],
        question="Tính GPA của tôi?",
    )
    assert result.status is VerificationStatus.PASS and len(provider.calls) == 1


def test_wrong_arithmetic_is_rejected_before_semantic_call():
    data = section(
        claims=[
            {
                "text": "Phép tính: 2 + 3 = 6 điểm.",
                "references": [{"evidenceId": "E1", "nodeId": "child"}],
            }
        ]
    )
    result, provider = run_review(data, [], question="Tính 2 + 3?")
    assert result.status is VerificationStatus.FAIL
    assert not provider.calls
    assert any("CALCULATION" in issue for issue in result.issues)
