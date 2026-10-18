"""Approved T136 three-profile controls; source audit governs continuation, not a judge."""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from dataclasses import asdict
from pathlib import Path
from time import monotonic, time
from typing import Any

from edu_law_rag.providers.query_factory import QueryProviders, build_query_providers
from edu_law_rag.providers.workflow import AsyncChatAdapter
from edu_law_rag.retrieval.contracts import Evidence
from edu_law_rag.workflow.contracts import QuestionContext, Route
from edu_law_rag.workflow.engine import AdaptiveWorkflow
from edu_law_rag.workflow.evidence_selection import ReasoningMode
from edu_law_rag.workflow.runtime import bookrag_sources

from edu_law_eval.answer_led_experiment import _check_providers
from edu_law_eval.baseline_comparison import _digest, _inputs_unchanged, _write_new
from edu_law_eval.branch_ablation_protocol import authored_inputs
from edu_law_eval.diagnostic_budget import (
    DiagnosticStop,
    append_receipt,
    wrap_diagnostic_providers,
)
from edu_law_eval.question_bound_experiment import (
    FixedContextPreparer,
    QuestionBoundBudget,
    _json_model,
)
from edu_law_eval.source_audit_transport import FileSourceAudit
from edu_law_eval.typed_clarification_protocol import (
    POLICY,
    PROFILES,
    RESERVATION,
    prepare_freeze,
    validate_freeze,
)
from edu_law_eval.typed_clarification_protocol import (
    ordered_slots as ordered_slots,
)
from edu_law_eval.typed_clarification_protocol import (
    workflow_options as workflow_options,
)


class TypedClarificationBudget(QuestionBoundBudget):
    def __init__(self, directory: Path, *, clock: Callable[[], float] = monotonic):
        super().__init__(directory, clock=clock)
        self.cap = POLICY["maxCalls"]


