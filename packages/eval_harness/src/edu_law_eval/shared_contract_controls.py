"""Four frozen, explicitly approved v3 controls; not a v5 restart or comparison."""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
from collections.abc import Callable, Mapping
from dataclasses import asdict
from pathlib import Path
from typing import Any

from edu_law_rag.providers.query_factory import QueryProviders, build_query_providers
from edu_law_rag.workflow.contracts import QuestionContext
from edu_law_rag.workflow.runtime import WorkflowRuntime, build_workflow_runtime

from edu_law_eval.diagnostic_budget import (
    DiagnosticBudget,
    append_receipt,
    wrap_diagnostic_providers,
)


def _hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _write_new(path: Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf8") as stream:
        stream.write(json.dumps(payload, ensure_ascii=False, indent=2) + "\n")


def _under_tmp(root: Path, path: Path) -> None:
    if not path.resolve().is_relative_to(root.resolve() / "tmp"):
        raise ValueError("Control artifacts must be beneath repository tmp")


def freeze_controls(root: Path, controls: Path, destination: Path) -> None:
    """Pin authored code/config/canonical data before loading provider credentials."""
    _under_tmp(root, destination)
    cases = json.loads(controls.read_text(encoding="utf8"))["cases"]
    if len(cases) != 4 or len({row["caseId"] for row in cases}) != 4:
        raise ValueError("Exactly four unique controls are required")
    if any(not row["question"].strip() or row["expectedType"] not in (
        "ANSWER", "CLARIFICATION",
    ) for row in cases):
        raise ValueError("Invalid control question/outcome")
    inputs = {str(controls.resolve()): _hash(controls)}
    for directory in (
        "packages/rag_engine/src", "packages/eval_harness/src", "packages/query_api/src",
        "configs/retrieval", "data/indexes/bookrag-aiteamvn-2048-v1",
    ):
        for path in (root / directory).rglob("*"):
            if path.is_file() and "__pycache__" not in path.parts and path.suffix in (
                ".py", ".yaml", ".json", ".npy", ".npz",
            ):
                inputs[str(path.resolve())] = _hash(path)
    for name in (
        "pyproject.toml", "uv.lock", "data/indexes/standard-v1-3/manifest.json",
        "data/processed/clean-tree-v1-1.json", "data/processed/clean-graph-v5.json",
        "data/processed/entity-tree-mapping-v5.json",
        "docs/specs/shared-answer-contract-v3.md",
    ):
        path = root / name
        if path.exists():
            inputs[str(path.resolve())] = _hash(path)
    _write_new(destination, {
        "profile": "SHARED_ANSWER_CONTRACT_V3", "cases": cases, "inputHashes": inputs,
        "maxCalls": 128, "maxCallsPerCase": 32, "judgeCalls": 0,
        "temperature": 0, "thinking": False, "rerank": "DISABLED", "support": "DISABLED",
        "scope": "ADAPTIVE_FOUR_CONTROL_DIAGNOSTIC_NOT_METHOD_COMPARISON",
        "qualityAcceptance": "NOT_ESTABLISHED", "retryWholeCase": False,
    })


def validate_freeze(root: Path, freeze: Path) -> dict[str, Any]:
    _under_tmp(root, freeze)
    manifest: dict[str, Any] = json.loads(freeze.read_text(encoding="utf8"))
    if manifest.get("profile") != "SHARED_ANSWER_CONTRACT_V3" or (
        manifest.get("maxCalls") != 128 or manifest.get("maxCallsPerCase") != 32
    ):
        raise ValueError("Control contract differs")
    for filename, digest in manifest["inputHashes"].items():
        path = Path(filename)
        if not path.is_relative_to(root.resolve()) or not path.is_file() or _hash(path) != digest:
            raise ValueError("INPUT_DRIFT")
    return manifest


def control_issues(response: Mapping[str, Any], expected_type: str) -> list[str]:
    trace = response.get("trace", {})
    issues = []
    if response.get("type") != expected_type:
        issues.append("BEHAVIOR_TYPE_MISMATCH")
    if any(row.get("errorCode") for row in trace.get("outputAttempts", [])):
        issues.append("OUTPUT_ATTEMPT_ERROR")
    if trace.get("failures"):
        issues.append("PROVIDER_FAILURE")
    if response.get("type") == "ERROR":
        issues.append("WORKFLOW_ERROR")
    return issues


async def run_controls(
    root: Path, freeze: Path, output: Path, environment: Mapping[str, str],
    providers: QueryProviders, *,
    runtime_factory: Callable[..., WorkflowRuntime] = build_workflow_runtime,
    provider_wrapper: Callable[..., QueryProviders] = wrap_diagnostic_providers,
) -> dict[str, Any]:
    manifest = validate_freeze(root, freeze)
    _under_tmp(root, output)
    if output.exists():
        raise FileExistsError(output)
    _write_new(freeze.with_suffix(".reservation.json"), {
        "output": str(output.resolve()), "freezeSha256": _hash(freeze), "resumeAllowed": False,
    })
    budget = DiagnosticBudget(output, "SHARED_CONTRACT")
    wrapped = provider_wrapper(providers, budget)
    settings = {role: getattr(providers, role).settings for role in (
        "decision", "fast", "deep", "planner",
    )} if isinstance(providers, QueryProviders) else {}
    _write_new(output / "manifest.json", manifest | {
        "freezeSha256": _hash(freeze), "roleSettings": {
            role: {"model": value.model, "maxTokens": value.max_tokens,
                   "timeoutSeconds": value.timeout_seconds, "thinking": value.enable_thinking}
            for role, value in settings.items()
        },
    })
    rows = []
    runtime = runtime_factory(root, environment, providers=wrapped)
    try:
        for case in manifest["cases"]:
            row: dict[str, Any] = dict(case) | {"status": "NOT_RUN"}
            try:
                validate_freeze(root, freeze)
            except ValueError:
                budget.stop_reason = "INPUT_DRIFT"
            if budget.stop_reason is None:
                budget.begin(case["caseId"], "ADAPTIVE")
                try:
                    run = await runtime.workflow.run(
                        case["question"], QuestionContext(), request_id=case["caseId"],
                    )
                    response = run.response.model_dump(mode="json", by_alias=True)
                    row.update({
                        "status": "COMPLETE", "response": response,
                        "audit": asdict(run.audit) if run.audit else None,
                        "contextSnapshots": [item.model_dump(mode="json", by_alias=True)
                                             for item in run.context_snapshots],
                        "clarificationReviews": [item.model_dump(mode="json", by_alias=True)
                                                 for item in run.clarification_reviews],
                        "issues": control_issues(response, case["expectedType"]),
                        "physicalCalls": budget.workflow_calls,
                    })
                    # asdict preserves nested Pydantic models; normalize through their JSON API.
                    row = json.loads(json.dumps(row, ensure_ascii=False, default=lambda value:
                        value.model_dump(mode="json", by_alias=True)))
                finally:
                    budget.end()
            rows.append(row)
            append_receipt(output / "cases.jsonl", row)
    finally:
        runtime.close()
    report = {
        "status": "PASS" if all(row["status"] == "COMPLETE" and not row["issues"]
                                 for row in rows) else "FAIL",
        "physicalCalls": budget.calls, "stopReason": budget.stop_reason,
        "judgeCalls": 0, "qualityAcceptance": "NOT_ESTABLISHED",
        "cases": [{"caseId": row["caseId"], "status": row["status"],
                   "issues": row.get("issues", [])} for row in rows],
    }
    _write_new(output / "report.json", report)
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--controls", type=Path)
    parser.add_argument("--freeze", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--confirm-max-128-live-calls", action="store_true")
    args = parser.parse_args()
    root, freeze = args.root.resolve(), args.freeze.resolve()
    if args.controls:
        freeze_controls(root, args.controls.resolve(), freeze)
        print("Control freeze created; no provider calls.")
        return 0
    if not args.confirm_max_128_live_calls or args.output is None:
        parser.error("Live requires --output and --confirm-max-128-live-calls")
    validate_freeze(root, freeze)
    from dotenv import load_dotenv

    load_dotenv(root / ".env", override=False)
    if os.environ.get("WORKFLOW_LLM_PROVIDER") != "EMPIRIOLABS" or any(
        os.environ.get(key, "DISABLED") != "DISABLED" for key in (
            "BOOKRAG_EVIDENCE_RERANK_MODE", "RETRIEVAL_RERANKER", "BOOKRAG_SUPPORT_MODE",
        )
    ):
        raise ValueError("Controls require EmpirioLabs and disabled optional features")
    with build_query_providers(os.environ) as providers:
        report = asyncio.run(run_controls(
            root, freeze, args.output.resolve(), os.environ, providers,
        ))
    print(json.dumps(report, ensure_ascii=False))
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
