"""ADR-0104 RULE_GRAPH_V1: rule cards and version diffs for HierarchicalRAG-routed answers."""

from __future__ import annotations

import asyncio
import json
from typing import Any

import pytest
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod
from edu_law_rag.retrieval.rule_graph.contracts import (
    Concept,
    ConceptVocabulary,
    ReferenceEdge,
    RuleCard,
    VersionAlignment,
)
from edu_law_rag.retrieval.rule_graph.release import RuleGraph
from edu_law_rag.workflow.answer_augmentation import AnswerAugmentation
from edu_law_rag.workflow.contracts import QuestionContext, Route
from edu_law_rag.workflow.engine import AdaptiveWorkflow
from edu_law_rag.workflow.grounded import GroundedGenerator
from edu_law_rag.workflow.rule_context import MAX_RULE_CARDS, build_rule_context
from test_answer_augmentation import answer
from test_grounded import FakeSources, evidence

OLD, NEW = "vnu_qd_5115_2014", "vnu_qd_3626_2022"
PROVENANCE = {"model": "deepseek-flash", "promptSha256": "0" * 64, "responseSha256": "1" * 64,
              "ledgerId": "t:1"}


def quote(node: str, text: str) -> dict[str, Any]:
    return {"nodeId": node, "text": text, "start": 0, "end": len(text)}


def card(node: str, document: str, index: int = 1, value: float = 2.0) -> RuleCard:
    text = f"không dưới {value:g}".replace(".", ",")
    return RuleCard.model_validate({
        "ruleId": f"rule:{node}:r{index}", "provision": {"nodeId": node, "documentId": document},
        "familyNodeId": node, "ruleType": "THRESHOLD", "statement": quote(node, text),
        "subject": {"conceptIds": ["student"], "quote": quote(node, "Sinh viên")},
        "conditions": [{"quote": quote(node, "đã học ít nhất một học kỳ"),
                        "polarity": "REQUIRED"}],
        "thresholds": [{"quantity": "cumulative_gpa", "comparator": "GTE", "value": value,
                        "unit": "POINT_4", "quote": quote(node, text)}],
        "exceptions": [{"quote": quote(node, "trừ trường hợp đặc biệt")}],
        "provenance": PROVENANCE})


def graph() -> RuleGraph:
    alignment = VersionAlignment.model_validate({
        "alignmentId": "align:1", "level": "CLAUSE", "changeType": "MODIFIED",
        "older": {"nodeId": "old", "documentId": OLD}, "newer": {"nodeId": "new",
                                                                 "documentId": NEW},
        "changes": [{"aspect": "THRESHOLD", "before": quote("old", "không dưới 2,0"),
                     "after": quote("new", "không dưới 2,5")}],
        "candidateSource": "test", "provenance": PROVENANCE})
    far = VersionAlignment.model_validate({
        "alignmentId": "align:2", "level": "CLAUSE", "changeType": "UNCHANGED",
        "older": {"nodeId": "old", "documentId": OLD}, "newer": {"nodeId": "elsewhere",
                                                                 "documentId": NEW},
        "candidateSource": "test", "provenance": PROVENANCE})
    reference = ReferenceEdge.model_validate({
        "edgeId": "ref:1", "relation": "EXCEPTION_TO",
        "source": {"nodeId": "new", "documentId": NEW},
        "target": {"nodeId": "outside", "documentId": NEW},
        "quote": quote("new", "trừ trường hợp"), "resolution": "EXPLICIT_SAME_DOCUMENT",
        "provenance": PROVENANCE})
    vocabulary = ConceptVocabulary(concepts=(
        Concept(concept_id="cumulative_gpa", label="điểm trung bình chung tích lũy",
                category="METRIC"),
        Concept(concept_id="student", label="sinh viên", category="ACTOR", stop=True)))
    return RuleGraph(
        "test", vocabulary,
        {"old": (card("old", OLD),), "new": (card("new", NEW, value=2.5),),
         "unused": (card("unused", NEW),)},
        {"new": (reference,), "outside": (reference,)},
        {"old": (alignment, far), "new": (alignment,), "elsewhere": (far,)})


def item(node: str, document: str) -> Evidence:
    return Evidence(node_id=node, covered_node_ids=(node,), document_id=document,
                    text=f"Nội dung {node}.", hierarchy_path=(node,), page_start=1, page_end=1,
                    retrieval_methods=(RetrievalMethod.DENSE,), score=1.0)


