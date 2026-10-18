import json
from types import SimpleNamespace

import pytest
from edu_law_eval.v6_judgment import BoundedJudgeProvider
from edu_law_rag.providers.chat import ChatMessage, ProviderRequestError


class Fake:
    model = "deepseek-flash"
    temperature = 0
    max_tokens = 2048
    thinking = "disabled"
    settings = SimpleNamespace(timeout_seconds=240, max_retries=0)

    def __init__(self):
        self.count = 0

    def complete_json(self, messages):
        self.count += 1
        return '{}'


def test_explicit_lower_judge_cap_is_enforced_before_transport(tmp_path):
    original = Fake()
    wrapped = BoundedJudgeProvider(
        original, tmp_path / 'small', batch='DEVELOPMENT', max_calls=1,
    )
    wrapped.identity = 'first'
    wrapped.complete_json([])
    wrapped.identity = 'second'
    with pytest.raises(ProviderRequestError):
        wrapped.complete_json([])
    assert original.count == 1 and wrapped.stop_reason == 'BATCH_CAP'
    for value in (0, 721, True):
        with pytest.raises(ValueError, match='cap'):
            BoundedJudgeProvider(
                Fake(), tmp_path / f'invalid-{value}', batch='DEVELOPMENT', max_calls=value,
            )


def test_write_ahead_two_attempts_and_batch_cap(tmp_path):
    original = Fake()
    wrapped = BoundedJudgeProvider(original, tmp_path / "journal", batch="FIXED_EVIDENCE")
    wrapped.identity = "same-input"
    messages = [ChatMessage(role="user", content="data")]
    wrapped.complete_json(messages)
    wrapped.complete_json(messages)
    with pytest.raises(ProviderRequestError):
        wrapped.complete_json(messages)
    assert original.count == 2
    entries = [json.loads(line) for line in (tmp_path / "journal").read_text().splitlines()]
    assert [entry["event"] for entry in entries] == ["START", "FINISH"] * 2
    assert wrapped.stop_reason == "INPUT_ATTEMPT_CAP"


def test_no_resume_from_existing_journal(tmp_path):
    path = tmp_path / "journal"
    path.write_text('interrupted START')
    with pytest.raises(ValueError, match="exists"):
        BoundedJudgeProvider(Fake(), path, batch="DEVELOPMENT")


def test_global_720_attempts_cannot_be_reset_by_changing_input_identity(tmp_path):
    original = Fake()
    wrapped = BoundedJudgeProvider(original, tmp_path / "journal", batch="DEVELOPMENT")
    for i in range(720):
        wrapped.identity = str(i)
        wrapped.complete_json([])
    wrapped.identity = "one-more"
    with pytest.raises(ProviderRequestError):
        wrapped.complete_json([])
    assert original.count == 720 and wrapped.stop_reason == "BATCH_CAP"


def test_real_total_fixed_cap_and_deadline_stop_before_transport(tmp_path):
    original = Fake()
    wrapped = BoundedJudgeProvider(original, tmp_path / "journal", batch="FIXED_EVIDENCE")
    for i in range(24):
        wrapped.identity = str(i)
        wrapped.complete_json([])
    wrapped.identity = "new"
    with pytest.raises(ProviderRequestError):
        wrapped.complete_json([])
    assert original.count == 24
    other = BoundedJudgeProvider(Fake(), tmp_path / "deadline", batch="DEVELOPMENT",
                                 deadline_epoch=0)
    other.identity = "input"
    with pytest.raises(ProviderRequestError):
        other.complete_json([])
    assert other.calls == 0 and other.stop_reason == "BATCH_DEADLINE"


def test_auth_failure_is_not_retried_and_three_transport_errors_stop(tmp_path):
    class Failed(Fake):
        code = 401

        def complete_json(self, messages):
            self.count += 1
            raise ProviderRequestError("safe", status_code=self.code)

    original = Failed()
    wrapped = BoundedJudgeProvider(original, tmp_path / "auth", batch="DEVELOPMENT")
    wrapped.identity = "input"
    for _ in range(2):
        with pytest.raises(ProviderRequestError):
            wrapped.complete_json([])
    assert original.count == 1 and wrapped.stop_reason == "AUTH_FAILURE"
    original.code = 503
    other = BoundedJudgeProvider(original, tmp_path / "transport", batch="DEVELOPMENT")
    for i in range(4):
        other.identity = str(i)
        with pytest.raises(ProviderRequestError):
            other.complete_json([])
    assert other.calls == 3 and other.stop_reason == "TRANSPORT_STREAK"


def test_saved_input_dedupe_keeps_case_and_stage_and_no_answer_denominators(tmp_path):
    from edu_law_eval.v6_judgment import judge_saved_inputs

    source = tmp_path / "input.jsonl"
    entries = [{"caseId": case, "method": method, "stage": stage,
                "input": {"caseId": case, "stage": stage,
                          "expectedBehavior": "GROUNDED_ANSWER", "question": "question"}}
               for case, method, stage in [("a", "B1_DENSE", "PRE_VERIFIER"),
                                           ("b", "ADAPTIVE", "POST_VERIFIER")]]
    source.write_text('\n'.join(json.dumps(row) for row in entries), encoding="utf8")
    report = judge_saved_inputs(source=source, output=tmp_path / "out",
        reservation=tmp_path / "reservation", provider=Fake(), sources=SimpleNamespace(),
        batch="DEVELOPMENT", deadline_epoch=10**12, confirm_live_api=True)
    assert report["inputCount"] == 2 and report["uniqueInputs"] == 1
    assert report["physicalCalls"] == 0
    outputs = [json.loads(line) for line in
               (tmp_path / "out/results.jsonl").read_text().splitlines()]
    assert [row["result"]["stage"] for row in outputs] == ["PRE_VERIFIER", "POST_VERIFIER"]
    assert [row["result"]["caseId"] for row in outputs] == ["a", "b"]
    assert all(row["result"]["strictSuccess"] == 0 for row in outputs)
