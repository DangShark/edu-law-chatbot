"""T163C GRAPH_V3_WALK: the Hierarchical branch walks typed Graph v3 edges (ADR-0114 C)."""

from __future__ import annotations

from edu_law_rag.retrieval.hierarchical_rag import graph_walk as gw
from edu_law_rag.retrieval.rule_graph.graph_v3 import (
    EdgeMethod,
    EdgeRelation,
    GraphEdge,
    GraphIndex,
    edge_id,
)
from test_hierarchical_rag_structure import NEW, OLD, Sources, build_tree, ev, nid

R = EdgeRelation
TREE = build_tree()


def a(doc: str, *parts: str) -> str:
    return nid(doc, *parts)


def edge(relation: EdgeRelation, source: str, target: str) -> GraphEdge:
    return GraphEdge(edge_id=edge_id(relation, source, target), relation=relation, source=source,
                     target=target, method=EdgeMethod.DETERMINISTIC, quote="q")


def context(*edges: GraphEdge) -> gw.WalkContext:
    return gw.WalkContext(GraphIndex(TREE, edges), Sources(TREE))


C1, C2 = a(OLD, "article_41", "clause_1"), a(OLD, "article_41", "clause_2")
A41, A42, A43, A44 = (a(OLD, f"article_{n}") for n in (41, 42, 43, 44))
A43C1 = a(OLD, "article_43", "clause_1")


def ids(evidence: tuple[object, ...]) -> list[str]:
    return [item.node_id for item in evidence]  # type: ignore[attr-defined]


def test_lookup_follows_one_reference_edge_and_ignores_chain_edges() -> None:
    walked, origins = gw.walk("q", {"intent": "LOOKUP"}, (ev(C1),),
                              context(edge(R.REFERS_TO, C1, A43C1), edge(R.LEADS_TO, C1, A42)))
    assert ids(walked) == [C1, A43C1]
    assert origins == {A43C1: "GRAPH_V3:REFERS_TO:1"}


def test_apply_walks_two_edges_and_a_multi_hop_lookup_walks_as_apply() -> None:
    graph = context(edge(R.LEADS_TO, C1, A42), edge(R.REQUIRES, A42, A44))
    for plan in ({"intent": "APPLY"}, {"intent": "LOOKUP", "category": "MULTI_HOP"}):
        walked, origins = gw.walk("q", plan, (ev(C1),), graph)
        assert ids(walked) == [C1, A42, A44]
        assert origins == {A42: "GRAPH_V3:LEADS_TO:1", A44: "GRAPH_V3:REQUIRES:2"}


def test_paths_pass_through_selected_units_without_repeating_them() -> None:
    evidence = (ev(C1), *(ev(a(NEW, f"article_4{n}")) for n in (1, 2, 3, 4)), ev(A42))
    walked, origins = gw.walk("q", {"intent": "APPLY"}, evidence,
                              context(edge(R.LEADS_TO, C1, A42), edge(R.REQUIRES, A42, A44)))
    assert ids(walked).count(A42) == 1
    assert origins == {A44: "GRAPH_V3:REQUIRES:2"}
    assert ids(walked)[5] == A44  # walked units follow the first window


def test_edges_on_an_ancestor_article_are_reachable_from_a_clause() -> None:
    walked, origins = gw.walk("q", {"intent": "FOLLOW_REFERENCE"}, (ev(C2),),
                              context(edge(R.REFERS_TO, A41, A43)))
    assert origins == {A43: "GRAPH_V3:REFERS_TO:1"}


def test_relation_priority_and_limit_are_fixed() -> None:
    targets = [a(OLD, "article_41", "clause_3"), A42, A43, A43C1, A44]
    edges = [edge(R.REFERS_TO, C1, t) for t in targets] + [edge(R.PARAMETER_OF, A44, C1)]
    reached = gw.follow_edges((ev(C1),), GraphIndex(TREE, edges), gw.CHAIN, 2, limit=3)
    assert reached[0] == (A44, "GRAPH_V3:PARAMETER_OF:1")
    assert len(reached) == 3
    assert reached == gw.follow_edges((ev(C1),), GraphIndex(TREE, list(reversed(edges))),
                                      gw.CHAIN, 2, limit=3)


