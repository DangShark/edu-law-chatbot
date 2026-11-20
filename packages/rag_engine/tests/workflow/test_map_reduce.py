"""T157G–I: HierarchicalRAG Map/Reduce, router V6 and BOOKINDEX_V3 runtime wiring (ADR-0109)."""

from __future__ import annotations

import asyncio
import json
from typing import Any

import pytest
from edu_law_rag.providers.chat import ProviderSettingsError
from edu_law_rag.providers.output_schema import current_output_schema
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod, RetrievalRequest
from edu_law_rag.retrieval.hierarchical_rag.retriever import (
    HierarchicalRAGRetriever,
    PreparedRetrieval,
)
from edu_law_rag.retrieval.rule_graph.contracts import Concept, ConceptVocabulary
from edu_law_rag.retrieval.rule_graph.release import RuleGraph
from edu_law_rag.workflow.answer_augmentation import AnswerAugmentation
from edu_law_rag.workflow.contracts import QuestionContext, Route
from edu_law_rag.workflow.engine import AdaptiveWorkflow
from edu_law_rag.workflow.map_reduce import MapStep, MapTask, plan_map_tasks
from edu_law_rag.workflow.routing import RouterProfile, RoutingAgent
from test_grounded import FakeSources

OLD, NEW = "vnu_qd_5115_2014", "vnu_qd_3626_2022"
QUESTION = "Điều kiện tốt nghiệp thay đổi thế nào giữa Quy chế 2014 và 2022?"


def unit(node: str, document: str) -> Evidence:
    return Evidence(node_id=node, covered_node_ids=(node,), document_id=document,
                    text=f"Nội dung {node}.", hierarchy_path=(node,), page_start=1, page_end=1,
                    retrieval_methods=(RetrievalMethod.DENSE,), score=1.0)


def article(document: str, number: int, clause: int) -> Evidence:
    node = f"node:{document}:attached_regulation:article_{number}:clause_{clause}"
    return unit(node, document)


def graph() -> RuleGraph:
    vocabulary = ConceptVocabulary(
        concepts=(Concept(concept_id="c", label="c", category="METRIC"),))
    return RuleGraph("t", vocabulary, {}, {}, {})


def map_json(status: str = "FOUND", ids: tuple[str, ...] = ("E1",)) -> str:
    notes = [{"text": "Phát hiện.", "evidenceIds": list(ids)}] if status == "FOUND" else []
    return json.dumps({"status": status, "notes": notes})


def test_comparison_maps_one_task_per_regulation() -> None:
    evidence = (unit("a", OLD), unit("b", NEW), unit("c", OLD))
    tasks = plan_map_tasks(QUESTION, {"intent": "COMPARE_VERSIONS"}, evidence)
    assert [(t.focus.split(":")[0], t.evidence_ids) for t in tasks] == [
        ("Quy chế 2014", ("E1", "E3")), ("Quy chế 2022", ("E2",))]


def test_aggregation_maps_balanced_article_chunks_and_single_hop_does_not_map() -> None:
    evidence = tuple(article(NEW, n, k) for n in (10, 11, 12, 13, 14) for k in (1, 2))
    tasks = plan_map_tasks("Những trường hợp nào?", {"category": "GLOBAL_AGGREGATION"}, evidence)
    assert len(tasks) == 4
    assert tasks[0].evidence_ids == ("E1", "E2", "E3", "E4")
    assert sum(len(t.evidence_ids) for t in tasks) == len(evidence)
    assert plan_map_tasks("x", {"category": "SINGLE_HOP", "intent": "LOOKUP"}, evidence) == ()
    # One Article (one task) adds nothing to the Reduce.
    assert plan_map_tasks("x", {"intent": "ENUMERATE"}, evidence[:2]) == ()


