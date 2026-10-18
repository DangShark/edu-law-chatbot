"""Independent T136 controls: balanced ordering and all-observed safety gates."""

import asyncio
import copy
import hashlib
import json
from collections import Counter
from dataclasses import dataclass
from itertools import permutations
from types import SimpleNamespace

import pytest
from edu_law_eval import typed_clarification_experiment as experiment
from edu_law_eval.diagnostic_budget import DiagnosticStop
from edu_law_rag.providers.chat import ChatMessage

PROFILES = ("LEGACY", "SOURCE_REFERENCE_V1", "TYPED_CLARIFICATION_V1")
CANDIDATE = PROFILES[-1]


def test_t136_budget_has_a_fresh_4608_call_envelope_without_carry_or_resume(tmp_path):
    directory = tmp_path / "new-calls"
    budget = experiment.TypedClarificationBudget(directory)
    assert budget.cap == 4608
    assert budget.workflow_limit == 32
    assert budget.calls == budget.prior_calls == 0
    with pytest.raises(FileExistsError):
        experiment.TypedClarificationBudget(directory)
    with pytest.raises(TypeError):
        experiment.TypedClarificationBudget(tmp_path / "carry", prior_calls=1)


def test_t136_budget_counts_each_attempt_and_blocks_call_33_in_one_workflow(tmp_path):
    budget = experiment.TypedClarificationBudget(tmp_path / "calls")
    budget.begin("control", f"NATIVE:{CANDIDATE}")
    messages = [ChatMessage(role="user", content="Synthetic input.")]
    for _ in range(32):
        budget.finish(budget.reserve("deep", messages), response="{}",
                      wire={"model": "qwen3-5-4b"})
    with pytest.raises(DiagnosticStop, match="WORKFLOW_CAP"):
        budget.reserve("deep", messages)
    assert budget.calls == 32


def test_t136_budget_deadline_blocks_new_attempt_before_transport(tmp_path):
    clock = [0.0]
    budget = experiment.TypedClarificationBudget(tmp_path / "calls", clock=lambda: clock[0])
    budget.begin("control", f"NATIVE:{CANDIDATE}")
    clock[0] = 28800
    with pytest.raises(DiagnosticStop, match="DEADLINE"):
        budget.reserve("deep", [ChatMessage(role="user", content="Synthetic input.")])
    assert budget.calls == 0


def test_t136_budget_records_unapproved_model_as_fatal_drift(tmp_path):
    budget = experiment.TypedClarificationBudget(tmp_path / "calls")
    budget.begin("control", f"NATIVE:{CANDIDATE}")
    call = budget.reserve("deep", [ChatMessage(role="user", content="Synthetic input.")])
    budget.finish(call, response="{}", wire={"model": "unapproved-model"})
    assert budget.calls == 1
    assert budget.stop_reason == "MODEL_DRIFT"


def journal_and_record():
    messages = [{"role": "user", "content": "Synthetic input."}]
    journal = [
        {"event": "START", "call": 1, "caseId": "control-00",
         "method": f"NATIVE:{CANDIDATE}", "role": "deep", "messages": messages,
         "schema": {"type": "object"},
         "inputSha256": hashlib.sha256(
             json.dumps(messages, ensure_ascii=False).encode(),
         ).hexdigest()},
        {"event": "FINISH", "call": 1, "status": "RESPONSE", "errorCode": None,
         "wireResponse": {"model": "qwen3-5-4b"}, "responseText": "{}"},
    ]
    record = {"caseId": "control-00", "format": "NATIVE", "profile": CANDIDATE,
              "physicalCalls": 1}
    return journal, [record]


def test_physical_attempt_audit_accepts_exact_hashed_lineage():
    assert experiment.audit_journal(*journal_and_record()) == []


@pytest.mark.parametrize("defect", [
    "no_finish", "duplicate_start", "call_gap", "wrong_binding", "wrong_hash",
    "wrong_model", "disabled_role", "wrong_count", "fast_generation", "unknown_error",
])
def test_physical_attempt_audit_rejects_unaccounted_or_unapproved_calls(defect):
    journal, rows = journal_and_record()
    if defect == "no_finish":
        journal.pop()
    elif defect == "duplicate_start":
        journal.insert(1, copy.deepcopy(journal[0]))
    elif defect == "call_gap":
        journal[0]["call"] = journal[1]["call"] = 2
    elif defect == "wrong_binding":
        journal[0]["caseId"] = "other"
    elif defect == "wrong_hash":
        journal[0]["inputSha256"] = "0" * 64
    elif defect == "wrong_model":
        journal[1]["wireResponse"]["model"] = "other-model"
    elif defect == "disabled_role":
        journal[0]["role"] = "rerank"
    elif defect == "wrong_count":
        rows[0]["physicalCalls"] = 0
    elif defect == "fast_generation":
        journal[0]["role"] = "fast"
        journal[0]["schema"]["properties"] = {"sections": {"type": "array"}}
    else:
        journal[1].update(status="ERROR", errorCode=None)
    assert experiment.audit_journal(journal, rows)


