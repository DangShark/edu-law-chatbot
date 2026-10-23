"""T158: our Tree / Graph / Mapping in the data model of the official BookRAG code.

The official repository (``sam234990/BookRAG``) indexes one document as a ``DocumentTree``
(``index_id`` = list position, root 0) plus an undirected entity ``Graph`` whose node key is
``"Name: {entity_name}\\nType: {entity_type}"`` and whose ``source_ids`` are tree ``index_id``
values (GT-Link). Entity resolution in that code makes (lower-cased name, upper-cased type)
the identity of an entity, so equal keys are merged here exactly as it would merge them.

This module only builds plain data; ``bookrag_official_runtime`` materialises it into the
official classes. The three regulations become one book: a synthetic root (index 0) above the
three DOCUMENT roots, so cross-regulation questions can be answered from one index.
"""

from __future__ import annotations

import json
from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

ROOT_CONTENT = "Quy chế đào tạo đại học ở Đại học Quốc gia Hà Nội (3079/2010, 5115/2014, 3626/2022)"
TITLE_TYPES = frozenset({"DOCUMENT", "DOCUMENT_PART", "CHAPTER", "ARTICLE"})
# Depth of an Article below the synthetic root: root 0 → DOCUMENT 1 → DOCUMENT_PART 2 →
# CHAPTER 3 → ARTICLE 4. Inside one regulation Chương is level 1 and Điều level 2, the level
# the official default ``select_depth: 2`` selects in a single book.
ARTICLE_SELECT_DEPTH = 4


@dataclass(frozen=True)
class TreeNodeData:
    index_id: int
    parent_id: int | None
    node_type: str  # official NodeType value: "root", "title" or "text"
    content: str
    page_idx: int
    node_id: str | None  # our clean-Tree node ID; None for the synthetic root
    document_id: str | None
    hierarchy_path: tuple[str, ...] = ()


@dataclass(frozen=True)
class EntityData:
    entity_name: str
    entity_type: str
    description: str
    source_ids: tuple[int, ...]
    members: tuple[str, ...]  # our entity/concept IDs merged into this official entity

    @property
    def key(self) -> str:
        return node_key(self.entity_name, self.entity_type)


@dataclass(frozen=True)
class EdgeData:
    source: str  # official node keys
    target: str
    relation_name: str


@dataclass(frozen=True)
class OfficialIndexData:
    nodes: tuple[TreeNodeData, ...]
    entities: tuple[EntityData, ...]
    edges: tuple[EdgeData, ...]
    graph_name: str

    @property
    def index_of(self) -> dict[str, int]:
        return {n.node_id: n.index_id for n in self.nodes if n.node_id is not None}

    @property
    def node_of(self) -> dict[int, str]:
        return {n.index_id: n.node_id for n in self.nodes if n.node_id is not None}

    def entity_types(self) -> tuple[str, ...]:
        return tuple(sorted({e.entity_type for e in self.entities}))


def node_key(entity_name: str, entity_type: str) -> str:
    """``Graph.get_node_name_from_str`` of the official code."""
    return f"Name: {entity_name}\nType: {entity_type}"


def _identity(name: str, entity_type: str) -> tuple[str, str]:
    return " ".join(name.split()).lower(), entity_type.strip().upper().replace(" ", "_")


def build_tree(citation_tree: Mapping[str, Any]) -> tuple[TreeNodeData, ...]:
    """Pre-order (reading order) official tree over all documents of the clean Tree."""
    nodes = [TreeNodeData(0, None, "root", ROOT_CONTENT, 0, None, None, ())]
    for document in citation_tree["documents"]:
        children: dict[str | None, list[Mapping[str, Any]]] = defaultdict(list)
        for node in document["nodes"]:
            children[node["parentNodeId"]].append(node)
        roots = children[None]
        if len(roots) != 1 or roots[0]["nodeType"] != "DOCUMENT":
            raise ValueError(f"{document['documentId']}: expected one DOCUMENT root")
        stack: list[tuple[Mapping[str, Any], int]] = [(roots[0], 0)]
        while stack:
            node, parent = stack.pop()
            index = len(nodes)
            nodes.append(TreeNodeData(
                index_id=index, parent_id=parent,
                node_type="title" if node["nodeType"] in TITLE_TYPES else "text",
                content=str(node["normalizedText"]),
                page_idx=int(node["provenance"]["canonicalPageStart"]) - 1,
                node_id=str(node["nodeId"]), document_id=str(document["documentId"]),
                hierarchy_path=tuple(str(p) for p in node["hierarchyPath"])))
            ordered = sorted(children[node["nodeId"]], key=lambda child: int(child["order"]))
            stack.extend((child, index) for child in reversed(ordered))
    return tuple(nodes)


