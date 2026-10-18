"""Fresh bounded execution and independent wire-lineage audit for T121A."""

from __future__ import annotations

import asyncio
import hashlib
import json
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

from edu_law_rag.providers.chat import ProviderRequestError, ProviderResponseError
from edu_law_rag.workflow.contracts import QuestionContext

from edu_law_eval.baseline_comparison import _inputs_unchanged, _write_new
from edu_law_eval.branch_ablation import VARIANTS, review_branch_smoke, run_branch_case
from edu_law_eval.branch_ablation_protocol import POLICY, validate_branch_protocol
from edu_law_eval.common_answer_judgment import prepare_common_judge_inputs
from edu_law_eval.common_baseline_workflow import CommonWorkflowSuite
from edu_law_eval.development_quality_check import evidence_requirement_groups
from edu_law_eval.diagnostic_budget import DiagnosticBudget, DiagnosticStop, append_receipt
from edu_law_eval.retrieval_comparison import GROUNDED_TYPES
from edu_law_eval.retrieval_scoring import FinalContextUnit, score_retrieval_case


class BranchBudget(DiagnosticBudget):
    def __init__(self, directory: Path, batch: str):
        if batch not in ("SMOKE", "DEVELOPMENT"):
            raise ValueError("Unknown branch batch")
        super().__init__(directory, "SMOKE" if batch == "SMOKE" else "DEVELOPMENT")
        self.cap = POLICY["smokeMaxCalls" if batch == "SMOKE" else "developmentMaxCalls"]

    def finish(self, call: int, *, response: str | None = None,
               error: ProviderRequestError | ProviderResponseError | None = None,
               wire: dict[str, object] | None = None, elapsed_ms: float | None = None) -> None:
        super().finish(call, response=response, error=error, wire=wire, elapsed_ms=elapsed_ms)
        if response is not None and (wire or {}).get("model") != "qwen3-5-4b":
            self.stop_reason = "MODEL_DRIFT"


def audit_branch_journal(
    journal: Sequence[Mapping[str, Any]], records: Sequence[Mapping[str, Any]], cap: int,
) -> list[str]:
    issues = []
    starts = [row for row in journal if row.get("event") == "START"]
    finishes = [row for row in journal if row.get("event") == "FINISH"]
    calls = [row.get("call") for row in starts]
    if (calls != list(range(1, len(starts) + 1))
            or calls != [row.get("call") for row in finishes]
            or [row.get("event") for row in journal] != ["START", "FINISH"] * len(starts)
            or len(starts) > cap):
        issues.append("ATTEMPT_LINEAGE_OR_CAP")
    expected = {(row["caseId"], row["method"]) for row in records}
    counts: Counter[tuple[str, str]] = Counter()
    for row in starts:
        key = (str(row.get("caseId")), str(row.get("method")))
        if key not in expected or row.get("method") not in VARIANTS or row.get("role") not in {
            "decision", "fast", "deep", "planner",
        }:
            issues.append("CALL_BINDING_OR_ROLE")
        counts[key] += 1
        digest = hashlib.sha256(json.dumps(row.get("messages"), ensure_ascii=False).encode())
        if digest.hexdigest() != row.get("inputSha256"):
            issues.append("REQUEST_HASH")
        schema = row.get("schema") or {}
        if "sections" in schema.get("properties", {}) and row.get("role") != "deep":
            issues.append("GENERATION_ROLE_PARITY")
    if any(count > 32 for count in counts.values()):
        issues.append("WORKFLOW_CAP")
    for row in finishes:
        if row.get("status") == "RESPONSE":
            if (row.get("wireResponse") or {}).get("model") != "qwen3-5-4b":
                issues.append("WIRE_MODEL")
            if row.get("errorCode") is not None:
                issues.append("WIRE_STATUS")
        elif row.get("status") != "ERROR" or row.get("errorCode") not in {
            "PROVIDER_OUTPUT_ERROR", "PROVIDER_REQUEST_ERROR", "PROVIDER_TIMEOUT",
            "PROVIDER_RATE_LIMIT", "PROVIDER_CONTEXT_LIMIT",
        }:
            issues.append("WIRE_STATUS")
    return sorted(set(issues))