def test_multi_hop_maps_each_subquery_over_the_families_it_ranked() -> None:
    evidence = (unit("f1", NEW), unit("f2", NEW), unit("f3", NEW))
    plan = {"category": "MULTI_HOP", "subqueries": ["điều kiện A", "hệ quả B"]}
    trace = [{"query": QUESTION, "familyIds": ["f1", "f2", "f3"]},
             {"query": "điều kiện A", "familyIds": ["f1"]},
             {"query": "hệ quả B", "familyIds": ["f3", "f2"]}]
    tasks = plan_map_tasks(QUESTION, plan, evidence, trace)
    assert [(t.focus, t.evidence_ids) for t in tasks] == [
        ("điều kiện A", ("E1",)), ("hệ quả B", ("E2", "E3"))]


def test_map_step_restricts_citations_to_its_group_and_skips_bad_outputs() -> None:
    schemas: list[Any] = []

    class Recording(FakeJsonChatProvider):
        async def complete_json(self, messages):  # type: ignore[no-untyped-def]
            schemas.append(current_output_schema())
            return await super().complete_json(messages)

    provider = Recording(model="deep", responses=(
        map_json(ids=("E1",)), map_json(ids=("E1",)), map_json(ids=("E1",)),
    ))
    tasks = (MapTask(task_id="M1", focus="Quy chế 2014", evidence_ids=("E1",)),
             MapTask(task_id="M2", focus="Quy chế 2022", evidence_ids=("E2",)))
    findings = asyncio.run(MapStep(provider).run(
        QUESTION, QuestionContext(), tasks, (unit("a", OLD), unit("b", NEW))))
    assert [f.status for f in findings] == ["FOUND", "FAILED"]
    enum = schemas[1]["$defs"]["MapNote"]["properties"]["evidenceIds"]["items"]["enum"]
    assert enum == ["E2"]
    sent = json.loads(provider.calls[1][1].content)
    assert [item["evidenceId"] for item in sent["evidence"]] == ["E2"]
    with pytest.raises(ValueError, match="outside the presented context"):
        asyncio.run(MapStep(provider).run(QUESTION, QuestionContext(), (
            MapTask(task_id="M1", focus="x", evidence_ids=("E9",)),), (unit("a", OLD),)))


def test_map_reduce_profile_adds_the_rule_graph_and_plan_solve() -> None:
    selected = AnswerAugmentation.for_profile("MAP_REDUCE_V1")
    assert selected == AnswerAugmentation(plan_solve=True, rule_graph=True, map_reduce=True)
    assert selected.needs_rule_graph


class StubHierarchicalRAG(HierarchicalRAGRetriever):
    def __init__(self, evidence: tuple[Evidence, ...], diagnostics: dict[str, Any]) -> None:
        self._stub, self._diagnostics = evidence, diagnostics

    async def retrieve_prepared(self, request: RetrievalRequest) -> PreparedRetrieval:
        return PreparedRetrieval(self._stub, tuple(e.node_id for e in self._stub), 0,
                                 "MULTI_HOP", self._diagnostics)


class PlainHybrid:
    def __init__(self, evidence: tuple[Evidence, ...]) -> None:
        self.evidence = evidence

    async def retrieve(self, request: RetrievalRequest) -> tuple[Evidence, ...]:
        return self.evidence


class Stop(Exception):
    pass


def run_until_generation(route: str, profile: str) -> tuple[dict[str, Any], FakeJsonChatProvider]:
    # The pre-gate needs no call here; the router is the only decision call.
    decision = FakeJsonChatProvider(model="decision", responses=(
        json.dumps({"route": route, "confidence": 0.9, "reason": "TEMPORAL_COMPARISON"}),))
    deep = FakeJsonChatProvider(model="deep", responses=(map_json(), map_json(ids=("E2",))))
    evidence = (unit("a", OLD), unit("b", NEW))
    plan = {"category": "MULTI_HOP", "intent": "COMPARE_VERSIONS", "subqueries": [QUESTION]}
    workflow = AdaptiveWorkflow(
        provider=decision, deep_reasoning_provider=deep, retriever=StubHierarchicalRAG(
            evidence, {"validatedPlan": plan, "graphTrace": []}),
        hybrid_retriever=PlainHybrid(evidence), sources=FakeSources(),
        hierarchical_rag_answer_profile=profile, rule_graph=graph())
    captured: dict[str, Any] = {}

    async def generate(*args: Any, **kwargs: Any) -> Any:
        captured.update(kwargs, evidence=args[2])
        raise Stop

    workflow._deep_grounded.generate = generate  # type: ignore[method-assign]
    workflow._fast_grounded.generate = generate  # type: ignore[method-assign]
    with pytest.raises(Stop):
        asyncio.run(workflow.run(QUESTION, QuestionContext(), request_id="t157"))
    return captured, deep


