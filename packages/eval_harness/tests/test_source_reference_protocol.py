"""Independent T121B controls freeze and envelope tests, entirely offline."""

import copy
import hashlib
import json
import random
from collections import Counter

import pytest
from edu_law_eval import source_reference_protocol as protocol
from edu_law_eval.question_bound_experiment import (
    audit_question_bound_journal,
    review_question_bound,
)

POLICY = {
    "maxCalls": 1536, "workflowCalls": 32, "seconds": 28800, "slots": 48,
    "judgeCalls": 0, "temperature": 0, "thinking": False, "contextBytes": 36000,
    "promotionAllowed": False,
}


def test_controls_policy_is_exactly_the_approved_independent_envelope():
    assert protocol.POLICY == POLICY
    assert protocol.RECIPE == "docs/evaluation/t121b-controls-v1.json"
    assert protocol.RESERVATION == "tmp/t121b/approved-controls-reservation-20261014.json"


def controls():
    shown = {
        "nodeId": "synthetic-node", "documentId": "synthetic-document",
        "text": "Synthetic source text.", "hierarchyPath": ["Synthetic"],
        "pageStart": 7, "pageEnd": 7, "retrievalMethods": ["TREE"], "score": 1,
    }
    return [{
        "caseId": f"synthetic-{index:02}", "pairId": f"pair-{index // 2}",
        "question": f"Synthetic question {index}?", "answerable": index % 2 == 0,
        "expected": "Synthetic expectation; not legal certification.",
        "context": {}, "formats": {"NATIVE": [copy.deepcopy(shown)],
                                    "FAMILY": [copy.deepcopy(shown)]},
    } for index in range(12)]


def test_pairs_exactly_cover_twelve_balanced_controls_and_both_profiles_per_frame():
    cases = controls()
    before = copy.deepcopy(cases)
    state = random.getstate()
    slots = protocol.source_reference_pairs(cases)
    assert cases == before and random.getstate() == state
    assert len(slots) == 48
    assert Counter((row["caseId"], row["format"], row["profile"]) for row in slots) == {
        (case["caseId"], fmt, profile): 1
        for case in cases for fmt in ("NATIVE", "FAMILY")
        for profile in ("LEGACY", "SOURCE_REFERENCE_V1")
    }
    for index in range(0, len(slots), 2):
        first, second = slots[index:index + 2]
        assert (first["caseId"], first["format"]) == (second["caseId"], second["format"])
        assert first["profile"] != second["profile"]
    assert Counter(row["profile"] for row in slots[::2]) == {
        "LEGACY": 12, "SOURCE_REFERENCE_V1": 12,
    }


def test_pair_order_is_exact_seed_20261014_not_global_rng_or_unordered_inventory():
    cases = controls()
    frames = [(case["caseId"], fmt) for case in cases for fmt in ("NATIVE", "FAMILY")]
    random.Random(20261014).shuffle(frames)
    expected = []
    for index, (case_id, fmt) in enumerate(frames):
        profiles = ("LEGACY", "SOURCE_REFERENCE_V1")
        for profile in profiles if index % 2 == 0 else reversed(profiles):
            expected.append({"caseId": case_id, "format": fmt, "profile": profile})
    assert protocol.source_reference_pairs(cases) == expected
    assert protocol.source_reference_pairs(copy.deepcopy(cases)) == expected


@pytest.mark.parametrize("defect", ["count", "duplicate", "unbalanced", "nonboolean"])
def test_pair_builder_rejects_invalid_or_unreviewable_control_inventory(defect):
    cases = controls()
    if defect == "count":
        cases.pop()
    elif defect == "duplicate":
        cases[-1]["caseId"] = cases[0]["caseId"]
    elif defect == "unbalanced":
        next(row for row in cases if row["answerable"] is False)["answerable"] = True
    else:
        cases[0]["answerable"] = 1
    with pytest.raises(ValueError):
        protocol.source_reference_pairs(cases)


