"""A self-contained HTML explorer of the Hierarchical branch's Tree, Graph and Link (ADR-0114).

* Tree  — the clean Tree (Văn bản → Chương → Điều → Khoản → Điểm) the releases were built on.
* Graph — Graph v3 provision–provision relations (dẫn chiếu, ngoại lệ, hệ quả, điều kiện,
  tham số, tương ứng phiên bản) plus the Legal Rule Graph concepts and rule cards.
* Link  — provision ↔ concept: the concepts a provision's rule cards are about, and the
  GT-Link repair links added for provisions the rule cards missed.

Read-only and 0 LLM: every release is loaded through its manifest-checked loader and must
name the same Tree; the page embeds the data and needs no network to open.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from edu_law_rag.retrieval.rule_graph.concept_aliases import load_aliases, with_aliases
from edu_law_rag.retrieval.rule_graph.contracts import DOCUMENT_ORDER
from edu_law_rag.retrieval.rule_graph.graph_v3 import GraphEdge
from edu_law_rag.retrieval.rule_graph.graph_v3_release import load_release
from edu_law_rag.retrieval.rule_graph.release import RuleGraph, load_rule_graph
from edu_law_rag.retrieval.rule_graph.tree import TreeIndex
from edu_law_rag.retrieval.rule_graph.tree_graph_link_template import PAGE_TEMPLATE

SCHEMA_VERSION = "tree-graph-link-view/1.0"
PAYLOAD_MARK = "__TREE_GRAPH_LINK_PAYLOAD__"
GT_LINK_SCHEMA = "gt-link-repair/1.0"


@dataclass(frozen=True)
class ViewSources:
    """The serving inputs of one Hierarchical profile (e.g. ``R3_HIERARCHICAL``)."""

    tree: Path  # citation-tree.json (the clean Tree the releases name)
    rule_graph: Path  # Legal Rule Graph v1 release directory
    graph_v3: Path  # Graph v3 release directory
    gt_link_repair: Path  # GT-Link repair release directory
    concept_aliases: Path  # concept-alias release directory


@dataclass(frozen=True)
class DocumentInfo:
    document_id: str
    number: str
    title: str


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_tree_details(path: Path) -> tuple[list[DocumentInfo], dict[str, int]]:
    """Document numbers/titles and each node's first canonical page (not kept by TreeIndex)."""
    payload = json.loads(path.read_text("utf-8"))
    documents: list[DocumentInfo] = []
    pages: dict[str, int] = {}
    for document in payload["documents"]:
        documents.append(DocumentInfo(document["documentId"], document["documentNumber"],
                                      document["title"]))
        for node in document["nodes"]:
            page = (node.get("provenance") or {}).get("canonicalPageStart")
            if isinstance(page, int):
                pages[node["nodeId"]] = page
    return documents, pages


def load_gt_link_repairs(path: Path, graph: RuleGraph,
                         tree: TreeIndex) -> dict[str, list[dict[str, str]]]:
    """Provision -> repaired ``{conceptId, quote}`` links, quotes kept for display.

    The serving loader (``gt_link_repair.load_repairs``) needs a BookIndex and drops quotes;
    the same manifest, graph and Tree checks apply here."""
    manifest = json.loads((path / "manifest.json").read_text("utf-8"))
    if manifest.get("schemaVersion") != GT_LINK_SCHEMA:
        raise ValueError("Unsupported GT-Link repair schema")
    if _sha(path / "links.json") != manifest["linksSha256"]:
        raise ValueError("GT-Link repairs differ from the release manifest")
    if (manifest.get("ruleGraph") != graph.release_id
            or manifest.get("treeSha256") != tree.source_sha256):
        raise ValueError("GT-Link repairs were built for another graph or Tree")
    links: dict[str, list[dict[str, str]]] = json.loads((path / "links.json").read_text("utf-8"))
    if not set(links) <= set(tree.nodes):
        raise ValueError("GT-Link repairs name provisions outside the Tree")
    return links


def _reading_order(tree: TreeIndex) -> list[str]:
    rank = {document: index for index, document in enumerate(DOCUMENT_ORDER)}
    roots = sorted((n for n in tree.nodes.values() if n.parent_id not in tree.nodes),
                   key=lambda n: (rank.get(n.document_id, len(rank)), n.order, n.node_id))
    ordered: list[str] = []
    for root in roots:
        ordered += tree.subtree(root.node_id)
    return ordered