def _merge(raw: Iterable[tuple[str, str, str, str, Iterable[int]]]) -> tuple[EntityData, ...]:
    """Merge (member id, name, type, description, source ids) on the official identity."""
    merged: dict[tuple[str, str], dict[str, Any]] = {}
    for member, name, entity_type, description, sources in raw:
        identity = _identity(name, entity_type)
        if not identity[0]:
            raise ValueError(f"Entity {member} has an empty name")
        slot = merged.setdefault(identity, {"description": description, "sources": set(),
                                            "members": []})
        slot["sources"].update(sources)
        slot["members"].append(member)
    return tuple(
        EntityData(name, entity_type, slot["description"], tuple(sorted(slot["sources"])),
                   tuple(slot["members"]))
        for (name, entity_type), slot in merged.items())


def _edges(raw: Iterable[tuple[str, str, str]], key_of: Mapping[str, str]) -> tuple[EdgeData, ...]:
    """Undirected simple graph as ``nx.Graph`` in the official code; self loops removed."""
    seen: dict[frozenset[str], EdgeData] = {}
    for source, target, relation in raw:
        a, b = key_of.get(source), key_of.get(target)
        if a is None or b is None or a == b:
            continue
        seen.setdefault(frozenset((a, b)), EdgeData(a, b, relation))
    return tuple(seen.values())


def graph_v2_index(tree: Sequence[TreeNodeData], graph: Mapping[str, Any],
                   mapping: Mapping[str, Any], *, name: str) -> OfficialIndexData:
    """Graph v2 entities with the bundle Mapping (``graphToTree``) as GT-Link."""
    index_of = {n.node_id: n.index_id for n in tree if n.node_id is not None}
    graph_to_tree: Mapping[str, Sequence[str]] = mapping["graphToTree"]
    missing = [t for nodes in graph_to_tree.values() for t in nodes if t not in index_of]
    if missing:
        raise ValueError(f"Mapping points outside the clean Tree: {missing[:3]}")
    entities = _merge(
        (str(n["id"]), str(n["name"]), str(n["entity_type"]), str(n.get("description") or ""),
         (index_of[t] for t in graph_to_tree.get(str(n["id"]), ())))
        for n in graph["nodes"])
    key_of = {member: e.key for e in entities for member in e.members}
    edges = _edges(((str(e["source"]), str(e["target"]), str(e["relation_name"]))
                    for e in graph["edges"]), key_of)
    return OfficialIndexData(tuple(tree), entities, edges, name)


def legal_rule_graph_index(tree: Sequence[TreeNodeData], release: Path, *,
                           name: str) -> OfficialIndexData:
    """Legal Rule Graph v1: concepts (no STOP), rule cards and provisions as entities.

    GT-Link: a provision maps to its own node, a rule to its provision, a concept to the
    provisions of the rules ABOUT it — the same deterministic link BookIndex v3 uses.
    """
    index_of = {n.node_id: n.index_id for n in tree if n.node_id is not None}
    path_of = {n.node_id: " / ".join(n.hierarchy_path) for n in tree if n.node_id is not None}
    graph = json.loads((release / "graph.json").read_text("utf-8"))
    concepts = {c["conceptId"]: c
                for c in json.loads((release / "concepts.json").read_text("utf-8"))["concepts"]}
    rules = {r["ruleId"]: r for r in (json.loads(line) for line in
             (release / "rules.jsonl").read_text("utf-8").splitlines() if line.strip())}
    stop = {cid for cid, c in concepts.items() if c.get("stop")}
    rule_node = {rid: str(r["provision"]["nodeId"]) for rid, r in rules.items()}
    concept_nodes: dict[str, set[str]] = defaultdict(set)
    for edge in graph["edges"]:
        if edge["relation"] == "ABOUT" and edge["target"] in concepts:
            concept_nodes[edge["target"]].add(rule_node[edge["source"]])
    if any(node not in index_of for node in rule_node.values()):
        raise ValueError("Rule provision outside the clean Tree")

    def raw() -> Iterable[tuple[str, str, str, str, Iterable[int]]]:
        for node in graph["nodes"]:
            nid, kind = str(node["id"]), str(node["type"])
            if kind == "CONCEPT" and nid not in stop:
                concept = concepts[nid]
                yield (nid, str(concept["label"]), str(concept["category"]), str(concept["label"]),
                       (index_of[t] for t in concept_nodes[nid]))
            elif kind == "RULE":
                statement = str(rules[nid]["statement"]["text"])
                yield nid, statement, "RULE", statement, (index_of[rule_node[nid]],)
            elif kind == "PROVISION":
                yield nid, path_of[nid], "PROVISION", path_of[nid], (index_of[nid],)

    entities = _merge(raw())
    key_of = {member: e.key for e in entities for member in e.members}
    edges = _edges(((str(e["source"]), str(e["target"]), str(e["relation"]))
                    for e in graph["edges"]), key_of)
    return OfficialIndexData(tuple(tree), entities, edges, name)