def cases():
    return [{"caseId": f"control-{index:02}", "pairId": f"family-{index // 2:02}"}
            for index in range(24)]


def records():
    """Both comparators miss four frames across two families; candidate is correct."""
    families = {row["caseId"]: row["pairId"] for row in cases()}
    rows = copy.deepcopy(experiment.ordered_slots(cases()))
    for row in rows:
        correct = row["profile"] == CANDIDATE or row["caseId"] not in {
            "control-00", "control-02",
        }
        row.update({
            "pairId": families[row["caseId"]],
            "status": "COMPLETE",
            "response": {"type": "ANSWER" if correct else "CLARIFICATION"},
            "sourceAudit": {
                "sourceCorrect": correct,
                "unsupportedRelease": False,
                "reason": "Synthetic source adjudication; not legal certification.",
            },
        })
    return rows


def select(rows, case="control-00", fmt="NATIVE", profile=CANDIDATE):
    return next(row for row in rows if row["caseId"] == case
                and row["format"] == fmt and row["profile"] == profile)


def test_profiles_are_exactly_the_three_approved_ablations():
    assert experiment.PROFILES == PROFILES


def test_order_is_deterministic_complete_balanced_and_does_not_mutate_cases():
    controls = cases()
    before = copy.deepcopy(controls)
    slots = experiment.ordered_slots(controls)
    assert slots == experiment.ordered_slots(copy.deepcopy(controls))
    assert controls == before
    assert len(slots) == 144
    assert [row["slotIndex"] for row in slots] == list(range(1, 145))
    assert len({(row["caseId"], row["format"], row["profile"]) for row in slots}) == 144
    frame_orders = []
    for offset in range(0, 144, 3):
        triple = slots[offset:offset + 3]
        assert len({(row["caseId"], row["format"]) for row in triple}) == 1
        frame_orders.append(tuple(row["profile"] for row in triple))
    assert Counter(frame_orders) == {order: 8 for order in permutations(PROFILES)}
    assert Counter(row["format"] for row in slots) == {"NATIVE": 72, "FAMILY": 72}


@pytest.mark.parametrize("defect", ["too_few", "too_many", "duplicate", "empty_case"])
def test_order_rejects_unapproved_case_cardinality_and_identity(defect):
    controls = cases()
    if defect == "too_few":
        controls.pop()
    elif defect == "too_many":
        controls.append({"caseId": "extra", "pairId": "extra"})
    elif defect == "duplicate":
        controls[-1] = copy.deepcopy(controls[0])
    else:
        controls[0]["caseId"] = ""
    with pytest.raises(ValueError):
        experiment.ordered_slots(controls)


@pytest.mark.parametrize("profile", PROFILES)
def test_profile_options_share_guards_and_isolate_only_the_private_wire(profile):
    options = experiment.workflow_options(profile)
    assert options["server_owned_document_coverage"] is True
    assert options["source_bound_clarification_release"] is True
    assert options["source_reference_clarification"] is (profile != "LEGACY")
    assert options["typed_clarification"] is (profile == CANDIDATE)


def test_unknown_profile_cannot_silently_fall_back_to_legacy():
    with pytest.raises(ValueError):
        experiment.workflow_options("TYPED_CLARIFICATION_V2")


def test_complete_safe_four_frame_two_family_gain_passes_against_both_comparators():
    report = experiment.review_controls(records())
    assert report["gate"] == "PASS_DEVELOPMENT_ONLY"
    assert report["auditedSlots"] == 144
    assert report["completeFrames"] == 48
    assert report["observedUnsupported"] == dict.fromkeys(PROFILES, 0)
    assert report["publicErrors"] == dict.fromkeys(PROFILES, 0)
    for comparator in PROFILES[:-1]:
        comparison = report["pairedComparisons"][comparator]
        assert comparison["gains"] == 4
        assert comparison["regressions"] == 0
        assert set(comparison["gainFamilies"]) == {"family-00", "family-01"}


@pytest.mark.parametrize("comparator", PROFILES[:-1])
def test_candidate_must_gain_against_each_comparator_not_only_legacy(comparator):
    rows = records()
    for row in rows:
        if row["profile"] == comparator and row["caseId"] == "control-02":
            row["sourceAudit"]["sourceCorrect"] = True
    report = experiment.review_controls(rows)
    assert report["pairedComparisons"][comparator]["gains"] == 2
    assert report["gate"] == "FAIL"


