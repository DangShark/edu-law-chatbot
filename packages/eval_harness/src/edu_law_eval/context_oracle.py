"""T164-R context oracle (user 27/10/2026): why do gold-complete Hierarchical cases fail?

The DEEP answers of the Q4 dev run fail on 11/58 gold-Hierarchical cases whose final context
already holds every gold node. Two presentations of the same replayed context separate the
causes, paired with DEEP on the same cases:

- ``GOLD_ONLY``: only the units covering a gold node (ADR-0117 matching), in context order —
  no distractor at all;
- ``GOLD_FIRST``: the same units first, every other unit after them in its own order — the
  distractors stay, only the position of the gold changes.

GOLD_FIRST close to GOLD_ONLY points at position; GOLD_FIRST close to DEEP while GOLD_ONLY wins
points at distractors; a case failing both is a model or gold limit to read by hand.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from enum import StrEnum
from typing import Any

from edu_law_rag.retrieval.contracts import Evidence

from edu_law_eval.retrieval_recall import saved_unit


class OracleContext(StrEnum):
    GOLD_ONLY = "GOLD_ONLY"
    GOLD_FIRST = "GOLD_FIRST"


def _covers(item: Evidence, gold: set[str]) -> bool:
    return bool(gold & {item.node_id, *item.covered_node_ids})


def present(evidence: Sequence[Evidence], gold: Iterable[str],
            policy: OracleContext) -> tuple[Evidence, ...]:
    wanted = set(gold)
    first = [item for item in evidence if _covers(item, wanted)]
    if policy is OracleContext.GOLD_ONLY:
        return tuple(first)
    return (*first, *(item for item in evidence if not _covers(item, wanted)))


class Presentation:
    """The per-case hook for the engine; it also records whether the replayed context is the
    one DEEP answered from (otherwise the pairing with DEEP would be meaningless)."""

    def __init__(self, gold: Iterable[str], policy: OracleContext,
                 deep_context: Sequence[str]) -> None:
        self.gold, self.policy, self.deep_context = set(gold), policy, tuple(deep_context)
        self.seen: tuple[str, ...] | None = None

    def __call__(self, evidence: tuple[Evidence, ...]) -> tuple[Evidence, ...]:
        self.seen = tuple(item.node_id for item in evidence)
        return present(evidence, self.gold, self.policy)

    def receipt(self) -> dict[str, Any]:
        return {"policy": self.policy.value, "replayedUnits": len(self.seen or ()),
                "matchesDeepContext": self.seen == self.deep_context}


def gold_complete(cases: Iterable[Mapping[str, Any]],
                  deep_rows: Mapping[str, Mapping[str, Any]]) -> list[Mapping[str, Any]]:
    """Gold-Hierarchical cases whose DEEP final context holds every gold node."""
    chosen: list[Mapping[str, Any]] = []
    for case in cases:
        row = deep_rows.get(str(case["caseId"]))
        if case["reasoning"].get("expectedRoute") != "HIERARCHICAL_RAG" or row is None:
            continue
        shown = {n for item in row.get("finalContext") or () for n in saved_unit(item).covered}
        if {e["nodeId"] for e in case["evidence"]} <= shown:
            chosen.append(case)
    return chosen


def presentation_for(case: Mapping[str, Any], policy: OracleContext,
                     deep_row: Mapping[str, Any]) -> Presentation:
    return Presentation({e["nodeId"] for e in case["evidence"]}, policy,
                        [item["nodeId"] for item in deep_row.get("finalContext") or ()])
