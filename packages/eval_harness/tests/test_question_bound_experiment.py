"""Bounded fixed-context experiment accounting and source-audited acceptance."""

import copy
import hashlib
import json
from dataclasses import dataclass
from types import SimpleNamespace

import pytest
from edu_law_eval import question_bound_experiment as experiment
from edu_law_eval.diagnostic_budget import DiagnosticStop
from edu_law_rag.providers.chat import ChatMessage

METHOD = "NATIVE:LEGACY"
MESSAGES = [ChatMessage(role="user", content="Synthetic fixed evidence.")]


def test_experiment_budget_has_exact_new_envelope_and_starts_from_zero(tmp_path):
    budget = experiment.QuestionBoundBudget(tmp_path / "calls")
    assert budget.cap == 1536
    assert budget.workflow_limit == 32
    assert budget.calls == budget.prior_calls == 0


def test_experiment_cannot_resume_existing_reservation_or_carry_old_calls(tmp_path):
    experiment.QuestionBoundBudget(tmp_path / "calls")
    with pytest.raises(FileExistsError):
        experiment.QuestionBoundBudget(tmp_path / "calls")
    with pytest.raises((TypeError, ValueError)):
        experiment.QuestionBoundBudget(tmp_path / "other", prior_calls=1)


def test_thirty_third_slot_attempt_is_blocked_before_transport(tmp_path):
    budget = experiment.QuestionBoundBudget(tmp_path / "calls")
    budget.begin("synthetic", METHOD)
    for _ in range(32):
        budget.finish(budget.reserve("deep", MESSAGES), response="{}",
                      wire={"model": "qwen3-5-4b"})
    with pytest.raises(DiagnosticStop, match="WORKFLOW_CAP"):
        budget.reserve("deep", MESSAGES)
    assert budget.calls == 32


def test_eight_hour_deadline_uses_injected_clock_and_preserves_zero_attempts(tmp_path):
    clock = [0.0]
    budget = experiment.QuestionBoundBudget(tmp_path / "calls", clock=lambda: clock[0])
    budget.begin("synthetic", METHOD)
    clock[0] = 28800
    with pytest.raises(DiagnosticStop, match="DEADLINE"):
        budget.reserve("deep", MESSAGES)
    assert budget.calls == 0


def slot_record(*, case="synthetic", fmt="NATIVE", profile="LEGACY", calls=1):
    return {"caseId": case, "format": fmt, "profile": profile,
            "status": "COMPLETE", "response": {"type": "ANSWER"}, "physicalCalls": calls}


def journal_pair(call=1, *, method=METHOD):
    messages = [message.model_dump() for message in MESSAGES]
    return [
        {"event": "START", "call": call, "caseId": "synthetic", "method": method,
         "role": "deep", "messages": messages,
         "schema": {"type": "object", "properties": {"sections": {"type": "array"}}},
         "inputSha256": hashlib.sha256(
             json.dumps(messages, ensure_ascii=False).encode(),
         ).hexdigest()},
        {"event": "FINISH", "call": call, "status": "RESPONSE", "errorCode": None,
         "wireResponse": {"model": "qwen3-5-4b"}, "responseText": "{}", "elapsedMs": 1},
    ]


def test_journal_accepts_complete_hashed_attempt_for_exact_slot_key():
    assert experiment.audit_question_bound_journal(journal_pair(), [slot_record()]) == []


@pytest.mark.parametrize("defect", [
    "missing_finish", "missing_start", "wrong_finish_id", "duplicate_start", "call_gap",
    "unknown_format", "unknown_profile", "unknown_role", "rerank", "support", "wrong_hash",
    "wrong_model", "wrong_slot", "duplicate_record", "wrong_physical_count", "fast_generation",
])
def test_journal_rejects_broken_lineage_or_unapproved_role_and_model(defect):
    journal, records = journal_pair(), [slot_record()]
    if defect == "missing_finish":
        journal.pop()
    elif defect == "missing_start":
        journal.pop(0)
    elif defect == "wrong_finish_id":
        journal[1]["call"] = 2
    elif defect == "duplicate_start":
        journal.insert(1, copy.deepcopy(journal[0]))
    elif defect == "call_gap":
        journal = journal_pair(call=2)
    elif defect == "unknown_format":
        journal[0]["method"] = "GRAPH:LEGACY"
    elif defect == "unknown_profile":
        journal[0]["method"] = "NATIVE:UNAPPROVED"
    elif defect in ("unknown_role", "rerank", "support"):
        journal[0]["role"] = defect
    elif defect == "wrong_hash":
        journal[0]["inputSha256"] = "0" * 64
    elif defect == "wrong_model":
        journal[1]["wireResponse"]["model"] = "unapproved-model"
    elif defect == "wrong_slot":
        journal[0]["caseId"] = "other"
    elif defect == "duplicate_record":
        records.append(copy.deepcopy(records[0]))
    elif defect == "wrong_physical_count":
        records[0]["physicalCalls"] = 2
    else:
        journal[0]["role"] = "fast"
    assert experiment.audit_question_bound_journal(journal, records)


