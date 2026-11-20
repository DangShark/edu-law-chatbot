"""ADR-0111 E4 (VER-005): the router decides where and whether, the HierarchicalRAG planner decides
how.

With ``ADAPTIVE_PLAN_PROFILE=DERIVED_V1`` the HierarchicalRAG category is no longer a second LLM
classification of the same complexity axis the router already labels: it follows from the
route reason and the version mode. A direct single-regulation lookup needs no planner call at
all; every other question still gets an LLM decomposition (subqueries and entities only).
``UNIFIED_V1`` asks the router for the decomposition in the same call. ``PLANNER_V1`` is the
measured behavior.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Any, Literal

from edu_law_rag.workflow.contracts import RouteReason
from edu_law_rag.workflow.version_plan import VersionMode


class PlanProfile(StrEnum):
    PLANNER_V1 = "PLANNER_V1"
    DERIVED_V1 = "DERIVED_V1"
    UNIFIED_V1 = "UNIFIED_V1"


MULTI_HOP_REASONS = frozenset({
    RouteReason.MULTI_PROVISION, RouteReason.TEMPORAL_COMPARISON,
    RouteReason.AMENDMENT_OR_EXCEPTION,
})


PlanCategory = Literal["SINGLE_HOP", "MULTI_HOP", "GLOBAL_AGGREGATION"]


def derived_category(reason: RouteReason, mode: VersionMode) -> PlanCategory:
    """The paper's category from the router's reason and the version mode."""
    if reason is RouteReason.STRUCTURAL_CONTEXT:
        return "GLOBAL_AGGREGATION"
    if mode is VersionMode.COMPARE or reason in MULTI_HOP_REASONS:
        return "MULTI_HOP"
    return "SINGLE_HOP"


def planner_needed(reason: RouteReason, mode: VersionMode) -> bool:
    """A direct lookup in one known regulation is retrieved with the question itself."""
    return not (reason is RouteReason.DIRECT_PROVISION and mode is VersionMode.APPLY)


def direct_plan(question: str) -> dict[str, Any]:
    """The plan of a question that needs no decomposition (same shape as ``RetrievalPlan``)."""
    return {"category": "SINGLE_HOP", "subqueries": [" ".join(question.split())],
            "entities": []}


__all__ = [
    "MULTI_HOP_REASONS",
    "PlanCategory",
    "PlanProfile",
    "derived_category",
    "direct_plan",
    "planner_needed",
]
