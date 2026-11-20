import pytest
from edu_law_rag.retrieval.hierarchical_rag.planner import RetrievalPlan
from edu_law_rag.workflow.contracts import RouteReason
from edu_law_rag.workflow.plan_axes import (
    PlanProfile,
    derived_category,
    direct_plan,
    planner_needed,
)
from edu_law_rag.workflow.version_plan import VersionMode


@pytest.mark.parametrize(("reason", "mode", "category"), [
    (RouteReason.DIRECT_PROVISION, VersionMode.APPLY, "SINGLE_HOP"),
    (RouteReason.DIRECT_PROVISION, VersionMode.UNRESOLVED, "SINGLE_HOP"),
    (RouteReason.DIRECT_PROVISION, VersionMode.COMPARE, "MULTI_HOP"),
    (RouteReason.MULTI_PROVISION, VersionMode.APPLY, "MULTI_HOP"),
    (RouteReason.TEMPORAL_COMPARISON, VersionMode.UNRESOLVED, "MULTI_HOP"),
    (RouteReason.AMENDMENT_OR_EXCEPTION, VersionMode.APPLY, "MULTI_HOP"),
    (RouteReason.STRUCTURAL_CONTEXT, VersionMode.COMPARE, "GLOBAL_AGGREGATION"),
    (RouteReason.LOW_CONFIDENCE_FALLBACK, VersionMode.APPLY, "SINGLE_HOP"),
])
def test_derived_category(reason: RouteReason, mode: VersionMode, category: str) -> None:
    assert derived_category(reason, mode) == category


def test_only_a_direct_single_regulation_lookup_skips_the_planner() -> None:
    assert not planner_needed(RouteReason.DIRECT_PROVISION, VersionMode.APPLY)
    assert planner_needed(RouteReason.DIRECT_PROVISION, VersionMode.UNRESOLVED)
    assert planner_needed(RouteReason.DIRECT_PROVISION, VersionMode.COMPARE)
    assert planner_needed(RouteReason.MULTI_PROVISION, VersionMode.APPLY)


def test_direct_plan_is_a_valid_retrieval_plan() -> None:
    plan = RetrievalPlan.model_validate(direct_plan("  Theo quy chế 2014,   học phí? "))
    assert plan.category == "SINGLE_HOP"
    assert plan.subqueries == ["Theo quy chế 2014, học phí?"] and plan.entities == []


def test_profiles_are_stable() -> None:
    assert [p.value for p in PlanProfile] == ["PLANNER_V1", "DERIVED_V1", "UNIFIED_V1"]