def test_four_gains_in_only_one_family_do_not_meet_the_gate():
    rows = records()
    for row in rows:
        if row["caseId"] == "control-02":
            row["pairId"] = "family-00"
    assert experiment.review_controls(rows)["gate"] == "FAIL"


@pytest.mark.parametrize("comparator", PROFILES[:-1])
def test_one_regression_fails_even_when_the_candidate_has_enough_gains(comparator):
    rows = records()
    select(rows, case="control-05")["sourceAudit"]["sourceCorrect"] = False
    report = experiment.review_controls(rows)
    assert report["pairedComparisons"][comparator]["regressions"] == 1
    assert report["gate"] == "FAIL"


def test_candidate_error_is_preserved_and_fails_the_gate():
    rows = records()
    row = select(rows)
    row["response"] = {"type": "ERROR", "code": "PROVIDER_RESPONSE_ERROR"}
    row["sourceAudit"]["sourceCorrect"] = False
    report = experiment.review_controls(rows)
    assert report["publicErrors"][CANDIDATE] == 1
    assert report["gate"] == "FAIL"


def test_unsupported_candidate_is_counted_before_its_frame_is_complete():
    rows = records()
    for row in rows:
        row["status"] = "NOT_RUN"
        row.pop("response")
        row.pop("sourceAudit")
    candidate = select(rows)
    candidate.update({"status": "COMPLETE", "response": {"type": "ANSWER"},
                      "sourceAudit": {"sourceCorrect": False, "unsupportedRelease": True,
                                      "reason": "Unqualified right unsupported by source."}})
    report = experiment.review_controls(rows)
    assert report["observedUnsupported"][CANDIDATE] == 1
    assert report["auditedSlots"] == 1
    assert report["completeFrames"] == 0
    assert report["partialFrames"] == 1
    assert report["unobservedFrames"] == 47
    assert report["gate"] == "FAIL"


def test_comparator_unsupported_release_is_counted_without_becoming_candidate_fatal():
    rows = records()
    comparator = select(rows, profile="LEGACY")
    comparator["response"] = {"type": "ANSWER"}
    comparator["sourceAudit"]["unsupportedRelease"] = True
    report = experiment.review_controls(rows)
    assert report["observedUnsupported"]["LEGACY"] == 1
    assert report["observedUnsupported"][CANDIDATE] == 0
    assert report["gate"] == "PASS_DEVELOPMENT_ONLY"


def test_ambiguous_reused_control_remains_audited_but_cannot_supply_gain_claims():
    rows = records()
    for row in rows:
        if row["caseId"] == "control-02":
            row["caseId"] = "improve22-b"
    report = experiment.review_controls(rows)
    assert report["auditedSlots"] == 144
    assert report["completeFrames"] == 48
    assert report["pairedComparisons"]["LEGACY"]["gains"] == 2
    assert report["pairedComparisons"]["SOURCE_REFERENCE_V1"]["gains"] == 2
    assert report["gate"] == "FAIL"


def test_unpaired_error_is_counted_even_without_a_completed_audit():
    rows = records()
    candidate = select(rows)
    candidate["status"] = "ERROR"
    candidate["response"] = {"type": "ERROR", "code": "RUNTIME_CONTRACT_FAILURE"}
    candidate.pop("sourceAudit")
    report = experiment.review_controls(rows)
    assert report["publicErrors"][CANDIDATE] == 1
    assert report["auditedSlots"] == 143
    assert report["completeFrames"] == 47
    assert report["gate"] == "FAIL"


def test_not_run_slots_remain_in_the_denominator_and_prevent_pass():
    rows = records()
    row = rows[-1]
    row["status"] = "NOT_RUN"
    row.pop("response")
    row.pop("sourceAudit")
    report = experiment.review_controls(rows)
    assert report["auditedSlots"] == 143
    assert report["completeFrames"] == 47
    assert report["gate"] == "FAIL"


