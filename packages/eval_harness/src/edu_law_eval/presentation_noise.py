"""T164-R (c, user 29/10/2026): the answer step's noise floor from presentation order alone.

Re-sending identical messages at temperature 0 changes nothing (Q5: 59/59 identical answers),
yet an arm that moves units changes ~22% of the answers in both directions (T164-R oracle). The
noise to compare arms against is therefore sensitivity to order, not re-generation. A
``ShuffledTail`` keeps the first ``KEEP`` units — what each branch ranked first — and shuffles
the rest with the case id as seed: same set, same head, reproducible. The flips between DEEP and
this arm on the same cases are the floor any other paired difference has to clear.
"""

from __future__ import annotations

import random
from typing import Any

from edu_law_rag.retrieval.contracts import Evidence

KEEP = 5


def tail_shuffled(evidence: tuple[Evidence, ...], seed: str) -> tuple[Evidence, ...]:
    tail = list(evidence[KEEP:])
    random.Random(seed).shuffle(tail)
    return (*evidence[:KEEP], *tail)


class ShuffledTail:
    """The per-case presentation hook; it records the order it received and returned."""

    def __init__(self, seed: str) -> None:
        self.seed = seed
        self.seen: tuple[str, ...] = ()
        self.shown: tuple[str, ...] = ()

    def __call__(self, evidence: tuple[Evidence, ...]) -> tuple[Evidence, ...]:
        presented = tail_shuffled(evidence, self.seed)
        self.seen = tuple(item.node_id for item in evidence)
        self.shown = tuple(item.node_id for item in presented)
        return presented

    def receipt(self) -> dict[str, Any]:
        return {"policy": "SHUFFLED_TAIL", "keep": KEEP, "seed": self.seed,
                "units": len(self.seen), "moved": sum(a != b for a, b in zip(self.seen,
                                                                            self.shown,
                                                                            strict=True))}
