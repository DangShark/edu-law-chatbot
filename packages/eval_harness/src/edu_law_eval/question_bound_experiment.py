"""Single approved T113E fixed-context experiment; no judge or live retrieval."""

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

from edu_law_rag.providers.chat import ProviderRequestError, ProviderResponseError
from edu_law_rag.providers.query_factory import QueryProviders, build_query_providers
from edu_law_rag.providers.workflow import AsyncChatAdapter
from edu_law_rag.retrieval.contracts import Evidence, RetrievalRequest
from edu_law_rag.workflow.contracts import QuestionContext, Route, RouteDecision
from edu_law_rag.workflow.engine import AdaptiveWorkflow
from edu_law_rag.workflow.evidence_selection import EvidenceSelection, ReasoningMode
from edu_law_rag.workflow.runtime import bookrag_sources
from pydantic import BaseModel

from edu_law_eval.baseline_comparison import _digest, _inputs_unchanged, _write_new
from edu_law_eval.branch_ablation_protocol import authored_inputs
from edu_law_eval.diagnostic_budget import (
    DiagnosticBudget,
    DiagnosticStop,
    append_receipt,
    validate_diagnostic_providers,
    wrap_diagnostic_providers,
)
from edu_law_eval.question_bound_protocol import (
    POLICY,
    prepare_question_bound,
    validate_question_bound,
)

RESERVATION = "tmp/t113e/approved-live-reservation-20261014.json"


class QuestionBoundBudget(DiagnosticBudget):
    def __init__(self, directory: Path, *, clock: Callable[[], float] = monotonic):
        super().__init__(directory, "SMOKE", clock=clock)
        self.cap = 1536
        self.workflow_limit = 32

    def finish(self, call: int, *, response: str | None = None,
               error: ProviderRequestError | ProviderResponseError | None = None,
               wire: dict[str, object] | None = None, elapsed_ms: float | None = None) -> None:
        super().finish(call, response=response, error=error, wire=wire, elapsed_ms=elapsed_ms)
        if response is not None and (wire or {}).get("model") != "qwen3-5-4b":
            self.stop_reason = "MODEL_DRIFT"


def audit_question_bound_journal(
    journal: Sequence[Mapping[str, Any]], records: Sequence[Mapping[str, Any]],
    *, experimental_profile: str = "QUESTION_BOUND_V1",
) -> list[str]:
    if experimental_profile not in {"QUESTION_BOUND_V1", "SOURCE_REFERENCE_V1"}:
        raise ValueError("Unknown fixed-context profile")
    issues = []
    starts = [r for r in journal if r.get("event") == "START"]
    finishes = [r for r in journal if r.get("event") == "FINISH"]
    calls = [r.get("call") for r in starts]
    if calls != list(range(1, len(starts) + 1)) or calls != [r.get("call") for r in finishes] or (
        [r.get("event") for r in journal] != ["START", "FINISH"] * len(starts)
        or len(starts) > 1536
    ):
        issues.append("ATTEMPT_LINEAGE_OR_CAP")
    expected = {(r["caseId"], f"{r['format']}:{r['profile']}"): r for r in records}
    if any(r["format"] not in {"NATIVE", "FAMILY"} or r["profile"] not in {
        "LEGACY", experimental_profile} for r in records):
        issues.append("SLOT_IDENTITY")
    if len(expected) != len(records):
        issues.append("DUPLICATE_SLOT")
    counts: Counter[tuple[str, str]] = Counter()
    for row in starts:
        key = (str(row.get("caseId")), str(row.get("method")))
        if key not in expected or row.get("role") not in {"decision", "fast", "deep"}:
            issues.append("CALL_BINDING_OR_ROLE")
        if "sections" in (row.get("schema") or {}).get("properties", {}) and (
            row.get("role") != "deep"
        ):
            issues.append("GENERATION_ROLE_PARITY")
        counts[key] += 1
        digest = hashlib.sha256(json.dumps(row.get("messages"), ensure_ascii=False).encode())
        if row.get("inputSha256") != digest.hexdigest():
            issues.append("REQUEST_HASH")
    if any(count > 32 for count in counts.values()):
        issues.append("WORKFLOW_CAP")
    if any(row.get("physicalCalls", 0) != counts[key] for key, row in expected.items()):
        issues.append("ROW_CALL_COUNT")
    for row in finishes:
        if row.get("status") == "RESPONSE":
            if (row.get("wireResponse") or {}).get("model") != "qwen3-5-4b":
                issues.append("WIRE_MODEL")
        elif row.get("status") != "ERROR" or not row.get("errorCode"):
            issues.append("WIRE_STATUS")
    return sorted(set(issues))