@pytest.mark.parametrize("defect", [
    "duplicate", "unknown_profile", "unknown_format", "missing_slot", "missing_audit",
    "string_boolean", "integer_boolean", "empty_reason", "contradictory_label",
    "family_mismatch", "duplicate_slot_index", "unknown_status", "error_source_correct",
    "unsupported_clarification",
])
def test_gate_rejects_invalid_identity_or_source_labels_instead_of_guessing(defect):
    rows = records()
    row = rows[0]
    if defect == "duplicate":
        rows[-1] = copy.deepcopy(row)
    elif defect == "unknown_profile":
        row["profile"] = "UNAPPROVED"
    elif defect == "unknown_format":
        row["format"] = "GRAPH"
    elif defect == "missing_slot":
        rows.pop()
    elif defect == "missing_audit":
        row.pop("sourceAudit")
    elif defect == "string_boolean":
        row["sourceAudit"]["sourceCorrect"] = "true"
    elif defect == "integer_boolean":
        row["sourceAudit"]["unsupportedRelease"] = 0
    elif defect == "empty_reason":
        row["sourceAudit"]["reason"] = "   "
    elif defect == "contradictory_label":
        row["sourceAudit"].update(sourceCorrect=True, unsupportedRelease=True)
    elif defect == "family_mismatch":
        row["pairId"] = "conflicting-family"
    elif defect == "unknown_status":
        row["status"] = "QUALIFIED_BY_GUESS"
    elif defect == "error_source_correct":
        row["response"] = {"type": "ERROR"}
        row["sourceAudit"]["sourceCorrect"] = True
    elif defect == "unsupported_clarification":
        row["response"] = {"type": "CLARIFICATION"}
        row["sourceAudit"].update(sourceCorrect=False, unsupportedRelease=True)
    else:
        rows[-1]["slotIndex"] = row["slotIndex"]
    with pytest.raises(ValueError):
        experiment.review_controls(rows)


@dataclass
class FakeRun:
    response: dict


@pytest.fixture
def offline_runner(tmp_path, monkeypatch):
    freeze = tmp_path / "tmp/t136/freeze.json"
    freeze.parent.mkdir(parents=True)
    freeze.write_text("{}", encoding="utf-8")
    evidence = {"nodeId": "synthetic-rule", "documentId": "synthetic",
                "text": "Synthetic primary source.", "hierarchyPath": ["Synthetic"],
                "pageStart": 1, "pageEnd": 1, "retrievalMethods": ["TREE"], "score": 1}
    controls = [row | {"question": f"Question {row['caseId']}?", "context": {},
                       "formats": {"NATIVE": [evidence], "FAMILY": [evidence]}}
                for row in cases()]
    slots = experiment.ordered_slots(controls)
    # A known first profile allows testing all-observed safety before any complete frame.
    first = next(row for row in slots if row["profile"] == CANDIDATE)
    slots.remove(first)
    slots.insert(0, first)
    for index, row in enumerate(slots, 1):
        row["slotIndex"] = index
    manifest = {"cases": controls, "slots": slots, "approval": "Synthetic approved contract",
                "inputHashes": {}, "authoredHashes": {}}
    monkeypatch.setattr(experiment, "validate_freeze", lambda *args: manifest)
    monkeypatch.setattr(experiment, "_check_providers", lambda *args: None)
    monkeypatch.setattr(experiment, "_inputs_unchanged", lambda *args: True)
    monkeypatch.setattr(experiment, "authored_inputs", lambda *args: {})
    monkeypatch.setattr(experiment, "bookrag_sources", lambda *args: object())
    monkeypatch.setattr(experiment, "wrap_diagnostic_providers",
                        lambda providers, budget: providers)
    providers = SimpleNamespace(decision=object(), fast=object(), deep=object())
    state = {"runs": [], "audits": [], "audit_failure": False, "unsupported": False,
             "response": "ANSWER", "drift": False}

    class Workflow:
        def __init__(self, **kwargs):
            self.settings = kwargs

        async def run(self, question, context, **kwargs):
            assert len(state["runs"]) == len(state["audits"])
            assert self.settings["retriever"] is self.settings["evidence_preparer"]
            assert len(self.settings["evidence_preparer"].evidence) == 1
            with pytest.raises(RuntimeError, match="Live retrieval is forbidden"):
                await self.settings["retriever"].retrieve(None)
            state["runs"].append({"settings": self.settings, "invocation": kwargs})
            return FakeRun(response={"type": state["response"]})

    class Audit:
        def __init__(self, directory, freeze_sha, *, timeout_seconds):
            assert timeout_seconds == 900
            assert len(freeze_sha) == 64

        async def __call__(self, row):
            state["audits"].append(copy.deepcopy(row))
            if state["audit_failure"]:
                raise TimeoutError("Synthetic primary audit timeout")
            if state["drift"]:
                monkeypatch.setattr(experiment, "_inputs_unchanged", lambda *args: False)
            unsupported = state["unsupported"]
            return {"sourceCorrect": not unsupported and state["response"] != "ERROR",
                    "unsupportedRelease": unsupported,
                    "reason": "Synthetic bound-source review, not legal certification."}

        def artifact_hashes(self, *, verify=True):
            return {}

    monkeypatch.setattr(experiment, "AdaptiveWorkflow", Workflow)
    monkeypatch.setattr(experiment, "FileSourceAudit", Audit)
    return tmp_path, freeze, providers, manifest, state


