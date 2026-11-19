"""Join run directories that each cover part of a bank into one run over the whole bank.

A system run in parts (e.g. a stratified subset first, its complement later, F41) must still be
one system under one configuration: the parts share system, dataset, config hash, answer model
and context budget, their cases are disjoint, and together they cover the target bank. Records
are copied byte for byte; the merged manifest names every part and keeps the union of their
retry/recovery lists, then the result is checked with ``load_run`` like any other run.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from edu_law_eval.capability.dataset import Benchmark
from edu_law_eval.capability.run_contract import (
    RunContractError,
    RunManifest,
    RunRecord,
    load_run,
)

SAME_FIELDS = ("system", "dataset_sha256", "config_sha256", "answer_model", "context_budget_bytes")


def _part(directory: Path) -> tuple[RunManifest, list[tuple[str, str]]]:
    manifest = RunManifest.model_validate_json(
        (directory / "run-manifest.json").read_text(encoding="utf-8"))
    lines = []
    for number, line in enumerate(
            (directory / "records.jsonl").read_text(encoding="utf-8").splitlines(), 1):
        if line.strip():
            try:
                record = RunRecord.model_validate(json.loads(line))
            except ValueError as exc:
                raise RunContractError(f"{directory}: records.jsonl line {number}: {exc}") from exc
            lines.append((record.case_id, line))
    return manifest, lines


def merge_runs(parts: Sequence[Path], benchmark: Benchmark, output: Path, *,
               accept_config_difference: str | None = None) -> dict[str, Any]:
    """``accept_config_difference`` is the stated reason to join parts whose config hashes
    differ (e.g. a hash that also covers export-only code); it is recorded with every hash."""
    if len(parts) < 2:
        raise RunContractError("merging needs at least two run directories")
    if output.exists():
        raise RunContractError(f"{output} exists; a merged run is never overwritten")
    if accept_config_difference is not None and not accept_config_difference.strip():
        raise RunContractError("accepting a config difference needs a reason")
    loaded = [_part(p) for p in parts]
    first = loaded[0][0]
    for directory, (manifest, _) in zip(parts, loaded, strict=True):
        for name in SAME_FIELDS:
            if name == "config_sha256" and accept_config_difference:
                continue
            if getattr(manifest, name) != getattr(first, name):
                raise RunContractError(f"{directory}: {name} differs from {parts[0]}")
    hashes = list(dict.fromkeys(m.config_sha256 for m, _ in loaded))
    merge_note = (f"{accept_config_difference.strip()} | config hashes: "
                  + ", ".join(f"{m.run_id}={m.config_sha256[:12]}" for m, _ in loaded)
                  if accept_config_difference and len(hashes) > 1 else None)
    if not benchmark.accepts_dataset(first.dataset_sha256):
        raise RunContractError("the parts were made on another dataset")
    notes = {m.recovery_note for m, _ in loaded if m.recovery_note}
    if len(notes) > 1:
        raise RunContractError("parts recovered records under different policies")
    by_case: dict[str, str] = {}
    for directory, (_, lines) in zip(parts, loaded, strict=True):
        for case_id, line in lines:
            if case_id in by_case:
                raise RunContractError(f"{directory}: {case_id} is in more than one part")
            by_case[case_id] = line
    expected = [c.case_id for c in benchmark.cases]
    if set(by_case) != set(expected):
        missing = sorted(set(expected) - set(by_case))
        extra = sorted(set(by_case) - set(expected))
        raise RunContractError(
            f"parts do not cover the bank: missing {missing[:5]} extra {extra[:5]}")
    run_ids = [m.run_id for m, _ in loaded]
    digest = hashlib.sha256("\n".join(run_ids).encode()).hexdigest()[:12]
    manifest = first.model_copy(update={
        "run_id": f"merged-{len(parts)}-{digest}",
        "created_at": datetime.now(UTC).isoformat(),
        "code_revision": " + ".join(dict.fromkeys(m.code_revision for m, _ in loaded)),
        "run_folders": tuple(f"{m.run_id}: {', '.join(m.run_folders) or '-'}" for m, _ in loaded),
        "retried_cases": tuple(sorted({c for m, _ in loaded for c in m.retried_cases})),
        "recovered_cases": tuple(sorted({c for m, _ in loaded for c in m.recovered_cases})),
        "recovery_note": next(iter(notes), None),
        "merge_note": merge_note,
    })
    output.mkdir(parents=True)
    (output / "run-manifest.json").write_text(
        json.dumps(manifest.model_dump(by_alias=True, mode="json"), ensure_ascii=False, indent=2)
        + "\n", encoding="utf-8")
    with (output / "records.jsonl").open("w", encoding="utf-8", newline="\n") as stream:
        for case_id in expected:
            stream.write(by_case[case_id] + "\n")
    load_run(output, benchmark)  # the merged run must pass the same contract as any run
    return {"output": str(output), "runId": manifest.run_id, "records": len(expected),
            "parts": run_ids}