async def write_branch_batch(
    *, repository_root: Path, output_dir: Path, suite: CommonWorkflowSuite,
    cases: Sequence[Mapping[str, Any]], manifest: Mapping[str, Any], budget: BranchBudget,
    protocol_validator: Callable[[Path], dict[str, Any]] | None = None,
    request_prefix: str = "t121a",
) -> dict[str, Any]:
    root, output = repository_root.resolve(), output_dir.resolve()
    if output / "attempts.jsonl" != budget.journal.resolve():
        raise ValueError("Branch budget and output differ")
    validate_protocol = protocol_validator or validate_branch_protocol
    frozen = validate_protocol(root)
    plan = frozen["smokePairs" if budget.batch == "SMOKE" else "developmentPairs"]
    by_id = {str(case["caseId"]): case for case in cases}
    _write_new(output / "manifest.json", dict(manifest) | {
        "schemaVersion": "branch-ablation-run-v1", "methods": list(VARIANTS),
        "bootstrapLoaderMethods": manifest["methods"], "expectedPairs": plan,
        "batch": budget.batch, "maxCalls": budget.cap, "judgeCalls": 0,
        "queryMode": "FRESH_ANALYSIS_SHARED_DEEP_NON_THINKING",
        "judgeQualification": "PROVISIONAL_UNCALIBRATED",
    })
    records = []
    for slot in plan:
        case = by_id[slot["caseId"]]
        row: dict[str, Any] = dict(slot) | {"caseType": case["caseType"], "status": "NOT_RUN"}
        if budget.stop_reason is None:
            try:
                current = validate_protocol(root)
                if current != frozen or not _inputs_unchanged(manifest):
                    raise DiagnosticStop("INPUT_DRIFT")
                budget.begin(slot["caseId"], slot["method"])
                append_receipt(output / "workflows.jsonl", dict(slot) | {"event": "START"})
                task = asyncio.ensure_future(run_branch_case(
                    suite, variant=slot["method"], question=str(case["question"]),
                    context=QuestionContext(),
                    request_id=f"{request_prefix}-{budget.batch}-{slot['caseId']}-{slot['method']}",
                ))
                done, _ = await asyncio.wait({task}, timeout=32 * 240 + 120)
                if not done:
                    budget.stop_reason = "WORKFLOW_DEADLINE"
                # Settle in-flight threaded transport; never abandon its receipt.
                result = await task
                if result.get("method") != slot["method"] or (
                    result.get("methodIdentity") != slot["method"]
                ) or result.get("caseId", slot["caseId"]) != slot["caseId"]:
                    raise DiagnosticStop("METHOD_IDENTITY_DRIFT")
                row.update(result)
                row["status"] = "COMPLETE"
                row["technicalIssues"] = []
                response = row["postVerifier"]["response"]
                row["outcomeIssues"] = ["WORKFLOW_ERROR"] if response["type"] == "ERROR" else []
                if row["presentationReceipt"]["finalTextBytes"] > 36000:
                    raise DiagnosticStop("CONTEXT_BUDGET_DRIFT")
                if case["caseType"] in GROUNDED_TYPES:
                    score = score_retrieval_case(
                        evidence_requirement_groups(case),
                        [FinalContextUnit.model_validate(item) for item in row["metricContext"]],
                        evaluate_precision=True,
                    )
                    row["retrievalScore"] = score.model_dump(mode="json", by_alias=True)
                    if budget.batch == "DEVELOPMENT":
                        for item in prepare_common_judge_inputs(row, case):
                            append_receipt(output / "judge-inputs.jsonl", {
                                **slot, "stage": item.stage.value,
                                "input": item.model_dump(mode="json", by_alias=True),
                            })
                if validate_protocol(root) != frozen or not _inputs_unchanged(manifest):
                    raise DiagnosticStop("INPUT_DRIFT")
            except DiagnosticStop as error:
                budget.stop_reason = str(error)
                row.update(status="ERROR", exceptionType="DiagnosticStop")
            except Exception as error:
                budget.stop_reason = "RUNTIME_CONTRACT_FAILURE"
                row.update(status="ERROR", exceptionType=type(error).__name__)
            finally:
                row["physicalCalls"] = budget.workflow_calls
                budget.end()
                append_receipt(output / "workflows.jsonl", dict(slot) | {
                    "event": "FINISH", "status": row["status"],
                    "physicalCalls": budget.workflow_calls,
                })
        append_receipt(output / "cases.jsonl", row)
        records.append(row)
        print(f"{request_prefix.upper()} {budget.batch} {slot['caseId']} {slot['method']}: "
              f"{row['status']} calls={budget.calls}", flush=True)
    journal = [json.loads(line) for line in budget.journal.read_text(encoding="utf-8").splitlines()]
    issues = audit_branch_journal(journal, records, budget.cap)
    if budget.batch == "SMOKE" and any(
        item.get("event") == "FINISH" and item.get("status") == "ERROR"
        and item.get("errorCode") != "PROVIDER_OUTPUT_ERROR" for item in journal
    ):
        issues.append("SMOKE_TRANSPORT_ERROR")
    complete = all(row["status"] == "COMPLETE" for row in records)
    gate = review_branch_smoke(records)["gate"] if budget.batch == "SMOKE" else (
        "PASS_DIAGNOSTIC_ONLY" if complete else "FAIL")
    if issues or budget.stop_reason:
        gate = "FAIL"
    report = {"status": "COMPLETE" if complete and not issues and not budget.stop_reason
              else "INCOMPLETE", "gate": gate, "settledSlots": sum(
                  row["status"] == "COMPLETE" for row in records),
              "expectedSlots": len(plan), "physicalCalls": budget.calls,
              "stopReason": budget.stop_reason, "technicalIssues": issues,
              "workflowErrors": sum(bool(row.get("outcomeIssues")) for row in records),
              "qualityAcceptance": "NOT_ESTABLISHED"}
    _write_new(output / "report.json", report)
    return report
