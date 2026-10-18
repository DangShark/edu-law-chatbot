"""Explicit ADR0082 continuation of six NOT_RUN slots, never a whole-case retry."""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from edu_law_rag.providers.query_factory import QueryProviders

from edu_law_eval.baseline_comparison import (
    ComparisonHooks,
    _digest,
    _write_new,
    run_native_baseline_comparison,
)
from edu_law_eval.diagnostic_budget import (
    DiagnosticBudget,
    append_receipt,
    wrap_diagnostic_providers,
)
from edu_law_eval.diagnostic_protocol import (
    diagnostic_pairs,
    freeze_diagnostic_inputs,
    validate_v5_protocol,
    write_diagnostic_batch,
)

APPROVAL = "docs/decisions/0082-v5-smoke-exact-slot-continuation.md"
ORIGINAL = "tmp/t117/v5-smoke-20261013"
ORIGINAL_HASHES = {
    "report.json": "07bd47f1d94593777a0462b789e2e6ab46f04ba5cb0b3755d31fd0296529d922",
    "manifest.json": "592b60e38ab297203c13172d0872dd63adac479dec79f0e134c045a253fd63c5",
    "cases.jsonl": "95fff1630d93187531a67c04364bd115b52f455d15f8caf6a73a809353ec7641",
    "attempts.jsonl": "6730a716739b64b4f879757145695dca551ed534fa045fd30cc2adf6ba4702de",
    "browser-receipt.json": "d3d39edeb5c4b1ff7843e03af0fa02bbc067274f676824e1c59c6dd5931eacfd",
}
ALLOWED_CHANGES = {
    "packages/eval_harness/src/edu_law_eval/diagnostic_budget.py",
    "packages/eval_harness/src/edu_law_eval/diagnostic_protocol.py",
    "packages/eval_harness/src/edu_law_eval/cli.py",
    "apps/web/next-env.d.ts",
}


def pending_smoke_slots(
    cases: Sequence[Mapping[str, Any]], records: Sequence[Mapping[str, Any]],
) -> list[dict[str, str]]:
    plan = diagnostic_pairs(cases, "SMOKE")
    if len(records) != 10:
        raise ValueError("Incomplete original expected rows")
    for index, (slot, record) in enumerate(zip(plan, records, strict=True)):
        if any(record.get(key) != value for key, value in slot.items()) or (
            record.get("status") != ("COMPLETE" if index < 4 else "NOT_RUN")
        ):
            raise ValueError("Only the six approved NOT_RUN slots can be continued")
    return plan[4:]


def continuation_inputs(root: Path, manifest: Mapping[str, Any]) -> list[dict[str, str]]:
    changes = []
    for filename, expected in manifest["inputHashes"].items():
        path = Path(filename)
        if path.name.startswith(".env") or not path.is_file():
            raise ValueError("Original non-harness input is missing/invalid")
        actual = _digest(path)
        if actual.casefold() == expected.casefold():
            continue
        if (not path.is_relative_to(root)
                or path.relative_to(root).as_posix() not in ALLOWED_CHANGES):
            raise ValueError("Original non-harness input drifted")
        changes.append({"path": str(path), "oldSha256": expected, "newSha256": actual})
    return changes


