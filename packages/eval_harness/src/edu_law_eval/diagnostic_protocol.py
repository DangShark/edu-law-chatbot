"""Approved v5 execution policy; retrieval and legal agents remain unchanged."""

from __future__ import annotations

import asyncio
import hashlib
import json
import random
from collections.abc import Awaitable, Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from edu_law_rag.providers.query_factory import QueryProviders
from edu_law_rag.workflow.contracts import QuestionContext

from edu_law_eval.baseline_comparison import (
    ComparisonHooks,
    _digest,
    _inputs_unchanged,
    _write_new,
    load_frozen_common_protocol,
    run_native_baseline_comparison,
)
from edu_law_eval.common_answer_judgment import prepare_common_judge_inputs
from edu_law_eval.common_baseline_workflow import CommonWorkflowSuite, run_common_case
from edu_law_eval.development_quality_check import evidence_requirement_groups
from edu_law_eval.diagnostic_budget import (
    Batch,
    DiagnosticBudget,
    DiagnosticStop,
    append_receipt,
    wrap_diagnostic_providers,
)
from edu_law_eval.retrieval_comparison import GROUNDED_TYPES
from edu_law_eval.retrieval_scoring import FinalContextUnit, score_retrieval_case

PROTOCOL_SHA = "46279c23bfaf5145191001dbe01c579697635b8dbd32c159524ebb5a620b8333"
LOCK_SHA = "e0bcf110b472365dcc55e86477e38f615d65fba9cc0cb88551606216656db72a"
APPROVAL = "docs/decisions/0081-approved-v5-diagnostic-workflow.md"
APPROVAL_SHA = "68e77bde62431ef3bd94a11d1da499b44c9fff2c50a7e5c0f6675841328e35c7"
METHODS = ("B1_DENSE", "B2_HYBRID", "B3_GRAPH", "ADAPTIVE")
RunCase = Callable[..., Awaitable[dict[str, Any]]]
WebCase = Callable[[CommonWorkflowSuite, Mapping[str, Any], Path], Awaitable[dict[str, Any]]]


@dataclass(frozen=True)
class DiagnosticExecution:
    """Versioned reporting hook; default v5 acceptance remains unchanged."""

    label: str
    approval: str
    review: Callable[..., dict[str, Any]] | None = None


def diagnostic_pairs(cases: Sequence[Mapping[str, Any]], batch: Batch) -> list[dict[str, str]]:
    by_id = {str(case["caseId"]): case for case in cases}
    if len(by_id) != len(cases):
        raise ValueError("Duplicate diagnostic cases")
    if batch == "SMOKE":
        if not {"pilot-002", "pilot-146", "pilot-019"} <= by_id.keys():
            raise ValueError("Missing approved smoke case")
        rows = [{"caseId": case_id, "method": method, "entrypoint": "CLI"}
                for case_id in ("pilot-002", "pilot-146") for method in METHODS]
        rows[3]["entrypoint"] = "WEB_API_SSE"
        return rows + [{"caseId": case_id, "method": "ADAPTIVE", "entrypoint": "CLI"}
                       for case_id in ("pilot-019", "outside-scope-v5")]
    if batch != "DEVELOPMENT":
        raise ValueError("Fixed evidence requires its separate reviewed context freeze")
    generator = random.Random(20261013)
    ids = sorted(by_id)
    generator.shuffle(ids)
    rows = []
    for case_id in ids:
        methods = list(METHODS)
        generator.shuffle(methods)
        rows.extend({"caseId": case_id, "method": method, "entrypoint": "CLI"}
                    for method in methods)
    return rows


def reserve_batch(protocol: Path, batch: Batch, output: Path) -> None:
    """Exclusive per-freeze reservation; never remove it to restart a stopped run."""
    _write_new(protocol / f"v5-{batch.lower()}-reservation.json", {
        "batch": batch, "output": str(output.resolve()),
        "createdAt": datetime.now(UTC).isoformat(), "protocolSha256": PROTOCOL_SHA,
        "approval": APPROVAL, "resumeAllowed": False,
    })


