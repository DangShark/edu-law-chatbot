"""BookIndex v3 (ADR-0109): the paper's ``B = (T, G, M)`` over the Tree and Legal Rule Graph v1.

- ``T`` is the serving citation tree (read-only :class:`TreeIndex`).
- ``G`` is the Legal Rule Graph: CONCEPT, RULE and PROVISION nodes joined by ABOUT, HAS_RULE,
  REFERS_TO, EXCEPTION_TO and CORRESPONDS_TO. ``STOP`` concepts never enter the traversal graph
  and documents are attributes only, so no node can become a document hub.
- ``M`` (GT-Link) maps every concept to the tree nodes holding a rule about it. It is built
  deterministically from the verified rule cards; no LLM and no evaluation label is read.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass

import networkx as nx

from edu_law_rag.retrieval.rule_graph.contracts import DOCUMENT_ORDER, Concept
from edu_law_rag.retrieval.rule_graph.release import RuleGraph
from edu_law_rag.retrieval.rule_graph.tree import TreeIndex

CONCEPT_PREFIX = "concept:"
# Schema §8: traversal edge weights are configuration; v1 weighs every relation equally.
EDGE_WEIGHT = 1.0
SECTION_TYPES = frozenset({"CHAPTER", "ARTICLE"})
TITLE_CHARACTERS = 120


def concept_node(concept_id: str) -> str:
    return CONCEPT_PREFIX + concept_id


@dataclass(frozen=True)
class TocEntry:
    """One table-of-contents line offered to Select_by_Section."""

    node_id: str
    document_id: str
    node_type: str
    title: str


class BookIndex:
    def __init__(self, tree: TreeIndex, graph: RuleGraph) -> None:
        self.tree = tree
        self.graph = graph
        self.concepts: dict[str, Concept] = {
            concept.concept_id: concept for concept in graph.vocabulary.concepts if not concept.stop
        }
        concept_nodes: dict[str, set[str]] = defaultdict(set)
        self.rule_node: dict[str, str] = {}
        for node_id, rules in graph.rules_by_node.items():
            if node_id not in tree.nodes:
                raise ValueError("Legal Rule Graph rule points outside the Tree")
            for rule in rules:
                self.rule_node[rule.rule_id] = node_id
                for concept_id in rule.concept_ids():
                    if concept_id in self.concepts:
                        concept_nodes[concept_id].add(node_id)
        self.concept_nodes: dict[str, frozenset[str]] = {
            key: frozenset(value) for key, value in sorted(concept_nodes.items())
        }
        node_concepts: dict[str, set[str]] = defaultdict(set)
        for concept_id, nodes in self.concept_nodes.items():
            for node_id in nodes:
                node_concepts[node_id].add(concept_id)
        self.node_concepts: dict[str, frozenset[str]] = {
            key: frozenset(value) for key, value in node_concepts.items()
        }
        self.traversal = self._traversal_graph()

    def _traversal_graph(self) -> nx.DiGraph:
        """Symmetric weighted view of G; each node id resolves to a concept, rule or tree node."""
        graph = nx.DiGraph()
        edges: list[tuple[str, str]] = []
        for rule_id, node_id in sorted(self.rule_node.items()):
            edges.append((node_id, rule_id))
        for _, rules in sorted(self.graph.rules_by_node.items()):
            for rule in rules:
                edges.extend((rule.rule_id, concept_node(concept_id))
                             for concept_id in sorted(rule.concept_ids())
                             if concept_id in self.concepts)
        seen: set[str] = set()
        for edges_of_node in self.graph.references_by_node.values():
            for edge in edges_of_node:
                if edge.edge_id in seen:
                    continue
                seen.add(edge.edge_id)
                if {edge.source.node_id, edge.target.node_id} <= self.tree.nodes.keys():
                    edges.append((edge.source.node_id, edge.target.node_id))
        seen.clear()
        for alignments in self.graph.alignments_by_node.values():
            for alignment in alignments:
                if alignment.alignment_id in seen or alignment.older is None or (
                        alignment.newer is None):
                    continue
                seen.add(alignment.alignment_id)
                if {alignment.older.node_id, alignment.newer.node_id} <= set(self.tree.nodes):
                    edges.append((alignment.older.node_id, alignment.newer.node_id))
        for source, target in sorted(edges):
            for left, right in ((source, target), (target, source)):
                current = graph.get_edge_data(left, right, {}).get("weight", 0.0)
                graph.add_edge(left, right, weight=current + EDGE_WEIGHT)
        return graph

    def ancestor(self, node_id: str, node_type: str) -> str | None:
        current = self.tree.nodes.get(node_id)
        while current is not None and current.node_type != node_type:
            current = self.tree.nodes.get(current.parent_id or "")
        return current.node_id if current is not None else None

    def toc(self, document_ids: Iterable[str] = DOCUMENT_ORDER) -> tuple[TocEntry, ...]:
        """Chapters and Articles of the given regulations in reading order.

        ``order`` counts siblings only, so the Tree is walked from each document root; sorting
        by ``order`` listed every first Article before its Chapter (T163F). Titles are headings
        only: an Article without Clauses used to show its body as well (48 of 164 entries)."""
        wanted = [doc for doc in DOCUMENT_ORDER if doc in set(document_ids)]
        entries: list[TocEntry] = []
        for document_id in wanted:
            roots = sorted((node for node in self.tree.nodes.values()
                            if node.document_id == document_id
                            and node.parent_id not in self.tree.nodes),
                           key=lambda node: (node.order, node.node_id))
            nodes = [self.tree.nodes[node_id] for root in roots
                     for node_id in self.tree.subtree(root.node_id)
                     if self.tree.nodes[node_id].node_type in SECTION_TYPES]
            entries.extend(
                TocEntry(node.node_id, document_id, node.node_type,
                         " ".join(self.tree.heading(node.node_id).replace("*", " ").split())
                         [:TITLE_CHARACTERS])
                for node in nodes
            )
        return tuple(entries)

    def section_nodes(self, section_id: str) -> tuple[str, ...]:
        """The section node and every descendant, in reading order (paper's Subtree(s))."""
        if section_id not in self.tree.nodes:
            raise ValueError("Unknown section node")
        return tuple(self.tree.subtree(section_id))

    def concept_label(self, concept_id: str) -> str:
        return self.concepts[concept_id].label
