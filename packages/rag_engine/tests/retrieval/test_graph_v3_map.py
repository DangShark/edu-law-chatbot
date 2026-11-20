"""T163C3: the Graph v3 relation block of the shared answer prompt (ADR-0114 D)."""

from __future__ import annotations

import pytest
from edu_law_rag.retrieval.rule_graph.graph_v3 import (
    EdgeMethod,
    EdgeRelation,
    GraphEdge,
    GraphIndex,
    edge_id,
)
from edu_law_rag.workflow.answer_augmentation import (
    GRAPH_INSTRUCTIONS,
    GRAPH_V3_INSTRUCTIONS,
    AnswerAugmentation,
    HierarchicalRAGAnswerProfile,
    augmentation_instructions,
    build_graph_v3_map,
)
from test_hierarchical_rag_structure import NEW, OLD, build_tree, ev, nid

R = EdgeRelation
TREE = build_tree()
A41, A42 = nid(OLD, "article_41"), nid(OLD, "article_42")
C1, C2 = nid(OLD, "article_41", "clause_1"), nid(OLD, "article_41", "clause_2")
A43C1 = nid(OLD, "article_43", "clause_1")


def edge(relation: EdgeRelation, source: str, target: str) -> GraphEdge:
    return GraphEdge(edge_id=edge_id(relation, source, target), relation=relation, source=source,
                     target=target, method=EdgeMethod.DETERMINISTIC, quote="q")


def test_relations_are_stated_by_evidence_label_through_the_link() -> None:
    graph = GraphIndex(TREE, [
        edge(R.LEADS_TO, C1, A42), edge(R.PARAMETER_OF, A42, A41),
        edge(R.REFERS_TO, C2, A43C1), edge(R.REQUIRES, C1, C2),
    ])
    block = build_graph_v3_map((ev(C1), ev(A42), ev(C2)), graph)
    assert block["relations"][:3] == [
        "E1 đòi điều kiện tiên quyết được quy định ở E3",
        "hệ quả/trạng thái ở E1 là điều kiện áp dụng quy định ở E2",
        "E2 cung cấp ngưỡng/hệ số/công thức dùng ở E1",
    ]
    # An outside target is named by its Tree path only (the fixture paths have no labels).
    assert block["relations"][3].startswith("E3 dẫn chiếu tới ")
    assert block["relations"][3].endswith("(không có trong evidence)")
    assert "versionAlignment" not in block


def test_version_edges_group_counterparts_and_unmatched_edges_are_dropped() -> None:
    graph = GraphIndex(TREE, [edge(R.CORRESPONDS_TO, A41, nid(NEW, "article_41")),
                              edge(R.LEADS_TO, A42, nid(OLD, "article_44"))])
    block = build_graph_v3_map((ev(C1), ev(nid(NEW, "article_41", "clause_1"))), graph)
    assert block == {"versionAlignment": [{"2014": ["E1"], "2022": ["E2"]}]}


def test_graph_v3_profiles_send_the_map_and_only_the_plan_profile_plans() -> None:
    plain = AnswerAugmentation.for_profile(HierarchicalRAGAnswerProfile.GRAPH_V3_MAP_V1)
    plan = AnswerAugmentation.for_profile(HierarchicalRAGAnswerProfile.GRAPH_V3_MAP_PLAN_V1)
    assert plain.graph_v3 and plain.graph_context and not plain.plan_solve
    assert plan.graph_v3 and plan.plan_solve and not plan.needs_rule_graph
    assert GRAPH_V3_INSTRUCTIONS in augmentation_instructions(plain)
    assert GRAPH_INSTRUCTIONS not in augmentation_instructions(plain)
    legacy = AnswerAugmentation.for_profile(HierarchicalRAGAnswerProfile.GRAPH_CONTEXT_V1)
    assert not legacy.graph_v3 and GRAPH_INSTRUCTIONS in augmentation_instructions(legacy)


def test_engine_refuses_a_graph_v3_profile_without_a_release() -> None:
    from edu_law_rag.workflow.engine import AdaptiveWorkflow

    with pytest.raises(ValueError, match="Graph v3 release"):
        AdaptiveWorkflow(provider=None, retriever=None, sources=None,  # type: ignore[arg-type]
                         hierarchical_rag_answer_profile=HierarchicalRAGAnswerProfile.GRAPH_V3_MAP_V1)


def test_relation_map_adds_tree_articles_and_link_concepts_by_label() -> None:
    from types import SimpleNamespace

    from edu_law_rag.workflow.answer_augmentation import (
        RELATION_MAP_INSTRUCTIONS,
        build_relation_map,
    )

    def concept(cid: str, label: str, stop: bool = False) -> SimpleNamespace:
        return SimpleNamespace(concept_id=cid, label=label, stop=stop)

    def cards(*about: str) -> tuple[SimpleNamespace, ...]:
        return (SimpleNamespace(about=about),)

    rules = SimpleNamespace(
        vocabulary=SimpleNamespace(concepts=(concept("gpa", "điểm trung bình"),
                                             concept("rule", "quy chế", stop=True))),
        rules_by_node={C1: cards("gpa", "rule"), C2: cards("rule"), A42: cards("gpa", "rule")})
    graph = GraphIndex(TREE, [edge(R.REQUIRES, C1, C2)])
    block = build_relation_map((ev(C1), ev(C2), ev(A42)), graph, rules)  # type: ignore[arg-type]
    assert block["relations"] == ["E1 đòi điều kiện tiên quyết được quy định ở E2"]
    assert [row["evidence"] for row in block["sameArticle"]] == [["E1", "E2"]]
    assert block["sameArticle"][0]["article"].endswith("(2014)")
    # A stop concept is never listed; a concept of one unit only links nothing.
    assert block["sharedConcepts"] == [{"concept": "điểm trung bình", "evidence": ["E1", "E3"]}]
    on = AnswerAugmentation(graph_context=True, graph_v3=True, relation_map=True)
    assert on.enabled and RELATION_MAP_INSTRUCTIONS in augmentation_instructions(on)


def test_engine_refuses_the_relation_map_without_releases() -> None:
    from edu_law_rag.workflow.engine import AdaptiveWorkflow

    with pytest.raises(ValueError, match="relation map"):
        AdaptiveWorkflow(provider=None, retriever=None, sources=None,  # type: ignore[arg-type]
                         relation_map_gate="ALL_V1")
