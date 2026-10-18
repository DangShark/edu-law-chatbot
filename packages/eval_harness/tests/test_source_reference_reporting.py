"""New-profile audit reuses the sealed, blinded owner without weakening old gates."""

import json

import pytest
from edu_law_eval.baseline_comparison import _digest
from edu_law_eval.question_bound_reporting import (
    finalize_question_bound_audit,
    prepare_question_bound_audit,
)
from test_question_bound_reporting import saved_run as inherited_saved_run
from test_question_bound_reporting import write_json


@pytest.fixture
def reference_run(tmp_path):
    saved_run = inherited_saved_run.__wrapped__(tmp_path)
    for name in ("manifest.json", "cases.jsonl"):
        path = saved_run / name
        path.write_text(path.read_text(encoding="utf-8").replace(
            "QUESTION_BOUND_V1", "SOURCE_REFERENCE_V1",
        ), encoding="utf-8")
    seal = json.loads((saved_run / "settled.json").read_text(encoding="utf-8"))
    seal["artifactHashes"] = {name: _digest(saved_run / name) for name in seal["artifactHashes"]}
    write_json(saved_run / "settled.json", seal)
    return saved_run


@pytest.mark.parametrize("defect", [None, "critical", "binding", "packet"])
def test_reference_audit_preserves_blinding_lineage_and_quality_gate(reference_run, defect):
    output = reference_run
    assert prepare_question_bound_audit(output, experimental_profile="SOURCE_REFERENCE_V1") == {
        "auditRows": 48, "blindedProfile": True,
    }
    packet_path = output / "source-audit-packet.json"
    packet = json.loads(packet_path.read_text(encoding="utf-8"))
    assert "SOURCE_REFERENCE_V1" not in json.dumps(packet)
    assert "LEGACY" not in json.dumps(packet)
    bindings_path = output / "source-audit-bindings.json"
    bindings = json.loads(bindings_path.read_text(encoding="utf-8"))
    labels = []
    for row in bindings["rows"]:
        index = int(row["caseId"].rsplit("-", 1)[1])
        labels.append({
            "auditId": row["auditId"], "sourceCorrect": index < 8 or (
                row["profile"] == "SOURCE_REFERENCE_V1" and index == 8),
            "criticalFalsePass": defect == "critical" and row["profile"] == "SOURCE_REFERENCE_V1",
            "reason": "Synthetic source-audited label.",
        })
    labels_path = output / "labels.json"
    write_json(labels_path, {"reviewStatus": "USER_DELEGATED_AI",
                            "packetSha256": _digest(packet_path), "rows": labels})
    if defect == "binding":
        bindings["rows"][0]["profile"] = "UNKNOWN"
        write_json(bindings_path, bindings)
    elif defect == "packet":
        packet["rows"][0]["expected"] = "Tampered after freeze."
        write_json(packet_path, packet)
    if defect in {"binding", "packet"}:
        with pytest.raises(ValueError):
            finalize_question_bound_audit(
                output, labels_path, experimental_profile="SOURCE_REFERENCE_V1",
            )
        assert not (output / "quality-report.json").exists()
    else:
        result = finalize_question_bound_audit(
            output, labels_path, experimental_profile="SOURCE_REFERENCE_V1",
        )
        assert result["gate"] == ("FAIL" if defect else "PASS_DEVELOPMENT_ONLY")
        assert result["sourceCorrect"] == {"LEGACY": 16, "SOURCE_REFERENCE_V1": 18}
        assert result["pairedGain"] == 2
        assert result["judgeCalls"] == 0 and not result["defaultEnabled"]
