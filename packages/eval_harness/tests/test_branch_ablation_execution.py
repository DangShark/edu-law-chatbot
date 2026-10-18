"""Write-ahead branch budgets and role/attempt lineage without live providers."""

import copy
import hashlib
import json

import pytest
from edu_law_eval import branch_ablation_execution
from edu_law_eval.diagnostic_budget import DiagnosticStop
from edu_law_rag.providers.chat import ChatMessage, ProviderTimeoutError

VARIANT = "A_ADAPTIVE"
MESSAGES = [ChatMessage(role="user", content="Dữ liệu kiểm thử tổng hợp.")]


@pytest.mark.parametrize("batch,cap", [("SMOKE", 256), ("DEVELOPMENT", 6400)])
def test_branch_budget_has_fresh_protocol_caps_and_no_prior_usage(tmp_path, batch, cap):
    budget = branch_ablation_execution.BranchBudget(tmp_path / "calls", batch)
    assert budget.cap == cap
    assert budget.workflow_limit == 32
    assert budget.calls == budget.prior_calls == 0


@pytest.mark.parametrize("batch", ["FIXED_EVIDENCE", "SHARED_CONTRACT", "UNKNOWN"])
def test_other_experiment_budget_types_cannot_create_branch_reservation(tmp_path, batch):
    with pytest.raises(ValueError):
        branch_ablation_execution.BranchBudget(tmp_path / "calls", batch)
    assert not (tmp_path / "calls").exists()


def test_branch_budget_reserves_thirty_two_calls_before_refusing_next(tmp_path):
    budget = branch_ablation_execution.BranchBudget(tmp_path / "calls", "SMOKE")
    budget.begin("synthetic", VARIANT)
    for _ in range(32):
        call = budget.reserve("deep", MESSAGES)
        budget.finish(call, response="{}", wire={"model": "qwen3-5-4b"})
    with pytest.raises(DiagnosticStop, match="WORKFLOW_CAP"):
        budget.reserve("deep", MESSAGES)
    assert budget.calls == 32
    rows = [json.loads(line) for line in budget.journal.read_text(encoding="utf-8").splitlines()]
    assert len([row for row in rows if row["event"] == "START"]) == 32
    assert len([row for row in rows if row["event"] == "FINISH"]) == 32


def test_branch_smoke_cap_cannot_inherit_old_three_hundred_twenty_budget(tmp_path):
    budget = branch_ablation_execution.BranchBudget(tmp_path / "calls", "SMOKE")
    for index in range(8):
        budget.begin(f"case-{index}", VARIANT)
        for _ in range(32):
            budget.finish(budget.reserve("deep", MESSAGES), response="{}",
                          wire={"model": "qwen3-5-4b"})
        budget.end()
    budget.begin("extra", VARIANT)
    with pytest.raises(DiagnosticStop, match="BATCH_CAP"):
        budget.reserve("deep", MESSAGES)
    assert budget.calls == 256


def test_model_drift_stops_next_reservation_after_saving_wire_evidence(tmp_path):
    budget = branch_ablation_execution.BranchBudget(tmp_path / "calls", "SMOKE")
    budget.begin("synthetic", VARIANT)
    budget.finish(budget.reserve("deep", MESSAGES), response="{}",
                  wire={"model": "different-model"})
    with pytest.raises(DiagnosticStop, match="MODEL_DRIFT"):
        budget.reserve("deep", MESSAGES)
    assert budget.calls == 1
    assert "different-model" in budget.journal.read_text(encoding="utf-8")


def test_existing_output_directory_is_not_a_resume_authorization(tmp_path):
    directory = tmp_path / "calls"
    branch_ablation_execution.BranchBudget(directory, "SMOKE")
    with pytest.raises(FileExistsError):
        branch_ablation_execution.BranchBudget(directory, "SMOKE")


def test_prior_call_or_elapsed_carry_is_not_exposed_by_branch_budget(tmp_path):
    for parameter in ({"prior_calls": 1}, {"prior_elapsed_seconds": 1}):
        with pytest.raises((TypeError, ValueError)):
            branch_ablation_execution.BranchBudget(tmp_path / "calls", "SMOKE", **parameter)


@pytest.mark.parametrize("role", ["rerank", "support"])
def test_disabled_roles_are_stopped_before_creating_start_record(tmp_path, role):
    budget = branch_ablation_execution.BranchBudget(tmp_path / "calls", "SMOKE")
    budget.begin("synthetic", VARIANT)
    with pytest.raises(DiagnosticStop, match="DISABLED_ROLE"):
        budget.reserve(role, MESSAGES)
    assert budget.calls == 0


def test_transport_streak_stops_after_three_failed_physical_calls(tmp_path):
    budget = branch_ablation_execution.BranchBudget(tmp_path / "calls", "SMOKE")
    for index in range(3):
        budget.begin(f"synthetic-{index}", VARIANT)
        budget.finish(budget.reserve("deep", MESSAGES), error=ProviderTimeoutError("hidden"))
        budget.end()
    with pytest.raises(DiagnosticStop, match="TRANSPORT_STREAK"):
        budget.begin("next", VARIANT)
    assert budget.calls == 3