def test_walked_units_stay_inside_the_asked_regulations() -> None:
    walked, origins = gw.walk("q", {"intent": "LOOKUP"}, (ev(C1),),
                              context(edge(R.REFERS_TO, C1, A43C1)), (NEW,))
    assert ids(walked) == [C1] and origins == {}


def test_versions_only_for_compare_intent_or_two_named_regulations() -> None:
    graph = context(edge(R.CORRESPONDS_TO, A41, a(NEW, "article_41")))
    walked, origins = gw.walk("q", {"intent": "COMPARE_VERSIONS"}, (ev(C1),), graph)
    assert origins == {a(NEW, "article_41"): "GRAPH_V3:CORRESPONDS_TO:1"}
    _, origins = gw.walk("q", {"intent": "LOOKUP"}, (ev(C1),), graph)
    assert origins == {}
    _, origins = gw.walk("Quy chế 2014 và quy chế 2022 khác gì?", {"intent": "LOOKUP"},
                         (ev(C1),), graph)
    assert origins == {a(NEW, "article_41"): "GRAPH_V3:CORRESPONDS_TO:1"}


def test_structure_intent_expands_the_chosen_chapter_first() -> None:
    walked, origins = gw.walk("q", {"intent": "STRUCTURE", "sections": [a(OLD, "chapter_viii")]},
                              (ev(C1),), context())
    assert ids(walked)[:2] == [A43, A44]
    assert origins == {A43: "SECTION_EXPAND", A44: "SECTION_EXPAND"}


# T163F GRAPH_NATIVE_V1 (ADR-0115): directed walk, hub limit, version closure.


def test_directed_walk_follows_what_the_provision_needs_only() -> None:
    # C1 requires A42; A43C1 requires C1 (a user of C1, not a need); A44 parameterises C1.
    edges = [edge(R.REQUIRES, C1, A42), edge(R.REQUIRES, A43C1, C1),
             edge(R.PARAMETER_OF, A44, C1)]
    graph = GraphIndex(TREE, edges)
    both = {n for n, _ in gw.follow_edges((ev(C1),), graph, gw.CHAIN, 1)}
    needs = {n for n, _ in gw.follow_edges((ev(C1),), graph, gw.CHAIN, 1, directed=True)}
    assert both == {A42, A43C1, A44}
    assert needs == {A42, A44}


def test_a_hub_is_not_expanded() -> None:
    targets = [a(OLD, "article_41", "clause_3"), A42, A43, A43C1, A44]
    graph = GraphIndex(TREE, [edge(R.REFERS_TO, C1, t) for t in targets])
    assert gw.follow_edges((ev(C1),), graph, gw.REFERENCES, 1, directed=True, hub_limit=4) == []
    assert len(gw.follow_edges((ev(C1),), graph, gw.REFERENCES, 1, directed=True,
                               hub_limit=5)) == 5


def test_version_closure_reaches_anchors_beyond_the_first_window() -> None:
    late = a(OLD, "article_43", "clause_1")
    evidence = (ev(C1), *(ev(a(OLD, f"article_4{n}")) for n in (2, 4)), ev(C2),
                ev(a(OLD, "article_41", "clause_3")), ev(late))
    graph = GraphIndex(TREE, [edge(R.CORRESPONDS_TO, late, a(NEW, "article_43", "clause_1"))])
    narrow = gw.WalkContext(graph, Sources(TREE))
    closed = gw.WalkContext(graph, Sources(TREE), version_window=len(evidence), version_limit=9)
    _, before = gw.walk("q", {"intent": "COMPARE_VERSIONS"}, evidence, narrow)
    _, after = gw.walk("q", {"intent": "COMPARE_VERSIONS"}, evidence, closed)
    assert before == {}
    assert after == {a(NEW, "article_43", "clause_1"): "GRAPH_V3:CORRESPONDS_TO:1"}


