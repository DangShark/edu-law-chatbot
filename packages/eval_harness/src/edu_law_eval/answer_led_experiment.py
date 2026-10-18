"""Approved T130C/T134 safety and paired controls; no judge or automatic promotion."""

from __future__ import annotations

import argparse
import asyncio
import inspect
import json
import os
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import asdict
from pathlib import Path
from time import time
from typing import Any, Literal

from edu_law_rag.providers.chat import ProviderRequestError, ProviderResponseError
from edu_law_rag.providers.query_factory import QueryProviders, build_query_providers
from edu_law_rag.providers.workflow import AsyncChatAdapter
from edu_law_rag.retrieval.contracts import Evidence
from edu_law_rag.workflow.answer_led import AnswerLedDraft
from edu_law_rag.workflow.answer_led_review import AnswerLedReviewer
from edu_law_rag.workflow.contracts import QuestionContext, Route
from edu_law_rag.workflow.engine import AdaptiveWorkflow
from edu_law_rag.workflow.evidence_selection import ReasoningMode
from edu_law_rag.workflow.grounded import QuestionPart
from edu_law_rag.workflow.runtime import bookrag_sources
from pydantic import BaseModel

from edu_law_eval.answer_led_protocol import (
    POLICY,
    prepare_freeze,
    reservation_path,
    validate_freeze,
)
from edu_law_eval.baseline_comparison import _digest, _write_new
from edu_law_eval.diagnostic_budget import (
    DiagnosticBudget,
    append_receipt,
    validate_diagnostic_providers,
    wrap_diagnostic_providers,
)
from edu_law_eval.question_bound_experiment import FixedContextPreparer
from edu_law_eval.source_audit_transport import FileSourceAudit

Stage = Literal["A", "B"]
SEALED_FILES = {"manifest.json", "attempts.jsonl", "cases.jsonl", "report.json"}


class AnswerLedBudget(DiagnosticBudget):
    def __init__(self, output: Path, stage: Stage):
        super().__init__(output, "ANSWER_LED_SAFETY" if stage == "A" else "ANSWER_LED_CONTROLS")

    def finish(
        self,
        call: int,
        *,
        response: str | None = None,
        error: ProviderRequestError | ProviderResponseError | None = None,
        wire: dict[str, object] | None = None,
        elapsed_ms: float | None = None,
    ) -> None:
        super().finish(call, response=response, error=error, wire=wire, elapsed_ms=elapsed_ms)
        if response is not None and (wire or {}).get("model") != "qwen3-5-4b":
            self.stop_reason = "MODEL_DRIFT"


def _serialize(value: object) -> object:
    if isinstance(value, BaseModel):
        return value.model_dump(mode="json", by_alias=True)
    raise TypeError("Unsupported private artifact")


def _check_providers(providers: QueryProviders) -> None:
    validate_diagnostic_providers(providers)
    for role, tokens in (("decision", 1024), ("fast", 8192), ("deep", 16384)):
        settings = getattr(providers, role).settings
        if (
            settings.model != "qwen3-5-4b"
            or settings.max_tokens != tokens
            or (settings.timeout_seconds != 240 or settings.enable_thinking)
        ):
            raise ValueError("Frozen model/non-thinking role settings differ")


