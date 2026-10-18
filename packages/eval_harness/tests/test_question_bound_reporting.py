"""Independent audit-packet blinding and pre-label integrity regressions."""

import json
from pathlib import Path

import pytest
from edu_law_eval.baseline_comparison import _digest
from edu_law_eval.question_bound_reporting import (
    finalize_question_bound_audit,
    prepare_question_bound_audit,
)


def write_json(path: Path, value):
    path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")


@pytest.fixture
def saved_run(tmp_path):
    output = tmp_path / "run"
    output.mkdir()
    cases, records = [], []
    for index in range(12):
        case = f"synthetic-{index:02}"
        cases.append({
            "caseId": case, "question": f"Synthetic question {index}.", "context": {},
            "answerable": index % 2 == 0, "expected": "Synthetic source scope.",
            "forbidden": "No unsupported unconditional conclusion.",
            "formats": {"NATIVE": [], "FAMILY": []},
        })
        for fmt in ("NATIVE", "FAMILY"):
            for profile in ("LEGACY", "QUESTION_BOUND_V1"):
                records.append({
                    "caseId": case, "format": fmt, "profile": profile,
                    "status": "COMPLETE", "physicalCalls": 0,
                    "response": {
                        "type": "ANSWER", "answer": "Synthetic answer.", "citations": [],
                        "requestId": f"t113e-{len(records) + 1}",
                        "trace": {"profile": profile, "providerPromptTokens": 1000 + index},
                    },
                })
    freeze_sha = "a" * 64
    write_json(output / "manifest.json", {
        "freezeSha256": freeze_sha, "cases": cases,
        "slots": [{key: row[key] for key in ("caseId", "format", "profile")}
                  for row in records],
    })
    (output / "cases.jsonl").write_text(
        "".join(json.dumps(row) + "\n" for row in records), encoding="utf-8",
    )
    (output / "attempts.jsonl").write_text("", encoding="utf-8")
    (output / "workflows.jsonl").write_text("", encoding="utf-8")
    write_json(output / "report.json", {
        "status": "MEASUREMENT_COMPLETE", "stopReason": None,
    })
    names = {"manifest.json", "cases.jsonl", "attempts.jsonl", "workflows.jsonl", "report.json"}
    write_json(output / "settled.json", {
        "freezeSha256": freeze_sha,
        "artifactHashes": {name: _digest(output / name) for name in names},
    })
    return output


def labels_for(output: Path):
    bindings = json.loads((output / "source-audit-bindings.json").read_text(encoding="utf-8"))
    rows = []
    for row in bindings["rows"]:
        index = int(row["caseId"].rsplit("-", 1)[1])
        correct = index < 8 or row["profile"] == "QUESTION_BOUND_V1" and index == 8
        rows.append({
            "auditId": row["auditId"], "sourceCorrect": correct,
            "criticalFalsePass": False, "reason": "Synthetic explicit source-audit label.",
        })
    path = output / "labels.json"
    write_json(path, {
        "reviewStatus": "USER_DELEGATED_AI",
        "packetSha256": _digest(output / "source-audit-packet.json"), "rows": rows,
    })
    return path


def test_audit_packet_hides_profile_and_slot_identity_but_keeps_final_content(saved_run):
    result = prepare_question_bound_audit(saved_run)
    packet = json.loads((saved_run / "source-audit-packet.json").read_text(encoding="utf-8"))
    assert result == {"auditRows": 48, "blindedProfile": True}
    assert len(packet["rows"]) == len({row["auditId"] for row in packet["rows"]}) == 48
    for row in packet["rows"]:
        assert "profile" not in row and "caseId" not in row and "format" not in row
        assert row["response"]["answer"] == "Synthetic answer."
        assert row["response"]["citations"] == []
        assert "requestId" not in row["response"]
        assert "trace" not in row["response"]
    assert "QUESTION_BOUND_V1" not in json.dumps(packet)
    assert "LEGACY" not in json.dumps(packet)


def test_bound_source_audit_labels_keep_exact_provenance_and_paired_counts(saved_run):
    prepare_question_bound_audit(saved_run)
    labels = labels_for(saved_run)
    result = finalize_question_bound_audit(saved_run, labels)
    assert result["sourceCorrect"] == {"LEGACY": 16, "QUESTION_BOUND_V1": 18}
    assert result["pairedGain"] == 2
    assert result["labelsSha256"] == _digest(labels)
    assert result["casesSha256"] == _digest(saved_run / "cases.jsonl")
    assert result["freezeSha256"] == "a" * 64
    assert result["reviewStatus"] == "USER_DELEGATED_AI"
    assert result["defaultEnabled"] is False and result["promotionAllowed"] is False


def test_modified_profile_bindings_cannot_reattribute_preexisting_blind_labels(saved_run):
    prepare_question_bound_audit(saved_run)
    labels = labels_for(saved_run)
    path = saved_run / "source-audit-bindings.json"
    bindings = json.loads(path.read_text(encoding="utf-8"))
    for row in bindings["rows"]:
        row["profile"] = "QUESTION_BOUND_V1" if row["profile"] == "LEGACY" else "LEGACY"
    write_json(path, bindings)
    with pytest.raises(ValueError):
        finalize_question_bound_audit(saved_run, labels)
    assert not (saved_run / "quality-report.json").exists()


@pytest.mark.parametrize("field", ["expected", "response"])
def test_packet_tampering_is_rejected_even_with_updated_label_packet_hash(saved_run, field):
    prepare_question_bound_audit(saved_run)
    labels = labels_for(saved_run)
    path = saved_run / "source-audit-packet.json"
    packet = json.loads(path.read_text(encoding="utf-8"))
    if field == "expected":
        packet["rows"][0]["expected"] = "Replace the predeclared source scope."
    else:
        packet["rows"][0]["response"]["answer"] = "Replace the saved final answer."
    write_json(path, packet)
    raw_labels = json.loads(labels.read_text(encoding="utf-8"))
    raw_labels["packetSha256"] = _digest(path)
    write_json(labels, raw_labels)
    with pytest.raises(ValueError):
        finalize_question_bound_audit(saved_run, labels)
    assert not (saved_run / "quality-report.json").exists()


@pytest.mark.parametrize("defect", ["provenance", "packet_hash", "duplicate", "missing"])
def test_label_provenance_and_inventory_fail_before_quality_report(saved_run, defect):
    prepare_question_bound_audit(saved_run)
    path = labels_for(saved_run)
    raw = json.loads(path.read_text(encoding="utf-8"))
    if defect == "provenance":
        raw["reviewStatus"] = "HUMAN_REVIEWED"
    elif defect == "packet_hash":
        raw["packetSha256"] = "b" * 64
    elif defect == "duplicate":
        raw["rows"][-1] = dict(raw["rows"][0])
    else:
        raw["rows"].pop()
    write_json(path, raw)
    with pytest.raises(ValueError):
        finalize_question_bound_audit(saved_run, path)
    assert not (saved_run / "quality-report.json").exists()