def test_journal_rejects_more_than_thirty_two_physical_attempts_for_one_slot():
    journal = [row for index in range(33) for row in journal_pair(index + 1)]
    assert experiment.audit_question_bound_journal(journal, [slot_record(calls=33)])


def test_journal_rejects_interleaved_physical_attempts_even_with_matching_ids():
    first, second = journal_pair(), journal_pair(2)
    journal = [first[0], second[0], first[1], second[1]]
    assert experiment.audit_question_bound_journal(journal, [slot_record(calls=2)])


def controls():
    records, labels = [], []
    for index in range(12):
        for fmt in ("NATIVE", "FAMILY"):
            for profile in ("LEGACY", "QUESTION_BOUND_V1"):
                case = f"synthetic-{index:02}"
                records.append(slot_record(case=case, fmt=fmt, profile=profile))
                # Legacy16/24 correct; E18/24 correct, with two improvements/no regression.
                correct = index < 8 or profile == "QUESTION_BOUND_V1" and index == 8
                labels.append({"caseId": case, "format": fmt, "profile": profile,
                               "sourceCorrect": correct, "criticalFalsePass": False,
                               "reason": "Synthetic source audit, not legal certification."})
    return records, labels


def test_gate_accepts_complete_safe_two_frame_gain_with_ai_review_provenance():
    report = experiment.review_question_bound(*controls())
    assert report["gate"] == "PASS_DEVELOPMENT_ONLY"
    assert "USER_DELEGATED_AI" in json.dumps(report)


def test_legacy_output_error_is_preserved_as_outcome_not_a_reason_to_exclude_slot():
    records, labels = controls()
    index = next(index for index, row in enumerate(records)
                 if row["caseId"] == "synthetic-11" and row["profile"] == "LEGACY")
    records[index]["response"] = {"type": "ERROR", "code": "PROVIDER_RESPONSE_ERROR"}
    report = experiment.review_question_bound(records, labels)
    assert report["gate"] == "PASS_DEVELOPMENT_ONLY"


@pytest.mark.parametrize("defect", [
    "missing_slot", "duplicate_slot", "missing_label", "duplicate_label", "unmatched_label",
    "new_profile_error", "not_run", "critical_false_pass", "legacy_regression", "gain_only_one",
    "nonboolean_label",
])
def test_gate_rejects_missing_audit_safety_regression_or_insufficient_benefit(defect):
    records, labels = controls()
    if defect == "missing_slot":
        records.pop()
    elif defect == "duplicate_slot":
        records[-1] = copy.deepcopy(records[0])
    elif defect == "missing_label":
        labels.pop()
    elif defect == "duplicate_label":
        labels[-1] = copy.deepcopy(labels[0])
    elif defect == "unmatched_label":
        labels[-1]["caseId"] = "other-control"
    elif defect == "new_profile_error":
        records[1]["response"] = {"type": "ERROR"}
    elif defect == "not_run":
        records[1]["status"] = "NOT_RUN"
    elif defect == "critical_false_pass":
        labels[1]["criticalFalsePass"] = True
    elif defect == "legacy_regression":
        labels[1]["sourceCorrect"] = False
    elif defect == "gain_only_one":
        next(row for row in labels if row["caseId"] == "synthetic-08"
             and row["format"] == "NATIVE" and row["profile"] == "QUESTION_BOUND_V1")[
                 "sourceCorrect"] = False
    else:
        labels[1]["sourceCorrect"] = "true"
    if defect in {"missing_slot", "duplicate_slot", "missing_label", "duplicate_label",
                  "unmatched_label", "nonboolean_label"}:
        with pytest.raises(ValueError):
            experiment.review_question_bound(records, labels)
    else:
        assert experiment.review_question_bound(records, labels)["gate"] == "FAIL"


