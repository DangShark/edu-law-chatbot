import asyncio
import json
from types import SimpleNamespace

import pytest
from edu_law_eval.shared_contract_controls import control_issues, freeze_controls, validate_freeze


def test_control_gate_keeps_failed_attempt_even_after_final_answer():
    response = {"type": "ANSWER", "trace": {
        "outputAttempts": [{"errorCode": "INVALID_JSON"}], "failures": [],
    }}
    assert control_issues(response, "ANSWER") == ["OUTPUT_ATTEMPT_ERROR"]
    assert "BEHAVIOR_TYPE_MISMATCH" in control_issues(response, "CLARIFICATION")


def test_freeze_is_exclusive_and_authored_drift_is_rejected(tmp_path):
    source = tmp_path / "packages/rag_engine/src/example.py"
    source.parent.mkdir(parents=True)
    source.write_text("original", encoding="utf8")
    controls = tmp_path / "controls.json"
    controls.write_text(json.dumps({"cases": [
        {"caseId": str(i), "question": "Question", "expectedType": "ANSWER"}
        for i in range(4)
    ]}), encoding="utf8")
    freeze = tmp_path / "tmp/freeze.json"
    freeze_controls(tmp_path, controls, freeze)
    assert validate_freeze(tmp_path, freeze)["maxCalls"] == 128
    with pytest.raises(FileExistsError):
        freeze_controls(tmp_path, controls, freeze)
    source.write_text("changed", encoding="utf8")
    with pytest.raises(ValueError, match="INPUT_DRIFT"):
        validate_freeze(tmp_path, freeze)


@pytest.mark.parametrize("fatal", [False, True])
def test_runner_preserves_four_rows_and_blocks_future_calls_on_fatal(tmp_path, fatal):
    from edu_law_eval.shared_contract_controls import run_controls

    controls = tmp_path / "controls.json"
    controls.write_text(json.dumps({"cases": [
        {"caseId": str(i), "question": "Question", "expectedType": "ANSWER"}
        for i in range(4)
    ]}), encoding="utf8")
    freeze = tmp_path / "tmp/freeze.json"
    freeze_controls(tmp_path, controls, freeze)
    invoked = []
    budgets = []

    def wrap(providers, budget):
        budgets.append(budget)
        return providers

    async def run(question, context, *, request_id):
        invoked.append(request_id)
        if fatal:
            budgets[0].stop_reason = "AUTH_FAILURE"
        return SimpleNamespace(response=SimpleNamespace(model_dump=lambda **_: {
            "type": "ERROR", "trace": {"failures": [], "outputAttempts": []},
        }), audit=None, context_snapshots=(), clarification_reviews=())

    runtime = SimpleNamespace(workflow=SimpleNamespace(run=run), close=lambda: None)
    report = asyncio.run(run_controls(
        tmp_path, freeze, tmp_path / "tmp/live", {}, SimpleNamespace(),
        runtime_factory=lambda *args, **kwargs: runtime,
        provider_wrapper=wrap,
    ))
    assert len(invoked) == (1 if fatal else 4)
    assert report["status"] == "FAIL"
    assert report["judgeCalls"] == 0
    rows = [json.loads(line) for line in
            (tmp_path / "tmp/live/cases.jsonl").read_text().splitlines()]
    assert len(rows) == 4
    assert sum(row["status"] == "COMPLETE" for row in rows) == (1 if fatal else 4)
    with pytest.raises(FileExistsError):
        asyncio.run(run_controls(
            tmp_path, freeze, tmp_path / "tmp/another", {}, SimpleNamespace(),
            runtime_factory=lambda *args, **kwargs: runtime, provider_wrapper=wrap,
        ))
