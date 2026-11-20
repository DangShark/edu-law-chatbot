"""T163F GRAPH_NATIVE_V1: text-free anchors from Graph + Tree + Link (ADR-0115)."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

import numpy as np
import pytest
from bookindex_fixture import NEW, OLD, build_base, build_index, build_linker, nid
from edu_law_rag.retrieval.hierarchical_rag import graph_anchors as ga

AXES = {"học lại": 0, "tích lũy": 1, "điểm F": 2}


def embed(texts: Sequence[str]) -> list[list[float]]:
    """One axis per concept word; a concept's own names weigh 1, its neighbours' labels 0.3."""
    rows = []
    for text in texts:
        names, _, related = text.partition(". Liên quan: ")
        row = [0.0, 0.0, 0.0, 0.1]
        for word, axis in AXES.items():
            row[axis] = 1.0 if word in names else 0.3 if word in related else 0.0
        rows.append(row)
    return rows


def concept_index(query_axis: dict[str, int] | None = None) -> ga.ConceptIndex:
    index = build_index()

    def query_vector(query: str) -> Any:
        vector = np.zeros(4)
        vector[(query_axis or {}).get(query, 3)] = 1.0
        return vector

    return ga.ConceptIndex(index, build_linker(index), embed, query_vector)


def test_dense_concept_neighbours_link_a_paraphrase_the_exact_linker_misses() -> None:
    concepts = concept_index({"phải thi lại môn trượt": 0})
    assert concepts.linker.link("phải thi lại môn trượt") == ()
    assert list(concepts.link("phải thi lại môn trượt")) == ["retake"]


def test_exact_and_dense_agreement_ranks_first_and_representations_are_graph_only() -> None:
    concepts = concept_index({"học lại học phần bị điểm F": 0})
    weights = concepts.link("học lại học phần bị điểm F")
    assert list(weights)[0] == "retake"  # exact rank 1 and dense rank 1
    assert set(weights) >= {"retake", "grade_f"}
    # retake and grade_f share a rule: each names the other, nothing from the provision text.
    assert concepts.texts["retake"] == "học lại. Liên quan: điểm F"
    assert "Sinh viên" not in " ".join(concepts.texts.values())


def test_specificity_falls_with_the_articles_holding_a_concept() -> None:
    concepts = concept_index()
    assert concepts.articles["retake"] == 2 and concepts.articles["score"] == 0
    assert concepts.specificity["score"] > concepts.specificity["retake"] > 0
    assert concepts.specific("retake")
    assert not concepts.specific("score")  # no rule holds it, so it cannot anchor


def operators() -> tuple[ga.GraphAnchorOperators, Any]:
    concepts = concept_index({"học lại": 0})
    base = build_base(concepts.index.tree)

    def no_text(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError("GRAPH_NATIVE_V1 must not score the regulation text")

    base.text_scores = no_text  # type: ignore[method-assign]
    return ga.GraphAnchorOperators(base, concepts.index, concepts.linker, concepts), base


def test_families_are_ranked_by_the_concepts_their_own_rules_hold() -> None:
    ops, base = operators()
    allowed = set(base.family_index.families)
    ops.link_concepts("học lại", ())
    ranked = ops.rank_query("học lại", ["retake"], [], allowed, limit=8)
    assert set(ranked["familyIds"][:2]) == {nid(NEW, "article_11", "clause_1"),
                                            nid(OLD, "article_11", "clause_1")}
    assert all(score["text"] is None for score in ranked["scores"])


def test_retrieve_reports_anchor_strength_and_strategy() -> None:
    ops, _ = operators()
    plan = {"category": "SINGLE_HOP", "intent": "LOOKUP", "subqueries": ["học lại"],
            "entities": [], "sections": []}
    result = ops.retrieve("Học lại học phần thế nào?", plan, document_ids=(NEW,))
    anchor = result["bookIndex"]["anchor"]
    assert "retake" in anchor["specificConcepts"] and anchor["weak"] is False
    assert result["config"]["strategy"] == "graph_native_v1"
    weak = ops.retrieve("Thời tiết hôm nay?", {**plan, "subqueries": ["thời tiết"]},
                        document_ids=(NEW,))
    assert weak["bookIndex"]["anchor"]["weak"] is True


def test_articles_qwen_chose_from_the_toc_anchor_the_query_and_join_the_ranking() -> None:
    ops, _ = operators()
    article = nid(NEW, "article_12")
    plan = {"category": "SINGLE_HOP", "intent": "LOOKUP", "subqueries": ["thời tiết"],
            "entities": [], "sections": [], "articles": [article], "article_selection": "CHOSEN"}
    result = ops.retrieve("Thời tiết hôm nay?", plan, document_ids=(NEW,))
    anchor = result["bookIndex"]["anchor"]
    assert anchor["weak"] is False and anchor["articles"] == [article]
    assert any(f.startswith(article) for f in result["rankedFamilyIds"])
    ignored = ops.retrieve("Thời tiết hôm nay?", {**plan, "article_selection": "FALLBACK"},
                           document_ids=(NEW,))
    assert ignored["bookIndex"]["anchor"]["weak"] is True


def test_a_generic_concept_alone_is_a_weak_anchor(monkeypatch: pytest.MonkeyPatch) -> None:
    ops, _ = operators()
    monkeypatch.setattr(ga, "GENERIC_ARTICLES", 1)
    plan = {"category": "SINGLE_HOP", "intent": "LOOKUP", "subqueries": ["học lại"],
            "entities": [], "sections": []}
    assert ops.retrieve("Học lại?", plan, document_ids=(NEW,))["bookIndex"]["anchor"]["weak"]
    with_section = {**plan, "sections": [nid(NEW, "chapter_ii")]}
    assert not ops.retrieve("Học lại?", with_section,
                            document_ids=(NEW,))["bookIndex"]["anchor"]["weak"]


def test_siblings_join_multi_word_names_that_contain_one_another() -> None:
    assert ga._contains(["bảo", "lưu", "kết", "quả", "học", "tập"], ["bảo", "lưu"])
    assert not ga._contains(["bảo", "lưu", "kết", "quả", "học", "tập"], ["kết", "học"])
    concepts = concept_index()
    assert {"grade_f", "cumulative_gpa"} <= set(concepts.siblings["score"])


def test_a_one_syllable_exact_match_needs_dense_support() -> None:
    concepts = concept_index({"điểm của em": 1})  # dense says cumulative GPA, not "điểm"
    assert "score" not in concepts.link("điểm của em")
    agreeing = concept_index()  # default axis: the "điểm" concept is the dense neighbour
    assert "score" in agreeing.link("điểm của em")


def test_a_long_question_is_only_matched_exactly() -> None:
    long_question = "thi lại " + "từ " * 20
    concepts = concept_index({long_question: 0})
    assert concepts.link(long_question) == {}



def test_released_aliases_join_exact_linking_and_the_representation() -> None:
    index = build_index()
    concepts = ga.ConceptIndex(index, build_linker(index), embed, lambda q: np.eye(4)[3],
                               aliases={"retake": ("thi lại môn",)})
    assert "retake" in concepts.link("Em phải thi lại môn này không?")
    assert concepts.texts["retake"].startswith("học lại; thi lại môn")
    plain = concept_index()
    assert "retake" not in plain.link("Em phải thi lại môn này không?")


def test_concept_cards_add_a_definition_to_the_graph_representation() -> None:
    index = build_index()
    concepts = ga.ConceptIndex(index, build_linker(index), embed, lambda q: np.eye(4)[3],
                               definitions={"retake": "Học lại học phần chưa đạt."})
    assert concepts.texts["retake"] == "học lại. Học lại học phần chưa đạt. Liên quan: điểm F"
    assert concept_index().texts["retake"] == "học lại. Liên quan: điểm F"


def test_candidate_only_aliases_stay_out_of_the_deterministic_link() -> None:
    from edu_law_rag.providers.workflow import FakeJsonChatProvider
    from edu_law_rag.retrieval.hierarchical_rag.concept_selection import ConceptSelector

    index = build_index()
    concepts = ga.ConceptIndex(index, build_linker(index), embed, lambda q: np.eye(4)[3],
                               aliases={"retake": ("thi lại môn",)}, alias_link=False)
    question = "Em phải thi lại môn này không?"
    assert "retake" not in concepts.link(question)
    assert concepts.texts["retake"].startswith("học lại; thi lại môn")
    selector = ConceptSelector(FakeJsonChatProvider(model="q", responses=()), concepts)
    assert "retake" in selector.candidates(question, {"subqueries": [], "entities": []})


def test_an_unannotated_provision_inherits_from_its_relevant_article() -> None:
    ops, base = operators()
    allowed = set(base.family_index.families)
    scores = ops.family_scores({"cumulative_gpa": 1.0}, allowed)
    annotated, bare = nid(NEW, "article_10", "clause_1"), nid(NEW, "article_10", "clause_2")
    assert bare in ops._unannotated and annotated not in ops._unannotated
    assert scores[bare] == pytest.approx(ga.INHERIT_SHARE * scores[annotated])
    assert nid(NEW, "article_11", "clause_1") not in scores  # another Article lends nothing



def test_chosen_articles_and_sections_get_seats_in_a_full_pool() -> None:
    ops, base = operators()
    allowed = set(base.family_index.families)
    ops.anchored = True
    chosen = nid(OLD, "article_12")
    ops._articles = [chosen]
    ranking = [f"x{i}" for i in range(6)]
    seated = ops._seat_anchors(ranking, [], allowed, limit=2, cap=6)
    # The head keeps its concept order; the chosen Article replaces the last unanchored family.
    assert seated[:2] == ["x0", "x1"] and seated[2] == chosen and len(seated) == 6
    assert "x5" not in seated
    section = nid(NEW, "article_12")
    assert section in ops._seat_anchors(ranking, [section], allowed, limit=2, cap=6)
    ops._articles = []
    assert ops._seat_anchors(ranking, [], allowed, limit=2, cap=6) == ranking


def test_a_seated_article_without_concept_score_is_ranked_with_an_origin() -> None:
    ops, base = operators()
    allowed = set(base.family_index.families)
    ops.anchored = True
    ops._heading_articles = [nid(NEW, "article_12")]  # no concept holds this Article
    ops.link_concepts("học lại", ())
    ranked = ops.rank_query("học lại", ["retake"], [], allowed, limit=8)
    seated = next(s for s in ranked["scores"] if s["familyId"] == nid(NEW, "article_12"))
    assert seated["origin"] == "SECTION_SELECT" and seated["anchor"] == 0.0


# T164 P2 (ADR-0116): DEFINES — the provision defining a linked concept gets a seat.


def test_defines_reads_the_about_of_definition_and_computation_rules() -> None:
    from bookindex_fixture import build_graph, build_tree
    from edu_law_rag.retrieval.hierarchical_rag.bookindex import BookIndex
    from edu_law_rag.retrieval.rule_graph.contracts import RuleType
    from edu_law_rag.retrieval.rule_graph.release import RuleGraph

    graph = build_graph()
    defining = nid(NEW, "article_10", "clause_1")
    rules = {node: tuple(r.model_copy(update={"rule_type": RuleType.DEFINITION})
                         if node == defining else r for r in cards)
             for node, cards in graph.rules_by_node.items()}
    index = BookIndex(build_tree(), RuleGraph(graph.release_id, graph.vocabulary, rules,
                                              graph.references_by_node,
                                              graph.alignments_by_node))
    # Only the rule's own ``about`` is defined; its subject (the student) is not.
    assert ga.defines(index) == {"cumulative_gpa": (defining,)}


def test_defining_families_take_seats_and_a_low_ranked_one_moves_up() -> None:
    ops, base = operators()
    allowed = set(base.family_index.families)
    ops.anchored = True
    defining = nid(NEW, "article_10", "clause_1")
    ops.definitions = {"retake": (defining,)}
    assert ops.defining_families({"retake": 1.0, "score": 0.5}, allowed) == [defining]
    assert ops.defining_families({"score": 1.0}, allowed) == []  # no definition: no seat
    ranking = [f"x{i}" for i in range(5)] + [defining]
    seated = ops._seat_anchors(ranking, [], allowed, limit=2, cap=6, defining=[defining])
    assert seated[:3] == ["x0", "x1", defining] and len(seated) == 6
    ranked_high = [defining, *ranking[:-1]]
    assert ops._seat_anchors(ranked_high, [], allowed, limit=2, cap=6,
                             defining=[defining]) == ranked_high


def test_a_defining_family_ranks_right_after_the_first_families() -> None:
    ops, base = operators()
    allowed = set(base.family_index.families)
    ops.anchored = True
    defining = nid(NEW, "article_11", "clause_1")
    ops.definitions = {"retake": (defining,)}
    ops.link_concepts("học lại", ())
    ranked = ops.rank_query("học lại", ["retake"], [], allowed, limit=8)["familyIds"]
    assert ranked.index(defining) <= ga.DEFINES_AT



def test_an_alias_flagged_as_another_notion_leaves_every_use_of_the_concept_names() -> None:
    # T164-R A2: the equivalence review removed "Môn học điều kiện" from "Môn học tiên quyết",
    # yet the dense representation, the candidate linker and Qwen's offer still read it.
    index = build_index()
    kept = ga.ConceptIndex(index, build_linker(index), embed, lambda q: np.zeros(4),
                           {"cumulative_gpa": ("điểm tích lũy",)})
    assert "GPA tích lũy" in kept.texts["cumulative_gpa"]
    removed = ga.ConceptIndex(index, build_linker(index), embed, lambda q: np.zeros(4),
                              {"cumulative_gpa": ("điểm tích lũy", "GPA tích lũy")},
                              alias_removals={"cumulative_gpa": ("GPA tích lũy",)})
    assert "GPA tích lũy" not in removed.texts["cumulative_gpa"]
    assert removed.names["cumulative_gpa"] == ()
    assert removed.aliases["cumulative_gpa"] == ("điểm tích lũy",)
    assert not [link for link in removed.candidate_linker.link("GPA tích lũy", ())
                if link.concept_id == "cumulative_gpa"]