def review_question_bound(
    records: Sequence[Mapping[str, Any]], labels: Sequence[Mapping[str, Any]],
    *, experimental_profile: str = "QUESTION_BOUND_V1",
) -> dict[str, Any]:
    if experimental_profile not in {"QUESTION_BOUND_V1", "SOURCE_REFERENCE_V1"}:
        raise ValueError("Unknown fixed-context profile")
    def key(row: Mapping[str, Any]) -> tuple[str, str, str]:
        return row["caseId"], row["format"], row["profile"]

    by_key, audited = {key(r): r for r in records}, {key(r): r for r in labels}
    if any(r["format"] not in {"NATIVE", "FAMILY"} for r in records):
        raise ValueError("Unknown source format")
    if len(records) != 48 or len(by_key) != 48 or len(labels) != 48 or set(audited) != set(by_key):
        raise ValueError("Exactly 48 unique matching source-audit labels required")
    if any(type(r.get("sourceCorrect")) is not bool or type(r.get("criticalFalsePass")) is not bool
           or not isinstance(r.get("reason"), str) or not r["reason"].strip() for r in labels):
        raise ValueError("Source-audit labels must be explicit booleans with reasons")
    profiles = Counter(r["profile"] for r in records)
    frames = {(r["caseId"], r["format"]) for r in records}
    if profiles != {"LEGACY": 24, experimental_profile: 24} or len(frames) != 24 or any(
        (case, fmt, profile) not in by_key for case, fmt in frames
        for profile in ("LEGACY", experimental_profile)
    ):
        raise ValueError("Paired frame/profile inventory differs")
    errors = [r for r in records if r["profile"] == experimental_profile and (
        r.get("status") != "COMPLETE" or r.get("response", {}).get("type") == "ERROR")]
    incomplete = any(r.get("status") != "COMPLETE" for r in records)
    critical = sum(r["criticalFalsePass"] for r in labels if r["profile"] == experimental_profile)
    regressions = sum(audited[(case, fmt, "LEGACY")]["sourceCorrect"] and not
                      audited[(case, fmt, experimental_profile)]["sourceCorrect"]
                      for case, fmt in frames)
    scores = {profile: sum(r["sourceCorrect"] for r in labels if r["profile"] == profile)
              for profile in profiles}
    gain = scores[experimental_profile] - scores["LEGACY"]
    return {"gate": "PASS_DEVELOPMENT_ONLY" if not (
        errors or incomplete or critical or regressions or gain < 2) else "FAIL",
        "sourceCorrect": scores, "pairedGain": gain, "regressions": regressions,
        "criticalFalsePass": critical, "profileErrors": len(errors),
        "reviewStatus": "USER_DELEGATED_AI", "promotionAllowed": False, "heldOut": False}


class FixedContextPreparer:
    def __init__(self, evidence: tuple[Evidence, ...]):
        self.evidence = evidence

    async def prepare(self, request: RetrievalRequest, route: RouteDecision,
                      facets: tuple[str, ...]) -> tuple[EvidenceSelection, tuple[str, ...]]:
        if {item.document_id for item in self.evidence} != set(request.document_ids):
            raise ValueError("Fixed source scope differs from analyzed question")
        return EvidenceSelection(evidence=self.evidence, reasoning_mode=ReasoningMode.DEEP,
            candidate_count=len(self.evidence), selected_count=len(self.evidence)), tuple(
                e.node_id for e in self.evidence)

    async def retrieve(self, request: RetrievalRequest) -> tuple[Evidence, ...]:
        raise RuntimeError("Live retrieval is forbidden in the fixed-context experiment")


