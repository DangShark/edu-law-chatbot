"""Approved diagnostic acceptance; never converts a semantic failure into quality PASS."""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from collections.abc import Mapping, Sequence
from typing import Any

from edu_law_rag.workflow.contracts import WorkflowResponseAdapter
from edu_law_rag.workflow.grounded import GroundedDraft
from pydantic import ValidationError

from edu_law_eval.common_baseline_workflow import COMMON_WORKFLOW_PROFILE
from edu_law_eval.diagnostic_protocol import METHODS, diagnostic_pairs

OUTPUT_ERRORS = {"INVALID_SCHEMA", "INVALID_JSON", "EMPTY_CONTENT", "TRUNCATED", "INCOMPLETE"}


def review_v6_smoke(
    records: Sequence[Mapping[str, Any]], journal: Sequence[Mapping[str, Any]],
    manifest: Mapping[str, Any], report: Mapping[str, Any],
) -> dict[str, Any]:
    """Fail closed on readiness/infra errors, retain handled output and semantic outcomes."""
    issues: list[str] = []
    expected = diagnostic_pairs([
        {"caseId": case_id} for case_id in ("pilot-002", "pilot-146", "pilot-019")
    ], "SMOKE")
    if [{key: row.get(key) for key in ("caseId", "method", "entrypoint")}
        for row in records] != expected:
        issues.append("SMOKE_PAIR_IDENTITY")
    if report.get("stopReason") or report.get("priorPhysicalCalls", 0) != 0:
        issues.append("BATCH_STOP_OR_CARRIED_COUNTER")
    if manifest.get("methods") != list(METHODS) or (
        manifest.get("commonWorkflowProfile") != COMMON_WORKFLOW_PROFILE
    ):
        issues.append("COMMON_PARITY")
    bridge = manifest.get("bridgeAudit", {})
    if bridge.get("chunkCount") != 512 or bridge.get("mappedChunkCount") != 512 or (
        bridge.get("unmappedChunkIds") != []
    ):
        issues.append("CANONICAL_BRIDGE")
    starts = [row for row in journal if row.get("event") == "START"]
    finishes = [row for row in journal if row.get("event") == "FINISH"]
    calls = [row.get("call") for row in starts]
    if calls != list(range(1, len(starts) + 1)) or (
        calls != [row.get("call") for row in finishes]
    ) or (
        len(journal) != 2 * len(starts)
        or [row.get("event") for row in journal] != ["START", "FINISH"] * len(starts)
        or report.get("physicalCalls") != len(starts) or len(starts) > 320
    ):
        issues.append("ATTEMPT_LINEAGE_OR_CAP")
    pairs = {(row["caseId"], row["method"]) for row in expected}
    bindings = Counter((row.get("caseId"), row.get("method")) for row in starts)
    for start in starts:
        if (start.get("caseId"), start.get("method")) not in pairs or start.get("role") not in {
            "decision", "planner", "deep", "fast",
        }:
            issues.append("CALL_BINDING_OR_DISABLED_ROLE")
        request_hash = hashlib.sha256(
            json.dumps(start.get("messages"), ensure_ascii=False).encode()
        ).hexdigest()
        if request_hash != start.get("inputSha256"):
            issues.append("REQUEST_HASH")
        if "sections" in start.get("schema", {}).get("properties", {}) and (
            start.get("role") != "deep"
        ):
            issues.append("GENERATION_ROLE_PARITY")
    if any(count > 32 for count in bindings.values()):
        issues.append("WORKFLOW_CAP")
    for finish in finishes:
        wire = finish.get("wireResponse")
        if not isinstance(wire, dict) or wire.get("model") != "qwen3-5-4b":
            issues.append("WIRE_MODEL")
        if finish.get("status") not in {"RESPONSE", "ERROR"} or (
            finish.get("status") == "ERROR" and finish.get("errorCode") != "PROVIDER_OUTPUT_ERROR"
        ) or (
            finish.get("status") == "RESPONSE" and finish.get("errorCode") is not None
        ):
            issues.append("PROVIDER_INFRA_OR_UNKNOWN_ERROR")
    draft_methods: set[str] = set()
    outcomes: Counter[str] = Counter()
    output_error_rows = 0
    for row in records:
        if row.get("status") != "COMPLETE":
            issues.append("UNSETTLED_WORKFLOW")
            continue
        response = row.get("postVerifier", {}).get("response", {})
        try:
            WorkflowResponseAdapter.validate_python(response)
        except ValidationError:
            issues.append("INVALID_FINAL_RESPONSE")
            continue
        outcomes[response["type"]] += 1
        trace = response.get("trace", {})
        attempts = trace.get("outputAttempts", [])
        errors = [item.get("errorCode") for item in attempts if item.get("errorCode")]
        if errors:
            output_error_rows += 1
        if any(error not in OUTPUT_ERRORS for error in errors):
            issues.append("NON_OUTPUT_ATTEMPT_FAILURE")
        if any(
            item.get("errorCode") != "PROVIDER_OUTPUT_ERROR"
            or item.get("responseCode") == "INVALID_ENVELOPE"
            or item.get("statusCode") not in (None, 200)
            or not errors for item in trace.get("failures", [])
        ):
            issues.append("PROVIDER_FAILURE")
        if response["type"] == "ERROR" and (
            response.get("code") != "PROVIDER_OUTPUT_ERROR" or not errors
        ):
            issues.append("UNKNOWN_OR_UNGUARDED_ERROR")
        context = row.get("finalContext", [])
        if sum(len(item["text"].encode("utf8")) for item in context) > 36000:
            issues.append("CONTEXT_BUDGET")
        if row.get("caseId") in {"pilot-002", "pilot-146"}:
            draft = row.get("preVerifier", {}).get("draft")
            generation_call = any(
                (start.get("caseId"), start.get("method")) == (row["caseId"], row["method"])
                and "sections" in start.get("schema", {}).get("properties", {}) for start in starts
            )
            if draft and context and row.get("metricContext") and generation_call:
                try:
                    parsed = GroundedDraft.model_validate(draft)
                    if parsed.answer or parsed.sections or parsed.claims:
                        draft_methods.add(row["method"])
                except ValidationError:
                    issues.append("INVALID_PRE_DRAFT")
        if row.get("entrypoint") == "WEB_API_SSE":
            receipt = row.get("webReceipt", {})
            if row.get("webTechnicalIssues") or receipt.get("exitCode") != 0 or (
                receipt.get("realApi") is not True or receipt.get("postCount") != 1
                or receipt.get("done") is not True or not receipt.get("canonicalSource")
                or receipt.get("pageErrors") != []
            ):
                issues.append("WEB_API_SSE")
    if draft_methods != set(METHODS):
        issues.append("MISSING_GROUNDED_DRAFT_METHOD")
    return {"gate": "FAIL" if issues else "PASS_DIAGNOSTIC_ONLY",
            "diagnosticIssues": sorted(set(issues)), "expectedPairs": 10,
            "groundedDraftMethods": [method for method in METHODS if method in draft_methods],
            "responseTypes": dict(outcomes), "outputErrorRows": output_error_rows,
            "qualityAcceptance": "NOT_ESTABLISHED", "judgeStatus": "NOT_SCORED"}
