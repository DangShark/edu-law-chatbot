# Ported from the source-grounded HierarchicalRAG legal adapter; see README.md.
"""Budgeted selection of tree-derived legal evidence families."""

from __future__ import annotations

import json
from collections.abc import Iterator
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from edu_law_rag.retrieval.hierarchical_rag.families import EvidenceFamilyIndex
from edu_law_rag.retrieval.hierarchical_rag.lexical import COMMON_TERMS, tokens
from edu_law_rag.retrieval.hierarchical_rag.profile import QueryProfile


@dataclass(frozen=True)
class FamilyCandidate:
    family_id: str
    document_id: str
    score: float
    family_rank: int | None
    node_rank: int | None
    anchor_node_ids: tuple[str, ...]


class SelectionPolicy(StrEnum):
    FUSED = "FUSED"
    FACET_COVERAGE = "FACET_COVERAGE"


class HierarchyOrder(StrEnum):
    """LEGACY demotes every article lead-in; RELEVANCE_V1 is ADR-0098.

    RELEVANCE_V1 demotes only bare article titles and presents selected families
    in merged relevance order; document coverage still reserves budget.
    """

    LEGACY = "LEGACY"
    RELEVANCE_V1 = "RELEVANCE_V1"


@dataclass(frozen=True)
class FacetRanking:
    query: str
    family_ids: tuple[str, ...]


class CoverageAwareSelector:
    def __init__(
        self, records: dict[str, Any], family_index: EvidenceFamilyIndex,
        *, order: HierarchyOrder = HierarchyOrder.LEGACY,
    ) -> None:
        self.records = records
        self.family_index = family_index
        self.order = HierarchyOrder(order)

    def demoted(self, family_id: str) -> bool:
        """Families packed and shown only after direct proof."""
        if self.order is HierarchyOrder.RELEVANCE_V1:
            return self.family_index.is_bare_support_heading(family_id)
        return self.family_index.is_support_heading(family_id)

    def select(
        self,
        candidates: list[FamilyCandidate],
        profile: QueryProfile,
        question: str,
        context_bytes: int,
        *,
        policy: SelectionPolicy = SelectionPolicy.FUSED,
        facets: tuple[FacetRanking, ...] = (),
    ) -> dict[str, Any]:
        policy = SelectionPolicy(policy)
        visible: dict[str, Any] = {}
        coverage = [0.0] * len(facets)
        gains: list[dict[str, Any]] = []
        effective = policy if len(facets) >= 2 else SelectionPolicy.FUSED
        ordered = self._coverage_order(candidates, profile)
        sequence = (
            self._facet_order(ordered, profile, facets, visible, coverage, gains, context_bytes)
            if effective == SelectionPolicy.FACET_COVERAGE
            else iter(ordered)
        )
        used = 0
        selected = []
        partial: list[str] = []
        deferred = []
        family_costs = {}
        for candidate in sequence:
            family = self.family_index.families[candidate.family_id]
            members = family.member_node_ids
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
            # A clause and its points form one legal proof group. Never present
            # only its root as if the required qualifications survived packing.
            deferred.append(candidate.family_id)
        # Supporting headings are optional and cannot displace direct proof.
        for candidate in ordered:
            if candidate.family_id not in selected:
                continue
            ancestors = self._relevant_ancestors(candidate.family_id, question)
            for ancestor in ancestors:
                additions = self._context_items((ancestor,), visible)
                cost = self._encoded_size(additions)
                if used + cost <= context_bytes:
                    visible.update(additions)
                    used += cost
        visible_documents = {self.records[node_id].get("document_id") for node_id in visible}
        missing_targets = sorted(set(profile.target_documents) - visible_documents)
        return {
            "context": list(visible.values()),
            "contextBytes": used,
            "serializedContextBytes": len(
                json.dumps(list(visible.values()), ensure_ascii=False).encode()
            ),
            "selectionTrace": {
                "selectedFamilies": selected,
                "partialFamilies": partial,
                "deferredFamilies": deferred,
                "missingTargetDocuments": missing_targets,
                "familyByteCosts": family_costs,
                "budgetAccounting": "UTF8_TEXT_ONLY",
                "atomicFamilies": True,
                "selectionPolicy": effective.value,
                "requestedSelectionPolicy": policy.value,
                "facetQueries": [facet.query for facet in facets],
                "facetCoverageProxy": coverage,
                "facetSelectionGains": gains,
            },
        }

    def _facet_order(
        self,
        ordered: list[FamilyCandidate],
        profile: QueryProfile,
        facets: tuple[FacetRanking, ...],
        visible: dict[str, Any],
        coverage: list[float],
        gains: list[dict[str, Any]],
        budget: int,
    ) -> Iterator[FamilyCandidate]:
        candidate_ids = {item.family_id for item in ordered}
        queries = [facet.query.strip() for facet in facets]
        if not all(queries) or len(set(queries)) != len(queries):
            raise ValueError("Facet ranking queries must be distinct and nonempty")
        utilities = []
        for facet in facets:
            if (
                len(set(facet.family_ids)) != len(facet.family_ids)
                or not set(facet.family_ids) <= candidate_ids
            ):
                raise ValueError("Facet ranking contains duplicate or unknown families")
            utilities.append({name: 1 / (rank + 1) for rank, name in enumerate(facet.family_ids)})
        pending = list(ordered)
        reservations = []
        for document in profile.target_documents:
            match = next((item for item in ordered if item.document_id == document), None)
            if match is not None and match not in reservations:
                reservations.append(match)
        while pending:
            if reservations:
                candidate = reservations.pop(0)
            else:
                used = self._encoded_size(visible)
                affordable = [
                    item
                    for item in pending
                    if used
                    + self._encoded_size(
                        self._context_items(
                            self.family_index.families[item.family_id].member_node_ids, visible
                        )
                    )
                    <= budget
                ]
                if not affordable:
                    yield from pending
                    return
                candidate = min(
                    affordable,
                    key=lambda item: (
                        self.demoted(item.family_id),
                        -sum(
                            max(utility.get(item.family_id, 0) - current, 0)
                            for utility, current in zip(utilities, coverage, strict=True)
                        ),
                        -item.score,
                        item.family_id,
                    ),
                )
            pending.remove(candidate)
            yield candidate
            # The caller packs atomically before resuming this iterator. A
            # deferred family must never improve the rank-based coverage proxy.
            if all(
                node in visible
                for node in self.family_index.families[candidate.family_id].member_node_ids
            ):
                before = sum(coverage)
                for index, utility in enumerate(utilities):
                    coverage[index] = max(coverage[index], utility.get(candidate.family_id, 0))
                gains.append({"familyId": candidate.family_id, "gain": sum(coverage) - before})

    def _coverage_order(
        self, candidates: list[FamilyCandidate], profile: QueryProfile
    ) -> list[FamilyCandidate]:
        ranked = sorted(
            candidates,
            key=lambda item: (
                self.demoted(item.family_id),
                -item.score,
                item.family_id,
            ),
        )
        reserved = []
        reserved_ids = set()
        for document_id in profile.target_documents:
            match = next((item for item in ranked if item.document_id == document_id), None)
            if match is not None and match.family_id not in reserved_ids:
                reserved.append(match)
                reserved_ids.add(match.family_id)
        remaining = [item for item in ranked if item.family_id not in reserved_ids]
        return [*reserved, *remaining]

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
        return sum(len(item["text"].encode("utf-8")) for item in items.values())
