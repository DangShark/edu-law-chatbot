"""Legal Rule Graph v3 (ADR-0114): typed edges between Tree provisions.

The Hierarchical branch walks Tree + Graph + Link. Graph v3 keeps the LRG v1 nodes and
GT-Link and adds provision-to-provision edges:

* ``REFERS_TO`` from explicit same-regulation mentions, found by code (no model);
* ``CORRESPONDS_TO`` imported from the T161 L4 version layer (audit 0.925);
* ``LEADS_TO`` / ``REQUIRES`` / ``PARAMETER_OF`` / ``EXCEPTION_TO`` labelled by a model
  on code-proposed candidate pairs (see ``graph_v3_links``).

Every edge names its two Tree nodes, the method that produced it and, for model edges,
the provenance. Quotes are exact substrings of the source node text.
"""

from __future__ import annotations

import hashlib
import re
from collections import defaultdict
from collections.abc import Iterable, Sequence
from enum import StrEnum

from pydantic import Field, model_validator

from edu_law_rag.retrieval.contracts import ContractModel
from edu_law_rag.retrieval.rule_graph.contracts import Provenance
from edu_law_rag.retrieval.rule_graph.contracts_v2 import VersionEdge
from edu_law_rag.retrieval.rule_graph.references import EXTERNAL, _article_of, _articles, _child
from edu_law_rag.retrieval.rule_graph.tree import LEGAL_NODE_TYPES, TreeIndex

SCHEMA_VERSION = "legal-rule-graph/3.0"


class EdgeRelation(StrEnum):
    REFERS_TO = "REFERS_TO"
    EXCEPTION_TO = "EXCEPTION_TO"
    LEADS_TO = "LEADS_TO"
    REQUIRES = "REQUIRES"
    PARAMETER_OF = "PARAMETER_OF"
    CORRESPONDS_TO = "CORRESPONDS_TO"


class EdgeMethod(StrEnum):
    DETERMINISTIC = "DETERMINISTIC"
    IMPORTED_L4 = "IMPORTED_L4"
    MODEL = "MODEL"
    # F38.4 (ADR-0127): written by a person and reviewed one by one; ``note`` names the source.
    CURATED = "CURATED"


class GraphEdge(ContractModel):
    edge_id: str = Field(min_length=1)
    relation: EdgeRelation
    source: str = Field(min_length=1)
    target: str = Field(min_length=1)
    method: EdgeMethod
    quote: str = Field(min_length=1)  # exact substring of the source node or a descendant
    note: str | None = None
    provenance: Provenance | None = None

    @model_validator(mode="after")
    def check_shape(self) -> GraphEdge:
        if self.source == self.target:
            raise ValueError("an edge needs two different provisions")
        if (self.method is EdgeMethod.MODEL) != (self.provenance is not None):
            raise ValueError("model edges, and only model edges, carry provenance")
        return self


def edge_id(relation: EdgeRelation, source: str, target: str) -> str:
    digest = hashlib.sha256(f"{relation}|{source}|{target}".encode()).hexdigest()[:16]
    return f"edge:{relation.value.lower()}:{digest}"


def validate_edge(edge: GraphEdge, tree: TreeIndex) -> list[str]:
    """Problems that make an edge unusable (empty list: valid)."""
    problems = []
    for side in (edge.source, edge.target):
        node = tree.nodes.get(side)
        if node is None or node.node_type not in LEGAL_NODE_TYPES:
            problems.append(f"{side} is not a legal Tree node")
    if not problems:
        if not any(edge.quote in tree.text(n) for n in tree.subtree(edge.source)):
            problems.append("quote is not in the source node or its subtree")
        same = tree.nodes[edge.source].document_id == tree.nodes[edge.target].document_id
        if same == (edge.relation is EdgeRelation.CORRESPONDS_TO):
            problems.append("CORRESPONDS_TO joins two regulations; other relations one")
    return problems


_ITEM = r"(?:\d{1,2}|[a-zđ])(?![0-9a-zà-ỹđ])"
_LIST = rf"{_ITEM}(?:\s*,\s*{_ITEM})*"
_EXCEPT = r"\s*\((?:trừ|không kể)[^)]*\)"
_GROUP = rf"(?:các\s+)?(?:mục|điểm|khoản)\s+{_LIST}(?:{_EXCEPT})?"
REFERENCE = re.compile(
    rf"(?P<groups>(?:{_GROUP}\s*,?\s*(?:và\s+)?)+)?(?:của\s+)?Điều\s+(?P<article>\d+|này)",
    re.IGNORECASE,
)
_GROUP_PART = re.compile(rf"(?P<kind>mục|điểm|khoản)\s+(?P<items>{_LIST})(?P<exc>{_EXCEPT})?",
                         re.IGNORECASE)


