"""GRAPH_V3_WALK: the Hierarchical branch walks Tree + Graph v3 + Link (ADR-0114 C, T163C).

The anchors are the first window of the BookIndex selection (text, GT-Link and Tree
sections). From them the branch follows typed Graph v3 edges chosen by the planner intent:

- LOOKUP: ``REFERS_TO``/``EXCEPTION_TO``, one edge;
- FOLLOW_REFERENCE: ``REFERS_TO``/``EXCEPTION_TO``, up to two edges;
- APPLY, or a MULTI_HOP plan: ``LEADS_TO``/``REQUIRES``/``PARAMETER_OF`` before references,
  up to two edges;
- COMPARE_VERSIONS, or two regulations named in the question: ``CORRESPONDS_TO``
  counterparts; a missing regulation takes the last window slot (T153B), the others
  follow the window;
- STRUCTURE/ENUMERATE or GLOBAL_AGGREGATION: the Chapter chosen by Select_by_Section leads,
  then one unit per Article in the first window.

An edge attaches to a provision's subtree and legal ancestors (the Link), as in the G-graph
measurement. A path may pass through a unit that is already selected; walked units follow
the first window and never displace a retrieved unit. Each added unit records the operator
that added it (``GRAPH_V3:<relation>:<hop>`` or ``SECTION_EXPAND``). Nothing here calls an
LLM or reads evaluation labels.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from edu_law_rag.retrieval.contracts import Evidence
from edu_law_rag.retrieval.hierarchical_rag.relations import SCAN_INTENTS, mark_added
from edu_law_rag.retrieval.hierarchical_rag.structure import (
    MAX_ARTICLE_BYTES,
    WINDOW,
    Sources,
    StructureContext,
    asked_documents,
    covered_nodes,
    diversify_articles,
    expand_chapter,
    fill_versions,
    insert_units,
)
from edu_law_rag.retrieval.rule_graph.contracts import DOCUMENT_ORDER
from edu_law_rag.retrieval.rule_graph.graph_v3 import EdgeRelation, GraphIndex
from edu_law_rag.retrieval.rule_graph.tree import TreeIndex

WALK_LIMIT = 6
REFERENCES = (EdgeRelation.REFERS_TO, EdgeRelation.EXCEPTION_TO)
CHAIN = (EdgeRelation.LEADS_TO, EdgeRelation.REQUIRES, EdgeRelation.PARAMETER_OF, *REFERENCES)
# intent -> (relations in priority order, maximum edges on a path)
WALKS: dict[str, tuple[tuple[EdgeRelation, ...], int]] = {
    "LOOKUP": (REFERENCES, 1),
    "FOLLOW_REFERENCE": (REFERENCES, 2),
    "APPLY": (CHAIN, 2),
}


# ADR-0115: from the provision being applied to what it needs — the provision it cites, its
# prerequisite, its consequence, the parameters of its computation and its exceptions.
NEEDS: dict[EdgeRelation, str] = {
    EdgeRelation.REFERS_TO: "out", EdgeRelation.REQUIRES: "out", EdgeRelation.LEADS_TO: "out",
    EdgeRelation.PARAMETER_OF: "in", EdgeRelation.EXCEPTION_TO: "in",
}
# T164 P3 (ADR-0116): a provision that cites the one being read also says how it applies
# ("được chuyển trường nếu đáp ứng khoản 1 Điều 34"), so references are followed both ways.
NEEDS_BOTH_REFERENCES: dict[EdgeRelation, frozenset[str]] = {
    **{relation: frozenset({side}) for relation, side in NEEDS.items()},
    EdgeRelation.REFERS_TO: frozenset({"out", "in"}),
}
# F46.2 (taxonomy A5, 18/11): the ANCHOR a question reaches may sit on either end of a
# consequence or a parameter edge — the provision triggered by a status (dev test-137: the
# reprimand of Điều 35 leads to the transfer of Điều 27, the question reaches Điều 27) or the
# parameter fed into a formula (test-154: the 50% deduction of Điều 32 is a parameter of the
# grade of Điều 38). NEEDS reaches neither, so these two relations are also walked backwards,
# after the forward options and under their own hub limit.
REVERSIBLE_CHAIN: frozenset[EdgeRelation] = frozenset({EdgeRelation.LEADS_TO,
                                                      EdgeRelation.PARAMETER_OF})
HUB_LIMIT = 8
VERSION_LIMIT = 9


@dataclass(frozen=True)
class WalkContext:
    graph: GraphIndex
    sources: Sources
    # GRAPH_V3_WALK (T163C) walks both ways from the first window; GRAPH_NATIVE_V1 (ADR-0115)
    # walks by NEEDS, never expands a hub, and closes versions over every anchor.
    directed: bool = False
    hub_limit: int | None = None
    version_window: int = WINDOW
    version_limit: int = 3
    # T163F 1b: walked units and gap-free counterparts follow every retrieved unit instead of
    # the first window (they held 13 of 376 early units that were gold on dev, v8).
    support_tail: bool = False
    # T164 P3: also walk from every unit of a chosen Article or section (not only the first
    # window) and follow ``REFERS_TO`` both ways.
    from_anchors: bool = False
    reverse_references: bool = False
    # F46.2: also walk ``LEADS_TO``/``PARAMETER_OF`` against NEEDS (directed walks only).
    reverse_chain: bool = False
    # T164 P5: a long Article the walk or the version closure adds is shown by its heading and
    # lead only; its Clauses come in through their own edges.
    compact_articles: bool = False
    # T164 P5 extension (user 27/10): the byte floor above which such an Article is compacted;
    # 0 compacts every walked Article that has Clauses.
    compact_min_bytes: int = MAX_ARTICLE_BYTES


def walk_intent(plan: Mapping[str, Any]) -> str:
    """The planner intent; a MULTI_HOP plan with a plain lookup intent walks as APPLY."""
    intent = str(plan.get("intent") or "LOOKUP")
    return "APPLY" if intent == "LOOKUP" and plan.get("category") == "MULTI_HOP" else intent


def scans(plan: Mapping[str, Any]) -> bool:
    """A structure scan (enumerate a Chapter, aggregate over the regulation): it needs the
    whole listing rather than a focused set."""
    return walk_intent(plan) in SCAN_INTENTS or plan.get("category") == "GLOBAL_AGGREGATION"


def _options(graph: GraphIndex, node: str, priority: Mapping[EdgeRelation, int],
             directed: bool, reverse_references: bool = False,
             ) -> list[tuple[str, EdgeRelation]]:
    if not directed:
        pairs = [p for p in graph.adjacent.get(node, ()) if p[1] in priority]
    else:
        needs = (NEEDS_BOTH_REFERENCES if reverse_references
                 else {relation: frozenset({side}) for relation, side in NEEDS.items()})
        pairs = list(dict.fromkeys(
            p for side, view in (("out", graph.outgoing), ("in", graph.incoming))
            for p in view.get(node, ()) if p[1] in priority and side in needs.get(p[1], ())))
    return sorted(pairs, key=lambda pair: (priority[pair[1]], pair[0]))


def _reverse_chain_options(graph: GraphIndex, node: str, priority: Mapping[EdgeRelation, int],
                           forward: Sequence[tuple[str, EdgeRelation]],
                           ) -> list[tuple[str, EdgeRelation]]:
    """F46.2: ``LEADS_TO``/``PARAMETER_OF`` edges on the side NEEDS does not follow."""
    seen = set(forward)
    pairs = list(dict.fromkeys(
        p for side, view in (("out", graph.outgoing), ("in", graph.incoming))
        for p in view.get(node, ())
        if p[1] in priority and p[1] in REVERSIBLE_CHAIN and side != NEEDS[p[1]]
        and p not in seen))
    return sorted(pairs, key=lambda pair: (priority[pair[1]], pair[0]))


def follow_edges(
    evidence: Sequence[Evidence], graph: GraphIndex, relations: Sequence[EdgeRelation],
    max_edges: int, *, limit: int = WALK_LIMIT, directed: bool = False,
    hub_limit: int | None = None, start: Sequence[Evidence] | None = None,
    reverse_references: bool = False, sources: dict[str, str] | None = None,
    covers: Callable[[str], Iterable[str]] | None = None, reverse_chain: bool = False,
) -> list[tuple[str, str]]:
    """Nodes reached from the first window (or ``start``), breadth first, each with its
    operator label. ``sources`` (when given) receives, per reached node, the evidence unit
    its path left from.

    Order is fixed: hop, then the rank of the unit the path left from, then relation
    priority, then node id. ``directed`` follows ``NEEDS`` only; a node with more than
    ``hub_limit`` such edges is not expanded (a definition many rules use is not a route).
    ``covers`` gives the nodes a reached unit's text holds (default: its whole subtree).
    ``reverse_chain`` (directed only) appends the backward ``LEADS_TO``/``PARAMETER_OF`` options
    after the forward ones, unless they alone exceed ``hub_limit``.
    """
    priority = {relation: index for index, relation in enumerate(relations)}
    shown = covered_nodes(evidence)
    origin: dict[str, str] = {}  # frontier node -> the evidence unit its path left from
    for item in (evidence[:WINDOW] if start is None else start):
        for node in (item.node_id, *item.covered_node_ids):
            if node in graph.tree.nodes:
                for anchor in graph.ordered_anchors(node):
                    origin.setdefault(anchor, item.node_id)
    frontier = list(origin)
    expanded = set(frontier)  # nodes whose edges were followed
    # T164-R A1: a unit's descendants are walked from as anchors, but a unit that shows only its
    # lead (a Clause without its Points) does not show them, so an edge may still bring them in.
    # Holds for starting units and for units the walk itself reached (bench-231: 2014 Đ26.2
    # came by REFERS_TO, then REQUIRES Đ26.2 -> Đ26.2.b was skipped as already walked).
    hidden = {node for item in (evidence[:WINDOW] if start is None else start)
              for node in graph.tree.subtree(item.node_id)
              if node in graph.tree.nodes and node not in shown}
    arrived: set[str] = set()
    reached: list[tuple[str, str]] = []
    for hop in range(1, max_edges + 1):
        following: list[str] = []
        for node in frontier:
            options = _options(graph, node, priority, directed, reverse_references)
            if hub_limit is not None and len(options) > hub_limit:
                continue
            if reverse_chain and directed:
                backward = _reverse_chain_options(graph, node, priority, options)
                if hub_limit is None or len(backward) <= hub_limit:
                    options = [*options, *backward]
            for neighbour, relation in options:
                if neighbour in arrived or (neighbour in expanded and neighbour not in hidden):
                    continue
                arrived.add(neighbour)
                if neighbour not in shown:
                    reached.append((neighbour, f"GRAPH_V3:{relation.value}:{hop}"))
                    if covers is not None:
                        held = {neighbour, *covers(neighbour)}
                        hidden.update(n for n in graph.tree.subtree(neighbour)
                                      if n not in shown and n not in held)
                    if sources is not None:
                        sources[neighbour] = origin[node]
                    if len(reached) >= limit:
                        return reached
                for anchor in graph.ordered_anchors(neighbour):
                    origin.setdefault(anchor, origin[node])
                following.extend(graph.ordered_anchors(neighbour))
        frontier = [node for node in dict.fromkeys(following) if node not in expanded]
        expanded.update(frontier)
    return reached


def _counterparts(graph: GraphIndex) -> Callable[[Evidence], Iterator[tuple[str, str]]]:
    def counterparts(item: Evidence) -> Iterator[tuple[str, str]]:
        for node in (item.node_id, *item.covered_node_ids):
            if node not in graph.tree.nodes:
                continue
            for anchor in graph.ordered_anchors(node):
                for neighbour, relation in sorted(graph.adjacent.get(anchor, ())):
                    if relation is EdgeRelation.CORRESPONDS_TO:
                        yield neighbour, graph.tree.nodes[neighbour].document_id
    return counterparts


def anchor_units(plan: Mapping[str, Any], evidence: Sequence[Evidence],
                 tree: TreeIndex) -> tuple[Evidence, ...]:
    """Every unit inside an Article or section the plan chose, then the first window (T164 P3).

    Qwen's Article choice and Select_by_Section name the provisions the question is about. A
    chosen Article often sits low in the pack (its families take seats after the head); walked
    from the first window first, the ``WALK_LIMIT`` edges were spent on wrongly linked units
    (bench-224: Article 34 chosen at rank 39, the six edges left the graduation Articles)."""
    chosen = {str(a) for a in plan.get("articles") or ()
              if plan.get("article_selection") == "CHOSEN"}
    chosen |= {str(s) for s in plan.get("sections") or ()}
    chosen |= {str(s) for s in plan.get("text_seeds") or ()}  # F38.2: Hybrid's first families

    def inside(node_id: str) -> bool:
        current = tree.nodes.get(node_id)
        while current is not None:
            if current.node_id in chosen:
                return True
            current = tree.nodes.get(current.parent_id or "")
        return False

    anchored = [item for item in evidence if chosen and inside(item.node_id)]
    return (*anchored, *(item for item in evidence[:WINDOW] if item not in anchored))


def compact_article(item: Evidence, tree: TreeIndex,
                    min_bytes: int = MAX_ARTICLE_BYTES) -> Evidence:
    """A walked Article longer than ``min_bytes`` with Clauses, as heading + lead.

    Whole counterpart Articles of the version closure took 2.2 KB per question on v2.2 (84
    units, 14 gold) and pushed ranked provisions past the 36 KB budget (T164 P5)."""
    node = tree.nodes.get(item.node_id)
    if (node is None or node.node_type != "ARTICLE" or not tree.children.get(item.node_id)
            or len(item.text.encode("utf-8")) <= min_bytes):
        return item
    return item.model_copy(update={"text": tree.text(item.node_id),
                                   "covered_node_ids": (item.node_id,),
                                   "page_end": item.page_start})


def walk(
    question: str,
    plan: Mapping[str, Any],
    evidence: Sequence[Evidence],
    context: WalkContext,
    document_ids: Sequence[str] = (),
) -> tuple[tuple[Evidence, ...], dict[str, str]]:
    """The walked evidence and, for every unit this step added, the operator that added it."""
    intent = walk_intent(plan)
    scan = scans(plan)
    tree, sources = context.graph.tree, context.sources
    origins: dict[str, str] = {}
    current = tuple(evidence)
    if scan:
        for section in plan.get("sections", ()):
            node = tree.nodes.get(str(section))
            if node is not None and node.node_type == "CHAPTER":
                expanded = expand_chapter(node.node_id, current, StructureContext(tree, sources))
                mark_added(current, expanded, "SECTION_EXPAND", origins)
                current = expanded
    relations, max_edges = WALKS.get(intent, ((), 0))
    start = anchor_units(plan, current, tree) if context.from_anchors else None
    left_from: dict[str, str] = {}
    reached = follow_edges(current, context.graph, relations, max_edges,
                           directed=context.directed, hub_limit=context.hub_limit, start=start,
                           reverse_references=context.reverse_references, sources=left_from,
                           covers=lambda node: sources.resolve(node).covered_node_ids,
                           reverse_chain=context.reverse_chain)
    allowed = set(document_ids)
    reached = [(node, label) for node, label in reached
               if not allowed or tree.nodes[node].document_id in allowed]
    if context.from_anchors:
        # T164 P3: both ends of a walked edge stay in the pack. A path leaving a chosen Article
        # low in the pack pushed that Article's own provision past the byte budget when the
        # reached unit was inserted after the first window (bench-224: Article 41.11 in, 34.1 out).
        late = {left_from[node] for node, _ in reached} - {e.node_id for e in current[:WINDOW]}
        moved = [e for e in current if e.node_id in late]
        current = (*current[:WINDOW], *moved,
                   *(e for e in current[WINDOW:] if e.node_id not in late))
    current = insert_units(current, len(current) if context.support_tail else WINDOW,
                           [node for node, _ in reached], sources)
    origins.update({node: label for node, label in reached})
    named = set(asked_documents(question))
    if intent == "COMPARE_VERSIONS" or len(named) >= 2:
        documents = set(document_ids) | named
        if len(documents) < 2:
            documents = set(DOCUMENT_ORDER)
        aligned = fill_versions(current, documents, _counterparts(context.graph), sources,
                                window=context.version_window, limit=context.version_limit,
                                tail=context.support_tail)
        mark_added(current, aligned, "GRAPH_V3:CORRESPONDS_TO:1", origins)
        current = aligned
    if scan:
        current = diversify_articles(question, current, sources, enabled=True)
    if context.compact_articles:
        current = tuple(compact_article(item, tree, context.compact_min_bytes)
                        if item.node_id in origins
                        and origins[item.node_id].startswith("GRAPH_V3:") else item
                        for item in current)
    return current, origins
