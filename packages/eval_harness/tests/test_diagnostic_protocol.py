import asyncio
import json
from types import SimpleNamespace

import pytest
from edu_law_eval.diagnostic_budget import DiagnosticBudget
from edu_law_eval.diagnostic_protocol import diagnostic_pairs, reserve_batch, write_diagnostic_batch


def cases():
    return [
        {"caseId": "pilot-002", "question": "Direct?", "caseType": "DIRECT"},
        {"caseId": "pilot-146", "question": "Compare?", "caseType": "SYNTHESIS_COMPARISON"},
        {"caseId": "pilot-019", "question": "Missing?", "caseType": "CLARIFICATION"},
    ]


def test_smoke_pairs_have_exactly_one_web_slot_and_no_extra_inference():
    rows = diagnostic_pairs(cases(), "SMOKE")
    assert len(rows) == 10
    assert sum(row["entrypoint"] == "WEB_API_SSE" for row in rows) == 1
    assert {(r["caseId"], r["method"]) for r in rows if r["entrypoint"] == "WEB_API_SSE"} == {
        ("pilot-002", "ADAPTIVE")
    }
    assert len({(r["caseId"], r["method"]) for r in rows}) == 10


def test_development_order_is_reproducible_interleaved_and_complete():
    rows = diagnostic_pairs(cases(), "DEVELOPMENT")
    assert rows == diagnostic_pairs(cases(), "DEVELOPMENT")
    assert len(rows) == 12
    for index in range(0, 12, 4):
        assert len({row["method"] for row in rows[index:index + 4]}) == 4
        assert len({row["caseId"] for row in rows[index:index + 4]}) == 1


def test_reservation_cannot_be_reset_by_new_output_directory(tmp_path):
    protocol = tmp_path / "protocol"
    protocol.mkdir()
    reserve_batch(protocol, "SMOKE", tmp_path / "one")
    with pytest.raises(FileExistsError):
        reserve_batch(protocol, "SMOKE", tmp_path / "two")


def test_fatal_stop_preserves_remaining_not_run_and_expected_denominator(tmp_path):
    output = tmp_path / "tmp/run"
    budget = DiagnosticBudget(output, "SMOKE")
    suite = SimpleNamespace(methods=("B1_DENSE", "B2_HYBRID", "B3_GRAPH", "ADAPTIVE"))
    calls = []

    async def fake_run(_suite, *, method, **kwargs):
        calls.append(method)
        budget.stop_reason = "AUTH_FAILURE"
        return {
            "method": method, "metricContext": [], "finalContext": [],
            "postVerifier": {"response": {"type": "ERROR", "trace": {}}},
        }

    report = asyncio.run(write_diagnostic_batch(
        repository_root=tmp_path, output_dir=output, suite=suite, cases=cases(),
        manifest={"inputHashes": {}}, budget=budget, run_case=fake_run,
    ))
    rows = [json.loads(line) for line in (output / "cases.jsonl").read_text().splitlines()]
    assert len(calls) == 1 and len(rows) == report["expectedPairs"] == 10
    assert report["completedPairs"] == 1 and report["gate"] == "FAIL"
    assert sum(row["status"] == "NOT_RUN" for row in rows) == 9


def test_input_drift_stops_before_next_call(tmp_path):
    output = tmp_path / "tmp/run"
    budget = DiagnosticBudget(output, "SMOKE")
    suite = SimpleNamespace(methods=("B1_DENSE", "B2_HYBRID", "B3_GRAPH", "ADAPTIVE"))
    called = []

    async def fail_if_called(*args, **kwargs):
        called.append(True)
        raise AssertionError("Must not infer")

    report = asyncio.run(write_diagnostic_batch(
        repository_root=tmp_path, output_dir=output, suite=suite, cases=cases(),
        manifest={"inputHashes": {str(tmp_path / "missing"): "stale"}},
        budget=budget, run_case=fail_if_called,
    ))
    assert report["stopReason"] == "INPUT_DRIFT" and not called
    assert report["completedPairs"] == 0 and report["expectedPairs"] == 10


def test_recovered_shape_error_still_closes_smoke_gate():
    from edu_law_eval.diagnostic_protocol import _technical_issues

    record = {"postVerifier": {"response": {
        "type": "ANSWER", "trace": {"outputAttempts": [
            {"errorCode": "INVALID_SCHEMA"}, {"errorCode": None},
        ]},
    }}}
    assert "OUTPUT_ATTEMPT_ERROR" in _technical_issues(record, "DIRECT")


def test_cli_refuses_live_before_loading_credentials(monkeypatch):
    from edu_law_eval.cli import main

    monkeypatch.setattr("sys.argv", ["edu-law-eval", "diagnostic-v5",
                        "--baseline-root", "missing", "--protocol-dir", "missing",
                        "--output-dir", "tmp/new"])
    with pytest.raises(SystemExit, match="confirm-live-api"):
        main()


def test_runtime_freeze_excludes_generated_next_types_but_protects_authored_code(tmp_path):
    from edu_law_eval.baseline_comparison import _inputs_unchanged
    from edu_law_eval.diagnostic_protocol import freeze_diagnostic_inputs

    web = tmp_path / "apps/web"
    web.mkdir(parents=True)
    generated = web / "next-env.d.ts"
    config = web / "next.config.ts"
    css = web / "app.css"
    generated.write_text("production types", encoding="utf8")
    config.write_text("authored config", encoding="utf8")
    css.write_text("authored styles", encoding="utf8")
    for relative in (
        "docs/decisions/0081-approved-v5-diagnostic-workflow.md", "pyproject.toml", "uv.lock",
    ):
        path = tmp_path / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("frozen", encoding="utf8")
    inputs = freeze_diagnostic_inputs(tmp_path, {})
    assert str(generated) not in inputs
    assert str(config) in inputs and str(css) in inputs
    generated.write_text("development types", encoding="utf8")
    assert _inputs_unchanged({"inputHashes": inputs})
    config.write_text("unexpected authored drift", encoding="utf8")
    assert not _inputs_unchanged({"inputHashes": inputs})