def test_support_tail_puts_walked_units_after_every_retrieved_unit() -> None:
    evidence = (ev(C1), *(ev(a(NEW, f"article_4{n}")) for n in (1, 2, 3, 4)), ev(A42))
    graph = GraphIndex(TREE, [edge(R.LEADS_TO, C1, A44)])
    walked, _ = gw.walk("q", {"intent": "APPLY"}, evidence, gw.WalkContext(graph, Sources(TREE)))
    assert ids(walked)[5] == A44
    tail = gw.WalkContext(graph, Sources(TREE), support_tail=True)
    walked, origins = gw.walk("q", {"intent": "APPLY"}, evidence, tail)
    assert ids(walked)[-1] == A44 and ids(walked)[:6] == ids(evidence)
    assert origins == {A44: "GRAPH_V3:LEADS_TO:1"}


# T164 P3 (ADR-0116): references both ways, walk from every chosen Article.


def test_reverse_references_reach_the_provision_that_cites_the_anchor() -> None:
    # bench-224 shape: 41.11 "chuyển trường nếu đáp ứng khoản 1 Điều 34"; the anchor is 34.1.
    graph = GraphIndex(TREE, [edge(R.REFERS_TO, C1, A43C1)])
    forward = gw.follow_edges((ev(A43C1),), graph, gw.REFERENCES, 1, directed=True)
    both = gw.follow_edges((ev(A43C1),), graph, gw.REFERENCES, 1, directed=True,
                           reverse_references=True)
    assert forward == []
    assert both == [(C1, "GRAPH_V3:REFERS_TO:1")]


def test_reverse_references_do_not_reverse_other_relations() -> None:
    graph = GraphIndex(TREE, [edge(R.REQUIRES, C1, A43C1)])
    assert gw.follow_edges((ev(A43C1),), graph, gw.CHAIN, 1, directed=True,
                           reverse_references=True) == []


def test_anchors_walk_from_chosen_articles_beyond_the_first_window() -> None:
    late = a(OLD, "article_43", "clause_1")
    evidence = (ev(C1), *(ev(a(NEW, f"article_4{n}")) for n in (1, 2, 3, 4)), ev(late))
    graph = GraphIndex(TREE, [edge(R.EXCEPTION_TO, A44, late)])
    plan = {"intent": "APPLY", "articles": [A43], "article_selection": "CHOSEN"}
    window = gw.WalkContext(graph, Sources(TREE), directed=True)
    anchors = gw.WalkContext(graph, Sources(TREE), directed=True, from_anchors=True)
    assert gw.walk("q", plan, evidence, window)[1] == {}
    assert gw.walk("q", plan, evidence, anchors)[1] == {A44: "GRAPH_V3:EXCEPTION_TO:1"}
    unchosen = {**plan, "article_selection": "FALLBACK"}
    assert gw.walk("q", unchosen, evidence, anchors)[1] == {}


def test_anchors_walk_chosen_articles_before_the_first_window() -> None:
    late = a(OLD, "article_43", "clause_1")
    evidence = (ev(C1), *(ev(a(NEW, f"article_4{n}")) for n in (1, 2, 3, 4)), ev(late))
    plan = {"articles": [A43], "article_selection": "CHOSEN"}
    start = gw.anchor_units(plan, evidence, TREE)
    assert ids(start) == [late, *ids(evidence[:gw.WINDOW])]