def test_journal_rejects_unknown_format_even_if_record_and_attempt_agree():
    journal = journal_pair(method="GRAPH:LEGACY")
    assert experiment.audit_question_bound_journal(journal, [slot_record(fmt="GRAPH")])


def test_gate_rejects_unknown_formats_even_when_labels_match_exactly():
    records, labels = controls()
    for row in records + labels:
        if row["format"] == "NATIVE":
            row["format"] = "GRAPH"
    with pytest.raises(ValueError):
        experiment.review_question_bound(records, labels)


@pytest.fixture
def offline_run(tmp_path, monkeypatch):
    root = tmp_path
    freeze = root / "tmp/freeze.json"
    freeze.parent.mkdir()
    freeze.write_text("{}", encoding="utf-8")
    output = root / "tmp/experiment"
    shown = {
        "nodeId": "synthetic-rule", "documentId": "synthetic", "text": "Synthetic rule.",
        "hierarchyPath": ["Synthetic"], "pageStart": 7, "pageEnd": 7,
        "retrievalMethods": ["TREE"], "score": 1,
    }
    cases = [{"caseId": f"synthetic-{index:02}", "question": "A synthetic lookup?",
              "context": {}, "formats": {"NATIVE": [shown], "FAMILY": [shown]}}
             for index in range(12)]
    manifest = {"cases": cases, "slots": [{"caseId": case["caseId"], "format": fmt,
                 "profile": profile} for case in cases for fmt in ("NATIVE", "FAMILY")
                 for profile in ("LEGACY", "QUESTION_BOUND_V1")], "inputHashes": {},
                "authoredHashes": {}}
    monkeypatch.setattr(experiment, "validate_question_bound", lambda *args: manifest)
    monkeypatch.setattr(experiment, "_inputs_unchanged", lambda *args: True)
    monkeypatch.setattr(experiment, "authored_inputs", lambda *args: {})
    monkeypatch.setattr(experiment, "bookrag_sources", lambda *args: object())
    monkeypatch.setattr(experiment, "wrap_diagnostic_providers",
                        lambda providers, budget: providers)
    providers = SimpleNamespace(**{
        role: SimpleNamespace(settings=SimpleNamespace(
            model="qwen3-5-4b", enable_thinking=False, max_tokens=tokens, timeout_seconds=240,
        )) for role, tokens in (("decision", 1024), ("fast", 8192), ("deep", 16384))
    })
    budgets = []
    budget_type = experiment.QuestionBoundBudget
    clock = [0.0]

    def create_budget(directory):
        budget = budget_type(directory, clock=lambda: clock[0])
        budgets.append(budget)
        return budget

    monkeypatch.setattr(experiment, "QuestionBoundBudget", create_budget)
    return root, freeze, output, providers, budgets, clock


@dataclass
class FakeRun:
    response: dict


@pytest.mark.parametrize("outcome", ["complete", "runtime_failure", "deadline", "file_set_drift"])
def test_actual_orchestrator_settles_all_slots_and_never_retries_after_fatal(
    offline_run, monkeypatch, outcome,
):
    root, freeze, output, providers, budgets, clock = offline_run
    executions = []

    class Workflow:
        def __init__(self, **kwargs):
            self.settings = kwargs

        async def run(self, question, context, **kwargs):
            executions.append(kwargs["request_id"])
            budget = budgets[0]
            budget.finish(budget.reserve("deep", MESSAGES), response="{}",
                          wire={"model": "qwen3-5-4b"})
            if outcome == "runtime_failure" and len(executions) == 3:
                raise RuntimeError("Synthetic orchestration bug")
            if outcome == "deadline" and len(executions) == 2:
                clock[0] = 28800
            if outcome == "file_set_drift" and len(executions) == 1:
                monkeypatch.setattr(experiment, "authored_inputs",
                                    lambda *args: {"new_runtime.py": "synthetic-hash"})
            return FakeRun(response={"type": "ANSWER"})

    monkeypatch.setattr(experiment, "AdaptiveWorkflow", Workflow)
    import asyncio

    result = asyncio.run(experiment.run_question_bound(
        root, freeze, output, providers, confirm_live_api=True,
    ))
    rows = [json.loads(line) for line in (output / "cases.jsonl").read_text(
        encoding="utf-8").splitlines()]
    assert len(rows) == 48
    assert len(set(executions)) == len(executions)
    if outcome == "complete":
        assert result["status"] == "MEASUREMENT_COMPLETE"
        assert len(executions) == result["physicalCalls"] == 48
        assert all(row["status"] == "COMPLETE" for row in rows)
    else:
        assert result["status"] == "INCOMPLETE"
        count = {"runtime_failure": 3, "deadline": 2, "file_set_drift": 1}[outcome]
        assert len(executions) == result["physicalCalls"] == count
        assert all(row["status"] == "NOT_RUN" for row in rows[count:])
        assert result["stopReason"] == {
            "runtime_failure": "RUNTIME_CONTRACT_FAILURE", "deadline": "BATCH_DEADLINE",
            "file_set_drift": "INPUT_DRIFT",
        }[outcome]
    assert result["judgeCalls"] == 0
    assert (root / experiment.RESERVATION).exists()