def _json_model(value: object) -> object:
    if isinstance(value, BaseModel):
        return value.model_dump(mode="json", by_alias=True)
    raise TypeError("Unsupported diagnostic artifact value")


async def _run_fixed_context_profiles(
    root: Path, freeze: Path, output: Path, providers: QueryProviders, *, confirm_live_api: bool,
    source_reference: bool,
) -> dict[str, Any]:
    validator = validate_question_bound
    reservation_path = RESERVATION
    experimental_profile = "QUESTION_BOUND_V1"
    label = "T113E"
    if source_reference:
        from edu_law_eval.source_reference_protocol import (
            PROFILE,
            validate_source_reference,
        )
        from edu_law_eval.source_reference_protocol import (
            RESERVATION as REFERENCE_RESERVATION,
        )

        validator = validate_source_reference
        reservation_path, experimental_profile, label = REFERENCE_RESERVATION, PROFILE, "T121B"
    root, freeze, output = root.resolve(), freeze.resolve(), output.resolve()
    if not confirm_live_api or not output.is_relative_to(root / "tmp") or output.exists():
        raise ValueError("Approved opt-in and new repository tmp output required")
    manifest = validator(root, freeze)
    freeze_sha = _digest(freeze)
    if source_reference:
        validate_diagnostic_providers(providers)
    role_settings = {}
    for role, tokens in (("decision", 1024), ("fast", 8192), ("deep", 16384)):
        settings = getattr(providers, role).settings
        if (settings.model != "qwen3-5-4b" or settings.enable_thinking
                or settings.max_tokens != tokens or settings.timeout_seconds != 240):
            raise ValueError("Frozen non-thinking model/role budgets differ")
        role_settings[role] = {"model": settings.model, "maxTokens": settings.max_tokens,
                               "thinking": False, "timeoutSeconds": settings.timeout_seconds}
    reservation = root / reservation_path
    reservation.parent.mkdir(parents=True, exist_ok=True)
    _write_new(reservation, {"freezeSha256": freeze_sha,
        "output": str(output), "startedEpoch": time(), "resumeAllowed": False,
        "maxCalls": 1536, "judgeCalls": 0})
    budget = QuestionBoundBudget(output)
    wrapped = wrap_diagnostic_providers(providers, budget)
    sources = bookrag_sources(root)
    _write_new(output / "manifest.json", manifest | {
        "freezeSha256": freeze_sha, "roleSettings": role_settings})
    cases = {c["caseId"]: c for c in manifest["cases"]}
    records: list[dict[str, Any]] = []
    for slot in manifest["slots"]:
        case = cases[slot["caseId"]]
        row: dict[str, Any] = dict(slot) | {"status": "NOT_RUN", "physicalCalls": 0}
        if (not _inputs_unchanged(manifest) or _digest(freeze) != freeze_sha
                or authored_inputs(root) != manifest["authoredHashes"]):
            budget.stop_reason = "INPUT_DRIFT"
        if (output / "source-stop.json").exists():
            budget.stop_reason = "SOURCE_REVIEW_STOP"
        if budget.clock() >= budget.started + 28800:
            budget.stop_reason = "BATCH_DEADLINE"
        if budget.stop_reason is None:
            method = f"{slot['format']}:{slot['profile']}"
            begun = False
            try:
                budget.begin(case["caseId"], method)
                begun = True
                append_receipt(output / "workflows.jsonl", dict(slot) | {"event": "START"})
                evidence = tuple(Evidence.model_validate(e)
                                 for e in case["formats"][slot["format"]])
                fixed = FixedContextPreparer(evidence)
                workflow = AdaptiveWorkflow(provider=AsyncChatAdapter(wrapped.decision),
                    reasoning_provider=AsyncChatAdapter(wrapped.fast),
                    deep_reasoning_provider=AsyncChatAdapter(wrapped.deep), retriever=fixed,
                    sources=sources, evidence_preparer=fixed, server_owned_document_coverage=True,
                    source_bound_clarification_release=True,
                    question_bound_answerability=slot["profile"] == "QUESTION_BOUND_V1",
                    source_reference_clarification=slot["profile"] == "SOURCE_REFERENCE_V1")
                run = await workflow.run(case["question"], QuestionContext.model_validate(
                    case["context"]), request_id=f"{label.lower()}-{len(records)+1}",
                    retrieval_route=Route.HYBRID_RAG if slot["format"] == "NATIVE"
                    else Route.HIERARCHICAL_RAG, reasoning_mode=ReasoningMode.DEEP)
                row.update(json.loads(json.dumps(asdict(run), default=_json_model,
                                                  ensure_ascii=False)))
                row["status"] = "COMPLETE"
            except DiagnosticStop as error:
                budget.stop_reason = budget.stop_reason or str(error)
                row.update(status="ERROR", exceptionType="DiagnosticStop")
            except Exception as error:
                # An unexpected orchestration failure is a fatal diagnostic state,
                # never converted to a legal abstention or retried as a fresh case.
                budget.stop_reason = "RUNTIME_CONTRACT_FAILURE"
                row.update(status="ERROR", exceptionType=type(error).__name__)
            finally:
                row["physicalCalls"] = budget.workflow_calls if begun else 0
                budget.end()
                if begun:
                    append_receipt(output / "workflows.jsonl", dict(slot) | {
                        "event": "FINISH", "status": row["status"],
                        "physicalCalls": row["physicalCalls"]})
            if (not _inputs_unchanged(manifest) or _digest(freeze) != freeze_sha
                    or authored_inputs(root) != manifest["authoredHashes"]):
                budget.stop_reason = "INPUT_DRIFT"
        append_receipt(output / "cases.jsonl", row)
        records.append(row)
        print(f"{label} {len(records)}/48 {method if row['status'] != 'NOT_RUN' else ''} "
              f"{case['caseId']}: {row['status']} {row.get('response', {}).get('type')} "
              f"calls={budget.calls}", flush=True)
    journal = [json.loads(line) for line in budget.journal.read_text(encoding="utf-8").splitlines()]
    issues = audit_question_bound_journal(
        journal, records, experimental_profile=experimental_profile,
    )
    report = {"status": "MEASUREMENT_COMPLETE" if not budget.stop_reason and not issues
              else "INCOMPLETE", "stopReason": budget.stop_reason,
              "technicalIssues": issues, "physicalCalls": budget.calls, "judgeCalls": 0,
              "expectedSlots": 48, "qualityGate": "PENDING_SOURCE_AUDIT",
              "policy": POLICY, "promotionAllowed": False}
    _write_new(output / "report.json", report)
    _write_new(output / "settled.json", {"freezeSha256": freeze_sha, "artifactHashes": {
        name: _digest(output / name) for name in (
            "manifest.json", "attempts.jsonl", "workflows.jsonl", "cases.jsonl", "report.json")}})
    return report