def _targets(tree: TreeIndex, article: str, groups: str | None) -> list[str]:
    """Resolve "mục c, khoản 1 và mục b, khoản 2" style groups inside one Article.

    Point letters bind to the next clause number that follows them; groups after the
    last clause, or with no clause at all, bind to the Article. Letters inside a
    "(trừ …)" carve-out are not targets.
    """
    resolved: list[str] = []
    pending: list[str] = []
    for part in _GROUP_PART.finditer(groups or ""):
        items = [item.strip() for item in part.group("items").split(",")]
        if part.group("kind").casefold() in ("mục", "điểm"):
            pending.extend(items)
            continue
        for number in items:
            clause = _child(tree, article, "CLAUSE", number)
            if clause is None:
                continue
            points = [p for p in (_child(tree, clause, "POINT", letter) for letter in pending)
                      if p is not None]
            resolved.extend(points or [clause])
        pending = []
    if pending:
        resolved.extend(p for p in (_child(tree, article, "POINT", letter) for letter in pending)
                        if p is not None)
    return resolved or [article]


def _owner(tree: TreeIndex, node_id: str, targets: Sequence[str]) -> str:
    """The provision a mention belongs to.

    A Point that names only its sibling Points ("điểm a, b, c khoản 3, Điều này") cannot be
    stating its own rule: the sentence is the Clause's closing paragraph that the Tree keeps
    inside the last Point, so the mention is owned by the Clause.
    """
    node = tree.nodes[node_id]
    if (node.node_type == "POINT" and targets and node.parent_id is not None
            and all(tree.nodes[t].parent_id == node.parent_id for t in targets)):
        return node.parent_id
    return node_id


def reference_edges(tree: TreeIndex) -> list[GraphEdge]:
    """``REFERS_TO`` edges for explicit same-regulation mentions (no model)."""
    found: dict[str, GraphEdge] = {}
    for node in sorted(tree.nodes.values(), key=lambda n: n.node_id):
        if node.node_type not in LEGAL_NODE_TYPES:
            continue
        own_article = _article_of(tree, node.node_id)
        if own_article is None:
            continue
        numbered = _articles(tree, node.document_id, own_article.split(":")[2])
        for match in REFERENCE.finditer(node.text):
            if EXTERNAL.match(node.text[match.end():match.end() + 40]):
                continue
            number = match.group("article")
            if not match.group("groups") and (number.casefold() == "này" or (
                    node.node_type == "ARTICLE" and match.start() < 3)):
                continue  # "Điều này" alone, or the Article's own heading "Điều N."
            article = own_article if number.casefold() == "này" else numbered.get(number)
            if article is None:
                continue
            targets = [t for t in _targets(tree, article, match.group("groups"))
                       if t != node.node_id and t not in tree.subtree(node.node_id)]
            source = _owner(tree, node.node_id, targets)
            for target in targets:
                if target == source or target in tree.subtree(source):
                    continue
                edge = GraphEdge(
                    edge_id=edge_id(EdgeRelation.REFERS_TO, source, target),
                    relation=EdgeRelation.REFERS_TO, source=source, target=target,
                    method=EdgeMethod.DETERMINISTIC, quote=match.group(0))
                found.setdefault(edge.edge_id, edge)
    return list(found.values())


def version_edges(edges: Iterable[VersionEdge], tree: TreeIndex) -> list[GraphEdge]:
    """``CORRESPONDS_TO`` edges from paired L4 version edges (older → newer)."""
    found: dict[str, GraphEdge] = {}
    for version in edges:
        if version.older is None or version.newer is None:
            continue
        source, target = version.older.node_id, version.newer.node_id
        if source not in tree.nodes or target not in tree.nodes:
            continue
        text = tree.text(source).strip()
        if not text:
            continue
        normative = version.normative.value if version.normative else "-"
        edge = GraphEdge(
            edge_id=edge_id(EdgeRelation.CORRESPONDS_TO, source, target),
            relation=EdgeRelation.CORRESPONDS_TO, source=source, target=target,
            method=EdgeMethod.IMPORTED_L4, quote=text[:200],
            note=f"L4 {version.structure.value}/{normative}")
        found.setdefault(edge.edge_id, edge)
    return list(found.values())


