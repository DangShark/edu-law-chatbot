"""Frozen calibration gates keep failures and labels independent of model outputs."""

import importlib
import json

import pytest
from edu_law_eval.answer_judge import AnswerStage, JudgeResult, JudgeStatus
from edu_law_eval.judge_calibration import CalibrationReview


def api():
    return importlib.import_module("edu_law_eval.judge_calibration_run")


def observations():
    reviews, results = [], []
    for index in range(32):
        good = index % 4 < 2
        case_id = f"cal-{index + 1:03d}"
        reviews.append(CalibrationReview(
            case_id=case_id, family_id=f"family-{index // 4}", tags=("TEST",),
            input_sha256="a" * 64, status="HUMAN_REVIEWED", reviewer="Reviewer",
            source_reviewed=True, reference_answer="Reference",
            citation_score=1, reasoning_score=1, conclusion_score=int(good),
        ))
        results.append(JudgeResult(
            case_id=case_id, stage=AnswerStage.PRE_VERIFIER, status=JudgeStatus.SCORED,
            citation_score=1, reasoning_score=1, conclusion_score=int(good),
        ))
    return reviews, results


def test_perfect_calibration_has_fixed_32_denominator_and_independent_axes():
    reviews, results = observations()
    report = api().summarize_judge_calibration(reviews, results)
    assert report["gate"] == "PASS"
    assert report["strict"] == {"trueAccept": 16, "trueReject": 16, "falseAccept": 0,
                                 "falseReject": 0, "positiveCount": 16, "negativeCount": 16}
    assert report["axes"]["citation"]["positiveCount"] == 32
    assert report["axes"]["conclusion"]["negativeCount"] == 16
    assert len(report["families"]) == 8 and report["totalCount"] == 32


@pytest.mark.parametrize("kind", ["false-accept", "third-false-reject", "error", "missing"])
def test_false_accept_reject_and_failures_cannot_pass_or_drop_denominators(kind):
    reviews, results = observations()
    if kind == "false-accept":
        results[2] = results[2].model_copy(update={"conclusion_score": 1})
    elif kind == "third-false-reject":
        for index in (0, 1, 4):
            results[index] = results[index].model_copy(update={"conclusion_score": 0})
    elif kind == "error":
        results[0] = JudgeResult(case_id="cal-001", stage=AnswerStage.PRE_VERIFIER,
                                 status=JudgeStatus.EVALUATION_FAILED, error_type="API_FAILED")
    else:
        results.pop()
    if kind == "missing":
        with pytest.raises(ValueError, match="exact|match|missing"):
            api().summarize_judge_calibration(reviews, results)
    else:
        report = api().summarize_judge_calibration(reviews, results)
        assert report["gate"] != "PASS" and report["totalCount"] == 32
        if kind == "error":
            assert report["gate"] == "INCOMPLETE" and report["evaluationErrorCount"] == 1
            assert report["strict"]["positiveCount"] == 16
            assert report["strict"]["falseReject"] == 0  # error is not a score of zero


def test_two_false_rejects_are_within_approved_tolerance():
    reviews, results = observations()
    for index in (0, 1):
        results[index] = results[index].model_copy(update={"conclusion_score": 0})
    assert api().summarize_judge_calibration(reviews, results)["gate"] == "PASS"


def test_journal_records_raw_responses_and_sanitized_failures_without_credentials(tmp_path):
    from edu_law_rag.providers.chat import ChatMessage, ProviderRequestError

    class Fake:
        model = "deepseek-flash"

        def complete_json(self, messages):
            if messages[0].content == "fail":
                raise ProviderRequestError("sensitive response / api-key", status_code=503)
            return '{"citationScore":0}'

    journal = tmp_path / "attempts.jsonl"
    provider = api().CalibrationJournalProvider(Fake(), journal, max_calls=2)
    provider.identity = "identity"
    assert provider.complete_json([ChatMessage(role="user", content="ok")]) == (
        '{"citationScore":0}')
    with pytest.raises(ProviderRequestError):
        provider.complete_json([ChatMessage(role="user", content="fail")])
    with pytest.raises(ValueError, match="budget|cap"):
        provider.complete_json([ChatMessage(role="user", content="ok")])
    records = [json.loads(line) for line in journal.read_text(encoding="utf-8").splitlines()]
    assert len(records) == 4 and records[1]["responseText"] == '{"citationScore":0}'
    assert "api-key" not in journal.read_text(encoding="utf-8")
    assert provider.call_count == 2


def test_run_requires_live_confirmation_before_provider_or_paths(tmp_path):
    class Forbidden:
        model = "deepseek-flash"

        def complete_json(self, messages):
            pytest.fail("Network before approval")

    with pytest.raises(ValueError, match="live|confirm"):
        api().run_frozen_judge_calibration(
            repository_root=tmp_path, frozen_dir=tmp_path / "missing",
            output_dir=tmp_path / "tmp/run", provider=Forbidden(), sources=None,
            confirm_live_api=False,
        )
    assert not (tmp_path / "tmp/run").exists()


def test_actual_provider_profile_is_checked_not_only_model(tmp_path):
    import httpx
    from edu_law_rag.providers.chat import DeepSeekChatSettings, DeepSeekOpenAIChatClient

    settings = DeepSeekChatSettings.from_mapping({
        "DEEPSEEK_API_KEY": "unit-test-only", "DEEPSEEK_API_BASE_URL": "https://api.deepseek.com",
        "DEEPSEEK_MODEL": "deepseek-flash",
    }, max_tokens=8192).model_copy(update={"temperature": 1.0})
    client = httpx.Client(transport=httpx.MockTransport(lambda _: pytest.fail("Network forbidden")))
    with (
        DeepSeekOpenAIChatClient(settings, client=client) as provider,
        pytest.raises(ValueError, match="profile|temperature|configuration"),
    ):
        api().run_frozen_judge_calibration(
            repository_root=tmp_path, frozen_dir=tmp_path / "missing",
            output_dir=tmp_path / "tmp/run", provider=provider, sources=None,
            confirm_live_api=True,
        )


@pytest.mark.parametrize("finish", ["length", "content_filter"])
def test_failed_http200_completion_is_retained_without_error_body_or_headers(tmp_path, finish):
    import httpx
    from edu_law_rag.providers.chat import (
        ChatMessage,
        DeepSeekChatSettings,
        DeepSeekOpenAIChatClient,
        ProviderResponseError,
    )

    settings = DeepSeekChatSettings.from_mapping({
        "DEEPSEEK_API_KEY": "unit-test-credential-never-journal",
        "DEEPSEEK_API_BASE_URL": "https://api.deepseek.com", "DEEPSEEK_MODEL": "deepseek-flash",
    }, max_tokens=2048)
    client = httpx.Client(transport=httpx.MockTransport(lambda _: httpx.Response(200, json={
        "choices": [{"message": {"content": '{"citationScore":'}, "finish_reason": finish}],
        "providerInternalSecret": "not-selected-assistant-content",
    })))
    with DeepSeekOpenAIChatClient(settings, client=client) as provider:
        journal = tmp_path / "attempts.jsonl"
        wrapped = api().CalibrationJournalProvider(provider, journal)
        wrapped.identity = "input"
        with pytest.raises(ProviderResponseError):
            wrapped.complete_json([ChatMessage(role="user", content="Judge this")])
    rows = [json.loads(line) for line in journal.read_text(encoding="utf8").splitlines()]
    assert rows[1]["responseText"] == '{"citationScore":'
    assert "unit-test-credential-never-journal" not in journal.read_text(encoding="utf8")
    assert "not-selected-assistant-content" not in journal.read_text(encoding="utf8")
