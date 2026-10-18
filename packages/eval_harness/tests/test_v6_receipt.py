import hashlib
import json

import pytest
from edu_law_eval import v6_receipt


def _write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value), encoding="utf8")
    return hashlib.sha256(path.read_bytes()).hexdigest()


@pytest.fixture
def approved(tmp_path, monkeypatch):
    protocol = tmp_path / v6_receipt.PROTOCOL_DIR
    smoke = tmp_path / v6_receipt.SMOKE_DIR
    source = tmp_path / "runtime.py"
    _write(source, {"unchanged": True})
    inputs = {str(source): hashlib.sha256(source.read_bytes()).hexdigest()}
    receipt = {"inputHashes": inputs, "baselineRoot": str(tmp_path / "baselines")}
    pins = {}
    values = {
        "protocol-manifest.json": {"sampleSha256": "sample"},
        "v6-runtime-freeze.json": receipt,
    }
    for name, value in values.items():
        path = protocol / name
        pins[path.relative_to(tmp_path).as_posix()] = _write(path, value)
    manifest = {"executionProfile": "v6", "batch": "SMOKE",
                "approval": v6_receipt.APPROVAL, "v6FreezeSha256":
                pins[(protocol / "v6-runtime-freeze.json").relative_to(tmp_path).as_posix()]}
    report = {"gate": "PASS_DIAGNOSTIC_ONLY", "status": "COMPLETE",
              "physicalCalls": 54, "diagnosticIssues": []}
    for name, value in (("manifest.json", manifest), ("report.json", report)):
        path = smoke / name
        pins[path.relative_to(tmp_path).as_posix()] = _write(path, value)
    for name in ("cases.jsonl", "attempts.jsonl"):
        path = smoke / name
        path.write_text('{}\n', encoding="utf8")
        pins[path.relative_to(tmp_path).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
    _write(protocol / "v6-smoke-reservation.json", {
        "freezeSha256": manifest["v6FreezeSha256"], "output": str(smoke),
        "approval": v6_receipt.APPROVAL, "resumeAllowed": False,
    })
    monkeypatch.setattr(v6_receipt, "APPROVED_HASHES", pins)
    monkeypatch.setattr(v6_receipt, "validate_v6_freeze", lambda root, protocol: receipt)
    monkeypatch.setattr(v6_receipt, "review_v6_smoke", lambda *args: {
        "gate": "PASS_DIAGNOSTIC_ONLY", "diagnosticIssues": [],
    })
    return tmp_path, protocol, smoke, source


def test_exact_approved_receipt_replays_before_acceptance(approved):
    root, _, _, _ = approved
    assert v6_receipt.validate_v6_receipt(root)["physicalCalls"] == 54


@pytest.mark.parametrize("name", ["manifest.json", "report.json", "cases.jsonl", "attempts.jsonl"])
def test_altered_receipt_rejected_even_if_it_still_claims_pass(approved, name):
    root, _, smoke, _ = approved
    (smoke / name).write_text('{"gate":"PASS_DIAGNOSTIC_ONLY"}', encoding="utf8")
    with pytest.raises(ValueError, match="identity"):
        v6_receipt.validate_v6_receipt(root)


def test_gate_is_recomputed_not_just_read_from_report(approved, monkeypatch):
    monkeypatch.setattr(v6_receipt, "review_v6_smoke", lambda *args: {
        "gate": "FAIL", "diagnosticIssues": ["MISSING_GROUNDED_DRAFT_METHOD"],
    })
    with pytest.raises(ValueError, match="gate"):
        v6_receipt.validate_v6_receipt(approved[0])


@pytest.mark.parametrize("field,value", [
    ("resumeAllowed", True), ("freezeSha256", "another-freeze"),
    ("output", "another-run"), ("approval", "v5"),
])
def test_reservation_cannot_be_rebound(approved, field, value):
    root, protocol, _, _ = approved
    path = protocol / "v6-smoke-reservation.json"
    data = json.loads(path.read_text(encoding="utf8"))
    data[field] = value
    _write(path, data)
    with pytest.raises(ValueError, match="reservation"):
        v6_receipt.validate_v6_receipt(root)


def test_missing_or_unknown_receipt_fails_without_environment(tmp_path):
    with pytest.raises(ValueError, match="identity"):
        v6_receipt.validate_v6_receipt(tmp_path)


def test_another_profile_is_rejected_even_when_test_hash_is_updated(approved, monkeypatch):
    root, _, smoke, _ = approved
    path = smoke / "manifest.json"
    data = json.loads(path.read_text(encoding="utf8"))
    data["executionProfile"] = "v5"
    digest = _write(path, data)
    monkeypatch.setitem(v6_receipt.APPROVED_HASHES, path.relative_to(root).as_posix(), digest)
    with pytest.raises(ValueError, match="profile"):
        v6_receipt.validate_v6_receipt(root)
