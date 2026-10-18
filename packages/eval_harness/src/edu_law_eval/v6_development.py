"""Separate evaluation execution overlay; the accepted query runtime is immutable."""

from __future__ import annotations

import argparse
import json
from collections.abc import Mapping, Sequence
from pathlib import Path
from time import time
from typing import Any

from edu_law_rag.providers.chat import ProviderRequestError, ProviderResponseError
from edu_law_rag.providers.query_factory import QueryProviders

from edu_law_eval.baseline_comparison import (
    ComparisonHooks,
    _digest,
    _inputs_unchanged,
    _write_new,
    run_native_baseline_comparison,
)
from edu_law_eval.diagnostic_budget import DiagnosticBudget, wrap_diagnostic_providers
from edu_law_eval.diagnostic_protocol import (
    DiagnosticExecution,
    diagnostic_pairs,
    freeze_diagnostic_inputs,
    write_diagnostic_batch,
)
from edu_law_eval.v6_protocol import APPROVAL, _new_under_tmp
from edu_law_eval.v6_receipt import PROTOCOL_DIR, SMOKE_DIR, _object, validate_v6_receipt
from edu_law_eval.v6_sources import AUDIT_FILE, SOURCE_FILE, validate_v6_sources

EXECUTION_FILE = "tmp/t117/v6-development-execution-20261014.json"
RESERVATION_FILE = f"{PROTOCOL_DIR}/v6-development-reservation.json"
HARNESS_FILES = (
    "packages/eval_harness/src/edu_law_eval/v6_receipt.py",
    "packages/eval_harness/src/edu_law_eval/v6_development.py",
    "packages/eval_harness/src/edu_law_eval/v6_judgment.py",
    "packages/eval_harness/src/edu_law_eval/v6_sources.py",
    "packages/eval_harness/src/edu_law_eval/v6_fixed.py",
    "packages/eval_harness/src/edu_law_eval/paired_statistics.py",
    "packages/eval_harness/src/edu_law_eval/v6_report.py",
    "packages/eval_harness/src/edu_law_eval/v6_pipeline.py",
    SOURCE_FILE, AUDIT_FILE,
    "docs/operations/v6-fixed12-source-review-20261014.md",
    "docs/specs/v6-downstream-execution-v1.md",
)
POLICY = {
    "profile": "V6_DEVELOPMENT_EXECUTION_V1", "approval": APPROVAL,
    "generationMaxCalls": 6400, "generationJudgeCalls": 0, "judgeMaxCalls": 720,
    "maxCallsPerWorkflow": 32, "maxSeconds": 28800, "priorPhysicalCalls": 0,
    "expectedPairs": 200, "resumeAllowed": False, "liveStatus": "NOT_RUN",
    "fixedEvidenceStatus": "REQUIRES_SEPARATE_SOURCE_FREEZE",
    "judgeQualification": "PROVISIONAL_UNCALIBRATED",
}


class V6Budget(DiagnosticBudget):
    """The accepted model alias is enforced as soon as a wire call settles."""

    def finish(self, call: int, *, response: str | None = None,
               error: ProviderRequestError | ProviderResponseError | None = None,
               wire: dict[str, object] | None = None, elapsed_ms: float | None = None) -> None:
        super().finish(call, response=response, error=error, wire=wire, elapsed_ms=elapsed_ms)
        if response is not None and (wire or {}).get("model") != "qwen3-5-4b":
            self.stop_reason = "MODEL_DRIFT"


def _authored_inputs(root: Path, inputs: Mapping[str, str]) -> dict[str, str]:
    current = freeze_diagnostic_inputs(root, inputs)
    for directory in ("packages/rag_engine/src", "packages/eval_harness/src", "apps/api"):
        for path in (root / directory).rglob("*.py"):
            if not path.resolve().is_relative_to(root):
                raise ValueError("Source path escapes repository")
            current[str(path)] = _digest(path)
    return current


def _execution_inputs(root: Path, approved: Mapping[str, Any]) -> dict[str, str]:
    validate_v6_sources(root)
    inputs = dict(approved["inputHashes"])
    if not _inputs_unchanged({"inputHashes": inputs}):
        raise ValueError("INPUT_DRIFT: accepted runtime or smoke receipt changed")
    current = _authored_inputs(root, inputs)
    allowed = {str(root / name) for name in HARNESS_FILES if name.endswith(".py")}
    if set(current) - set(inputs) != allowed:
        raise ValueError("INPUT_DRIFT: unexpected unfrozen authored source")
    for name in HARNESS_FILES:
        path = root / name
        if not path.is_file() or path.is_symlink():
            raise ValueError("Missing or unsafe execution harness source")
        current[str(path)] = _digest(path)
    return current


def freeze_v6_development(root: Path) -> dict[str, Any]:
    """Seal additive evaluation code offline; never edits or reruns the smoke freeze."""
    root = root.resolve()
    path = root / EXECUTION_FILE
    if path.exists():
        raise ValueError("Execution overlay exists; do not replace a frozen run")
    approved = validate_v6_receipt(root)
    inputs = _execution_inputs(root, approved)
    _write_new(path, dict(POLICY) | {
        "smokePhysicalCalls": approved["physicalCalls"],
        "baselineRoot": approved["baselineRoot"], "inputHashes": inputs,
    })
    return validate_v6_development(root)