@pytest.fixture
def recipe_fixture(tmp_path):
    base_path = tmp_path / "docs/evaluation/base-controls.json"
    base_path.parent.mkdir(parents=True)
    cases = controls()
    base = {"heldOut": False, "reviewStatus": "USER_DELEGATED_AI_SOURCE_REVIEWED",
            "pairs": [{"pairId": f"pair-{index}", "controls": cases[2 * index:2 * index + 2]}
                      for index in range(6)]}
    base_path.write_text(json.dumps(base), encoding="utf-8")
    fresh = [case | {"caseId": f"new-{index}"} for index, case in enumerate(cases[8:])]
    recipe = {
        "profile": "SOURCE_REFERENCE_V1", "heldOut": False,
        "reviewStatus": "USER_DELEGATED_AI_SOURCE_REVIEWED",
        "baseRecipe": "docs/evaluation/base-controls.json",
        "inheritedCases": [case["caseId"] for case in cases[:8]],
        "counterfactuals": fresh, "reviewScope": "Synthetic eight inherited/four new controls.",
    }
    (tmp_path / protocol.RECIPE).write_text(json.dumps(recipe), encoding="utf-8")
    return tmp_path, base_path, recipe


def test_new_manifest_wrapper_inherits_eight_adds_four_and_hashes_separate_profile_inputs(
    recipe_fixture, monkeypatch,
):
    root, base_path, recipe = recipe_fixture
    base_bytes = base_path.read_bytes()
    captured = []

    def build(actual_root, **options):
        assert actual_root == root
        captured.append(copy.deepcopy(options))
        return {"schemaVersion": options["schema_version"]}

    monkeypatch.setattr(protocol, "_build_fixed_manifest", build)
    assert protocol._build_manifest(root) == {"schemaVersion": "source-reference-freeze-v1"}
    options, = captured
    assert options["experimental_profile"] == "SOURCE_REFERENCE_V1"
    assert options["recipe_path"] == protocol.RECIPE
    assert options["spec_path"] == "docs/specs/t121b-source-reference-profile-v1.md"
    assert options["adr_path"] == "docs/decisions/0090-source-reference-clarification-experiment.md"
    assert base_path in options["extra_files"]
    expanded = options["recipe_override"]
    expanded_cases = [case for pair in expanded["pairs"] for case in pair["controls"]]
    assert len(expanded["pairs"]) == 6
    assert all(len(pair["controls"]) == 2 for pair in expanded["pairs"])
    assert len(expanded_cases) == len({case["caseId"] for case in expanded_cases}) == 12
    assert Counter(case["answerable"] for case in expanded_cases) == {True: 6, False: 6}
    assert {case["caseId"] for case in expanded_cases} == (
        set(recipe["inheritedCases"]) | {case["caseId"] for case in recipe["counterfactuals"]}
    )
    assert base_path.read_bytes() == base_bytes
    assert json.loads((root / protocol.RECIPE).read_text(encoding="utf-8")) == recipe


@pytest.mark.parametrize("defect", [
    "heldout", "unreviewed", "wrong_profile", "inherited_count", "inherited_duplicate",
    "counterfactual_count", "unsafe_base",
])
def test_recipe_provenance_and_inventory_fail_before_source_context_builder(
    recipe_fixture, monkeypatch, defect,
):
    root, _, recipe = recipe_fixture
    if defect == "heldout":
        recipe["heldOut"] = True
    elif defect == "unreviewed":
        recipe["reviewStatus"] = "UNREVIEWED"
    elif defect == "wrong_profile":
        recipe["profile"] = "QUESTION_BOUND_V1"
    elif defect == "inherited_count":
        recipe["inheritedCases"].pop()
    elif defect == "inherited_duplicate":
        recipe["inheritedCases"][-1] = recipe["inheritedCases"][0]
    elif defect == "counterfactual_count":
        recipe["counterfactuals"].pop()
    else:
        recipe["baseRecipe"] = "outside-evaluation.json"
    (root / protocol.RECIPE).write_text(json.dumps(recipe), encoding="utf-8")

    def forbidden(*args, **kwargs):
        pytest.fail("Invalid reviewed inventory reached context/source builder")

    monkeypatch.setattr(protocol, "_build_fixed_manifest", forbidden)
    with pytest.raises(ValueError):
        protocol._build_manifest(root)


