"""Deterministic development/held-out split for one tuning cycle (ADR-0098).

The development side is the set of cases already analysed while designing the
change; held-out cases must not be used for design or tuning in that cycle.
Prior exposure to older pipelines is recorded, never hidden.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any

from edu_law_eval.development_quality_check import load_candidate_cases

BEHAVIOR_TYPES = ("CLARIFICATION", "INSUFFICIENT_EVIDENCE")
SPLIT_SCHEMA = "evaluation-split-v1"


def _order_key(seed: int, case_id: str) -> str:
    return hashlib.sha256(f"{seed}:{case_id}".encode()).hexdigest()


def build_split(
    cases: Sequence[Mapping[str, Any]],
    analysed_ids: Iterable[str],
    *,
    seed: int,
    behavior_dev_fraction: float = 0.5,
) -> dict[str, Any]:
    """Dev = analysed cases plus a seeded half of each behavior type.

    Grounded cases outside the analysed set all go to held-out so that the
    held-out side keeps every grounded case type that was not inspected.
    """
    if not 0 < behavior_dev_fraction < 1:
        raise ValueError("behavior_dev_fraction must be between 0 and 1")
    by_id = {str(case["caseId"]): case for case in cases}
    if len(by_id) != len(cases):
        raise ValueError("Duplicate case IDs")
    analysed = set(analysed_ids)
    unknown = analysed - set(by_id)
    if unknown:
        raise ValueError(f"Analysed IDs missing from dataset: {sorted(unknown)[:5]}")
    dev = set(analysed)
    for case_type in BEHAVIOR_TYPES:
        members = sorted(
            (case_id for case_id, case in by_id.items() if case["caseType"] == case_type),
            key=lambda case_id: _order_key(seed, case_id),
        )
        target = round(len(members) * behavior_dev_fraction)
        for case_id in members:
            if sum(1 for item in dev if by_id[item]["caseType"] == case_type) >= target:
                break
            dev.add(case_id)
    held_out = sorted(set(by_id) - dev)

    def counts(ids: Iterable[str]) -> dict[str, int]:
        return dict(sorted(Counter(str(by_id[i]["caseType"]) for i in ids).items()))

    return {
        "schemaVersion": SPLIT_SCHEMA,
        "seed": seed,
        "behaviorDevFraction": behavior_dev_fraction,
        "devCaseIds": sorted(dev),
        "heldOutCaseIds": held_out,
        "devCounts": counts(dev),
        "heldOutCounts": counts(held_out),
        "analysedCaseIds": sorted(analysed),
    }


def write_split(
    dataset: Path, analysed_sources: Sequence[Path], output: Path, *, seed: int,
    exposure_note: str,
) -> dict[str, Any]:
    if output.exists():
        raise ValueError("Split manifest exists; create a new version instead of overwriting")
    cases = load_candidate_cases(dataset)
    analysed: set[str] = set()
    for source in analysed_sources:
        analysed.update(_case_ids(source))
    split = build_split(cases, analysed, seed=seed)
    split.update(
        sourcePath=dataset.as_posix(),
        sourceSha256=hashlib.sha256(dataset.read_bytes()).hexdigest(),
        analysedSources=[source.as_posix() for source in analysed_sources],
        exposureNote=exposure_note,
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(split, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return split


def load_split(path: Path, dataset: Path) -> dict[str, Any]:
    split: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    if split.get("schemaVersion") != SPLIT_SCHEMA:
        raise ValueError("Unsupported split manifest")
    if hashlib.sha256(dataset.read_bytes()).hexdigest() != split["sourceSha256"]:
        raise ValueError("Dataset differs from the split source")
    if set(split["devCaseIds"]) & set(split["heldOutCaseIds"]):
        raise ValueError("Split sides overlap")
    return split


def _case_ids(source: Path) -> set[str]:
    """Read IDs from a sample manifest (caseIds) or a JSONL of case records."""
    if source.suffix == ".jsonl":
        return {
            str(json.loads(line)["caseId"])
            for line in source.read_text(encoding="utf-8").splitlines() if line.strip()
        }
    payload = json.loads(source.read_text(encoding="utf-8"))
    return {str(item) for item in payload["caseIds"]}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--analysed", type=Path, action="append", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--exposure-note", required=True)
    args = parser.parse_args()
    split = write_split(args.dataset, args.analysed, args.output, seed=args.seed,
                        exposure_note=args.exposure_note)
    print(json.dumps({"dev": split["devCounts"], "heldOut": split["heldOutCounts"]}))


if __name__ == "__main__":
    main()
