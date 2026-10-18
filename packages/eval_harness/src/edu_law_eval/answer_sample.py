"""Freeze random proportional development samples before any model evaluation."""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path
from typing import Any

from edu_law_eval.development_quality_check import (
    _sample_coverage,
    load_candidate_cases,
    select_stratified_sample,
)


def proportional_allocation(counts: dict[str, int], size: int) -> dict[str, int]:
    """Allocate nearest proportional quotas, retaining at least one of each type."""
    if not counts or any(type(n) is not int or n < 1 for n in counts.values()):
        raise ValueError("Population counts must be positive integers")
    if type(size) is not int or not len(counts) <= size <= sum(counts.values()):
        raise ValueError("Sample size must cover all types and not exceed population")
    total = sum(counts.values())
    allocation = {k: max(1, size * n // total) for k, n in counts.items()}
    while sum(allocation.values()) < size:
        key = max((k for k in counts if allocation[k] < counts[k]),
                  key=lambda k: (size * counts[k] - total * allocation[k], k))
        allocation[key] += 1
    while sum(allocation.values()) > size:
        key = max((k for k in counts if allocation[k] > 1),
                  key=lambda k: (total * allocation[k] - size * counts[k], k))
        allocation[key] -= 1
    return allocation


def freeze_answer_sample(
    *, repository_root: Path, candidate_path: Path, output_dir: Path,
    size: int = 50, seed: int = 20261008,
) -> dict[str, Any]:
    root, source, output = repository_root.resolve(), candidate_path.resolve(), output_dir.resolve()
    if not source.is_relative_to(root) or not source.is_file():
        raise ValueError("Candidate source must be a repository file")
    if not output.is_relative_to(root / "tmp"):
        raise ValueError("Sample artifacts must stay under repository tmp/")
    cases = load_candidate_cases(source)
    counts = dict(Counter(str(case["caseType"]) for case in cases))
    allocation = proportional_allocation(counts, size)
    selected, attempt = select_stratified_sample(cases, seed=seed, allocation=allocation)
    content = (json.dumps(selected, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    manifest = {
        "schemaVersion": "frozen-answer-sample-v1", "seed": seed, "size": size,
        "sourcePath": source.relative_to(root).as_posix(),
        "sourceSha256": hashlib.sha256(source.read_bytes()).hexdigest(),
        "sampleSha256": hashlib.sha256(content).hexdigest(),
        "allocation": allocation, "populationCounts": counts, "selectionAttempt": attempt,
        "caseIds": [c["caseId"] for c in selected], "coverage": _sample_coverage(selected),
        "policy": "Random by type, unique families, all styles/forms/years, >=8 multi-document; "
                  "metadata constraints only; no outcomes or answer text used for selection",
        "status": "CANDIDATE_UNREVIEWED_DEVELOPMENT_ONLY",
    }
    if output.exists() and any(output.iterdir()):
        saved = output / "sample-manifest.json"
        sample = output / "sample.json"
        if (not saved.is_file() or not sample.is_file()
            or json.loads(saved.read_text("utf-8")) != manifest or sample.read_bytes() != content):
            raise ValueError("Frozen sample inputs differ; use a new output directory")
        return manifest
    output.mkdir(parents=True, exist_ok=True)
    (output / "sample.json").write_bytes(content)
    (output / "sample-manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return manifest
