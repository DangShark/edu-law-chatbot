from pathlib import Path

import pytest
from edu_law_eval.answer_led_protocol import build_manifest, control_slots, validate_freeze
from edu_law_eval.diagnostic_budget import DiagnosticBudget

ROOT = Path(__file__).resolve().parents[3]


def test_real_control_inventory_source_bindings_and_all_negative_probes_are_structurally_clean():
    manifest = build_manifest(ROOT)
    assert len(manifest["cases"]) == 24 and len(manifest["probes"]) == 24
    assert len(manifest["slots"]) == 96
    assert manifest["policy"]["stageACalls"] == 48
    assert manifest["policy"]["stageBCalls"] == 3072
    assert len({p["pairId"] for p in manifest["probes"]}) >= 8
    assert control_slots(manifest["cases"]) == manifest["slots"]
    assert len(manifest["sourceReview"]) >= 24


def test_new_stage_budgets_do_not_change_old_envelopes(tmp_path):
    a = DiagnosticBudget(tmp_path / "a", "ANSWER_LED_SAFETY")
    b = DiagnosticBudget(tmp_path / "b", "ANSWER_LED_CONTROLS")
    old = DiagnosticBudget(tmp_path / "old", "PRESENTATION")
    assert (a.cap, a.workflow_limit, b.cap, b.workflow_limit) == (48, 2, 3072, 32)
    assert (old.cap, old.workflow_limit) == (80, 6)


def test_unknown_or_missing_freeze_fails_before_network(tmp_path):
    with pytest.raises(ValueError):
        validate_freeze(ROOT, tmp_path / "nonexistent")


def test_t134_preserves_frozen_controls_and_runtime_but_has_separate_identity():
    import hashlib
    import json
    import zipfile

    original = json.loads((ROOT / "tmp/t130c/freeze-20261015.json").read_text("utf-8"))
    freeze = ROOT / "tmp/t134/freeze-20261015.json"
    assert hashlib.sha256(freeze.read_bytes()).hexdigest() == (
        "2ef34a01fde8aa44df0ee55d5a61e64c6e0ad8e7fbea0846ac94c5997fa0fb27"
    )
    current = json.loads(freeze.read_text("utf-8"))
    assert current["experiment"] == "T134"
    assert current["auditTransport"] == "BOUND_FILE_V1"
    assert current["auditTimeoutSeconds"] == 900
    assert current["mechanismParity"]["unchangedInputs"] == 39
    for key in ("cases", "slots", "probes", "sourceReview", "policy"):
        assert json.loads(json.dumps(current[key])) == original[key]
    protected = {path: sha for path, sha in original["inputHashes"].items()
                 if "/workflow/" in path.replace("\\", "/")
                 or path.replace("\\", "/").endswith("docs/evaluation/t130c-controls-v1.json")}
    assert len(protected) == 39
    archive = ROOT / "tmp/t134/authored-source-20261015.zip"
    assert hashlib.sha256(archive.read_bytes()).hexdigest() == (
        "3e3e4e2ea7b1b9686e94806de6c9f5698944d38daaa8e7243a5a2d7bde017ed0"
    )
    with zipfile.ZipFile(archive) as snapshot:
        for path, sha in protected.items():
            saved = snapshot.read(Path(path).relative_to(ROOT).as_posix())
            assert hashlib.sha256(saved).hexdigest() == sha


def test_t134_cannot_be_recreated_on_current_changed_workflow_source():
    # T135 legitimately changes opt-in workflow source. The old mechanism freeze
    # must still reject it, even though the production default remains LEGACY.
    with pytest.raises(ValueError, match="mechanism/recipe changed"):
        build_manifest(ROOT, experiment="T134")


def test_unapproved_experiment_cannot_create_new_cap():
    with pytest.raises(ValueError, match="experiment"):
        build_manifest(ROOT, experiment="T135")


def test_new_identity_does_not_reset_old_reservation_and_requires_new_a(tmp_path):
    from edu_law_eval.answer_led_experiment import require_safety_pass
    from edu_law_eval.answer_led_protocol import reservation_path

    old = reservation_path(tmp_path, "A")
    old.parent.mkdir(parents=True)
    old.write_text("{}", encoding="utf-8")
    new = reservation_path(tmp_path, "A", "T134")
    assert old != new and not new.exists()
    with pytest.raises(FileNotFoundError):
        require_safety_pass(tmp_path, tmp_path / "tmp/missing-a", "sha", experiment="T134")
    assert old.read_text("utf-8") == "{}"