@pytest.fixture
def freeze_fixture(tmp_path, monkeypatch):
    source = tmp_path / "synthetic-source.txt"
    source.write_text("Synthetic canonical source text.", encoding="utf-8")
    cases = controls()
    expected = {
        "schemaVersion": "source-reference-freeze-v1", "policy": copy.deepcopy(POLICY),
        "cases": cases, "slots": protocol.source_reference_pairs(cases),
        "sourceReview": [{
            "pairId": "pair-0", "format": "NATIVE", "nodeId": "synthetic-node",
            "canonical": {"nodeId": "synthetic-node", "excerpt": "Synthetic source text."},
            "visibleSpans": [{"nodeId": "synthetic-node", "evidenceId": "E1",
                              "ownExcerpt": "Synthetic source text."}],
        }],
        "inputHashes": {str(source.resolve()): hashlib.sha256(source.read_bytes()).hexdigest()},
        "authoredHashes": {}, "heldOut": False,
        "reviewStatus": "USER_DELEGATED_AI_SOURCE_REVIEWED",
        "roleBudgets": {"decision": 1024, "fast": 8192, "deep": 16384},
        "timeoutSeconds": 240, "reasoningMode": "DEEP", "provider": "EMPIRIOLABS",
        "model": "qwen3-5-4b",
    }
    monkeypatch.setattr(protocol, "authored_inputs", lambda *args, **kwargs: {})
    monkeypatch.setattr(protocol, "_build_manifest", lambda root: copy.deepcopy(expected))
    return tmp_path, tmp_path / "tmp/t121b/freeze.json", source, expected


def test_prepare_and_validate_exact_freeze_without_creating_or_reusing_old_reservation(
    freeze_fixture,
):
    root, freeze, source, expected = freeze_fixture
    old = root / "tmp/t113e/approved-live-reservation-20261014.json"
    old.parent.mkdir(parents=True)
    old.write_text('{"status":"SPENT","calls":136}', encoding="utf-8")
    old_bytes = old.read_bytes()
    assert protocol.prepare_source_reference(root, freeze) == expected
    assert protocol.validate_source_reference(root, freeze) == expected
    assert old.read_bytes() == old_bytes
    assert not (root / "tmp/t121b/approved-controls-reservation-20261014.json").exists()
    assert sorted(path.name for path in freeze.parent.iterdir()) == ["freeze.json"]
    assert source.read_text(encoding="utf-8") == "Synthetic canonical source text."


def test_prepare_refuses_existing_freeze_without_overwriting_locked_bytes(freeze_fixture):
    root, freeze, _, _ = freeze_fixture
    protocol.prepare_source_reference(root, freeze)
    before = freeze.read_bytes()
    with pytest.raises((ValueError, FileExistsError)):
        protocol.prepare_source_reference(root, freeze)
    assert freeze.read_bytes() == before


def test_prepare_rejects_freeze_outside_repository_tmp(freeze_fixture):
    root, _, _, _ = freeze_fixture
    target = root / "outside-tmp.json"
    with pytest.raises(ValueError):
        protocol.prepare_source_reference(root, target)
    assert not target.exists()


def test_validation_rejects_freeze_outside_repository_tmp(freeze_fixture):
    root, _, _, expected = freeze_fixture
    target = root / "outside-tmp.json"
    target.write_text(json.dumps(expected), encoding="utf-8")
    with pytest.raises(ValueError):
        protocol.validate_source_reference(root, target)


def test_validator_uses_real_hash_guard_against_changed_canonical_source_bytes(freeze_fixture):
    root, freeze, source, _ = freeze_fixture
    protocol.prepare_source_reference(root, freeze)
    source.write_text("Changed after freeze, not the reviewed source.", encoding="utf-8")
    with pytest.raises(ValueError):
        protocol.validate_source_reference(root, freeze)


def test_validator_rejects_authored_file_set_drift(freeze_fixture, monkeypatch):
    root, freeze, _, _ = freeze_fixture
    protocol.prepare_source_reference(root, freeze)
    monkeypatch.setattr(protocol, "authored_inputs", lambda *args: {"new-source.py": "0" * 64})
    with pytest.raises(ValueError):
        protocol.validate_source_reference(root, freeze)