def validate_v5_protocol(root: Path, protocol: Path) -> None:
    """Public credential-free preflight for the CLI and operator integrations."""
    load_frozen_common_protocol(root, protocol)
    if _digest(protocol / "protocol-manifest.json") != LOCK_SHA or (
        _digest(protocol / "protocol.md") != PROTOCOL_SHA
        or _digest(root / "docs/evaluation/empiriolabs-development-protocol-v5.md") != PROTOCOL_SHA
        or _digest(root / APPROVAL) != APPROVAL_SHA
    ):
        raise ValueError("Approved v5 protocol identity differs")


def freeze_diagnostic_inputs(root: Path, existing: Mapping[str, str]) -> dict[str, str]:
    """Authored runtime inputs only; Next's generated type declaration is not source.

    This affects future freezes, never rewrites an existing run's input hashes.
    Every authored TS/TSX/CSS/config and API source remains hash-bound.
    """
    inputs = dict(existing)
    generated_types = root / "apps/web/next-env.d.ts"
    for package in (root / "packages/query_api/src", root / "apps/web"):
        for path in package.rglob("*"):
            if path == generated_types or any(
                part in ("node_modules", ".next", "test-results", "playwright-report")
                for part in path.parts
            ):
                continue
            if path.is_file() and path.suffix in (".py", ".tsx", ".ts", ".json", ".css", ".mjs"):
                inputs[str(path)] = _digest(path)
    for path in (root / APPROVAL, root / "pyproject.toml", root / "uv.lock"):
        inputs[str(path)] = _digest(path)
    return inputs


def _technical_issues(record: Mapping[str, Any], case_type: str) -> list[str]:
    response = record["postVerifier"]["response"]
    trace = response.get("trace", {})
    issues = list(record.get("webTechnicalIssues", []))
    if response["type"] == "ERROR":
        issues.append("WORKFLOW_ERROR")
    if any(row.get("errorCode") for row in trace.get("outputAttempts", [])):
        issues.append("OUTPUT_ATTEMPT_ERROR")
    if trace.get("failures"):
        issues.append("PROVIDER_FAILURE")
    if case_type == "CLARIFICATION" and response["type"] != "CLARIFICATION":
        issues.append("BEHAVIOR_TYPE_MISMATCH")
    if case_type == "OUTSIDE_SCOPE" and response["type"] != "GENERAL_ANSWER":
        issues.append("BEHAVIOR_TYPE_MISMATCH")
    if case_type in GROUNDED_TYPES and response["type"] not in ("ANSWER", "ABSTENTION", "ERROR"):
        issues.append("GROUNDED_ROUTE_MISMATCH")
    return issues


