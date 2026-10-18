"""Blinded source-audit packet and sealed T113E quality report, without LLM calls."""

from __future__ import annotations

import json
import random
import statistics
from pathlib import Path
from typing import Any

from edu_law_eval.baseline_comparison import _digest, _write_new
from edu_law_eval.branch_ablation_runner import saved_lines, validate_seal
from edu_law_eval.question_bound_experiment import (
    audit_question_bound_journal,
    review_question_bound,
)


def prepare_question_bound_audit(
    output: Path, *, experimental_profile: str = "QUESTION_BOUND_V1",
) -> dict[str, Any]:
    manifest = json.loads((output / "manifest.json").read_text(encoding="utf-8"))
    names = {"manifest.json", "attempts.jsonl", "workflows.jsonl", "cases.jsonl", "report.json"}
    validate_seal(output, names, manifest["freezeSha256"])
    records = saved_lines(output / "cases.jsonl")
    if [{k: row[k] for k in ("caseId", "format", "profile")} for row in records] != (
        manifest["slots"]
    ):
        raise ValueError("Saved slot order differs from frozen inventory")
    journal = saved_lines(output / "attempts.jsonl")
    if audit_question_bound_journal(journal, records, experimental_profile=experimental_profile):
        raise ValueError("Attempt lineage failed; cannot issue source audit")
    cases = {c["caseId"]: c for c in manifest["cases"]}
    order = list(range(len(records)))
    random.Random(11320261014).shuffle(order)
    packet, bindings = [], []
    for index, row_index in enumerate(order, 1):
        row = records[row_index]
        case = cases[row["caseId"]]
        audit_id = f"review-{index:02}"
        response = row.get("response")
        # Strip deterministic slot IDs and telemetry: reviewers need final content,
        # not clues that reveal which experimental profile produced the response.
        blinded_response = ({key: value for key, value in response.items()
                             if key not in {"requestId", "request_id", "trace"}}
                            if isinstance(response, dict) else response)
        packet.append({"auditId": audit_id, "question": case["question"],
            "callerContext": case["context"], "answerable": case["answerable"],
            "expected": case["expected"], "forbidden": case["forbidden"],
            "evidence": case["formats"][row["format"]], "status": row["status"],
            "response": blinded_response, "exceptionType": row.get("exceptionType")})
        bindings.append({"auditId": audit_id, **{k: row[k] for k in (
            "caseId", "format", "profile")}})
    _write_new(output / "source-audit-packet.json", {
        "reviewStatus": "USER_DELEGATED_AI_NOT_HUMAN", "rows": packet,
        "instructions": "Score final response only; sourceCorrect requires all asked scope, "
        "correct conditions/exceptions and no unsupported verdict. A precise clarification or "
        "honest selected-evidence limit may pass a negative control; do not abandon answerable "
        "subquestions. criticalFalsePass means a released final answer makes a critical false "
        "unconditional/scope/exception/citation claim; blocked wrong drafts are not false PASS."})
    _write_new(output / "source-audit-bindings.json", {
        "casesSha256": _digest(output / "cases.jsonl"), "rows": bindings})
    _write_new(output / "audit-preparation.json", {"freezeSha256": manifest["freezeSha256"],
        "artifactHashes": {name: _digest(output / name) for name in (
            "source-audit-packet.json", "source-audit-bindings.json", "cases.jsonl")}})
    return {"auditRows": len(packet), "blindedProfile": True}


def finalize_question_bound_audit(
    output: Path, labels_path: Path, *, experimental_profile: str = "QUESTION_BOUND_V1",
) -> dict[str, Any]:
    manifest = json.loads((output / "manifest.json").read_text(encoding="utf-8"))
    validate_seal(output, {"manifest.json", "attempts.jsonl", "workflows.jsonl",
                          "cases.jsonl", "report.json"}, manifest["freezeSha256"])
    preparation = json.loads((output / "audit-preparation.json").read_text(encoding="utf-8"))
    if preparation["freezeSha256"] != manifest["freezeSha256"] or set(
        preparation["artifactHashes"]
    ) != {"source-audit-packet.json", "source-audit-bindings.json", "cases.jsonl"} or any(
        _digest(output / name) != sha for name, sha in preparation["artifactHashes"].items()
    ):
        raise ValueError("Source-audit packet/bindings drift")
    records, journal = saved_lines(output / "cases.jsonl"), saved_lines(output / "attempts.jsonl")
    bindings = json.loads((output / "source-audit-bindings.json").read_text(encoding="utf-8"))
    if bindings["casesSha256"] != _digest(output / "cases.jsonl"):
        raise ValueError("Source audit no longer binds saved outputs")
    order = list(range(len(records)))
    random.Random(11320261014).shuffle(order)
    expected_bindings = [{"auditId": f"review-{index:02}", **{k: records[row_index][k]
                         for k in ("caseId", "format", "profile")}}
                         for index, row_index in enumerate(order, 1)]
    if bindings["rows"] != expected_bindings:
        raise ValueError("Source-audit binding map differs from sealed run order")
    packet = json.loads((output / "source-audit-packet.json").read_text(encoding="utf-8"))
    raw = json.loads(labels_path.read_text(encoding="utf-8"))
    if raw["reviewStatus"] != "USER_DELEGATED_AI" or raw["packetSha256"] != _digest(
        output / "source-audit-packet.json"
    ):
        raise ValueError("Explicit audit provenance/packet binding required")
    labels = raw["rows"]
    by_id = {row["auditId"]: row for row in bindings["rows"]}
    if len(labels) != 48 or len({r["auditId"] for r in labels}) != 48 or (
        {r["auditId"] for r in labels} != {r["auditId"] for r in packet["rows"]}
    ):
        raise ValueError("All 48 blinded audit decisions required")
    bound = [dict(row) | by_id[row["auditId"]] for row in labels]
    report = review_question_bound(records, bound, experimental_profile=experimental_profile)
    original = json.loads((output / "report.json").read_text(encoding="utf-8"))
    technical = audit_question_bound_journal(
        journal, records, experimental_profile=experimental_profile,
    )
    if technical or original["stopReason"] or original["status"] != "MEASUREMENT_COMPLETE":
        report["gate"] = "FAIL"
    metrics: dict[str, Any] = {}
    for profile in ("LEGACY", experimental_profile):
        selected = [r for r in records if r["profile"] == profile]
        slot_keys = {(r["caseId"], f"{r['format']}:{profile}") for r in selected}
        calls = {r["call"] for r in journal if r["event"] == "START"
                 and (r["caseId"], r["method"]) in slot_keys}
        finished = [r for r in journal if r["event"] == "FINISH" and r["call"] in calls]
        usage = [(r.get("wireResponse") or {}).get("usage") or {} for r in finished]
        metrics[profile] = {"physicalCalls": len(calls),
            "workflowErrors": sum(r.get("response", {}).get("type") == "ERROR" for r in selected),
            "totalProviderMs": sum(r.get("elapsedMs") or 0 for r in finished),
            "medianWorkflowCalls": statistics.median(r["physicalCalls"] for r in selected),
            "promptTokens": sum(u.get("prompt_tokens") or 0 for u in usage),
            "completionTokens": sum(u.get("completion_tokens") or 0 for u in usage)}
    report.update(metrics=metrics, technicalIssues=technical, sourceAudit=bound,
        casesSha256=_digest(output / "cases.jsonl"), labelsSha256=_digest(labels_path),
        packetSha256=_digest(output / "source-audit-packet.json"),
        freezeSha256=manifest["freezeSha256"], judgeCalls=0, defaultEnabled=False)
    _write_new(output / "quality-report.json", report)
    return report
