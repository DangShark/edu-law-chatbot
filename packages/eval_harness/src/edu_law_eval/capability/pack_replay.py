"""F49.2c: replay the Hierarchical answer-context cut on probed packs — 0 calls.

A probe (``retrieval_probe``) keeps the pack the branch built before the answer-budget cut.
Here the cut and B4 packing run again on that same pack with the package's own functions
(``article_merge.cap_context_bytes``, ``structural_packing.pack_with_neighbours`` with the
F46.3 walked-unit guard), as the engine composes them on the served profile: B4 replaces the
cut only when it added a neighbour. A pack ordered again (``selection_replay``) or cut at
another budget is then scored on identical packs, free of the run-to-run variation of the
planner and evidence-set steps. Evidence is scored with the capability rule. At the served
budget a replay of a probe must give back the probe's own answer context (``matches_probe``).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from edu_law_rag.retrieval.contracts import Evidence
from edu_law_rag.workflow.article_merge import cap_context_bytes
from edu_law_rag.workflow.structural_packing import (
    PackingSources,
    pack_with_neighbours,
    walked_units,
)

from edu_law_eval.capability.adaptive_adapter import context_units
from edu_law_eval.capability.dataset import GoldCase
from edu_law_eval.capability.evidence_coverage import coverage
from edu_law_eval.capability.run_contract import ContextUnit


def answer_context(pack: Sequence[Evidence], origins: Mapping[str, str], budget: int,
                   sources: PackingSources) -> tuple[Evidence, ...]:
    cut = cap_context_bytes(pack, budget)
    packed = pack_with_neighbours(cut, sources, budget, kept=walked_units(dict(origins)))
    return packed.evidence if packed.added else cut


def replay_row(gold: GoldCase, pack_row: Mapping[str, Any], budget: int,
               sources: PackingSources) -> dict[str, Any]:
    pack = [Evidence.model_validate(item) for item in pack_row["pack"]]
    origins = pack_row.get("origins") or {}
    final = answer_context(pack, origins, budget, sources)
    found = coverage(gold, [ContextUnit.model_validate(u) for u in context_units(final)])
    walked = walked_units(dict(origins))
    return {
        "caseId": gold.case_id,
        "units": [item.node_id for item in final],
        "walkedBytes": sum(len(i.text.encode("utf-8")) for i in final if walked(i)),
        "evidence": {name: {"recall": c.recall, "allFound": c.all_found,
                            "requiredFound": list(c.required_found)}
                     for name, c in found.items()},
    }


def matches_probe(replayed: Sequence[Mapping[str, Any]],
                  probed: Sequence[Mapping[str, Any]]) -> list[str]:
    """Cases whose replayed served cut differs from the probe's answer context."""
    by_case = {row["caseId"]: [u["nodeId"] for u in row["units"]] for row in probed}
    return sorted(row["caseId"] for row in replayed if by_case.get(row["caseId"]) != row["units"])


__all__ = ["answer_context", "matches_probe", "replay_row"]
