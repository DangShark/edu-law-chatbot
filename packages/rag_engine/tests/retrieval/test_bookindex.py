"""T157B–D: BookIndex v3 (Tree + LRG + GT-Link), concept linking and paper operators."""

from __future__ import annotations

import pytest
from bookindex_fixture import (
    NEW,
    OLD,
    build_base,
    build_graph,
    build_index,
    build_linker,
    build_tree,
    nid,
)
from edu_law_rag.retrieval.hierarchical_rag.bookindex import BookIndex, concept_node
from edu_law_rag.retrieval.hierarchical_rag.bookindex_operators import (
    BookIndexAblation,
    BookIndexFusion,
    BookIndexOperators,
    Origin,
)
from edu_law_rag.retrieval.hierarchical_rag.operators import TextScores

GPA_NODES = {nid(OLD, "article_10", "clause_1"), nid(NEW, "article_10", "clause_1")}


def operators(ablation: BookIndexAblation = BookIndexAblation.FULL) -> BookIndexOperators:
    index = build_index()
    return BookIndexOperators(build_base(index.tree), index, build_linker(index),
                              ablation=ablation)


def test_gt_link_maps_concepts_to_tree_nodes_and_skips_stop_concepts() -> None:
    index = build_index()
    assert index.concept_nodes["cumulative_gpa"] == GPA_NODES
    assert "student" not in index.concepts and "student" not in index.concept_nodes
    assert index.node_concepts[nid(NEW, "article_11", "clause_1")] == {"retake", "grade_f"}
    graph = index.traversal
    assert concept_node("student") not in graph
    assert not any(str(node).startswith("doc") for node in graph)
    # References and version alignments are traversable in both directions.
    ref = (nid(NEW, "article_10", "clause_2"), nid(NEW, "article_11", "clause_1"))
    aligned = (nid(OLD, "article_10", "clause_1"), nid(NEW, "article_10", "clause_1"))
    for left, right in (ref, aligned):
        assert graph.has_edge(left, right) and graph.has_edge(right, left)


def test_rules_outside_the_tree_are_refused() -> None:
    tree = build_tree()
    del tree.nodes[nid(NEW, "article_11", "clause_1")]
    with pytest.raises(ValueError, match="outside the Tree"):
        BookIndex(tree, build_graph())


def test_toc_lists_chapters_and_articles_in_reading_order() -> None:
    toc = build_index().toc([NEW])
    assert [entry.node_id for entry in toc] == [
        nid(NEW, "chapter_i"), nid(NEW, "article_10"), nid(NEW, "chapter_ii"),
        nid(NEW, "article_11"), nid(NEW, "article_12")]
    assert toc[0].title == "Chương I TỐT NGHIỆP" and {e.document_id for e in toc} == {NEW}
    assert build_index().section_nodes(nid(NEW, "article_10")) == (
        nid(NEW, "article_10"), nid(NEW, "article_10", "clause_1"),
        nid(NEW, "article_10", "clause_2"))


def test_toc_follows_the_tree_when_order_counts_siblings_only() -> None:
    # The serving Tree numbers ``order`` within a parent: Article 1 and Chapter I may share 1.
    from dataclasses import replace

    tree = build_tree()
    for node_id, node in list(tree.nodes.items()):
        siblings = sorted((n for n in tree.nodes.values() if n.parent_id == node.parent_id
                           and n.document_id == node.document_id), key=lambda n: n.order)
        tree.nodes[node_id] = replace(node, order=[n.node_id for n in siblings].index(node_id))
    toc = BookIndex(tree, build_graph()).toc([NEW])
    assert [entry.node_id for entry in toc] == [
        nid(NEW, "chapter_i"), nid(NEW, "article_10"), nid(NEW, "chapter_ii"),
        nid(NEW, "article_11"), nid(NEW, "article_12")]


def test_toc_shows_an_article_heading_never_its_body() -> None:
    from dataclasses import replace

    index = build_index()
    node_id = nid(NEW, "article_12")
    body = "Điều 12. Nghỉ học tạm thời Sinh viên được nghỉ học tạm thời khi có đơn."
    index.tree.nodes[node_id] = replace(index.tree.nodes[node_id], text=body,
                                        title="Điều 12. Nghỉ học tạm thời")
    entry = next(e for e in index.toc([NEW]) if e.node_id == node_id)
    assert entry.title == "Điều 12. Nghỉ học tạm thời"
    assert index.tree.heading(nid(NEW, "article_10")) == "Điều 10. Điều kiện tốt nghiệp"


def test_linker_prefers_the_longest_term_and_ignores_stop_concepts() -> None:
    linker = build_linker(build_index())
    links = linker.link("Sinh viên có Điểm trung bình chung tích lũy 1,9 và bị điểm F",
                        ["GPA tích lũy", "học lại"])
    assert [(link.concept_id, link.source) for link in links] == [
        ("cumulative_gpa", "QUESTION"), ("grade_f", "QUESTION"), ("retake", "ENTITY")]
    assert linker.link("điểmF không khớp ranh giới") == ()


def test_select_by_entity_takes_the_families_of_linked_articles() -> None:
    ops = operators()
    allowed = set(ops.base.family_index.families)
    families = ops.select_by_entity(["retake"], allowed)
    assert families == [nid(NEW, "article_11"), nid(NEW, "article_11", "clause_1"),
                        nid(OLD, "article_11"), nid(OLD, "article_11", "clause_1")]
    only_new = {f for f in allowed if NEW in f}
    assert all(NEW in f for f in ops.select_by_entity(["retake"], only_new))


