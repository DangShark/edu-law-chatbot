"""A deterministic stratified subset of a locked bank, and scoring restricted to it.

A subset keeps every stratum (group x operation) at its share of the bank, keeps the two cases
of a pair together, and among seeded draws keeps the one whose other axes (reach, freshness,
applicability, regulation, pairing) sit closest to the bank's shares. Selection reads case
metadata and evidence locations only, never answers. The subset file records the bank sha256;
loading it narrows a ``Benchmark`` so runs and scores cover exactly its cases.
"""

from __future__ import annotations

import dataclasses
import hashlib
import json
import random
from collections import Counter, defaultdict
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from edu_law_eval.capability.dataset import Benchmark, GoldCase
from edu_law_eval.capability.run_contract import DOCUMENT_IDS

SUBSET_SCHEMA = "capability-case-subset-v1"
METHOD = ("strata = group x operation, share of the bank (DP on feasible sizes); pairs move "
          "together; seed = argmin L1 gap of reach/freshness/applicability/regulation/pairing "
          "to the bank's shares, ties to the lower seed")

Unit = tuple[GoldCase, ...]


class SubsetError(ValueError):
    """A subset file does not fit the bank it claims."""


class CaseSubset(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    schemaVersion: Literal["capability-case-subset-v1"]
    dataset: str
    datasetSha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    size: int = Field(gt=0)
    method: str
    seed: int = Field(ge=0)
    trials: int = Field(gt=0)
    gap: float = Field(ge=0)
    caseIds: tuple[str, ...]
    strata: dict[str, int]


def stratum(case: GoldCase) -> str:
    operation = case.axes.get("operation")
    return f"{case.capability}/{operation}" if operation else case.capability


def regulation(case: GoldCase) -> str:
    documents = [d for d in DOCUMENT_IDS if any(d in e.nodeId for e in case.evidence_items)]
    return "+".join(documents) or "NONE"


BALANCE_AXES: dict[str, Callable[[GoldCase], str]] = {
    "reach": lambda c: c.axes.get("reach", c.exposure),
    "freshness": lambda c: c.axes.get("freshness", "NA"),
    "applicability": lambda c: c.axes.get("applicability", "NA"),
    "regulation": regulation,
    "paired": lambda c: "PAIR" if c.pair_id else "SINGLE",
}


def _units(cases: Sequence[GoldCase]) -> dict[str, list[Unit]]:
    pairs: dict[str, list[GoldCase]] = defaultdict(list)
    by_stratum: dict[str, list[Unit]] = defaultdict(list)
    for case in cases:
        if case.pair_id:
            pairs[case.pair_id].append(case)
        else:
            by_stratum[stratum(case)].append((case,))
    for pair_id, members in sorted(pairs.items()):
        if len({stratum(c) for c in members}) != 1:
            raise SubsetError(f"pair {pair_id} spans strata")
        by_stratum[stratum(members[0])].append(tuple(members))
    return dict(sorted(by_stratum.items()))


def _feasible(units: list[Unit]) -> dict[int, tuple[int, int]]:
    """Every size a stratum can give → (pairs, singles), pairs as close to its pair share."""
    pairs = sum(1 for u in units if len(u) == 2)
    singles = len(units) - pairs
    total = 2 * pairs + singles
    options: dict[int, tuple[int, int]] = {}
    for a in range(pairs + 1):
        for b in range(singles + 1):
            k = 2 * a + b
            share = (2 * pairs / total) * k / 2 if total else 0
            if k not in options or abs(a - share) < abs(options[k][0] - share):
                options[k] = (a, b)
    return options


def quotas(by_stratum: dict[str, list[Unit]], size: int) -> dict[str, tuple[int, int]]:
    """Per stratum (pairs, singles) summing to ``size``, closest to proportional (DP)."""
    total = sum(len(u) for units in by_stratum.values() for u in units)
    if not 0 < size <= total:
        raise SubsetError(f"size {size} outside 1..{total}")
    names = list(by_stratum)
    best: dict[int, tuple[float, list[int]]] = {0: (0.0, [])}
    for name in names:
        n = sum(len(u) for u in by_stratum[name])
        ideal = n * size / total
        step: dict[int, tuple[float, list[int]]] = {}
        for used, (cost, picks) in best.items():
            for k in sorted(_feasible(by_stratum[name])):
                if used + k > size:
                    continue
                candidate = (cost + (k - ideal) ** 2, [*picks, k])
                if used + k not in step or candidate[0] < step[used + k][0] - 1e-12:
                    step[used + k] = candidate
        best = step
    if size not in best:
        raise SubsetError(f"no stratified subset of exactly {size} cases")
    return {name: _feasible(by_stratum[name])[k] for name, k in zip(names, best[size][1],
                                                                    strict=True)}


def _gap(selected: list[GoldCase], cases: Sequence[GoldCase]) -> float:
    gap = 0.0
    ratio = len(selected) / len(cases)
    for axis in BALANCE_AXES.values():
        bank, chosen = Counter(map(axis, cases)), Counter(map(axis, selected))
        gap += sum(abs(chosen[value] - count * ratio) for value, count in bank.items())
    return gap


def _draw(by_stratum: dict[str, list[Unit]], plan: dict[str, tuple[int, int]],
          seed: int) -> list[GoldCase]:
    rng = random.Random(seed)
    chosen: list[GoldCase] = []
    for name, units in by_stratum.items():
        pairs, singles = plan[name]
        order = list(units)
        rng.shuffle(order)
        chosen += [c for u in [u for u in order if len(u) == 2][:pairs] for c in u]
        chosen += [u[0] for u in [u for u in order if len(u) == 1][:singles]]
    return chosen


def select_subset(benchmark: Benchmark, size: int, *, trials: int = 2000) -> CaseSubset:
    if trials < 1:
        raise SubsetError("trials must be positive")
    by_stratum = _units(benchmark.cases)
    plan = quotas(by_stratum, size)
    best: tuple[float, int, list[GoldCase]] | None = None
    for seed in range(trials):
        chosen = _draw(by_stratum, plan, seed)
        gap = _gap(chosen, benchmark.cases)
        if best is None or gap < best[0] - 1e-9:
            best = (gap, seed, chosen)
    assert best is not None
    gap, seed, chosen = best
    ids = {c.case_id for c in chosen}
    return CaseSubset(
        schemaVersion="capability-case-subset-v1", dataset=benchmark.taxonomy.name,
        datasetSha256=benchmark.sha256, size=size, method=METHOD, seed=seed, trials=trials,
        gap=round(gap, 6), caseIds=tuple(c.case_id for c in benchmark.cases if c.case_id in ids),
        strata={name: 2 * a + b for name, (a, b) in plan.items()})


def subset_counts(subset_benchmark: Benchmark) -> dict[str, dict[str, int]]:
    """Counts per stratum and balance axis, for the receipt next to the subset file."""
    cases = subset_benchmark.cases
    return {"stratum": dict(sorted(Counter(map(stratum, cases)).items())),
            **{name: dict(sorted(Counter(map(axis, cases)).items()))
               for name, axis in BALANCE_AXES.items()}}


def restrict(benchmark: Benchmark, subset: CaseSubset, subset_sha256: str) -> Benchmark:
    if not benchmark.accepts_dataset(subset.datasetSha256):
        raise SubsetError("subset was drawn from another bank")
    wanted = list(subset.caseIds)
    if len(wanted) != len(set(wanted)) or len(wanted) != subset.size:
        raise SubsetError("subset caseIds must be unique and match size")
    known = benchmark.by_id()
    if unknown := sorted(set(wanted) - set(known)):
        raise SubsetError(f"unknown caseIds {unknown[:5]}")
    pairs = Counter(p for i in wanted if (p := known[i].pair_id))
    full = Counter(p for c in benchmark.cases if (p := c.pair_id))
    if broken := sorted(p for p, n in pairs.items() if n != full[p]):
        raise SubsetError(f"subset splits pairs {broken[:5]}")
    keep = set(wanted)
    return dataclasses.replace(
        benchmark, cases=tuple(c for c in benchmark.cases if c.case_id in keep),
        subset_sha256=subset_sha256)


def load_subset(path: Path, benchmark: Benchmark) -> Benchmark:
    data = path.read_bytes()
    subset = CaseSubset.model_validate_json(data)
    return restrict(benchmark, subset, hashlib.sha256(data).hexdigest())


def write_subset(path: Path, subset: CaseSubset) -> str:
    """Write once (never overwrite) and return the file's sha256."""
    if path.exists():
        raise SubsetError(f"{path} exists; a subset is never redrawn in place")
    path.parent.mkdir(parents=True, exist_ok=True)
    data = (json.dumps(subset.model_dump(), ensure_ascii=False, indent=2) + "\n").encode()
    path.write_bytes(data)
    return hashlib.sha256(data).hexdigest()
