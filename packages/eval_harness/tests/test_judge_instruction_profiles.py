"""Judge-v2 is generic and opt-in; legacy prompt identities remain unchanged."""

import json

from edu_law_eval import answer_judge as module
from edu_law_eval.answer_judge import AnswerJudge, JudgeStatus
from test_answer_judge import FakeProvider, FakeSources, _case, _response


def v2(provider):
    return AnswerJudge(provider, FakeSources(), instruction_profile="EXPLICIT_FRAMEWORK_V2")


def test_v2_explains_visible_arithmetic_support_and_completeness_without_case_ids():
    provider = FakeProvider(_response())
    v2(provider).evaluate(_case())
    system = provider.calls[0][0].content
    assert "arithmetic" in system and "internal contradiction" in system
    assert "Citation=0" in system and "presence" in system
    assert "completeness" in system and "last sentence" in system
    assert not any(word in system for word in ("pilot-", "cal-020", "25,6", "QH-2022"))


def test_legacy_is_default_and_exact_input_identity_differs_only_by_instruction_profile():
    default = AnswerJudge(FakeProvider(), FakeSources())
    explicit = AnswerJudge(FakeProvider(), FakeSources(), instruction_profile="LEGACY")
    assert default.input_identity(_case()) == explicit.input_identity(_case())
    assert default.input_identity(_case()) != v2(FakeProvider()).input_identity(_case())
    assert module.judge_prompt_sha256("LEGACY") == module.JUDGE_PROMPT_SHA256
    assert module.judge_prompt_sha256("EXPLICIT_FRAMEWORK_V2") != module.JUDGE_PROMPT_SHA256


def test_v2_rejects_all_pass_with_residual_error_without_forcing_a_score():
    contradictory = json.loads(_response())
    contradictory["errorType"] = "arithmetic_inconsistency"
    provider = FakeProvider(json.dumps(contradictory), json.dumps(contradictory))
    result = v2(provider).evaluate(_case())
    assert result.status is JudgeStatus.EVALUATION_FAILED
    assert result.error_type == "JUDGE_OUTPUT_SCHEMA_ERROR"
    assert len(provider.calls) == 2 and result.strict_success is None


def test_v2_preserves_independent_scores_when_final_is_correct_but_reasoning_fails():
    payload = json.loads(_response(reasoning=0))
    payload["errorType"] = "arithmetic_inconsistency"
    result = v2(FakeProvider(json.dumps(payload))).evaluate(_case())
    assert (result.citation_score, result.reasoning_score, result.conclusion_score) == (1, 0, 1)
    assert result.status is JudgeStatus.SCORED


def test_legacy_does_not_silently_adopt_new_consistency_guard():
    contradictory = json.loads(_response())
    contradictory["errorType"] = "arithmetic_inconsistency"
    result = AnswerJudge(FakeProvider(json.dumps(contradictory)), FakeSources()).evaluate(_case())
    assert result.status is JudgeStatus.SCORED and result.strict_success == 1
