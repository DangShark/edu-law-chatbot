import json

import pytest
from edu_law_eval.diagnostic_budget import DiagnosticBudget, DiagnosticStop
from edu_law_eval.diagnostic_continuation import continuation_inputs, pending_smoke_slots
from edu_law_eval.diagnostic_protocol import diagnostic_pairs
from test_diagnostic_protocol import cases


def test_continuation_runs_only_six_not_run_slots_no_best_of():
    rows = diagnostic_pairs(cases(), "SMOKE")
    saved = [row | {"status": "COMPLETE" if i < 4 else "NOT_RUN"}
             for i, row in enumerate(rows)]
    assert pending_smoke_slots(cases(), saved) == rows[4:]
    saved[1]["status"] = "ERROR"
    with pytest.raises(ValueError):
        pending_smoke_slots(cases(), saved)


def test_continuation_rejects_missing_or_duplicate_saved_pairs():
    rows = diagnostic_pairs(cases(), "SMOKE")
    saved = [row | {"status": "COMPLETE" if i < 4 else "NOT_RUN"}
             for i, row in enumerate(rows)]
    for bad in (saved[:-1], saved[:-1] + [saved[0]]):
        with pytest.raises(ValueError):
            pending_smoke_slots(cases(), bad)


def test_counter_and_deadline_are_carried_not_reset(tmp_path):
    clock = [100.0]
    budget = DiagnosticBudget(tmp_path / "carry", "SMOKE", prior_calls=20,
                              prior_elapsed_seconds=28799, clock=lambda: clock[0])
    budget.begin("pending", "ADAPTIVE")
    call = budget.reserve("deep", [])
    budget.finish(call, response="{}")
    assert call == 21 and budget.calls == 21 and budget.prior_calls == 20
    clock[0] += 1.1
    with pytest.raises(DiagnosticStop, match="DEADLINE"):
        budget.reserve("deep", [])
    assert budget.calls == 21
    rows = [json.loads(line) for line in budget.journal.read_text().splitlines()]
    assert rows[0]["call"] == rows[1]["call"] == 21


def test_only_allowlisted_harness_drift_can_be_linked(tmp_path):
    import hashlib

    harness = tmp_path / "packages/eval_harness/src/edu_law_eval/diagnostic_budget.py"
    core = tmp_path / "packages/rag_engine/src/edu_law_rag/workflow/grounded.py"
    for path in (harness, core):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("old", encoding="utf8")
    old = hashlib.sha256(b"old").hexdigest()
    manifest = {"inputHashes": {str(harness): old, str(core): old.upper()}}
    assert continuation_inputs(tmp_path, manifest) == []
    harness.write_text("new harness", encoding="utf8")
    changes = continuation_inputs(tmp_path, manifest)
    assert changes[0]["path"] == str(harness)
    core.write_text("changed prompt", encoding="utf8")
    with pytest.raises(ValueError, match="non-harness"):
        continuation_inputs(tmp_path, manifest)