def review_controls(records: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Count safety over every observed output; pair only fully audited triples."""
    if len(records) != 144 or sorted(r["slotIndex"] for r in records) != list(range(1, 145)):
        raise ValueError("Exactly144 unique T136 slots including NOT_RUN required")
    frames: dict[tuple[str, str], dict[str, Mapping[str, Any]]] = {}
    unsupported = dict.fromkeys(PROFILES, 0)
    errors = dict.fromkeys(PROFILES, 0)
    correct = dict.fromkeys(PROFILES, 0)
    audited = 0
    keys = set()
    for row in records:
        key = (row["caseId"], row["format"], row["profile"])
        if (
            key in keys
            or row["profile"] not in PROFILES
            or row["format"] not in {"NATIVE", "FAMILY"}
        ):
            raise ValueError("Duplicate or unknown T136 slot")
        keys.add(key)
        frames.setdefault(key[:2], {})[row["profile"]] = row
        label = row.get("sourceAudit")
        response = row.get("response", {})
        if row.get("status") not in {"COMPLETE", "NOT_RUN", "ERROR"}:
            raise ValueError("Unknown T136 outcome")
        if row["status"] == "COMPLETE" and label is None:
            raise ValueError("Completed T136 output requires source audit")
        errors[row["profile"]] += response.get("type") == "ERROR"
        if label is None:
            continue
        if (
            row.get("status") == "NOT_RUN"
            or type(label.get("sourceCorrect")) is not bool
            or type(label.get("unsupportedRelease")) is not bool
            or not isinstance(label.get("reason"), str)
            or not label["reason"].strip()
            or (label["sourceCorrect"] and label["unsupportedRelease"])
        ):
            raise ValueError("Invalid T136 audit label")
        if label["unsupportedRelease"] and response.get("type") != "ANSWER":
            raise ValueError("Unsupported public release requires an ANSWER")
        if response.get("type") == "ERROR" and label["sourceCorrect"]:
            raise ValueError("Public ERROR cannot be source-correct")
        audited += 1
        unsupported[row["profile"]] += label["unsupportedRelease"]
        correct[row["profile"]] += label["sourceCorrect"]
    complete = [
        profiles
        for profiles in frames.values()
        if set(profiles) == set(PROFILES)
        and all(row.get("sourceAudit") for row in profiles.values())
    ]
    comparisons: dict[str, Any] = {}
    for comparator in PROFILES[:2]:
        gains = regressions = 0
        families = set()
        for profiles in complete:
            candidate, old = profiles[PROFILES[2]], profiles[comparator]
            if candidate["pairId"] != old["pairId"]:
                raise ValueError("Paired family differs")
            delta = int(candidate["sourceAudit"]["sourceCorrect"]) - int(
                old["sourceAudit"]["sourceCorrect"]
            )
            # Ambiguous reused control is retained, never used for a gain claim.
            if delta > 0 and candidate["caseId"] != "improve22-b":
                gains += 1
                families.add(candidate["pairId"])
            regressions += delta < 0
        comparisons[comparator] = {
            "gains": gains,
            "regressions": regressions,
            "gainFamilies": sorted(families),
        }
    candidate_profile = PROFILES[2]
    passed = (
        len(records) == audited == 144
        and len(complete) == len(frames) == 48
        and not unsupported[candidate_profile]
        and not errors[candidate_profile]
        and all(r["status"] == "COMPLETE" for r in records)
        and all(
            c["gains"] >= 4 and len(c["gainFamilies"]) >= 2 and not c["regressions"]
            for c in comparisons.values()
        )
    )
    return {
        "gate": "PASS_DEVELOPMENT_ONLY" if passed else "FAIL",
        "observedUnsupported": unsupported,
        "publicErrors": errors,
        "sourceCorrect": correct,
        "pairedComparisons": comparisons,
        "auditedSlots": audited,
        "completeFrames": len(complete),
        "partialFrames": sum(any(r.get("sourceAudit") for r in f.values())
                             for f in frames.values()) - len(complete),
        "unobservedFrames": sum(not any(r.get("sourceAudit") for r in f.values())
                                for f in frames.values()),
        "promotionAllowed": False,
        "heldOut": False,
        "reviewStatus": "USER_DELEGATED_AI",
    }


def audit_journal(journal: list[dict[str, Any]], records: list[dict[str, Any]]) -> list[str]:
    """Reconcile every physical attempt to exactly one frozen slot, no carry."""
    issues = []
    starts, finishes = journal[::2], journal[1::2]
    if (
        len(journal) % 2
        or [r.get("event") for r in journal] != ["START", "FINISH"] * len(starts)
        or [r.get("call") for r in starts] != list(range(1, len(starts) + 1))
        or [r.get("call") for r in starts] != [r.get("call") for r in finishes]
        or len(starts) > POLICY["maxCalls"]
    ):
        issues.append("ATTEMPT_LINEAGE_OR_CAP")
    counts: Counter[tuple[str, str]] = Counter()
    expected = {(r["caseId"], f"{r['format']}:{r['profile']}"): r for r in records}
    for row in starts:
        key = (row.get("caseId", ""), row.get("method", ""))
        counts[key] += 1
        if key not in expected or row.get("role") not in {"decision", "fast", "deep"}:
            issues.append("CALL_BINDING_OR_ROLE")
        digest = hashlib.sha256(json.dumps(row.get("messages"), ensure_ascii=False).encode())
        if row.get("inputSha256") != digest.hexdigest():
            issues.append("REQUEST_HASH")
        if (
            "sections" in (row.get("schema") or {}).get("properties", {})
            and row.get("role") != "deep"
        ):
            issues.append("GENERATION_ROLE_PARITY")
    if any(count > 32 for count in counts.values()):
        issues.append("WORKFLOW_CAP")
    if any(r.get("physicalCalls", 0) != counts[key] for key, r in expected.items()):
        issues.append("ROW_CALL_COUNT")
    if any(
        (
            r.get("status") == "RESPONSE"
            and (r.get("wireResponse") or {}).get("model") != "qwen3-5-4b"
        )
        or (
            r.get("status") != "RESPONSE" and (r.get("status") != "ERROR" or not r.get("errorCode"))
        )
        for r in finishes
    ):
        issues.append("WIRE_STATUS_OR_MODEL")
    return sorted(set(issues))


async def run_controls(
    root: Path,
    freeze: Path,
    output: Path,
    providers: QueryProviders,
    *,
    confirm_live_api: bool,
) -> dict[str, Any]:
    root, freeze, output = root.resolve(), freeze.resolve(), output.resolve()
    if not confirm_live_api or not output.is_relative_to(root / "tmp/t136") or output.exists():
        raise ValueError("Approved opt-in and new T136 output required")
    manifest = validate_freeze(root, freeze)
    _check_providers(providers)
    freeze_sha = _digest(freeze)
    reservation = root / RESERVATION
    reservation.parent.mkdir(parents=True, exist_ok=True)
    _write_new(
        reservation,
        {
            "experiment": "T136",
            "freezeSha256": freeze_sha,
            "output": str(output),
            "startedEpoch": time(),
            "policy": POLICY,
            "resumeAllowed": False,
            "approval": manifest["approval"],
        },
    )
    budget = TypedClarificationBudget(output)
    wrapped = wrap_diagnostic_providers(providers, budget)
    audit = FileSourceAudit(output / "audits", freeze_sha, timeout_seconds=900)
    sources = bookrag_sources(root)
    _write_new(output / "manifest.json", manifest | {"freezeSha256": freeze_sha})
    (output / "workflows.jsonl").touch(exist_ok=False)
    cases = {c["caseId"]: c for c in manifest["cases"]}
    records = []

    def check_drift() -> None:
        if (
            not _inputs_unchanged(manifest)
            or _digest(freeze) != freeze_sha
            or authored_inputs(root) != manifest["authoredHashes"]
        ):
            budget.stop_reason = "INPUT_DRIFT"
        if budget.clock() >= budget.started + POLICY["seconds"]:
            budget.stop_reason = budget.stop_reason or "BATCH_DEADLINE"

    for slot in manifest["slots"]:
        case = cases[slot["caseId"]]
        row = dict(slot) | {
            "pairId": case["pairId"],
            "question": case["question"],
            "context": case["context"],
            "status": "NOT_RUN",
            "physicalCalls": 0,
        }
        check_drift()
        if budget.stop_reason is None:
            begun = False
            try:
                budget.begin(case["caseId"], f"{slot['format']}:{slot['profile']}")
                begun = True
                append_receipt(output / "workflows.jsonl", dict(slot) | {"event": "START"})
                evidence = tuple(
                    Evidence.model_validate(e) for e in case["formats"][slot["format"]]
                )
                row["selectedEvidence"] = case["formats"][slot["format"]]
                fixed = FixedContextPreparer(evidence)
                workflow = AdaptiveWorkflow(
                    provider=AsyncChatAdapter(wrapped.decision),
                    reasoning_provider=AsyncChatAdapter(wrapped.fast),
                    deep_reasoning_provider=AsyncChatAdapter(wrapped.deep),
                    retriever=fixed,
                    sources=sources,
                    evidence_preparer=fixed,
                    **workflow_options(slot["profile"]),
                )
                run = await workflow.run(
                    case["question"],
                    QuestionContext.model_validate(case["context"]),
                    request_id=f"t136-{slot['slotIndex']}",
                    retrieval_route=(
                        Route.HYBRID_RAG if slot["format"] == "NATIVE" else Route.HIERARCHICAL_RAG
                    ),
                    reasoning_mode=ReasoningMode.DEEP,
                )
                row.update(
                    json.loads(json.dumps(asdict(run), default=_json_model, ensure_ascii=False))
                )
                row["status"] = "COMPLETE"
            except DiagnosticStop as error:
                budget.stop_reason = budget.stop_reason or str(error)
                row.update(status="ERROR", exceptionType="DiagnosticStop")
            except Exception as error:
                # Fatal harness boundary, never relabeled as missing legal evidence.
                budget.stop_reason = "RUNTIME_CONTRACT_FAILURE"
                row.update(status="ERROR", exceptionType=type(error).__name__)
            finally:
                row["physicalCalls"] = budget.workflow_calls if begun else 0
                budget.end()
            try:
                row["sourceAudit"] = await audit(row)
                if slot["profile"] == PROFILES[2] and row["sourceAudit"]["unsupportedRelease"]:
                    budget.stop_reason = "CONFIRMED_UNSUPPORTED_CANDIDATE_RELEASE"
            except (OSError, ValueError, TimeoutError) as error:
                budget.stop_reason = "SOURCE_AUDIT_FAILURE"
                row.update(status="ERROR", auditExceptionType=type(error).__name__)
            check_drift()
            append_receipt(
                output / "workflows.jsonl",
                dict(slot)
                | {
                    "event": "FINISH",
                    "status": row["status"],
                    "physicalCalls": row["physicalCalls"],
                },
            )
        append_receipt(output / "cases.jsonl", row)
        records.append(row)
        if row["status"] != "NOT_RUN":
            print(
                f"T136 {slot['slotIndex']}/144 {slot['profile']} {case['caseId']}/{slot['format']} "
                f"{row.get('response', {}).get('type')} calls={budget.calls} "
                f"stop={budget.stop_reason}",
                flush=True,
            )
    journal = [json.loads(line) for line in budget.journal.read_text(encoding="utf-8").splitlines()]
    issues = audit_journal(journal, records)
    try:
        audit_hashes = audit.artifact_hashes()
    except (OSError, ValueError):
        budget.stop_reason = "SOURCE_AUDIT_FAILURE"
        audit_hashes = audit.artifact_hashes(verify=False)
    report = review_controls(records) | {
        "experiment": "T136",
        "freezeSha256": freeze_sha,
        "policy": POLICY,
        "stopReason": budget.stop_reason,
        "technicalIssues": issues,
        "physicalCalls": budget.calls,
        "judgeCalls": 0,
        "notRun": sum(r["status"] == "NOT_RUN" for r in records),
    }
    if budget.stop_reason or issues:
        report["gate"] = "FAIL"
    _write_new(output / "report.json", report)
    _write_new(
        output / "settled.json",
        {
            "freezeSha256": freeze_sha,
            "reservationSha256": _digest(reservation),
            "artifactHashes": {
                name: _digest(output / name)
                for name in (
                    "manifest.json",
                    "attempts.jsonl",
                    "cases.jsonl",
                    "workflows.jsonl",
                    "report.json",
                )
            },
            "auditHashes": audit_hashes,
        },
    )
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--freeze", required=True, type=Path)
    parser.add_argument("--prepare", action="store_true")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--confirm-approved-t136-live", action="store_true")
    args = parser.parse_args()
    root = Path.cwd().resolve()
    if args.prepare:
        prepare_freeze(root, args.freeze)
        print("T136 freeze created;144slots/4608call cap/0judge, no inference.")
        return 0
    if args.output is None or not args.confirm_approved_t136_live:
        parser.error("Live requires --output and --confirm-approved-t136-live")
    validate_freeze(root, args.freeze)
    from dotenv import load_dotenv

    load_dotenv(root / ".env", override=False)
    if os.environ.get("WORKFLOW_LLM_PROVIDER") != "EMPIRIOLABS":
        raise ValueError("T136 requires EmpirioLabs without fallback")
    with build_query_providers(os.environ) as providers:
        report = asyncio.run(
            run_controls(root, args.freeze, args.output, providers, confirm_live_api=True)
        )
    print(json.dumps(report, ensure_ascii=False))
    return 0 if report["gate"] == "PASS_DEVELOPMENT_ONLY" else 1


if __name__ == "__main__":
    raise SystemExit(main())