def test_inherited_eight_hour_deadline_blocks_transport_without_new_attempt(tmp_path):
    budget = branch_ablation_execution.BranchBudget(tmp_path / "calls", "SMOKE")
    budget.begin("synthetic", VARIANT)
    budget.clock = lambda: budget.started + 28800
    with pytest.raises(DiagnosticStop, match="DEADLINE"):
        budget.reserve("deep", MESSAGES)
    assert budget.calls == 0


def journal_pair(*, call=1, role="deep", method=VARIANT):
    messages = [message.model_dump() for message in MESSAGES]
    start = {
        "event": "START", "call": call, "caseId": "synthetic", "method": method,
        "role": role, "messages": messages,
        "schema": {"type": "object", "properties": {"sections": {"type": "array"}}},
        "inputSha256": hashlib.sha256(
            json.dumps(messages, ensure_ascii=False).encode(),
        ).hexdigest(),
    }
    finish = {
        "event": "FINISH", "call": call, "status": "RESPONSE", "errorCode": None,
        "wireResponse": {"model": "qwen3-5-4b"}, "elapsedMs": 1, "responseText": "{}",
    }
    return [start, finish]


def records():
    return [{"caseId": "synthetic", "method": VARIANT, "status": "COMPLETE"}]


def test_journal_audit_accepts_complete_hashed_deep_role_pair():
    assert branch_ablation_execution.audit_branch_journal(journal_pair(), records(), 256) == []


@pytest.mark.parametrize("defect", [
    "missing_finish", "missing_start", "wrong_finish_id", "duplicate_start", "unknown_variant",
    "unknown_role", "rerank", "support", "wrong_hash", "fast_generation", "model_drift",
    "record_pair_mismatch", "cap_exceeded",
])
def test_journal_audit_rejects_attempt_and_role_contract_violations(defect):
    journal = journal_pair()
    outcomes = records()
    cap = 256
    if defect == "missing_finish":
        journal.pop()
    elif defect == "missing_start":
        journal.pop(0)
    elif defect == "wrong_finish_id":
        journal[1]["call"] = 2
    elif defect == "duplicate_start":
        journal.insert(1, copy.deepcopy(journal[0]))
    elif defect == "unknown_variant":
        journal[0]["method"] = "B3_GRAPH"
    elif defect == "unknown_role":
        journal[0]["role"] = "new-unapproved-role"
    elif defect in ("rerank", "support"):
        journal[0]["role"] = defect
    elif defect == "wrong_hash":
        journal[0]["inputSha256"] = "0" * 64
    elif defect == "fast_generation":
        journal[0]["role"] = "fast"
    elif defect == "model_drift":
        journal[1]["wireResponse"]["model"] = "different-model"
    elif defect == "record_pair_mismatch":
        outcomes[0]["caseId"] = "other-case"
    else:
        cap = 0
    assert branch_ablation_execution.audit_branch_journal(journal, outcomes, cap)


def test_journal_audit_rejects_more_than_thirty_two_attempts_for_one_workflow():
    journal = [row for index in range(33) for row in journal_pair(call=index + 1)]
    assert branch_ablation_execution.audit_branch_journal(journal, records(), 256)


def test_writer_keeps_locked_slot_identity_and_remaining_not_run_on_dispatch_drift(
    tmp_path, monkeypatch,
):
    import asyncio

    slot = {"caseId": "synthetic", "method": "A_ADAPTIVE"}
    plan = [slot, {"caseId": "synthetic", "method": "T_HIERARCHY"}]
    monkeypatch.setattr(branch_ablation_execution, "validate_branch_protocol",
                        lambda root: {"smokePairs": plan})

    async def bad_dispatch(*args, **kwargs):
        return {"method": "B3_GRAPH", "methodIdentity": "B3_GRAPH"}

    monkeypatch.setattr(branch_ablation_execution, "run_branch_case", bad_dispatch)
    output = tmp_path / "run"
    budget = branch_ablation_execution.BranchBudget(output, "SMOKE")
    report = asyncio.run(branch_ablation_execution.write_branch_batch(
        repository_root=tmp_path, output_dir=output, suite=object(),
        cases=[{"caseId": "synthetic", "caseType": "DIRECT", "question": "Synthetic?"}],
        manifest={"methods": ["B2_HYBRID"], "inputHashes": {}}, budget=budget,
    ))
    rows = [json.loads(line) for line in (output / "cases.jsonl").read_text(
        encoding="utf-8").splitlines()]
    assert [{key: row[key] for key in ("caseId", "method")} for row in rows] == plan
    assert rows[0]["status"] == "ERROR" and rows[1]["status"] == "NOT_RUN"
    assert report["gate"] == "FAIL" and report["physicalCalls"] == 0
