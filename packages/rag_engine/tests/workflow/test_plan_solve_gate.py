"""T163D Plan-and-Solve reasoning gate: same rule on both branches (ADR-0114 D, OFF default)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from edu_law_rag.providers.chat import ProviderSettingsError
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.retrieval.rule_graph.graph_v3 import GraphIndex
from edu_law_rag.retrieval.rule_graph.tree import TreeIndex
from edu_law_rag.workflow.answer_augmentation import HierarchicalRAGAnswerProfile, PlanSolveGate
from edu_law_rag.workflow.contracts import ReasoningType, Route
from edu_law_rag.workflow.engine import AdaptiveWorkflow
from edu_law_rag.workflow.routing import RouterProfile
from edu_law_rag.workflow.runtime import build_workflow_runtime
from test_grounded import FakeSources, evidence


class NoRetrieval:
    async def retrieve(self, request: Any) -> tuple[()]:
        return ()


def workflow(gate: PlanSolveGate, **options: Any) -> AdaptiveWorkflow:
    return AdaptiveWorkflow(provider=FakeJsonChatProvider(model="fake", responses=()),
                            retriever=NoRetrieval(), sources=FakeSources(),
                            router_profile=RouterProfile.V7, plan_solve_gate=gate, **options)


def plans(engine: AdaptiveWorkflow, route: Route, kind: ReasoningType | None) -> bool:
    options = engine._augmentation_options(route, (evidence(),), "q", reasoning_type=kind)
    augmentation = options.get("augmentation")
    return bool(augmentation is not None and augmentation.plan_solve)


@pytest.mark.parametrize("route", [Route.HYBRID_RAG, Route.HIERARCHICAL_RAG])
def test_gate_plans_reasoning_types_on_both_branches_alike(route: Route) -> None:
    gated = workflow(PlanSolveGate.REASONING_R_V1)
    for kind in ReasoningType:
        assert plans(gated, route, kind) is kind.value.startswith("R"), kind
    assert not plans(gated, route, None)
    off = workflow(PlanSolveGate.OFF)
    assert not any(plans(off, route, kind) for kind in ReasoningType)


def test_gate_keeps_the_hierarchical_relation_block() -> None:
    engine = workflow(PlanSolveGate.REASONING_R_V1,
                      hierarchical_rag_answer_profile=HierarchicalRAGAnswerProfile.GRAPH_V3_MAP_V1,
                      graph_v3=GraphIndex(TreeIndex({}, "0" * 64), ()))
    options = engine._augmentation_options(Route.HIERARCHICAL_RAG, (evidence(),), "q",
                                           reasoning_type=ReasoningType.R4_CALCULATION)
    assert options["augmentation"].graph_v3 and options["augmentation"].plan_solve
    assert "evidence_map" in options
    hybrid = engine._augmentation_options(Route.HYBRID_RAG, (evidence(),), "q",
                                          reasoning_type=ReasoningType.R4_CALCULATION)
    assert not hybrid["augmentation"].graph_v3 and "evidence_map" not in hybrid


def test_gate_needs_router_v7(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="router V7"):
        AdaptiveWorkflow(provider=FakeJsonChatProvider(model="fake", responses=()),
                         retriever=NoRetrieval(), sources=FakeSources(),
                         plan_solve_gate=PlanSolveGate.REASONING_R_V1)
    with pytest.raises(ProviderSettingsError, match="ROUTER_PROFILE=V7"):
        build_workflow_runtime(tmp_path, {"ADAPTIVE_PLAN_SOLVE_GATE": "REASONING_R_V1"})
    with pytest.raises(ProviderSettingsError, match="Invalid ADAPTIVE_PLAN_SOLVE_GATE"):
        build_workflow_runtime(tmp_path, {"ADAPTIVE_PLAN_SOLVE_GATE": "NOPE"})


# T164 Q4 (ADR-0116): the worked-example gate, same rule on both branches, OFF by default.


@pytest.mark.parametrize("route", [Route.HYBRID_RAG, Route.HIERARCHICAL_RAG])
def test_icl_gate_adds_the_examples_on_both_branches(route: Route) -> None:
    from edu_law_rag.workflow.answer_augmentation import (
        ICL_V1_INSTRUCTIONS,
        IclGate,
        augmentation_instructions,
    )

    gated = workflow(PlanSolveGate.REASONING_R_V1, icl_gate=IclGate.ALL_V1)
    options = gated._augmentation_options(route, (evidence(),), "q",
                                          reasoning_type=ReasoningType.R4_CALCULATION)
    augmentation = options["augmentation"]
    assert augmentation.icl and augmentation.plan_solve and augmentation.enabled
    assert ICL_V1_INSTRUCTIONS in augmentation_instructions(augmentation)
    off = workflow(PlanSolveGate.OFF)._augmentation_options(
        route, (evidence(),), "q", reasoning_type=ReasoningType.L1_LOOKUP)
    assert "augmentation" not in off or not off["augmentation"].icl


def test_icl_text_is_the_user_approved_file_byte_for_byte() -> None:
    import hashlib

    from edu_law_rag.workflow.answer_augmentation import (
        ICL_V1_INSTRUCTIONS,
        ICL_V1_SHA256,
        ICL_V1_SOURCE,
    )

    approved = (Path(__file__).resolve().parents[4] / ICL_V1_SOURCE).read_bytes()
    assert hashlib.sha256(approved).hexdigest() == ICL_V1_SHA256
    assert (ICL_V1_INSTRUCTIONS + "\n").encode("utf-8") == approved
    assert ICL_V1_SHA256 == "c4fd4a7492d30c9cc0da2d2f907b9150bd1cbb8ed55dfb06b33bb4d22ded3f4f"