def test_the_unit_a_walk_left_from_moves_up_with_what_it_reached() -> None:
    late = a(OLD, "article_43", "clause_1")
    evidence = (ev(C1), *(ev(a(NEW, f"article_4{n}")) for n in (1, 2, 3, 4)), ev(A42),
                ev(late))
    graph = GraphIndex(TREE, [edge(R.REFERS_TO, A44, late)])
    plan = {"intent": "LOOKUP", "articles": [A43], "article_selection": "CHOSEN"}
    context = gw.WalkContext(graph, Sources(TREE), directed=True, from_anchors=True,
                             reverse_references=True)
    walked, origins = gw.walk("q", plan, evidence, context)
    assert origins == {A44: "GRAPH_V3:REFERS_TO:1"}
    assert ids(walked)[:7] == [*ids(evidence[:5]), A44, late]
    left: dict[str, str] = {}
    gw.follow_edges(evidence, graph, gw.REFERENCES, 1, directed=True, start=(ev(late),),
                    reverse_references=True, sources=left)
    assert left == {A44: late}


def test_a_long_walked_article_is_shown_by_its_heading_and_lead() -> None:
    long = ev(A41).model_copy(update={"text": "x" * (gw.MAX_ARTICLE_BYTES + 1),
                                      "covered_node_ids": (A41, C1, C2)})
    compact = gw.compact_article(long, TREE)
    assert compact.text == TREE.text(A41) and compact.covered_node_ids == (A41,)
    assert gw.compact_article(ev(A41), TREE) == ev(A41)  # short: kept whole
    assert gw.compact_article(ev(C1), TREE) == ev(C1)  # a Clause is never cut


def test_compact_v2_shows_every_walked_article_with_clauses_by_heading_and_lead() -> None:
    whole = ev(A41).model_copy(update={"covered_node_ids": (A41, C1, C2)})
    compact = gw.compact_article(whole, TREE, min_bytes=0)
    assert compact.text == TREE.text(A41) and compact.covered_node_ids == (A41,)
    assert gw.compact_article(ev(C1), TREE, min_bytes=0) == ev(C1)


def test_a_child_the_starting_unit_does_not_show_is_reached_by_its_edge() -> None:
    # T164-R A1 (2014 Đ26.2.b): a Clause unit shows its lead only; its Points are anchors of the
    # walk, so the REQUIRES edge to a Point was skipped and the Point never entered the pack.
    lead = ev(A41)  # covers the Article lead, not its Clauses
    walked, origins = gw.walk("q", {"intent": "APPLY"}, (lead,),
                              context(edge(R.REQUIRES, A41, C2)))
    assert ids(walked) == [A41, C2]
    assert origins == {C2: "GRAPH_V3:REQUIRES:1"}


def test_a_shown_child_or_the_starting_units_own_article_is_not_added_again() -> None:
    shown = gw.walk("q", {"intent": "APPLY"}, (ev(A41), ev(C2)),
                    context(edge(R.REQUIRES, A41, C2)))
    assert ids(shown[0]) == [A41, C2] and shown[1] == {}
    parent = gw.walk("q", {"intent": "APPLY"}, (ev(C1),), context(edge(R.REFERS_TO, C2, A41)))
    assert A41 not in ids(parent[0])  # the Article of the starting Clause stays out


class LeadOnly(Sources):
    """Every unit shows its own text only (a Clause without its Points)."""

    def resolve(self, node_id):  # type: ignore[no-untyped-def]
        meta = super().resolve(node_id)
        return meta.model_copy(update={"covered_node_ids": (node_id,)})


def test_a_child_of_a_walked_lead_only_unit_is_reached_by_its_edge() -> None:
    # T164-R A1 (bench-231): 2014 Đ26.2 was itself reached by REFERS_TO and showed its lead only;
    # its Points became anchors, so REQUIRES Đ26.2 -> Đ26.2.b was skipped as "already walked".
    edges = (edge(R.REFERS_TO, C1, A43), edge(R.REQUIRES, A43, A43C1))
    lead_only = gw.WalkContext(GraphIndex(TREE, edges), LeadOnly(TREE))
    walked, origins = gw.walk("q", {"intent": "APPLY"}, (ev(C1),), lead_only)
    assert ids(walked) == [C1, A43, A43C1]
    assert origins == {A43: "GRAPH_V3:REFERS_TO:1", A43C1: "GRAPH_V3:REQUIRES:2"}
    covering = gw.walk("q", {"intent": "APPLY"}, (ev(C1),), context(*edges))
    assert ids(covering[0]) == [C1, A43]  # the walked Article's text already holds the Clause


