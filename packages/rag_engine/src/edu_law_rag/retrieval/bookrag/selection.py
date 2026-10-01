# Ported from the source-grounded BookRAG legal adapter; see README.md.
"""Budgeted selection of tree-derived legal evidence families."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from edu_law_rag.retrieval.bookrag.families import EvidenceFamilyIndex
from edu_law_rag.retrieval.bookrag.lexical import BM25, COMMON_TERMS, tokens
from edu_law_rag.retrieval.bookrag.profile import QueryProfile


@dataclass(frozen=True)
class FamilyCandidate:
    family_id: str
    document_id: str
    score: float
    family_rank: int | None
    node_rank: int | None
    anchor_node_ids: tuple[str, ...]


class CoverageAwareSelector:
    def __init__(self, records: dict[str, Any], family_index: EvidenceFamilyIndex) -> None:
        self.records = records
        self.family_index = family_index

    def select(
        self,
        candidates: list[FamilyCandidate],
        profile: QueryProfile,
        question: str,
        context_bytes: int,
    ) -> dict[str, Any]:
        ordered = self._coverage_order(candidates, profile)
        visible: dict[str, Any] = {}
        used = 0
        selected = []
        partial = []
        deferred = []
        family_costs = {}
        for candidate in ordered:
            members = self._expanded_members(candidate, profile, question)
            additions = self._context_items(members, visible)
            full_cost = self._encoded_size(additions)
            family_costs[candidate.family_id] = full_cost
            if additions and used + full_cost <= context_bytes:
                visible.update(additions)
                used += full_cost
                selected.append(candidate.family_id)
                continue
            if not additions:
                selected.append(candidate.family_id)
                continue
            fallback_members = self._anchor_members(candidate, question)
            fallback = self._context_items(fallback_members, visible)
            fallback_cost = self._encoded_size(fallback)
            if fallback and used + fallback_cost <= context_bytes:
                visible.update(fallback)
                used += fallback_cost
                partial.append(candidate.family_id)
            else:
                deferred.append(candidate.family_id)
        visible_documents = {self.records[node_id].get("document_id") for node_id in visible}
        missing_targets = sorted(set(profile.target_documents) - visible_documents)
        return {
            "context": list(visible.values()),
            "contextBytes": used,
            "selectionTrace": {
                "selectedFamilies": selected,
                "partialFamilies": partial,
                "deferredFamilies": deferred,
                "missingTargetDocuments": missing_targets,
                "familyByteCosts": family_costs,
            },
        }

    def _coverage_order(
        self, candidates: list[FamilyCandidate], profile: QueryProfile
    ) -> list[FamilyCandidate]:
        ranked = sorted(candidates, key=lambda item: (-item.score, item.family_id))
        reserved = []
        reserved_ids = set()
        for document_id in profile.target_documents:
            match = next((item for item in ranked if item.document_id == document_id), None)
            if match is not None and match.family_id not in reserved_ids:
                reserved.append(match)
                reserved_ids.add(match.family_id)
        remaining = [item for item in ranked if item.family_id not in reserved_ids]
        return [*reserved, *remaining]

    def _expanded_members(
        self, candidate: FamilyCandidate, profile: QueryProfile, question: str
    ) -> tuple[str, ...]:
        family = self.family_index.families[candidate.family_id]
        relevant_ancestors = self._relevant_ancestors(family.root_node_id, question)
        if profile.exhaustive_family:
            return tuple(dict.fromkeys([*relevant_ancestors, *family.member_node_ids]))
        selected = {family.root_node_id}
        for anchor in candidate.anchor_node_ids:
            selected.add(anchor)
        if family.point_node_ids and question:
            point_index = BM25(
                {
                    node_id: " / ".join(self.records[node_id].get("hierarchy_path", []))
                    + " "
                    + self.records[node_id].get("source_text", "")
                    for node_id in family.point_node_ids
                }
            )
            ranking, scores = point_index.rank(question)
            selected.update(node_id for node_id in ranking[:4] if scores[node_id] > 0)
        return tuple(
            dict.fromkeys(
                [
                    *relevant_ancestors,
                    *(node_id for node_id in family.member_node_ids if node_id in selected),
                ]
            )
        )

    def _anchor_members(self, candidate: FamilyCandidate, question: str) -> tuple[str, ...]:
        selected = {candidate.family_id}
        for anchor in candidate.anchor_node_ids:
            selected.add(anchor)
        family = self.family_index.families[candidate.family_id]
        return tuple(
            dict.fromkeys(
                [
                    *self._relevant_ancestors(candidate.family_id, question),
                    *(node_id for node_id in family.member_node_ids if node_id in selected),
                ]
            )
        )

    def _relevant_ancestors(self, node_id: str, question: str) -> tuple[str, ...]:
        query_terms = {
            term for term in tokens(question) if term not in COMMON_TERMS and len(term) >= 3
        }
        ancestors = self.family_index.ancestor_chain(node_id)[:-1]
        return tuple(
            ancestor
            for ancestor in ancestors
            if query_terms
            & {
                term
                for term in tokens(self.records[ancestor].get("source_text", ""))
                if term not in COMMON_TERMS and len(term) >= 3
            }
        )

    def _context_items(self, node_ids: Any, visible: Any) -> Any:
        return {
            node_id: {
                "nodeId": node_id,
                "path": self.records[node_id].get("hierarchy_path", []),
                "text": self.records[node_id].get("source_text", ""),
                "provenance": self.records[node_id].get("provenance", {}),
            }
            for node_id in node_ids
            if node_id not in visible
        }

    @staticmethod
    def _encoded_size(items: dict[str, Any]) -> int:
        if not items:
            return 0
        return len(json.dumps(list(items.values()), ensure_ascii=False).encode())
