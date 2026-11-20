"""Relation operators of BookIndex v3 (ADR-0109), chosen by the planner instead of patterns.

After family selection the HierarchicalRAG branch follows the Legal Rule Graph and the Tree:

- SECTION_EXPAND: a Chapter chosen by Select_by_Section lists its Articles first, for
  STRUCTURE/ENUMERATE intents or GLOBAL_AGGREGATION plans.
- REFERENCE: targets of ``REFERS_TO``/``EXCEPTION_TO`` edges of the first window follow it
  (FOLLOW_REFERENCE/APPLY intents or MULTI_HOP plans).
- VERSION_ALIGN: ``CORRESPONDS_TO`` counterparts in the compared regulations
  (COMPARE_VERSIONS); a missing regulation may take the last window slot, every other
  counterpart follows the window.
- ARTICLE_DIVERSITY: one unit per Article in the first window when the plan scans a range.

Units added here never displace the first window except for the version gap fill measured in
T153B. They are reused from :mod:`structure`; only the triggers differ.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from edu_law_rag.retrieval.contracts import Evidence
from edu_law_rag.retrieval.hierarchical_rag.structure import (
    StructureContext,
    align_versions,
    asked_documents,
    diversify_articles,
    expand_chapter,
    follow_references,
)
from edu_law_rag.retrieval.rule_graph.contracts import DOCUMENT_ORDER

SCAN_INTENTS = frozenset({"STRUCTURE", "ENUMERATE"})
REFERENCE_INTENTS = frozenset({"FOLLOW_REFERENCE", "APPLY"})


def mark_added(before: Sequence[Evidence], after: Sequence[Evidence], label: str,
          origins: dict[str, str]) -> None:
    known = {item.node_id for item in before}
    for item in after:
        if item.node_id not in known:
            origins.setdefault(item.node_id, label)


def relate(
    question: str,
    plan: Mapping[str, Any],
    evidence: Sequence[Evidence],
    context: StructureContext,
    document_ids: Sequence[str] = (),
) -> tuple[tuple[Evidence, ...], dict[str, str]]:
    """The related evidence and, for every unit this step added, the operator that added it."""
    intent = str(plan.get("intent") or "")
    scan = intent in SCAN_INTENTS or plan.get("category") == "GLOBAL_AGGREGATION"
    origins: dict[str, str] = {}
    current = tuple(evidence)
    if scan:
        for section in plan.get("sections", ()):
            node = context.tree.nodes.get(str(section))
            if node is not None and node.node_type == "CHAPTER":
                expanded = expand_chapter(node.node_id, current, context)
                mark_added(current, expanded, "SECTION_EXPAND", origins)
                current = expanded
    # A v1 plan has no intent: references always, versions whenever two regulations are asked
    # (E0 replay). With an intent, each relation runs only for the needs that call for it.
    if not intent or intent in REFERENCE_INTENTS or plan.get("category") == "MULTI_HOP":
        referenced = follow_references(current, context)
        mark_added(current, referenced, "REFERENCE", origins)
        current = referenced
    documents = set(document_ids) | set(asked_documents(question))
    if intent == "COMPARE_VERSIONS" and len(documents) < 2:
        documents = set(DOCUMENT_ORDER)
    if len(documents) >= 2 and (not intent or intent == "COMPARE_VERSIONS"):
        aligned = align_versions(question, current, context, documents)
        mark_added(current, aligned, "VERSION_ALIGN", origins)
        current = aligned
    if scan:
        current = diversify_articles(question, current, context.sources, enabled=True)
    return current, origins