def validate_v6_development(root: Path) -> dict[str, Any]:
    """Validate the old acceptance and new harness independently, before credentials."""
    root = root.resolve()
    approved = validate_v6_receipt(root)
    overlay = _object(root / EXECUTION_FILE)
    if any(overlay.get(key) != value for key, value in POLICY.items()) or (
        overlay.get("baselineRoot") != approved["baselineRoot"]
        or overlay.get("smokePhysicalCalls") != approved["physicalCalls"]
        or overlay.get("inputHashes") != _execution_inputs(root, approved)
    ):
        raise ValueError("INPUT_DRIFT: v6 execution overlay or budget differs")
    return overlay


def _review_development(
    records: Sequence[Mapping[str, Any]], journal: Sequence[Mapping[str, Any]],
    manifest: Mapping[str, Any], report: Mapping[str, Any],
) -> dict[str, Any]:
    # Output failures are measurements, not permission to discard cases or certify quality.
    complete = len(records) == 200 and all(row.get("status") == "COMPLETE" for row in records)
    complete = complete and not report.get("stopReason") and report.get("attemptLineage") == "PASS"
    return {"gate": "DIAGNOSTIC_ONLY" if complete else "FAIL",
            "measurementStatus": (
                "COMPLETE_WITH_WORKFLOW_ERRORS" if report.get("issues") else "COMPLETE"
            ) if complete else "INCOMPLETE",
            "qualityAcceptance": "NOT_ESTABLISHED", "judgeStatus": "NOT_SCORED"}


async def run_v6_development(
    *, repository_root: Path, output_dir: Path, environment: Mapping[str, str],
    confirm_live_api: bool,
) -> dict[str, Any]:
    """Generate 200 saved outcomes with no judgment; no continuation or counter reset.

    The sealed overlay includes judge/fixed-source/statistics dependencies.
    """
    if not confirm_live_api:
        raise ValueError("Explicit live opt-in is required")
    root, output = repository_root.resolve(), output_dir.resolve()
    overlay = validate_v6_development(root)
    _new_under_tmp(root, output)
    if any(output.is_relative_to(root / name) for name in (PROTOCOL_DIR, SMOKE_DIR)):
        raise ValueError("Do not write development output inside immutable smoke/protocol")
    reservation = root / RESERVATION_FILE
    if reservation.exists():
        raise ValueError("Development already reserved; no new-output retry or cap reset")
    budget: DiagnosticBudget | None = None

    def transform(providers: QueryProviders) -> QueryProviders:
        nonlocal budget
        validate_v6_development(root)
        _write_new(reservation, {
            "executionSha256": _digest(root / EXECUTION_FILE),
            "output": str(output), "approval": APPROVAL, "resumeAllowed": False,
            "maxCalls": 6400, "priorPhysicalCalls": 0,
            "startedEpoch": time(),
        })
        budget = V6Budget(output, "DEVELOPMENT")
        return wrap_diagnostic_providers(providers, budget)

    async def writer(**kwargs: Any) -> dict[str, Any]:
        assert budget is not None
        validate_v6_development(root)
        manifest = dict(kwargs.pop("manifest"))
        if len(kwargs["cases"]) != 50 or (
            len(diagnostic_pairs(kwargs["cases"], "DEVELOPMENT")) != 200
        ):
            raise ValueError("Development requires the frozen 50 cases and 200 pairs")
        if any(overlay["inputHashes"].get(path) != digest
               for path, digest in manifest["inputHashes"].items()):
            raise ValueError("INPUT_DRIFT: runtime contains an unfrozen or changed input")
        manifest["inputHashes"] = dict(overlay["inputHashes"]) | {
            str(root / EXECUTION_FILE): _digest(root / EXECUTION_FILE),
            str(reservation): _digest(reservation),
        }
        manifest["v6ExecutionSha256"] = _digest(root / EXECUTION_FILE)
        manifest["v6SmokeReportSha256"] = _digest(root / SMOKE_DIR / "report.json")
        return await write_diagnostic_batch(
            **kwargs, manifest=manifest, budget=budget,
            execution=DiagnosticExecution("v6", APPROVAL, _review_development),
        )

    return await run_native_baseline_comparison(
        repository_root=root, baseline_root=Path(overlay["baselineRoot"]),
        protocol_dir=root / PROTOCOL_DIR, output_dir=output, environment=environment,
        confirm_live_api=True, protocol_reviewed=True,
        hooks=ComparisonHooks(transform_providers=transform, writer=writer),
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="V6 downstream offline execution freeze")
    parser.add_argument("action", choices=("freeze", "validate", "receipt"))
    parser.add_argument("--root", type=Path, default=Path.cwd())
    args = parser.parse_args()
    if args.action == "receipt":
        result = validate_v6_receipt(args.root)
    elif args.action == "freeze":
        result = freeze_v6_development(args.root)
    else:
        result = validate_v6_development(args.root)
    print(json.dumps({"status": "PASS_OFFLINE", "inputCount": len(result["inputHashes"]),
                      "qualityAcceptance": "NOT_ESTABLISHED", "newModelCalls": 0}))


if __name__ == "__main__":
    main()
