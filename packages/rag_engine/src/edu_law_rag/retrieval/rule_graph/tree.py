"""Read-only view of the serving Tree that Legal Rule Graph records must quote.

Quotes are checked against ``normalizedText`` of ``citation-tree.json``. Extraction
units are the retrieval evidence families (a Clause with its Points, or an Article
without Clauses), built by the same :class:`EvidenceFamilyIndex` the retriever uses.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from edu_law_rag.retrieval.hierarchical_rag.families import EvidenceFamilyIndex
from edu_law_rag.retrieval.rule_graph.contracts import DOCUMENT_ORDER

LEGAL_NODE_TYPES = frozenset({"ARTICLE", "CLAUSE", "POINT"})
HEADED_TYPES = frozenset({"ARTICLE", "CHAPTER"})


def _heading(node: dict[str, Any]) -> str:
    """An Article's heading is the first line of its source text; a Chapter's number and name
    span the first two lines ("Chương I" / "**NHỮNG QUY ĐỊNH CHUNG**")."""
    lines = [line.strip() for line in str(node.get("sourceText") or "").splitlines()
             if line.strip()]
    if not lines:
        return ""
    taken = lines[:2] if node["nodeType"] == "CHAPTER" else lines[:1]
    return " ".join(" ".join(taken).replace("*", " ").split())


@dataclass(frozen=True)
class TreeNode:
    node_id: str
    document_id: str
    node_type: str
    parent_id: str | None
    order: int
    path: tuple[str, ...]
    text: str
    # The heading line of an Article/Chapter ("Điều 11. Cấu trúc chương trình đào tạo");
    # ``text`` joins it with the Article's own body when the Article has no Clauses.
    title: str = ""


@dataclass(frozen=True)
class Family:
    family_id: str
    document_id: str
    member_ids: tuple[str, ...]


class TreeIndex:
    def __init__(self, nodes: dict[str, TreeNode], source_sha256: str) -> None:
        self.nodes = nodes
        self.source_sha256 = source_sha256
        records: dict[str, Any] = {
            node.node_id: {"node_type": node.node_type, "parent_node_id": node.parent_id,
                           "order": node.order, "hierarchy_path": list(node.path),
                           "source_text": node.text, "document_id": node.document_id}
            for node in nodes.values()
        }
        allowed = {n.node_id for n in nodes.values() if n.node_type in LEGAL_NODE_TYPES}
        index = EvidenceFamilyIndex(records, allowed)
        self.families = {
            family_id: Family(family_id, family.document_id, family.member_node_ids)
            for family_id, family in index.families.items()
        }
        self.family_of = dict(index.family_for_node)
        self.children: dict[str, list[str]] = {}
        for node in sorted(nodes.values(), key=lambda n: (n.order, n.node_id)):
            if node.parent_id is not None:
                self.children.setdefault(node.parent_id, []).append(node.node_id)

    @classmethod
    def from_citation_tree(cls, path: Path) -> TreeIndex:
        raw = path.read_bytes()
        payload = json.loads(raw.decode("utf-8"))
        nodes = {}
        for document in payload["documents"]:
            for node in document["nodes"]:
                if node["documentId"] not in DOCUMENT_ORDER:
                    raise ValueError("Tree node is outside the locked corpus")
                nodes[node["nodeId"]] = TreeNode(
                    node_id=node["nodeId"], document_id=node["documentId"],
                    node_type=node["nodeType"], parent_id=node.get("parentNodeId"),
                    order=int(node.get("order", 0)), path=tuple(node["hierarchyPath"]),
                    text=node["normalizedText"] or "",
                    title=_heading(node) if node["nodeType"] in HEADED_TYPES else "",
                )
        return cls(nodes, hashlib.sha256(raw).hexdigest())

    def text(self, node_id: str) -> str:
        return self.nodes[node_id].text

    def heading(self, node_id: str) -> str:
        """The heading of an Article/Chapter, never its body; other nodes give their text."""
        node = self.nodes[node_id]
        return node.title or node.text

    def family_text(self, family_id: str) -> list[tuple[str, str]]:
        """``(node_id, text)`` of a family's members in reading order."""
        return [(node_id, self.text(node_id)) for node_id in self.families[family_id].member_ids]

    def context_of(self, family_id: str) -> str | None:
        """The parent Article whose lead-in frames a Clause family (quotable context)."""
        parent = self.nodes.get(self.nodes[family_id].parent_id or "")
        if parent is None or parent.node_type != "ARTICLE" or not parent.text.strip():
            return None
        return parent.node_id

    def quotable(self, family_id: str) -> tuple[str, ...]:
        """Nodes a family's records may quote: its members and its Article lead-in."""
        context = self.context_of(family_id)
        members = self.families[family_id].member_ids
        return (*members, context) if context is not None else members

    def subtree(self, node_id: str) -> list[str]:
        """``node_id`` and its descendants in reading order."""
        ordered = [node_id]
        for child in self.children.get(node_id, ()):
            ordered += self.subtree(child)
        return ordered