def test_block_uses_only_nodes_in_context_by_evidence_label() -> None:
    result = build_rule_context((item("old", OLD), item("new", NEW)), graph())
    assert [c["evidence"] for c in result["ruleCards"]] == ["E1", "E2"]
    threshold = result["ruleCards"][1]["thresholds"][0]
    assert threshold == {"quantity": "điểm trung bình chung tích lũy", "comparator": "≥",
                         "value": "2,5", "unit": "thang 4", "quote": "không dưới 2,5"}
    assert result["versionDiff"] == [{
        "older": "E1 (2014)", "newer": "E2 (2022)", "change": "MODIFIED",
        "aspects": [{"aspect": "THRESHOLD", "before": "không dưới 2,0",
                     "after": "không dưới 2,5"}]}]
    assert result["references"] == [{"from": "E2", "to": "(không có trong evidence)",
                                     "relation": "EXCEPTION_TO"}]
    assert "unused" not in json.dumps(result)


def test_block_is_empty_without_matching_nodes_and_bounded() -> None:
    assert build_rule_context((item("lone", NEW),), graph()) == {}
    many = RuleGraph("t", graph().vocabulary,
                     {"n": tuple(card("n", NEW, i) for i in range(40))}, {}, {})
    assert len(build_rule_context((item("n", NEW),), many)["ruleCards"]) == MAX_RULE_CARDS


def test_profile_combines_plan_solve_with_the_rule_graph() -> None:
    selected = AnswerAugmentation.for_profile("RULE_GRAPH_V1")
    assert selected == AnswerAugmentation(plan_solve=True, rule_graph=True)
    assert selected.enabled


def test_generation_sends_the_block_and_instructions_only_when_enabled() -> None:
    block = build_rule_context((evidence(),), RuleGraph(
        "t", graph().vocabulary, {evidence().node_id: (card(evidence().node_id, NEW),)}, {}, {}))
    assert block

    def run(augmentation: AnswerAugmentation) -> FakeJsonChatProvider:
        provider = FakeJsonChatProvider(model="fake",
                                        responses=(answer(augmentation.plan_solve),))
        asyncio.run(GroundedGenerator(provider, FakeSources(), compact_sources=True).generate(
            "Điều kiện là gì?", QuestionContext(), (evidence(),), augmentation=augmentation,
            rule_context=block))
        return provider

    enabled = run(AnswerAugmentation.for_profile("RULE_GRAPH_V1"))
    assert "THẺ QUY TẮC (ruleGraph)" in enabled.calls[0][0].content
    assert "ruleGraph" in enabled.calls[0][1].content
    plain = run(AnswerAugmentation.for_profile("PLAN_SOLVE_V1"))
    assert "ruleGraph" not in plain.calls[0][1].content


def test_engine_requires_a_release_and_keeps_hybrid_unchanged() -> None:
    class NoRetrieval:
        async def retrieve(self, request: Any) -> tuple[Evidence, ...]:
            return ()

    def workflow(rule_graph: RuleGraph | None) -> AdaptiveWorkflow:
        return AdaptiveWorkflow(
            provider=FakeJsonChatProvider(model="fake", responses=()),
            retriever=NoRetrieval(),
            sources=FakeSources(),
            hierarchical_rag_answer_profile="RULE_GRAPH_V1",
            rule_graph=rule_graph,
        )

    with pytest.raises(ValueError, match="Legal Rule Graph"):
        workflow(None)
    engine = workflow(graph())
    presented = (item("old", OLD), item("new", NEW))
    assert engine._augmentation_options(Route.HYBRID_RAG, presented) == {}
    options = engine._augmentation_options(Route.HIERARCHICAL_RAG, presented)
    assert options["rule_context"]["versionDiff"]


def test_runtime_requires_a_release_inside_data_indexes(tmp_path: Any) -> None:
    from edu_law_rag.providers.chat import ProviderSettingsError
    from edu_law_rag.workflow.runtime import load_rule_graph_release

    with pytest.raises(ProviderSettingsError, match="requires"):
        load_rule_graph_release(tmp_path, None)
    (tmp_path / "elsewhere").mkdir()
    with pytest.raises(ProviderSettingsError, match="data/indexes"):
        load_rule_graph_release(tmp_path, "elsewhere")
    (tmp_path / "data/indexes/broken").mkdir(parents=True)
    with pytest.raises(ProviderSettingsError, match="invalid"):
        load_rule_graph_release(tmp_path, "data/indexes/broken")
