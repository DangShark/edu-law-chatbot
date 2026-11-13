"""Predeclared family-cluster bootstrap; missing scores never become selected pairs."""

from collections.abc import Mapping, Sequence
from math import isfinite
from typing import Any

import numpy as np


def paired_family_comparison(
    rows: Sequence[Mapping[str, Any]], baseline: str,
) -> dict[str, Any]:
    """Compare per-case means, resampling complete families with replacement."""
    if baseline not in ("B1_DENSE", "B2_HYBRID", "B3_GRAPH"):
        raise ValueError("Unknown primary baseline")
    return paired_method_comparison(rows, "ADAPTIVE", baseline)


def paired_method_comparison(
    rows: Sequence[Mapping[str, Any]], left: str, baseline: str, *,
    primary_contrasts: int = 6,
) -> dict[str, Any]:
    """Same frozen mathematics, explicit method identities instead of baseline aliases.

    ``primary_contrasts`` sets the Bonferroni family for ``ciAdjusted`` (6 for the T140
    protocol; capability-v1 compares Adaptive with 4 baselines).
    """
    if not left or not baseline or left == baseline:
        raise ValueError("Paired methods must be distinct nonempty identities")
    if primary_contrasts < 1:
        raise ValueError("primary_contrasts must be positive")
    indexed: dict[tuple[str, str], Mapping[str, Any]] = {}
    for row in rows:
        if row["method"] not in (baseline, left):
            continue
        key = (str(row["method"]), str(row["caseId"]))
        if key in indexed:
            raise ValueError("Duplicate method/case score")
        value = row["value"]
        if value is not None and (not isinstance(value, (int, float)) or
                                  not isfinite(value) or not 0 <= value <= 1):
            raise ValueError("Scores must be finite values in [0, 1]")
        indexed[key] = row
    ids = sorted({key[1] for key in indexed})
    result: dict[str, Any] = {
        "baseline": baseline, "status": "INCOMPLETE", "pairCount": len(ids),
        "familyCount": 0, "delta": None, "ci95": None, "ciAdjusted": None,
        "bootstrapSamples": 10000, "seed": 20261010, "primaryContrasts": primary_contrasts,
        "adjustedCoverage": 1 - .05 / primary_contrasts,
    }
    if not ids:
        return result | {"status": "NOT_APPLICABLE"}
    grouped: dict[str, list[float]] = {}
    for case_id in ids:
        ours, other = indexed.get((left, case_id)), indexed.get((baseline, case_id))
        if ours is None or other is None or ours["value"] is None or other["value"] is None:
            return result
        if not ours.get("familyId") or ours["familyId"] != other.get("familyId"):
            return result
        grouped.setdefault(str(ours["familyId"]), []).append(ours["value"] - other["value"])
    families = sorted(grouped)
    sums = np.array([sum(grouped[key]) for key in families], dtype=float)
    counts = np.array([len(grouped[key]) for key in families], dtype=float)
    samples = np.random.default_rng(20261010).integers(
        0, len(families), size=(10000, len(families)))
    deltas = sums[samples].sum(axis=1) / counts[samples].sum(axis=1)
    adjusted_tail = .05 / primary_contrasts / 2
    return result | {
        "status": "COMPLETE", "familyCount": len(families),
        "delta": float(sums.sum() / counts.sum()),
        "ci95": np.quantile(deltas, [.025, .975]).tolist(),
        "ciAdjusted": np.quantile(deltas, [adjusted_tail, 1 - adjusted_tail]).tolist(),
    }