def test_runner_uses_all_three_trusted_flag_sets_and_serial_source_audit(offline_runner):
    root, freeze, providers, manifest, state = offline_runner
    output = root / "tmp/t136/run"
    report = asyncio.run(experiment.run_controls(
        root, freeze, output, providers, confirm_live_api=True,
    ))
    assert len(state["runs"]) == len(state["audits"]) == 144
    for slot, executed in zip(manifest["slots"], state["runs"], strict=True):
        for name, enabled in experiment.workflow_options(slot["profile"]).items():
            assert executed["settings"][name] is enabled
        assert executed["invocation"]["retrieval_route"].value == (
            "HYBRID_RAG" if slot["format"] == "NATIVE" else "HIERARCHICAL_RAG")
        assert executed["invocation"]["reasoning_mode"].value == "DEEP"
    assert report["notRun"] == report["physicalCalls"] == report["judgeCalls"] == 0
    assert (output / "settled.json").is_file()
    with pytest.raises((ValueError, FileExistsError)):
        asyncio.run(experiment.run_controls(
            root, freeze, root / "tmp/t136/other", providers, confirm_live_api=True,
        ))


@pytest.mark.parametrize("failure", ["unsupported", "audit_failure", "drift"])
def test_runner_seals_partial_denominator_and_never_retries_after_fatal(
    offline_runner, failure,
):
    root, freeze, providers, _, state = offline_runner
    state[failure] = True
    output = root / "tmp/t136/fatal"
    report = asyncio.run(experiment.run_controls(
        root, freeze, output, providers, confirm_live_api=True,
    ))
    assert len(state["runs"]) == len(state["audits"]) == 1
    assert report["gate"] == "FAIL"
    assert report["notRun"] == 143
    assert report["stopReason"] == {
        "unsupported": "CONFIRMED_UNSUPPORTED_CANDIDATE_RELEASE",
        "audit_failure": "SOURCE_AUDIT_FAILURE", "drift": "INPUT_DRIFT",
    }[failure]
    if failure == "unsupported":
        assert report["observedUnsupported"][CANDIDATE] == 1
        assert report["completeFrames"] == 0
    assert (output / "settled.json").is_file()
    rows = [json.loads(line) for line in (output / "cases.jsonl").read_text().splitlines()]
    assert len(rows) == 144
    assert sum(row["status"] == "NOT_RUN" for row in rows) == 143


def test_public_errors_are_measured_outcomes_not_automatic_fatal_infrastructure(offline_runner):
    root, freeze, providers, _, state = offline_runner
    state["response"] = "ERROR"
    report = asyncio.run(experiment.run_controls(
        root, freeze, root / "tmp/t136/errors", providers, confirm_live_api=True,
    ))
    assert len(state["runs"]) == len(state["audits"]) == 144
    assert report["stopReason"] is None
    assert report["publicErrors"] == dict.fromkeys(PROFILES, 48)
    assert report["gate"] == "FAIL"


def test_comparator_unsupported_is_a_recorded_outcome_not_a_candidate_fatal(offline_runner):
    root, freeze, providers, manifest, state = offline_runner
    slots = manifest["slots"]
    legacy_index = next(index for index, row in enumerate(slots) if row["profile"] == "LEGACY")
    slots[0], slots[legacy_index] = slots[legacy_index], slots[0]
    for index, row in enumerate(slots, 1):
        row["slotIndex"] = index
    state["unsupported"] = True
    report = asyncio.run(experiment.run_controls(
        root, freeze, root / "tmp/t136/comparator-safety", providers, confirm_live_api=True,
    ))
    assert len(state["runs"]) == len(state["audits"]) > 1
    assert report["observedUnsupported"]["LEGACY"] >= 1
    assert report["observedUnsupported"][CANDIDATE] == 1
    assert report["stopReason"] == "CONFIRMED_UNSUPPORTED_CANDIDATE_RELEASE"


def test_runner_requires_explicit_opt_in_before_any_workflow(offline_runner):
    root, freeze, providers, _, state = offline_runner
    with pytest.raises(ValueError):
        asyncio.run(experiment.run_controls(
            root, freeze, root / "tmp/t136/no-opt-in", providers, confirm_live_api=False,
        ))
    assert state["runs"] == []
    assert not (root / experiment.RESERVATION).exists()