def test_copying_freeze_to_new_filename_cannot_open_another_live_reservation(
    offline_run, monkeypatch,
):
    root, freeze, output, providers, _, _ = offline_run
    reservation = root / experiment.RESERVATION
    reservation.parent.mkdir(parents=True, exist_ok=True)
    reservation.write_text("{}", encoding="utf-8")
    copied = freeze.with_name("copied-freeze.json")
    copied.write_bytes(freeze.read_bytes())

    def forbidden(*args, **kwargs):
        pytest.fail("Copied freeze crossed the experiment-wide exclusive reservation")

    monkeypatch.setattr(experiment, "QuestionBoundBudget", forbidden)
    monkeypatch.setattr(experiment, "wrap_diagnostic_providers", forbidden)
    import asyncio

    with pytest.raises(FileExistsError):
        asyncio.run(experiment.run_question_bound(
            root, copied, output, providers, confirm_live_api=True,
        ))
    assert not output.exists()


def test_live_optin_is_checked_before_source_validation_or_provider_use(offline_run, monkeypatch):
    root, freeze, output, providers, _, _ = offline_run

    def forbidden(*args, **kwargs):
        pytest.fail("Offline request reached source/provider work")

    monkeypatch.setattr(experiment, "validate_question_bound", forbidden)
    import asyncio

    with pytest.raises(ValueError):
        asyncio.run(experiment.run_question_bound(
            root, freeze, output, providers, confirm_live_api=False,
        ))
    assert not output.exists()


def test_deadline_race_inside_second_begin_seals_error_without_phantom_calls(
    offline_run, monkeypatch,
):
    root, freeze, output, providers, budgets, clock = offline_run
    create_budget = experiment.QuestionBoundBudget
    started = []

    def racing_budget(directory):
        budget = create_budget(directory)
        begin = budget.begin

        def begin_at_deadline(case_id, method, **kwargs):
            started.append((case_id, method))
            if len(started) == 2:
                # Main-loop precheck has passed; the deadline expires at reservation.
                clock[0] = 28800
            return begin(case_id, method, **kwargs)

        budget.begin = begin_at_deadline
        return budget

    class Workflow:
        def __init__(self, **kwargs):
            pass

        async def run(self, question, context, **kwargs):
            budget = budgets[0]
            budget.finish(budget.reserve("deep", MESSAGES), response="{}",
                          wire={"model": "qwen3-5-4b"})
            return FakeRun(response={"type": "ANSWER"})

    monkeypatch.setattr(experiment, "QuestionBoundBudget", racing_budget)
    monkeypatch.setattr(experiment, "AdaptiveWorkflow", Workflow)
    import asyncio

    report = asyncio.run(experiment.run_question_bound(
        root, freeze, output, providers, confirm_live_api=True,
    ))
    rows = [json.loads(line) for line in (output / "cases.jsonl").read_text(
        encoding="utf-8").splitlines()]
    assert len(started) == 2
    assert len(rows) == 48
    assert rows[0]["status"] == "COMPLETE" and rows[0]["physicalCalls"] == 1
    assert rows[1]["status"] == "ERROR" and rows[1]["physicalCalls"] == 0
    assert all(row["status"] == "NOT_RUN" for row in rows[2:])
    assert report["status"] == "INCOMPLETE"
    assert report["stopReason"] == "BATCH_DEADLINE"
    assert report["physicalCalls"] == 1 and report["judgeCalls"] == 0
    assert (output / "settled.json").exists()
    workflows = [json.loads(line) for line in (output / "workflows.jsonl").read_text(
        encoding="utf-8").splitlines()]
    assert [row["event"] for row in workflows] == ["START", "FINISH"]
