"""Bounded offline top-five oracle; gold never crosses the runtime boundary."""

from __future__ import annotations

from collections.abc import Sequence
from itertools import combinations
from typing import Any

from edu_law_eval.retrieval_scoring import (
    EvidenceRequirementGroup,
    FinalContextUnit,
    score_retrieval_case,
)


def oracle_top_five(
    groups: Sequence[EvidenceRequirementGroup],
    units: Sequence[FinalContextUnit],
    *,
    max_subsets: int = 5000,
) -> dict[str, Any]:
    """Search subsets with canonical scoring, retaining explicit bounds on timeout.

    Witnesses keep original relative order. This diagnostic does not optimize
    artificial cross-unit string concatenations by permuting source fragments.
    """
    if max_subsets < 1:
        raise ValueError("max_subsets must be positive")
    unique = tuple({u.node_id: u for u in reversed(units)}.values())[::-1]
    base = score_retrieval_case(groups, unique, evaluate_precision=False)
    if not groups:
        return {
            "exact": True,
            "lowerRecallAt5": None,
            "upperRecallAt5": None,
            "witnessUnitIds": [],
            "subsetsEvaluated": 0,
            "unitCount": len(unique),
        }
    best = base.recall_at_5 or 0.0
    witness = unique[:5]
    priority = sorted(
        range(len(unique)),
        key=lambda i: (
            -(
                score_retrieval_case(groups, (unique[i],), evaluate_precision=False).recall_at_5
                or 0
            ),
            -(score_retrieval_case(groups, (unique[i],), evaluate_precision=False).mrr_at_5 or 0),
            i,
        ),
    )
    evaluated, exhausted = 0, True
    if best < 1:
        for size in range(min(5, len(unique)), 0, -1):
            for indexes in combinations(priority, size):
                if evaluated >= max_subsets:
                    exhausted = False
                    break
                subset = tuple(unique[i] for i in sorted(indexes))
                value = score_retrieval_case(groups, subset, evaluate_precision=False).recall_at_5
                assert value is not None
                evaluated += 1
                if value > best:
                    best, witness = value, subset
                if best == 1:
                    break
            if best == 1 or not exhausted:
                break
    exact = best == 1 or exhausted
    return {
        "exact": exact,
        "lowerRecallAt5": best,
        "upperRecallAt5": best if exact else 1.0,
        "witnessUnitIds": [u.node_id for u in witness],
        "subsetsEvaluated": evaluated,
        "unitCount": len(unique),
        "originalRecallAt5": base.recall_at_5,
        "fullContextRecall": base.final_context_recall,
        "status": "EXACT_SUBSET_CEILING" if exact else "BOUNDED_SEARCH",
    }