class GraphIndex:
    """Undirected adjacency over Graph v3 edges with Tree-aware endpoint matching."""

    def __init__(self, tree: TreeIndex, edges: Sequence[GraphEdge]) -> None:
        self.tree = tree
        self.edges = list(edges)
        self.adjacent: dict[str, list[tuple[str, EdgeRelation]]] = defaultdict(list)
        # Directed views: node -> (other end, relation) along / against the edge direction.
        self.outgoing: dict[str, list[tuple[str, EdgeRelation]]] = defaultdict(list)
        self.incoming: dict[str, list[tuple[str, EdgeRelation]]] = defaultdict(list)
        for edge in self.edges:
            self.adjacent[edge.source].append((edge.target, edge.relation))
            self.adjacent[edge.target].append((edge.source, edge.relation))
            self.outgoing[edge.source].append((edge.target, edge.relation))
            self.incoming[edge.target].append((edge.source, edge.relation))

    def anchors(self, node_id: str) -> set[str]:
        """Nodes an edge may attach to for ``node_id``: its subtree and its legal ancestors.

        A Point is covered by an edge on its Clause or Article and vice versa; this is
        how a retriever expands an anchor before following edges.
        """
        return set(self.ordered_anchors(node_id))

    def ordered_anchors(self, node_id: str) -> list[str]:
        """:meth:`anchors` in a fixed order: the subtree in reading order, then ancestors upward."""
        found = list(self.tree.subtree(node_id))
        current = self.tree.nodes[node_id].parent_id
        while current is not None and self.tree.nodes[current].node_type in LEGAL_NODE_TYPES:
            found.append(current)
            current = self.tree.nodes[current].parent_id
        return found

    def connected(self, source: str, target: str, relations: Iterable[EdgeRelation],
                  max_edges: int) -> bool:
        """True when a simple path of 1..max_edges allowed edges joins the two anchors.

        The path must end on a node different from where it started, so two provisions
        under one Article are not "joined" by leaving the Article and coming back.
        """
        allowed = set(relations)
        ends = self.anchors(target)
        for start in self.anchors(source):
            paths = [[start]]
            for _ in range(max_edges):
                extended = []
                for path in paths:
                    for neighbour, relation in self.adjacent.get(path[-1], ()):
                        if relation not in allowed or neighbour in path:
                            continue
                        if neighbour in ends and neighbour != start:
                            return True
                        extended.append([*path, neighbour])
                paths = extended
        return False


AUDIT_SEED = 20261023
MODEL_AUDIT_PER_RELATION = 15


def audit_sample(edges: Sequence[GraphEdge], seed: int = AUDIT_SEED,
                 exclude: frozenset[str] = frozenset()) -> dict[str, list[str]]:
    """Edges to audit by hand: every deterministic reference and a seeded sample of model edges.

    Model edges are stratified by relation (up to ``MODEL_AUDIT_PER_RELATION`` each), ordered by
    a hash of seed and id so the sample does not depend on build order. Imported L4 edges keep
    the T161 audit and are not re-sampled. A rebuild draws with a new seed and ``exclude``s
    model edges an earlier audit already judged, so the new sample is not the one the fix
    was designed against.
    """
    def key(edge: GraphEdge) -> str:
        return hashlib.sha256(f"{seed}:{edge.edge_id}".encode()).hexdigest()

    deterministic = sorted((e for e in edges if e.method is EdgeMethod.DETERMINISTIC), key=key)
    model: list[GraphEdge] = []
    for relation in EdgeRelation:
        group = sorted((e for e in edges if e.method is EdgeMethod.MODEL
                        and e.relation is relation and e.edge_id not in exclude), key=key)
        model += group[:MODEL_AUDIT_PER_RELATION]
    return {"deterministic": [e.edge_id for e in deterministic],
            "model": [e.edge_id for e in model]}


def precision(sample: dict[str, list[str]], review: dict[str, dict[str, bool | None]]
              ) -> dict[str, float | None]:
    """Share of sampled edges the reviewer marked correct; ``None`` while any is unreviewed."""
    result: dict[str, float | None] = {}
    for layer, ids in sample.items():
        marks = [review.get(layer, {}).get(i) for i in ids]
        result[layer] = (None if not ids or any(m is None for m in marks)
                         else round(sum(bool(m) for m in marks) / len(ids), 4))
    return result