def assemble_view(
    tree: TreeIndex,
    graph: RuleGraph,
    edges: Sequence[GraphEdge],
    *,
    aliases: Mapping[str, Sequence[str]],
    repairs: Mapping[str, Sequence[Mapping[str, str]]],
    documents: Sequence[DocumentInfo],
    pages: Mapping[str, int],
    releases: Mapping[str, str],
) -> dict[str, Any]:
    """The page payload: index-addressed arrays so the embedded JSON stays small.

    ``nodes[i] = [nodeId, docIndex, nodeType, label, parentIndex|-1, title, text, page|0]``
    ``concepts[j] = [conceptId, label, category, stop, aliases]``
    ``rules[k] = [nodeIndex, ruleType, statement, consequence|"", [conceptIndex…]]``
    ``edges[e] = [sourceIndex, targetIndex, relation, method, quote, note|""]``
    ``links[l] = [nodeIndex, conceptIndex, quote]`` (GT-Link repair)
    """
    order = _reading_order(tree)
    node_index = {node_id: index for index, node_id in enumerate(order)}
    known_docs = {d.document_id for d in documents}
    doc_ids = [d for d in DOCUMENT_ORDER if d in known_docs or
               any(n.document_id == d for n in tree.nodes.values())]
    doc_index = {document: index for index, document in enumerate(doc_ids)}
    info = {d.document_id: d for d in documents}

    nodes = []
    for node_id in order:
        node = tree.nodes[node_id]
        parent = node_index.get(node.parent_id or "", -1)
        label = node.path[-1] if node.path else node.node_type
        nodes.append([node_id, doc_index[node.document_id], node.node_type, label, parent,
                      node.title, node.text, pages.get(node_id, 0)])

    concepts_with_aliases = with_aliases(graph.vocabulary.concepts, aliases)
    concept_index = {c.concept_id: i for i, c in enumerate(concepts_with_aliases)}
    concepts = [[c.concept_id, c.label, str(c.category), c.stop, list(c.aliases)]
                for c in concepts_with_aliases]

    rules = []
    for node_id in order:
        for card in graph.rules_by_node.get(node_id, ()):
            about = sorted(concept_index[c] for c in card.concept_ids() if c in concept_index)
            consequence = card.consequence.quote.text if card.consequence is not None else ""
            rules.append([node_index[node_id], str(card.rule_type), card.statement.text,
                          consequence, about])
    unplaced = set(graph.rules_by_node) - set(node_index)
    if unplaced:
        raise ValueError(f"Rule cards on {len(unplaced)} provisions outside the Tree")

    edge_rows = []
    for edge in sorted(edges, key=lambda e: e.edge_id):
        if edge.source not in node_index or edge.target not in node_index:
            raise ValueError(f"Graph v3 edge {edge.edge_id} names a node outside the Tree")
        edge_rows.append([node_index[edge.source], node_index[edge.target], str(edge.relation),
                          str(edge.method), edge.quote, edge.note or ""])

    link_rows = []
    for node_id in order:
        for item in repairs.get(node_id, ()):
            concept = concept_index.get(item["conceptId"])
            if concept is None:
                raise ValueError(f"GT-Link repair names unknown concept {item['conceptId']}")
            link_rows.append([node_index[node_id], concept, item.get("quote", "")])

    return {
        "schemaVersion": SCHEMA_VERSION,
        "treeSha256": tree.source_sha256,
        "releases": dict(releases),
        "documents": [{"id": d, "number": info[d].number if d in info else d,
                       "title": info[d].title if d in info else ""} for d in doc_ids],
        "nodes": nodes,
        "concepts": concepts,
        "rules": rules,
        "edges": edge_rows,
        "links": link_rows,
    }


def build_view(sources: ViewSources) -> dict[str, Any]:
    """Load the five serving inputs (hash-checked, same Tree) and assemble the payload."""
    tree = TreeIndex.from_citation_tree(sources.tree)
    graph = load_rule_graph(sources.rule_graph)
    release = load_release(sources.graph_v3)
    if release.tree_sha256 != tree.source_sha256:
        raise ValueError("Graph v3 was built on another Tree")
    lrg_manifest = json.loads((sources.rule_graph / "manifest.json").read_text("utf-8"))
    if lrg_manifest.get("treeSha256", tree.source_sha256) != tree.source_sha256:
        raise ValueError("Legal Rule Graph was built on another Tree")
    aliases = load_aliases(sources.concept_aliases, graph)
    repairs = load_gt_link_repairs(sources.gt_link_repair, graph, tree)
    documents, pages = read_tree_details(sources.tree)
    releases = {
        "ruleGraph": graph.release_id,
        "graphV3": release.release_id,
        "gtLinkRepair": sources.gt_link_repair.name,
        "conceptAliases": sources.concept_aliases.name,
    }
    return assemble_view(tree, graph, release.edges, aliases=aliases, repairs=repairs,
                         documents=documents, pages=pages, releases=releases)


def render_view_html(payload: Mapping[str, Any]) -> str:
    """The page with the payload embedded; ``<`` is escaped so legal text cannot close the tag."""
    data = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    return PAGE_TEMPLATE.replace(PAYLOAD_MARK, data)


def view_summary(payload: Mapping[str, Any]) -> dict[str, Any]:
    relations: dict[str, int] = {}
    for edge in payload["edges"]:
        relations[edge[2]] = relations.get(edge[2], 0) + 1
    return {
        "treeSha256": payload["treeSha256"],
        "releases": payload["releases"],
        "nodes": len(payload["nodes"]),
        "concepts": len(payload["concepts"]),
        "rules": len(payload["rules"]),
        "edges": dict(sorted(relations.items())),
        "gtLinkRepairs": len(payload["links"]),
    }
