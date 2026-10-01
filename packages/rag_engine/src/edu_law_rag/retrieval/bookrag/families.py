# Ported from the source-grounded BookRAG legal adapter; see README.md.
"""Tree-derived evidence families for legal retrieval."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import Any

from edu_law_rag.retrieval.bookrag.lexical import BM25


@dataclass(frozen=True)
class EvidenceFamily:
    family_id: str
    root_node_id: str
    document_id: str
    member_node_ids: tuple[str, ...]
    point_node_ids: tuple[str, ...]
    text: str


class EvidenceFamilyIndex:
    def __init__(
        self, records: dict[str, Any], allowed: set[str], *, include_ancestor_text: bool = False
    ) -> None:
        self.records = records
        self.allowed = allowed
        children = defaultdict(list)
        for node_id in allowed:
            children[records[node_id].get("parent_node_id")].append(node_id)
        for siblings in children.values():
            siblings.sort(key=lambda node_id: self._order_key(node_id))
        roots = set()
        self.family_for_node = {}
        for node_id in sorted(allowed):
            record = records[node_id]
            parent = record.get("parent_node_id")
            root = parent if record.get("node_type") == "POINT" and parent in allowed else node_id
            roots.add(root)
            self.family_for_node[node_id] = root
        self.families = {}
        for root in sorted(roots):
            points = tuple(
                node_id
                for node_id in children[root]
                if records[node_id].get("node_type") == "POINT"
            )
            members = tuple(dict.fromkeys([root, *points]))
            ancestor_text = []
            if include_ancestor_text:
                parent = records[root].get("parent_node_id")
                while parent in records and parent in allowed:
                    ancestor_text.append(records[parent].get("source_text", ""))
                    parent = records[parent].get("parent_node_id")
                ancestor_text.reverse()
            text = "\n".join(
                [
                    " / ".join(records[root].get("hierarchy_path", [])),
                    *ancestor_text,
                    *(records[node_id].get("source_text", "") for node_id in members),
                ]
            )
            self.families[root] = EvidenceFamily(
                family_id=root,
                root_node_id=root,
                document_id=records[root].get("document_id", ""),
                member_node_ids=members,
                point_node_ids=points,
                text=text,
            )
            for node_id in points:
                self.family_for_node[node_id] = root
        self.index = BM25({family_id: family.text for family_id, family in self.families.items()})

    def _order_key(self, node_id: str) -> Any:
        record = self.records[node_id]
        return (record.get("order", 0), node_id)

    def ancestor_chain(self, node_id: str) -> list[str]:
        chain = [node_id]
        parent = self.records[node_id].get("parent_node_id")
        while parent in self.records and parent in self.allowed:
            chain.append(parent)
            parent = self.records[parent].get("parent_node_id")
        return list(reversed(chain))

    def rank(self, question: str) -> list[str]:
        ranking, _ = self.index.rank(question)
        return ranking

    def rank_with_scores(self, question: str) -> Any:
        return self.index.rank(question)