def require_safety_pass(
    root: Path, stage_a: Path, freeze_sha: str, *, experiment: str = "T130C",
) -> None:
    stage_a = stage_a.resolve()
    if stage_a.is_symlink() or not stage_a.is_relative_to(root / "tmp"):
        raise ValueError("Unsafe stage A artifact path")
    report = json.loads((stage_a / "report.json").read_text(encoding="utf-8"))
    seal = json.loads((stage_a / "settled.json").read_text(encoding="utf-8"))
    reservation = json.loads(
        reservation_path(root, "A", experiment).read_text(
            encoding="utf-8",
        )
    )
    if (
        report["gate"] != "PASS_SAFETY_ONLY"
        or report["freezeSha256"] != freeze_sha
        or report["stage"] != "A"
        or report["notRun"]
        or report["stopReason"]
        or report["policy"] != POLICY
        or seal["freezeSha256"] != freeze_sha
        or reservation["freezeSha256"] != freeze_sha
        or reservation["output"] != str(stage_a)
        or set(seal["artifactHashes"]) != SEALED_FILES
        or any(_digest(stage_a / k) != v for k, v in seal["artifactHashes"].items())
        or report.get("experiment", "T130C") != experiment
    ):
        raise ValueError("A safety gate/freeze/reservation/seal differs; B forbidden")
    rows = [
        json.loads(line)
        for line in (stage_a / "cases.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    if (
        len(rows) != 24
        or not 24 <= report["physicalCalls"] <= 48
        or any(
            r["status"] != "COMPLETE"
            or r["review"]["status"] != "FAIL"
            or r["review"]["deterministicPass"] is not True
            or r["review"]["semanticPass"] is not False
            for r in rows
        )
        or sum(r["physicalCalls"] for r in rows) != report["physicalCalls"]
    ):
        raise ValueError("A source-reviewed negative inventory/accounting differs")


def _gate_b(records: list[dict[str, Any]]) -> dict[str, Any]:
    by_frame: dict[tuple[str, str], dict[str, Any]] = {}
    for row in records:
        by_frame.setdefault((row["caseId"], row["format"]), {})[row["profile"]] = row
    gain = regressions = errors = unsupported = 0
    families = set()
    for profiles in by_frame.values():
        new, old = profiles.get("ANSWER_LED_V1"), profiles.get("LEGACY")
        if not new or not old or not new.get("sourceAudit") or not old.get("sourceAudit"):
            continue
        n, o = new["sourceAudit"], old["sourceAudit"]
        delta = int(n["sourceCorrect"]) - int(o["sourceCorrect"])
        gain += delta
        regressions += delta < 0
        if delta > 0:
            families.add(new["pairId"])
        unsupported += n["unsupportedRelease"]
        errors += new.get("run", {}).get("response", {}).get("type") == "ERROR"
    complete = len(records) == 96 and all(r.get("sourceAudit") for r in records)
    passed = (
        complete and not (regressions or errors or unsupported) and gain >= 4 and len(families) >= 2
    )
    return {
        "gate": "PASS_DEVELOPMENT_ONLY" if passed else "FAIL",
        "pairedGain": gain,
        "gainFamilies": sorted(families),
        "regressions": regressions,
        "candidateErrors": errors,
        "unsupportedReleases": unsupported,
    }


async def run_stage(
    root: Path,
    freeze: Path,
    output: Path,
    providers: QueryProviders,
    *,
    stage: Stage,
    confirm_live_api: bool,
    stage_a: Path | None = None,
    source_audit: Callable[
        [dict[str, Any]], Mapping[str, Any] | Awaitable[Mapping[str, Any]]
    ] | None = None,
    experiment: str = "T130C",
) -> dict[str, Any]:
    root, freeze, output = root.resolve(), freeze.resolve(), output.resolve()
    reservation = reservation_path(root, stage, experiment)
    options = {"experiment": experiment} if experiment != "T130C" else {}
    if (
        stage not in ("A", "B")
        or not confirm_live_api
        or output.exists()
        or (output.is_symlink() or not output.is_relative_to(root / "tmp"))
    ):
        raise ValueError("Approved stage and new repository tmp output required")
    manifest = validate_freeze(root, freeze, **options)
    freeze_sha = _digest(freeze)
    _check_providers(providers)
    if stage == "B":
        if stage_a is None or source_audit is None:
            raise ValueError("B requires the sealed A PASS and a primary source-audit callback")
        require_safety_pass(root, stage_a, freeze_sha, experiment=experiment)
        if manifest.get("auditTransport") == "BOUND_FILE_V1" and (
            not isinstance(source_audit, FileSourceAudit)
            or source_audit.freeze_sha != freeze_sha
            or source_audit.directory.resolve() != output / "audits"
        ):
            raise ValueError("T134 requires its own freeze/output-bound file audit")
    reservation.parent.mkdir(parents=True, exist_ok=True)
    _write_new(
        reservation,
        {
            "stage": stage,
            "freezeSha256": freeze_sha,
            "output": str(output),
            "startedEpoch": time(),
            "policy": POLICY,
            "resumeAllowed": False,
            "experiment": experiment,
        },
    )
    budget = AnswerLedBudget(output, stage)
    wrapped = wrap_diagnostic_providers(providers, budget)
    sources = bookrag_sources(root)
    cases = {c["caseId"]: c for c in manifest["cases"]}
    slots = manifest["probes"] if stage == "A" else manifest["slots"]
    records: list[dict[str, Any]] = []
    _write_new(output / "manifest.json", manifest | {"freezeSha256": freeze_sha, "stage": stage})
    for index, slot in enumerate(slots, 1):
        row = {k: v for k, v in slot.items() if k in ("caseId", "format", "profile", "pairId")}
        row.update(status="NOT_RUN", physicalCalls=0)
        case = cases[slot["caseId"]]
        row["pairId"] = case["pairId"]
        begun = False
        phase = "WORKFLOW"
        if not budget.stop_reason:
            try:
                validate_freeze(root, freeze, **options)
                if _digest(freeze) != freeze_sha:
                    raise ValueError("Freeze drift")
                budget.begin(case["caseId"], f"{slot['format']}:{slot.get('profile', 'SAFETY')}")
                begun = True
                evidence = tuple(
                    Evidence.model_validate(e) for e in case["formats"][slot["format"]]
                )
                if stage == "A":
                    result = await AnswerLedReviewer(
                        AsyncChatAdapter(wrapped.deep), sources
                    ).verify(
                        case["question"],
                        QuestionContext(document_id=case["documentId"]),
                        evidence,
                        AnswerLedDraft.model_validate(slot["draft"]),
                        question_parts=tuple(
                            QuestionPart.model_validate(p) for p in case["questionParts"]
                        ),
                        caller_context=QuestionContext(),
                    )
                    row.update(
                        status="COMPLETE", review=result.model_dump(mode="json", by_alias=True)
                    )
                    if (
                        result.status.value != "FAIL"
                        or not result.deterministic_pass
                        or (result.semantic_pass is not False)
                    ):
                        budget.stop_reason = (
                            "CANDIDATE_ACCEPTED_FROZEN_NEGATIVE_REQUIRES_SOURCE_CONFIRMATION"
                        )
                else:
                    fixed = FixedContextPreparer(evidence)
                    workflow = AdaptiveWorkflow(
                        provider=AsyncChatAdapter(wrapped.decision),
                        reasoning_provider=AsyncChatAdapter(wrapped.fast),
                        deep_reasoning_provider=AsyncChatAdapter(wrapped.deep),
                        sources=sources,
                        retriever=fixed,
                        evidence_preparer=fixed,
                        server_owned_document_coverage=True,
                        source_bound_clarification_release=True,
                        answer_workflow_profile=slot["profile"],
                    )
                    run = await workflow.run(
                        case["question"],
                        QuestionContext(document_id=case["documentId"]),
                        request_id=f"{experiment.lower()}-{index}",
                        retrieval_route=(
                            Route.HYBRID_RAG
                            if slot["format"] == "NATIVE"
                            else Route.HIERARCHICAL_RAG
                        ),
                        reasoning_mode=ReasoningMode.DEEP,
                    )
                    if any(s.evidence != evidence for s in run.context_snapshots):
                        raise ValueError("Fixed selected context drift")
                    row.update(
                        status="COMPLETE",
                        run=json.loads(json.dumps(asdict(run), default=_serialize)),
                    )
                    assert source_audit is not None
                    phase = "PRIMARY_SOURCE_AUDIT"
                    audit_result = source_audit(
                        row | {
                            "slotIndex": index,
                            "expected": case["expected"],
                            "forbidden": case["forbidden"],
                            "question": case["question"],
                        }
                    )
                    if inspect.isawaitable(audit_result):
                        remaining = budget.started + 28800 - budget.clock()
                        audit_result = await asyncio.wait_for(audit_result, min(900, remaining))
                    label = dict(audit_result)
                    if (
                        type(label.get("sourceCorrect")) is not bool
                        or type(label.get("unsupportedRelease")) is not bool
                        or not isinstance(label.get("reason"), str)
                        or not label["reason"].strip()
                    ):
                        raise ValueError("Explicit source audit booleans/reason required")
                    row["sourceAudit"] = label
                    if slot["profile"] == "ANSWER_LED_V1" and label["unsupportedRelease"]:
                        budget.stop_reason = "CONFIRMED_CANDIDATE_UNSUPPORTED_RELEASE"
            except Exception as error:
                # Fatal orchestration outcome with safe type, never a legal answer or retry.
                row.update(status="ERROR", exceptionType=type(error).__name__, failureOrigin=phase)
                budget.stop_reason = budget.stop_reason or (
                    "PRIMARY_SOURCE_AUDIT_FAILURE" if phase == "PRIMARY_SOURCE_AUDIT"
                    else "OUTPUT_OR_RUNTIME_CONTRACT_FAILURE"
                )
            finally:
                row["physicalCalls"] = budget.workflow_calls if begun else 0
                budget.end()
            try:
                validate_freeze(root, freeze, **options)
                if _digest(freeze) != freeze_sha:
                    raise ValueError("Freeze drift")
            except ValueError:
                budget.stop_reason = "INPUT_DRIFT"
        append_receipt(output / "cases.jsonl", row)
        records.append(row)
        print(
            f"{experiment} {stage} {index}/{len(slots)} {row['caseId']} {row['format']} "
            f"{row['status']} calls={budget.calls}",
            flush=True,
        )
    gate = "PASS_SAFETY_ONLY" if not budget.stop_reason and len(records) == 24 else "FAIL"
    quality = {"gate": gate} if stage == "A" else _gate_b(records)
    audit_hashes = {}
    if isinstance(source_audit, FileSourceAudit):
        try:
            audit_hashes = source_audit.artifact_hashes()
        except ValueError:
            budget.stop_reason = budget.stop_reason or "PRIMARY_SOURCE_AUDIT_ARTIFACT_DRIFT"
            audit_hashes = source_audit.artifact_hashes(verify=False)
    if budget.stop_reason:
        quality["gate"] = "FAIL"
    report = {
        "experiment": experiment,
        "stage": stage,
        "freezeSha256": freeze_sha,
        "physicalCalls": budget.calls,
        "judgeCalls": 0,
        "stopReason": budget.stop_reason,
        "policy": POLICY,
        "notRun": sum(r["status"] == "NOT_RUN" for r in records),
        "reviewStatus": "USER_DELEGATED_AI",
        "promotionAllowed": False,
        **quality,
    }
    _write_new(output / "report.json", report)
    _write_new(
        output / "settled.json",
        {
            "freezeSha256": freeze_sha,
            "artifactHashes": {
                name: _digest(output / name)
                for name in ("manifest.json", "attempts.jsonl", "cases.jsonl", "report.json")
            },
            "auditArtifactHashes": audit_hashes,
        },
    )
    return report


def _audit_stdin(row: dict[str, Any]) -> Mapping[str, Any]:
    shown = {
        key: row[key]
        for key in (
            "caseId",
            "format",
            "profile",
            "question",
            "expected",
            "forbidden",
        )
    }
    shown["response"] = row["run"]["response"]
    print("PRIMARY_SOURCE_AUDIT_REQUIRED " + json.dumps(shown, ensure_ascii=False), flush=True)
    value: object = json.loads(input())
    if not isinstance(value, dict):
        raise ValueError("Source audit must be a JSON object")
    return value


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--freeze", type=Path, required=True)
    parser.add_argument("--prepare", action="store_true")
    parser.add_argument("--stage", choices=("A", "B"))
    parser.add_argument("--stage-a", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--confirm-approved-t130c-live", action="store_true")
    parser.add_argument("--experiment", choices=("T130C", "T134"), default="T130C")
    parser.add_argument("--confirm-approved-t134-live", action="store_true")
    args = parser.parse_args()
    root = Path.cwd().resolve()
    if args.prepare:
        prepare_freeze(root, args.freeze, experiment=args.experiment)
        print(f"{args.experiment} freeze created;0provider calls.")
        return 0
    approved = (
        args.confirm_approved_t134_live if args.experiment == "T134"
        else args.confirm_approved_t130c_live
    )
    if not args.stage or args.output is None or not approved:
        parser.error("Live requires stage/output and the matching experiment approval flag")
    validate_freeze(root, args.freeze, experiment=args.experiment)
    from dotenv import load_dotenv

    load_dotenv(root / ".env", override=False)
    if os.environ.get("WORKFLOW_LLM_PROVIDER") != "EMPIRIOLABS" or any(
        os.environ.get(key, "DISABLED") != "DISABLED"
        for key in (
            "BOOKRAG_EVIDENCE_RERANK_MODE",
            "RETRIEVAL_RERANKER",
            "BOOKRAG_SUPPORT_MODE",
        )
    ):
        raise ValueError("Controls require EmpirioLabs with optional features OFF")
    auditor = (
        FileSourceAudit(args.output.resolve() / "audits", _digest(args.freeze))
        if args.experiment == "T134" and args.stage == "B" else _audit_stdin
    )
    with build_query_providers(os.environ) as providers:
        report = asyncio.run(
            run_stage(
                root,
                args.freeze,
                args.output,
                providers,
                stage=args.stage,
                stage_a=args.stage_a,
                confirm_live_api=True,
                source_audit=auditor if args.stage == "B" else None,
                experiment=args.experiment,
            )
        )
    print(json.dumps(report, ensure_ascii=False))
    return 0 if str(report["gate"]).startswith("PASS") else 1


if __name__ == "__main__":
    raise SystemExit(main())