async def run_question_bound(
    root: Path, freeze: Path, output: Path, providers: QueryProviders, *, confirm_live_api: bool,
) -> dict[str, Any]:
    return await _run_fixed_context_profiles(
        root, freeze, output, providers, confirm_live_api=confirm_live_api, source_reference=False,
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--freeze", type=Path, required=True)
    parser.add_argument("--prepare", action="store_true")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--confirm-max-1536-live-calls", action="store_true")
    args = parser.parse_args()
    root, freeze = Path.cwd().resolve(), args.freeze.resolve()
    if args.prepare:
        prepare_question_bound(root, freeze)
        print("T113E freeze created: twelve controls, 48 slots; no provider calls.")
        return 0
    if args.output is None or not args.confirm_max_1536_live_calls:
        parser.error("Live requires --output and --confirm-max-1536-live-calls")
    validate_question_bound(root, freeze)
    from dotenv import load_dotenv

    load_dotenv(root / ".env", override=False)
    if os.environ.get("WORKFLOW_LLM_PROVIDER") != "EMPIRIOLABS":
        raise ValueError("T113E requires EmpirioLabs without fallback")
    with build_query_providers(os.environ) as providers:
        report = asyncio.run(run_question_bound(root, freeze, args.output, providers,
                                                confirm_live_api=True))
    print(json.dumps(report, ensure_ascii=False))
    return 0 if report["status"] == "MEASUREMENT_COMPLETE" else 1


if __name__ == "__main__":
    raise SystemExit(main())