def validate_continuation(
    root: Path, protocol: Path,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    validate_v5_protocol(root, protocol)
    if not (root / APPROVAL).is_file():
        raise ValueError("Explicit continuation approval is required")
    original = root / ORIGINAL
    for relative, expected in ORIGINAL_HASHES.items():
        if _digest(original / relative) != expected:
            raise ValueError("Original receipt was changed")
    manifest = json.loads((original / "manifest.json").read_text(encoding="utf8"))
    rows = [json.loads(line) for line in (original / "cases.jsonl").read_text(
        encoding="utf8").splitlines()]
    continuation_inputs(root, manifest)
    return manifest, rows


async def run_smoke_continuation(
    *, repository_root: Path, baseline_root: Path, protocol_dir: Path, output_dir: Path,
    environment: Mapping[str, str], confirm_live_api: bool,
) -> dict[str, Any]:
    if not confirm_live_api:
        raise ValueError("Continuation requires explicit live opt-in")
    root, protocol, output = repository_root.resolve(), protocol_dir.resolve(), output_dir.resolve()
    original_manifest, old_rows = validate_continuation(root, protocol)
    if not output.is_relative_to(root / "tmp") or output == root / "tmp" or output.exists():
        raise ValueError("Use a new continuation directory under tmp")
    reservation_file = protocol / "v5-smoke-continuation-reservation.json"
    if reservation_file.exists():
        raise ValueError("Continuation already reserved; no second continuation")
    original_reservation = json.loads((protocol / "v5-smoke-reservation.json").read_text(
        encoding="utf8"))
    if Path(original_reservation["output"]).resolve() != root / ORIGINAL:
        raise ValueError("Original reservation target differs")
    elapsed = (datetime.now(UTC) - datetime.fromisoformat(
        original_reservation["createdAt"])).total_seconds()
    if not 0 <= elapsed < 28800:
        raise ValueError("Original eight-hour deadline expired")
    budget: DiagnosticBudget | None = None

    def transform(providers: QueryProviders) -> QueryProviders:
        nonlocal budget
        _write_new(reservation_file, {
            "approval": APPROVAL, "original": ORIGINAL, "priorCalls": 20,
            "output": str(output), "createdAt": datetime.now(UTC).isoformat(),
            "originalReceipts": ORIGINAL_HASHES, "resumeAgainAllowed": False,
        })
        carried_elapsed = (datetime.now(UTC) - datetime.fromisoformat(
            original_reservation["createdAt"])).total_seconds()
        budget = DiagnosticBudget(output, "SMOKE", prior_calls=20,
                                  prior_elapsed_seconds=carried_elapsed)
        return wrap_diagnostic_providers(providers, budget)

    async def writer(**kwargs: Any) -> dict[str, Any]:
        assert budget is not None
        cases = kwargs["cases"]
        pending = pending_smoke_slots(cases, old_rows)
        manifest = dict(kwargs.pop("manifest"))
        changes = continuation_inputs(root, original_manifest)
        inputs = freeze_diagnostic_inputs(root, manifest["inputHashes"])
        inputs[str(root / APPROVAL)] = _digest(root / APPROVAL)
        manifest.update(inputHashes=inputs, continuationApproval=APPROVAL,
                        originalReceipts=ORIGINAL_HASHES, harnessChanges=changes,
                        segmentedFreeze=True, originalReservation=original_reservation)
        result = await write_diagnostic_batch(**kwargs, manifest=manifest, budget=budget,
                                              continuation_plan=pending)
        new_rows = [json.loads(line) for line in (output / "cases.jsonl").read_text(
            encoding="utf8").splitlines()]
        # Replace only NOT_RUN in an additional combined receipt, never old records on disk.
        full_rows = old_rows[:4] + new_rows
        for row in full_rows:
            append_receipt(output / "combined-cases.jsonl", row)
        summary = {
            "schemaVersion": "v5-segmented-smoke-v1", "segmentedFreeze": True,
            "original": ORIGINAL, "originalGate": "FAIL", "continuationGate": result["gate"],
            "expectedPairs": 10,
            "completedPairs": sum(row["status"] == "COMPLETE" for row in full_rows),
            "physicalCalls": budget.calls, "priorCalls": 20, "newCalls": budget.calls - 20,
            "gate": result["gate"], "judgeCalls": 0, "qualityAcceptance": "NOT_ESTABLISHED",
        }
        _write_new(output / "combined-report.json", summary)
        return summary

    return await run_native_baseline_comparison(
        repository_root=root, baseline_root=baseline_root, protocol_dir=protocol,
        output_dir=output, environment=environment, confirm_live_api=True, protocol_reviewed=True,
        hooks=ComparisonHooks(transform_providers=transform, writer=writer),
    )