def test_graph_reasoning_reaches_referenced_and_aligned_provisions() -> None:
    ops = operators()
    scores = ops.graph_scores(["cumulative_gpa"], set(ops.base.family_index.families))
    assert scores[nid(NEW, "article_10", "clause_1")] > 0
    assert scores[nid(OLD, "article_10", "clause_1")] > 0
    assert ops.graph_scores([], set(ops.base.family_index.families)) == {}


def narrow_text(ops: BookIndexOperators, monkeypatch: pytest.MonkeyPatch) -> None:
    """The fixture has fewer than 40 families, so dense top-40 would admit all of them."""
    real = ops.base.text_scores

    def text_scores(query: str, allowed: set[str], **_: object) -> TextScores:
        scores = real(query, allowed)
        return TextScores(scores.dense_all, scores.lexical_rank[:1], scores.lexical_rank[:1],
                          {k: v for k, v in scores.text_norm.items()
                           if k in scores.lexical_rank[:1]})

    monkeypatch.setattr(ops.base, "text_scores", text_scores)


def test_rank_query_records_the_origin_of_each_family_and_ablations(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    ops = operators()
    narrow_text(ops, monkeypatch)
    allowed = set(ops.base.family_index.families)
    ranked = ops.rank_query("học phần bị điểm F thì sao", ["grade_f"], [], allowed, limit=24)
    origins = {s["familyId"]: s["origin"] for s in ranked["scores"]}
    assert origins[nid(NEW, "article_11", "clause_1")] == Origin.TEXT.value
    # The Article lead-in has no query word: it enters through Select_by_Entity.
    assert origins[nid(NEW, "article_11")] == Origin.ENTITY_SELECT.value
    no_selector_ops = operators(BookIndexAblation.NO_SELECTOR)
    narrow_text(no_selector_ops, monkeypatch)
    no_selector = no_selector_ops.rank_query(
        "học phần bị điểm F thì sao", ["grade_f"], [], allowed, limit=24)
    assert Origin.ENTITY_SELECT.value not in {s["origin"] for s in no_selector["scores"]}
    no_graph = operators(BookIndexAblation.NO_GRAPH).rank_query(
        "học phần bị điểm F thì sao", ["grade_f"], [], allowed, limit=24)
    assert {s["graph"] for s in no_graph["scores"]} == {0.0}
    no_text = operators(BookIndexAblation.NO_TEXT).rank_query(
        "học phần bị điểm F thì sao", ["grade_f"], [], allowed, limit=24)
    assert {s["text"] for s in no_text["scores"]} == {0.0}


def test_filter_range_puts_the_selected_section_first_in_reading_order() -> None:
    ops = operators()
    allowed = set(ops.base.family_index.families)
    ranked = ops.rank_query("Chương học tập gồm những điều nào", [], [nid(NEW, "chapter_ii")],
                            allowed, limit=24, filter_range=True)
    assert ranked["familyIds"][:3] == [nid(NEW, "article_11"), nid(NEW, "article_11", "clause_1"),
                                       nid(NEW, "article_12")]


def test_retrieve_packs_through_the_shared_selector_with_bookindex_diagnostics() -> None:
    ops = operators()
    plan = {"category": "MULTI_HOP", "subqueries": ["điều kiện học lại điểm F"],
            "entities": ["điểm trung bình chung tích lũy"], "sections": []}
    result = ops.retrieve("Theo Quy chế 2022, GPA tích lũy thấp thì xét tốt nghiệp thế nào?",
                          plan, context_bytes=10_000)
    assert result["config"]["strategy"] == "bookindex_v3"
    assert result["config"]["ruleGraph"] == "lrg-test"
    diagnostics = result["bookIndex"]
    assert diagnostics["ablation"] == "FULL"
    assert "cumulative_gpa" in next(iter(diagnostics["linkedConcepts"].values()))
    selected = result["selectionTrace"]["selectedFamilies"]
    assert set(diagnostics["familyOrigins"]) == set(selected)
    # The question names 2022, so the shared selector keeps only that regulation.
    assert selected and all(NEW in family for family in selected)
    with pytest.raises(ValueError, match="Tree nodes"):
        ops.retrieve("x", {**plan, "sections": ["node:unknown"]})


def test_text_first_pool_keeps_the_text_head_and_appends_graph_only_families(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    index = build_index()
    ops = BookIndexOperators(build_base(index.tree), index, build_linker(index),
                             fusion=BookIndexFusion.TEXT_FIRST_POOL)
    narrow_text(ops, monkeypatch)
    allowed = set(ops.base.family_index.families)
    ranked = ops.rank_query("học phần bị điểm F thì sao", ["grade_f"], [], allowed, limit=24)
    origins = [s["origin"] for s in ranked["scores"]]
    # The single text hit leads; structural families only follow it.
    assert origins[0] == Origin.TEXT.value
    assert set(origins[1:]) <= {Origin.ENTITY_SELECT.value, Origin.GRAPH_PPR.value}
    assert len(ranked["familyIds"]) <= 24  # no graph-pool profile: no doubled ranking