# F46.2 (18/11, taxonomy A5): the ANCHOR may sit on either end of LEADS_TO / PARAMETER_OF.


def test_reverse_chain_reaches_the_status_that_triggers_the_anchor() -> None:
    # dev test-137 shape: A42 (reprimand) LEADS_TO C1 (transfer); the question reaches C1.
    graph = GraphIndex(TREE, [edge(R.LEADS_TO, A42, C1)])
    assert gw.follow_edges((ev(C1),), graph, gw.CHAIN, 1, directed=True) == []
    assert gw.follow_edges((ev(C1),), graph, gw.CHAIN, 1, directed=True,
                           reverse_chain=True) == [(A42, "GRAPH_V3:LEADS_TO:1")]


def test_reverse_chain_reaches_the_formula_a_parameter_feeds() -> None:
    # dev test-154 shape: C1 (50% deduction) PARAMETER_OF A44 (grade formula); anchor C1.
    graph = GraphIndex(TREE, [edge(R.PARAMETER_OF, C1, A44)])
    assert gw.follow_edges((ev(C1),), graph, gw.CHAIN, 1, directed=True) == []
    assert gw.follow_edges((ev(C1),), graph, gw.CHAIN, 1, directed=True,
                           reverse_chain=True) == [(A44, "GRAPH_V3:PARAMETER_OF:1")]


def test_reverse_chain_keeps_requires_and_exceptions_directed() -> None:
    graph = GraphIndex(TREE, [edge(R.REQUIRES, A42, C1), edge(R.EXCEPTION_TO, C1, A44)])
    assert gw.follow_edges((ev(C1),), graph, gw.CHAIN, 1, directed=True,
                           reverse_chain=True) == []


def test_forward_options_come_before_backward_ones_under_the_limit() -> None:
    forward = [edge(R.REFERS_TO, C1, t) for t in (A43, A43C1)]
    graph = GraphIndex(TREE, [*forward, edge(R.LEADS_TO, A42, C1)])
    reached = gw.follow_edges((ev(C1),), graph, gw.CHAIN, 1, directed=True, limit=2,
                              reverse_chain=True)
    assert reached == [(A43, "GRAPH_V3:REFERS_TO:1"), (A43C1, "GRAPH_V3:REFERS_TO:1")]


def test_a_backward_hub_is_skipped_but_forward_needs_stay() -> None:
    # A parameter used by many rules (the training-year table) is not a route backwards.
    users = [a(OLD, "article_41", "clause_3"), A42, A43, A43C1, A44]
    graph = GraphIndex(TREE, [*(edge(R.PARAMETER_OF, C1, u) for u in users),
                              edge(R.REQUIRES, C1, C2)])
    reached = gw.follow_edges((ev(C1),), graph, gw.CHAIN, 1, directed=True, hub_limit=4,
                              reverse_chain=True)
    assert reached == [(C2, "GRAPH_V3:REQUIRES:1")]


def test_walk_context_reverse_chain_is_off_by_default() -> None:
    graph = GraphIndex(TREE, [edge(R.LEADS_TO, A42, C1)])
    off = gw.WalkContext(graph, Sources(TREE), directed=True, hub_limit=gw.HUB_LIMIT)
    on = gw.WalkContext(graph, Sources(TREE), directed=True, hub_limit=gw.HUB_LIMIT,
                        reverse_chain=True)
    assert gw.walk("q", {"intent": "APPLY"}, (ev(C1),), off)[1] == {}
    assert gw.walk("q", {"intent": "APPLY"}, (ev(C1),), on)[1] == {A42: "GRAPH_V3:LEADS_TO:1"}
    # LOOKUP walks references only, so the reversed chain stays out of it.
    assert gw.walk("q", {"intent": "LOOKUP"}, (ev(C1),), on)[1] == {}
