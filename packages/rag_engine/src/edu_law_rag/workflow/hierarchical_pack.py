"""F49.2a: where each unit of the Hierarchical pack came from and whether it reached the answer.

The answer context of the Hierarchical branch is the BookRAG pack after the evidence-set
selection (Qwen moves the units it chooses to the front), cut to the answer budget and then
packed with structural neighbours (B4). This module records, for every unit of the pack
*before* the budget cut, the operator that added it, whether it carries an F38.2 Hybrid seed,
the position Qwen gave it and whether it survived into the answer context; units B4 added
afterwards are listed too. Diagnosis only: nothing here changes what is retrieved or sent.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from edu_law_rag.retrieval.contracts import Evidence

# Units the retriever window ranked (concept, Article, section or heading selection).
WINDOW = "ANCHOR_WINDOW"
# Units structural packing added after the budget cut (ADR-0125 B4).
PACKING = "B4"


def _nodes(item: Evidence) -> tuple[str, ...]:
    return (item.node_id, *item.covered_node_ids)


def unit_origin(item: Evidence, origins: Mapping[str, str]) -> str:
    """The relation step's label for the unit (``GRAPH_V3:<relation>:<hop>``, ``SECTION_EXPAND``,
    ``REFERENCE``, ``VERSION_ALIGN``) by its own node or a node it covers, else the window."""
    for node in _nodes(item):
        label = origins.get(node)
        if label:
            return str(label)
    return WINDOW


def pack_trace(pack: Sequence[Evidence], final: Sequence[Evidence],
               diagnostics: Mapping[str, Any] | None) -> dict[str, Any]:
    """The pack before the answer-budget cut, unit by unit, and the units B4 added."""
    diagnostics = diagnostics if isinstance(diagnostics, Mapping) else {}
    raw_origins = diagnostics.get("bookIndexRelations")
    origins = ({str(k): str(v) for k, v in raw_origins.items()}
               if isinstance(raw_origins, Mapping) else {})
    plan = diagnostics.get("validatedPlan")
    seeds = frozenset(str(s) for s in (plan.get("text_seeds") or ())
                      ) if isinstance(plan, Mapping) else frozenset()
    selection = diagnostics.get("evidenceSetSelection")
    chosen = ([str(n) for n in selection.get("units") or ()]
              if isinstance(selection, Mapping) else [])
    kept = {item.node_id for item in final}
    in_pack = {item.node_id for item in pack}

    def row(item: Evidence, origin: str) -> dict[str, Any]:
        return {
            "nodeId": item.node_id,
            "bytes": len(item.text.encode("utf-8")),
            "origin": origin,
            "seed": any(node in seeds for node in _nodes(item)),
            "chosenRank": chosen.index(item.node_id) + 1 if item.node_id in chosen else None,
            "kept": item.node_id in kept,
        }

    units = [row(item, unit_origin(item, origins)) for item in pack]
    units += [row(item, PACKING) for item in final if item.node_id not in in_pack]
    return {
        "evidenceSetStatus": selection.get("status") if isinstance(selection, Mapping) else None,
        "packBytes": sum(len(item.text.encode("utf-8")) for item in pack),
        "units": units,
    }


__all__ = ["PACKING", "WINDOW", "pack_trace", "unit_origin"]
