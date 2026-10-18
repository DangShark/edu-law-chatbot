import json

from edu_law_eval.answer_judge import AnswerJudge, JudgeStatus
from edu_law_eval.answer_witness import ChecklistClaim
from test_answer_judge import FakeProvider, FakeSources, _case, _response


def setup(provider, checklist=None):
    return AnswerJudge(
        provider,
        FakeSources(),
        instruction_profile="ANSWER_WITNESS_V3",
        required_claims={
            _case().case_id: checklist
            or (ChecklistClaim(claim_id="C1", text="Answer the requested rule."),)
        },
    )


def response(**updates):
    payload = json.loads(_response())
    answer = _case().answer
    payload["requiredClaims"] = [
        {"claimId": "C1", "status": "PRESENT", "start": 0, "end": len(answer), "text": answer}
    ]
    payload.update(updates)
    return json.dumps(payload)


def test_new_profile_is_scored_but_does_not_replace_legacy_identity():
    provider = FakeProvider(response())
    judge = setup(provider)
    assert judge.evaluate(_case()).status is JudgeStatus.SCORED
    prompt = json.loads(provider.calls[0][1].content)
    assert prompt["requiredClaims"][0]["claimId"] == "C1"
    assert prompt["answerSha256"]
    assert prompt["answerSpans"][0]["start"] == 0
    assert judge.input_identity(_case()) != AnswerJudge(
        FakeProvider(), FakeSources()
    ).input_identity(_case())


def test_missing_checklist_fails_before_network():
    provider = FakeProvider()
    judge = AnswerJudge(provider, FakeSources(), instruction_profile="ANSWER_WITNESS_V3")
    result = judge.evaluate(_case())
    assert result.status is JudgeStatus.EVALUATION_FAILED
    assert result.error_type == "MISSING_CHECKLIST"
    assert not provider.calls


def test_invalid_witness_is_not_a_score_and_has_two_attempt_limit():
    wrong = response(
        requiredClaims=[
            {"claimId": "C1", "status": "PRESENT", "start": 0, "end": 10, "text": "reference-only"}
        ]
    )
    provider = FakeProvider(wrong, wrong)
    result = setup(provider).evaluate(_case())
    assert result.status is JudgeStatus.EVALUATION_FAILED and result.strict_success is None
    assert len(provider.calls) == 2


def test_duplicate_json_key_is_rejected_only_in_new_opt_in_profile():
    duplicate = response()[:-1] + ',"conclusionScore":1}'
    provider = FakeProvider(duplicate, duplicate)
    assert setup(provider).evaluate(_case()).status is JudgeStatus.EVALUATION_FAILED


def test_valid_semantic_fail_is_not_retried():
    absent = response(
        conclusionScore=0,
        requiredClaims=[
            {"claimId": "C1", "status": "ABSENT", "start": None, "end": None, "text": ""}
        ],
    )
    provider = FakeProvider(absent)
    result = setup(provider).evaluate(_case())
    assert result.status is JudgeStatus.SCORED and result.conclusion_score == 0
    assert len(provider.calls) == 1