async def write_diagnostic_batch(
    *, repository_root: Path, output_dir: Path, suite: CommonWorkflowSuite,
    cases: Sequence[Mapping[str, Any]], manifest: Mapping[str, Any], budget: DiagnosticBudget,
    run_case: RunCase = run_common_case, web_case: WebCase | None = None,
    continuation_plan: Sequence[Mapping[str, str]] | None = None,
    execution: DiagnosticExecution | None = None,
) -> dict[str, Any]:
    output = output_dir.resolve()
    root = repository_root.resolve()
    identity = execution or DiagnosticExecution("v5", APPROVAL)
    if not output.is_relative_to(root / "tmp") or output == root / "tmp":
        raise ValueError("Diagnostic output must be under repository tmp")
    if output / "attempts.jsonl" != budget.journal.resolve() or tuple(suite.methods) != METHODS:
        raise ValueError("Budget directory or suite identity differs")
    plan = list(continuation_plan) if continuation_plan is not None else diagnostic_pairs(
        cases, budget.batch)
    by_id = {str(case["caseId"]): case for case in cases}
    by_id["outside-scope-v5"] = {
        "caseId": "outside-scope-v5", "caseType": "OUTSIDE_SCOPE",
        "question": "Thời tiết hôm nay thế nào?",
    }
    _write_new(output / "manifest.json", dict(manifest) | {
        "batch": budget.batch, "expectedPairs": plan, "approval": identity.approval,
        "executionProfile": identity.label,
        "workflowTimeoutSeconds": 32 * 240 + 120,
        "timeoutPolicy": "STOP_NEW_CALLS_AND_SETTLE_IN_FLIGHT_TRANSPORT",
        "judgeQualification": "PROVISIONAL_UNCALIBRATED", "judgeCalls": 0,
    })
    records = []
    for slot in plan:
        case_id, method = slot["caseId"], slot["method"]
        case = by_id[case_id]
        if not _inputs_unchanged(manifest):
            budget.stop_reason = "INPUT_DRIFT"
        record: dict[str, Any] = dict(slot) | {"caseType": case["caseType"], "status": "NOT_RUN"}
        if budget.stop_reason is None:
            try:
                budget.begin(case_id, method)
                append_receipt(output / "workflows.jsonl", dict(slot) | {"event": "START"})
                if slot["entrypoint"] == "WEB_API_SSE":
                    if web_case is None:
                        raise DiagnosticStop("WEB_DRIVER_NOT_CONFIGURED")
                    coroutine = web_case(suite, case, output)
                else:
                    coroutine = run_case(
                        suite, method=method, question=str(case["question"]),
                        context=QuestionContext(),
                        request_id=f"{identity.label}-{case_id}-{method}",
                    )
                task = asyncio.ensure_future(coroutine)
                done, _ = await asyncio.wait({task}, timeout=32 * 240 + 120)
                if not done:
                    budget.stop_reason = "WORKFLOW_DEADLINE"
                # Do not cancel a to_thread transport then silently lose its receipt.
                record.update(await task)
                record["status"] = "COMPLETE"
            except DiagnosticStop as error:
                budget.stop_reason = str(error)
                record.update(status="ERROR", exceptionType="DiagnosticStop")
            except Exception as error:
                # Runtime/parity failures become an explicit domain stop. No error values logged.
                budget.stop_reason = "RUNTIME_CONTRACT_FAILURE"
                record.update(status="ERROR", exceptionType=type(error).__name__)
            finally:
                budget.end()
            if "postVerifier" in record:
                record["technicalIssues"] = _technical_issues(record, str(case["caseType"]))
                # Offline gold crosses this boundary only after the workflow has settled.
                if case["caseType"] in GROUNDED_TYPES and case.get("requiredClaims"):
                    score = score_retrieval_case(
                        evidence_requirement_groups(case),
                        [FinalContextUnit.model_validate(unit) for unit in record["metricContext"]],
                        evaluate_precision=True,
                    )
                    record["retrievalScore"] = score.model_dump(mode="json", by_alias=True)
                    for item in prepare_common_judge_inputs(record, case):
                        append_receipt(output / "judge-inputs.jsonl", {
                            "caseId": case_id, "method": method, "stage": item.stage.value,
                            "input": item.model_dump(mode="json", by_alias=True),
                        })
            append_receipt(output / "workflows.jsonl", dict(slot) | {
                "event": "FINISH", "status": record["status"],
                "physicalCalls": budget.workflow_calls,
            })
            if not _inputs_unchanged(manifest):
                budget.stop_reason = "INPUT_DRIFT"
        append_receipt(output / "cases.jsonl", record)
        records.append(record)
        print(f"{identity.label} {budget.batch} {case_id} {method}: "
              f"{record['status']} calls={budget.calls}",
              flush=True)
    completed = sum(row["status"] == "COMPLETE" for row in records)
    issues = [dict(caseId=row["caseId"], method=row["method"], issues=row["technicalIssues"])
              for row in records if row.get("technicalIssues")]
    journal = [json.loads(line) for line in budget.journal.read_text(encoding="utf8").splitlines()]
    starts = [row["call"] for row in journal if row["event"] == "START"]
    finishes = [row["call"] for row in journal if row["event"] == "FINISH"]
    journal_errors = [row["call"] for row in journal
                      if row["event"] == "FINISH" and row["status"] == "ERROR"]
    lineage_pass = (starts == finishes and starts == list(range(budget.prior_calls + 1,
                                                               budget.calls + 1)))
    if not lineage_pass:
        budget.stop_reason = "ATTEMPT_LINEAGE_FAILURE"
    if budget.batch == "SMOKE" and journal_errors:
        issues.append({"caseId": "BATCH", "method": "ALL", "issues": ["PROVIDER_ATTEMPT_ERROR"]})
    gate = "FAIL" if budget.stop_reason or issues or completed != len(plan) else "PASS"
    if gate == "PASS" and budget.batch == "SMOKE":
        gate = "PENDING_BEHAVIOR_SOURCE_REVIEW"
    report = {
        "schemaVersion": f"diagnostic-{identity.label}-run-v1", "batch": budget.batch, "gate": gate,
        "status": "COMPLETE" if completed == len(plan) else "INCOMPLETE",
        "expectedPairs": len(plan), "completedPairs": completed,
        "physicalCalls": budget.calls, "stopReason": budget.stop_reason, "issues": issues,
        "priorPhysicalCalls": budget.prior_calls,
        "newPhysicalCalls": budget.calls - budget.prior_calls,
        "attemptLineage": "PASS" if lineage_pass else "FAIL",
        "providerErrorCalls": journal_errors,
        "judgeStatus": "NOT_SCORED", "qualityAcceptance": "NOT_ESTABLISHED",
        "runtimeManifestSha256": _digest(output / "manifest.json"),
    }
    if identity.review is not None:
        report["strictTechnicalGate"] = report["gate"]
        report.update(identity.review(records, journal, manifest, report))
    _write_new(output / "report.json", report)
    return report