def test_engine_maps_before_reduce_only_on_the_hierarchical_rag_route() -> None:
    captured, deep = run_until_generation("HIERARCHICAL_RAG", "MAP_REDUCE_V1")
    assert len(deep.calls) == 2
    findings = captured["map_findings"]
    assert [f["focus"].split(":")[0] for f in findings] == ["Quy chế 2014", "Quy chế 2022"]
    assert captured["augmentation"].map_reduce
    hybrid, untouched = run_until_generation("HYBRID_RAG", "MAP_REDUCE_V1")
    assert hybrid["evidence"] and "augmentation" not in hybrid and untouched.calls == ()
    plain, idle = run_until_generation("HIERARCHICAL_RAG", "PLAN_SOLVE_V1")
    assert "map_findings" not in plain and idle.calls == ()


def test_router_v6_states_the_division_of_labour_and_falls_back_to_hybrid() -> None:
    provider = FakeJsonChatProvider(model="fake", responses=(
        json.dumps({"route": "HYBRID_RAG", "confidence": 0.9, "reason": "MULTI_PROVISION"}),
        "not json"))
    agent = RoutingAgent(provider, profile=RouterProfile.V6)
    decision = asyncio.run(agent.route("Theo từng quy chế, học kỳ phụ bao lâu?", QuestionContext()))
    assert decision.route is Route.HYBRID_RAG
    system = provider.calls[0][0].content
    assert "tra cứu độc lập trong 1–3 quy" in system and "cây mục lục + graph" in system
    fallback = asyncio.run(agent.route("x", QuestionContext()))
    assert fallback.route is Route.HYBRID_RAG and fallback.fallback_cause == "INVALID_JSON"


def test_runtime_rejects_bad_or_conflicting_bookindex_profiles(tmp_path: Any) -> None:
    from edu_law_rag.workflow.runtime import build_workflow_runtime

    with pytest.raises(ProviderSettingsError, match="ADAPTIVE_HIERARCHICAL_RAG_PROFILE"):
        build_workflow_runtime(tmp_path, {"ADAPTIVE_HIERARCHICAL_RAG_PROFILE": "NOPE"})
    with pytest.raises(ProviderSettingsError, match="STRUCTURED_V1"):
        build_workflow_runtime(
            tmp_path,
            {
                "ADAPTIVE_HIERARCHICAL_RAG_PROFILE": "BOOKINDEX_V3",
                "ADAPTIVE_HIERARCHICAL_RAG_STRUCTURE_PROFILE": "STRUCTURED_V1",
            },
        )
    with pytest.raises(ProviderSettingsError, match="rerank/support"):
        build_workflow_runtime(tmp_path, {"ADAPTIVE_HIERARCHICAL_RAG_PROFILE": "BOOKINDEX_V3",
                                          "HIERARCHICAL_RAG_SUPPORT_MODE": "REQUIREMENT_SUPPORT"})
    # Configuration errors surface before any artifact load or network I/O.
    with pytest.raises(ProviderSettingsError, match="requires ADAPTIVE_RULE_GRAPH_BUNDLE"):
        build_workflow_runtime(tmp_path, {"ADAPTIVE_HIERARCHICAL_RAG_PROFILE": "BOOKINDEX_V3"})
