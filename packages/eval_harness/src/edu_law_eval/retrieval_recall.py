"""ADR-0117 retrieval scorer: Macro Recall@k and allFound on the context sent to the LLM.

A gold node counts as found when a unit of the context prefix carries its ID or is an
ancestor whose text holds the node in full (the unit's ``coveredNodeIds``); a child alone or
an ID whose text was cut does not count. Recall is taken per case and averaged over cases
(macro); allFound is the share of cases with every gold node found. Precision and F1 are not
reported (ADR-0117 §1). The cutoffs are those the user chose on 27/10/2026 (ADR-0117 §4):
the first 5 and 10 units, the prefixes that fit 6 000 and 12 000 bytes, and the final context
(≤ 36 000 bytes, the engine cap).
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class Cutoff:
    name: str
    units: int | None = None
    max_bytes: int | None = None


CUTOFFS: tuple[Cutoff, ...] = (
    Cutoff("top-5", units=5),
    Cutoff("top-10", units=10),
    Cutoff("6KB", max_bytes=6000),
    Cutoff("12KB", max_bytes=12000),
    Cutoff("36KB"),
)


@dataclass(frozen=True)
class ContextUnit:
    """One evidence unit as the LLM sees it: the nodes its text holds and its size."""

    covered: frozenset[str]
    size: int


def context_unit(node_id: str, covered_node_ids: Iterable[str], text: str) -> ContextUnit:
    return ContextUnit(frozenset({node_id, *covered_node_ids}), len(text.encode("utf-8")))


def saved_unit(item: Mapping[str, Any]) -> ContextUnit:
    """A unit of a saved ``finalContext`` (``nodeId``, ``coveredNodeIds``, ``text``)."""
    return context_unit(str(item["nodeId"]), item.get("coveredNodeIds") or (), str(item["text"]))


def prefix(units: Sequence[ContextUnit], cutoff: Cutoff) -> Sequence[ContextUnit]:
    """The units in context order up to the cutoff; a byte cutoff stops at the first unit
    that no longer fits (the LLM never sees half a unit)."""
    if cutoff.units is not None:
        return units[:cutoff.units]
    if cutoff.max_bytes is None:
        return units
    used = 0
    for index, unit in enumerate(units):
        used += unit.size
        if used > cutoff.max_bytes:
            return units[:index]
    return units


def case_recall(gold: Iterable[str], units: Sequence[ContextUnit],
                cutoffs: Sequence[Cutoff] = CUTOFFS) -> dict[str, dict[str, Any]]:
    """Recall and allFound of one case at every cutoff."""
    wanted = set(gold)
    if not wanted:
        raise ValueError("A scored case needs at least one gold node")
    result: dict[str, dict[str, Any]] = {}
    for cutoff in cutoffs:
        shown = {node for unit in prefix(units, cutoff) for node in unit.covered}
        found = len(wanted & shown)
        result[cutoff.name] = {"recall": found / len(wanted), "allFound": found == len(wanted)}
    return result


def macro(cases: Iterable[Mapping[str, Mapping[str, Any]]]) -> dict[str, dict[str, Any]]:
    """Mean per-case recall and share of complete cases, per cutoff (every case weighs one)."""
    rows = list(cases)
    if not rows:
        return {}
    return {name: {"cases": len(rows),
                   "recall": round(sum(r[name]["recall"] for r in rows) / len(rows), 4),
                   "allFound": round(sum(bool(r[name]["allFound"]) for r in rows) / len(rows), 4)}
            for name in rows[0]}


def grouped_macro(rows: Iterable[Mapping[str, Any]], groups: Callable[[Mapping[str, Any]],
                  Iterable[str]], key: str = "recallAt") -> dict[str, dict[str, dict[str, Any]]]:
    """Macro scores of ``row[key]`` for every group a row belongs to (ALL, route, R1–R5,
    side…); rows without ``key`` (a replay miss) are left out."""
    members: dict[str, list[Mapping[str, Mapping[str, Any]]]] = defaultdict(list)
    for row in rows:
        if row.get(key):
            for group in groups(row):
                members[group].append(row[key])
    return {group: macro(scored) for group, scored in sorted(members.items())}