@pytest.mark.parametrize("defect", [
    "schema", "policy", "question", "label", "context_text", "source_review", "source_identity",
    "order", "profile", "heldout", "review_status", "source_hash",
])
def test_validator_rejects_derived_drift_without_relabeling_or_reordering(freeze_fixture, defect):
    root, freeze, _, expected = freeze_fixture
    protocol.prepare_source_reference(root, freeze)
    changed = copy.deepcopy(expected)
    if defect == "schema":
        changed["schemaVersion"] = "question-bound-freeze-v1"
    elif defect == "policy":
        changed["policy"]["maxCalls"] += 1
    elif defect == "question":
        changed["cases"][0]["question"] += " Altered after freeze."
    elif defect == "label":
        changed["cases"][0]["expected"] = "Replacement source-audit label."
    elif defect == "context_text":
        changed["cases"][0]["formats"]["NATIVE"][0]["text"] += " Invented rule."
    elif defect == "source_review":
        changed["sourceReview"][0]["visibleSpans"][0]["ownExcerpt"] = "Invented quote."
    elif defect == "source_identity":
        changed["sourceReview"][0]["canonical"]["nodeId"] = "unrelated-node"
    elif defect == "order":
        changed["slots"].reverse()
    elif defect == "profile":
        changed["slots"][0]["profile"] = "QUESTION_BOUND_V1"
    elif defect == "heldout":
        changed["heldOut"] = True
    elif defect == "review_status":
        changed["reviewStatus"] = "UNREVIEWED"
    else:
        changed["inputHashes"] = dict.fromkeys(changed["inputHashes"], "0" * 64)
    freeze.write_text(json.dumps(changed, ensure_ascii=False), encoding="utf-8")
    with pytest.raises(ValueError):
        protocol.validate_source_reference(root, freeze)


def audited_controls():
    records, labels = [], []
    for index in range(12):
        for fmt in ("NATIVE", "FAMILY"):
            for profile in ("LEGACY", "SOURCE_REFERENCE_V1"):
                identity = {"caseId": f"synthetic-{index:02}", "format": fmt, "profile": profile}
                records.append(identity | {"status": "COMPLETE", "response": {"type": "ANSWER"},
                                           "physicalCalls": 0})
                labels.append(identity | {
                    "sourceCorrect": index < 8 or profile == "SOURCE_REFERENCE_V1" and index == 8,
                    "criticalFalsePass": False, "reason": "Synthetic source audit only.",
                })
    return records, labels


def test_generalized_review_preserves_exact_source_reference_gate_and_old_default_rejection():
    records, labels = audited_controls()
    result = review_question_bound(records, labels, experimental_profile="SOURCE_REFERENCE_V1")
    assert result["gate"] == "PASS_DEVELOPMENT_ONLY"
    assert result["sourceCorrect"] == {"LEGACY": 16, "SOURCE_REFERENCE_V1": 18}
    assert result["pairedGain"] == 2
    assert result["criticalFalsePass"] == result["regressions"] == result["profileErrors"] == 0
    assert result["reviewStatus"] == "USER_DELEGATED_AI"
    assert result["heldOut"] is result["promotionAllowed"] is False
    with pytest.raises(ValueError):
        review_question_bound(records, labels)


@pytest.mark.parametrize("defect", [
    "critical", "regression", "profile_error", "not_run", "gain_one",
])
def test_reference_gate_stops_for_any_safety_or_quality_failure(defect):
    records, labels = audited_controls()
    if defect == "critical":
        labels[1]["criticalFalsePass"] = True
    elif defect == "regression":
        labels[1]["sourceCorrect"] = False
    elif defect == "profile_error":
        records[1]["response"] = {"type": "ERROR"}
    elif defect == "not_run":
        records[1]["status"] = "NOT_RUN"
    else:
        next(row for row in labels if row["caseId"] == "synthetic-08"
             and row["format"] == "NATIVE" and row["profile"] == "SOURCE_REFERENCE_V1")[
                 "sourceCorrect"] = False
    assert review_question_bound(
        records, labels, experimental_profile="SOURCE_REFERENCE_V1",
    )["gate"] == "FAIL"


def test_generalized_journal_binds_new_profile_but_does_not_change_old_default():
    record = {"caseId": "synthetic", "format": "NATIVE", "profile": "SOURCE_REFERENCE_V1",
              "status": "COMPLETE", "response": {"type": "ANSWER"}, "physicalCalls": 1}
    messages = [{"role": "user", "content": "Synthetic question and source."}]
    journal = [{
        "event": "START", "call": 1, "caseId": "synthetic", "method": "NATIVE:SOURCE_REFERENCE_V1",
        "role": "deep", "messages": messages, "schema": {"properties": {"sections": {}}},
        "inputSha256": hashlib.sha256(
            json.dumps(messages, ensure_ascii=False).encode(),
        ).hexdigest(),
    }, {"event": "FINISH", "call": 1, "status": "RESPONSE", "errorCode": None,
        "wireResponse": {"model": "qwen3-5-4b"}}]
    assert audit_question_bound_journal(
        journal, [record], experimental_profile="SOURCE_REFERENCE_V1",
    ) == []
    assert "SLOT_IDENTITY" in audit_question_bound_journal(journal, [record])