async def run_v5_diagnostic(
    *, repository_root: Path, baseline_root: Path, protocol_dir: Path, output_dir: Path,
    environment: Mapping[str, str], confirm_live_api: bool, batch: Batch,
    web_case: WebCase | None = None,
) -> dict[str, Any]:
    root, protocol, output = repository_root.resolve(), protocol_dir.resolve(), output_dir.resolve()
    if not confirm_live_api:
        raise ValueError("Explicit live opt-in is required")
    validate_v5_protocol(root, protocol)
    if batch != "SMOKE":
        raise ValueError("Development opens only after exact smoke acceptance is recorded")
    if web_case is None:
        raise ValueError("Smoke requires a real web/API/SSE driver")
    if not output.is_relative_to(root / "tmp") or output == root / "tmp" or output.exists():
        raise ValueError("Use a new output directory under tmp")
    if (protocol / f"v5-{batch.lower()}-reservation.json").exists():
        raise ValueError("This frozen batch is already reserved; no resume or new-output retry")
    budget: DiagnosticBudget | None = None

    def transform(providers: QueryProviders) -> QueryProviders:
        nonlocal budget
        reserve_batch(protocol, batch, output)
        budget = DiagnosticBudget(output, batch)
        return wrap_diagnostic_providers(providers, budget)

    async def writer(**kwargs: Any) -> dict[str, Any]:
        assert budget is not None
        manifest = dict(kwargs.pop("manifest"))
        inputs = freeze_diagnostic_inputs(root, manifest["inputHashes"])
        manifest["inputHashes"] = inputs
        manifest["runtimeFreezeSha256"] = hashlib.sha256(
            json.dumps(inputs, sort_keys=True).encode()).hexdigest()
        return await write_diagnostic_batch(**kwargs, manifest=manifest, budget=budget,
                                            web_case=web_case)

    return await run_native_baseline_comparison(
        repository_root=root, baseline_root=baseline_root, protocol_dir=protocol,
        output_dir=output, environment=environment, confirm_live_api=True, protocol_reviewed=True,
        hooks=ComparisonHooks(transform_providers=transform, writer=writer),
    )
