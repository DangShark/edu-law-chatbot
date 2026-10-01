# Ported from the source-grounded BookRAG legal adapter; see README.md.
"""Paper-style BookRAG operators over the frozen legal Tree/Graph/Mapping."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, replace
from typing import Any

import networkx as nx
import numpy as np

from edu_law_rag.retrieval.bookrag.families import EvidenceFamilyIndex
from edu_law_rag.retrieval.bookrag.profile import profile_question
from edu_law_rag.retrieval.bookrag.selection import CoverageAwareSelector, FamilyCandidate
from edu_law_rag.retrieval.bookrag.vectors import EmbeddingStore, stable_id

RELATION_WEIGHTS = {
    "REGULATES": 0.9,
    "DEFINED_IN": 0.8,
    "APPLIES_TO": 1.0,
    "REFERS_TO": 0.7,
    "SUPERSEDES": 0.9,
    "EXCEPTION_TO": 1.1,
}
RECIPROCAL_RELATIONS = {"REGULATES", "DEFINED_IN", "APPLIES_TO"}


@dataclass(frozen=True)
class QueryRanking:
    family_ids: tuple[str, ...]
    dense_scores: dict[str, float]
    graph_scores: dict[str, float]
    skyline_layers: dict[str, int]
    seed_entities: tuple[str, ...]
    scope_entities: tuple[str, ...]


def minmax(values: dict[str, float]) -> dict[str, float]:
    if not values:
        return {}
    low, high = (min(values.values()), max(values.values()))
    if high <= low:
        return {key: 1.0 for key in values}
    return {key: (value - low) / (high - low) for key, value in values.items()}


def skyline_rank(
    scores: dict[str, tuple[float, float]], limit: int
) -> tuple[list[str], dict[str, int]]:
    """Return deterministic Pareto layers over (graph, text) relevance."""
    remaining = set(scores)
    ordered: list[str] = []
    layers = {}
    layer = 0
    while remaining and len(ordered) < limit:
        front = []
        for item in remaining:
            point = scores[item]
            dominated = any(
                other != item
                and scores[other][0] >= point[0]
                and (scores[other][1] >= point[1])
                and (scores[other] != point)
                for other in remaining
            )
            if not dominated:
                front.append(item)
        front.sort(
            key=lambda item: (-(scores[item][0] + scores[item][1]), -max(scores[item]), item)
        )
        for item in front:
            if len(ordered) >= limit:
                break
            ordered.append(item)
            layers[item] = layer
        remaining.difference_update(front)
        layer += 1
    return (ordered, layers)


def scoped_personalized_pagerank(
    graph: nx.DiGraph,
    seeds: dict[str, float],
    *,
    hops: int = 2,
    cap: int = 256,
    alpha: float = 0.85,
) -> tuple[dict[str, float], tuple[str, ...]]:
    positive = {key: value for key, value in seeds.items() if value > 0}
    # The measured source algorithm retains every seed. The cap bounds neighbor expansion,
    # not seed admission: truncating seeds changes evidence selection and loses coverage.
    scope = set(positive) & set(graph)
    frontier = set(scope)
    undirected = graph.to_undirected(as_view=True)
    for _ in range(hops):
        candidates = {
            neighbor
            for node in frontier
            if node in undirected
            for neighbor in undirected.neighbors(node)
            if neighbor not in scope
        }
        room = max(0, cap - len(scope))
        frontier = set(sorted(candidates)[:room])
        scope.update(frontier)
        if not frontier or len(scope) >= cap:
            break
    if not scope:
        return ({}, ())
    local = graph.subgraph(scope).copy()
    personalization = {node: positive.get(node, 0.0) for node in local}
    total = sum(personalization.values())
    if total <= 0:
        return ({}, tuple(sorted(scope)))
    personalization = {node: score / total for node, score in personalization.items()}
    ranking = nx.pagerank(
        local,
        alpha=alpha,
        personalization=personalization,
        dangling=personalization,
        weight="weight",
        max_iter=200,
        tol=1e-10,
    )
    return (ranking, tuple(sorted(scope)))


class PaperStyleRetriever:
    """BookRAG operator implementation with no access to evaluation labels."""

    def __init__(
        self,
        records: dict[str, Any],
        allowed: set[str],
        bundle: dict[str, Any],
        embeddings: EmbeddingStore,
    ) -> None:
        self.records = records
        self.allowed = allowed
        self.bundle = bundle
        self.embeddings = embeddings
        self.family_index = EvidenceFamilyIndex(records, allowed, include_ancestor_text=True)
        self.selector = CoverageAwareSelector(records, self.family_index)
        self.family_ids = sorted(self.family_index.families)
        self.entity_ids = sorted(
            (key for key, value in bundle["entities"].items() if value["type"] != "DOCUMENT")
        )
        self.family_matrix = embeddings.matrix("families", self.family_ids)
        self.entity_matrix = embeddings.matrix("entities", self.entity_ids)
        self.document_ids = {records[node_id].get("document_id", "") for node_id in allowed} - {""}
        self.entity_families = {}
        self.family_entities = defaultdict(set)
        for entity_id, node_ids in bundle["mapping"].items():
            families = {
                self.family_index.family_for_node[node_id]
                for node_id in node_ids
                if node_id in self.family_index.family_for_node
            }
            self.entity_families[entity_id] = families
            for family_id in families:
                self.family_entities[family_id].add(entity_id)
        self.graph = self._build_graph()

    def _build_graph(self) -> nx.DiGraph:
        graph = nx.DiGraph()
        graph.add_nodes_from(self.bundle["entities"])
        for source, target, relation, _ in sorted(
            self.bundle["edges"], key=lambda value: (value[0], value[1], value[2])
        ):
            weight = RELATION_WEIGHTS.get(relation, 0.5)
            current = graph.get_edge_data(source, target, {}).get("weight", 0.0)
            graph.add_edge(source, target, weight=current + weight)
            if relation in RECIPROCAL_RELATIONS:
                reverse = graph.get_edge_data(target, source, {}).get("weight", 0.0)
                graph.add_edge(target, source, weight=reverse + weight)
        return graph

    def _dense_scores(
        self, query: str, collection: str, ids: list[str], matrix: np.ndarray
    ) -> dict[str, float]:
        vector = self.embeddings.vector("queries", stable_id(query))
        values = matrix @ vector
        return {item_id: float(values[index]) for index, item_id in enumerate(ids)}

    def rank_families(
        self,
        query: str,
        entity_query: str,
        allowed_families: set[str],
        *,
        dense_limit: int = 40,
        entity_limit: int = 12,
        output_limit: int = 24,
        enforce_graph_scope: bool = False,
    ) -> QueryRanking:
        dense_all = self._dense_scores(query, "families", self.family_ids, self.family_matrix)
        dense_rank = sorted(allowed_families, key=lambda key: (-dense_all[key], key))[:dense_limit]
        entity_all = self._dense_scores(
            entity_query, "entities", self.entity_ids, self.entity_matrix
        )
        eligible_entities = self.entity_ids
        graph = self.graph
        if enforce_graph_scope and allowed_families != set(self.family_ids):
            eligible_entities = [
                key
                for key in self.entity_ids
                if self.entity_families.get(key, set()) & allowed_families
            ]
            allowed_nodes = set(eligible_entities)
            documents = {self.family_index.families[key].document_id for key in allowed_families}
            allowed_nodes.update(
                key
                for key, node in self.bundle["entities"].items()
                if node["type"] == "DOCUMENT" and node.get("document_id") in documents
            )
            graph = nx.DiGraph()
            graph.add_nodes_from(allowed_nodes)
            for source, target, relation, evidence in self.bundle["edges"]:
                if source not in allowed_nodes or target not in allowed_nodes:
                    continue
                if not any(
                    self.family_index.family_for_node.get(node) in allowed_families
                    for node in evidence
                ):
                    continue
                weight = RELATION_WEIGHTS.get(relation, 0.5)
                current = graph.get_edge_data(source, target, {}).get("weight", 0.0)
                graph.add_edge(source, target, weight=current + weight)
                if relation in RECIPROCAL_RELATIONS:
                    current = graph.get_edge_data(target, source, {}).get("weight", 0.0)
                    graph.add_edge(target, source, weight=current + weight)
        entity_rank = sorted(eligible_entities, key=lambda key: (-entity_all[key], key))[
            :entity_limit
        ]
        entity_norm = minmax({key: entity_all[key] for key in entity_rank})
        family_norm = minmax({key: dense_all[key] for key in dense_rank})
        seeds: dict[str, float] = defaultdict(float)
        for entity_id, score in entity_norm.items():
            seeds[entity_id] += score + 0.01
        for family_id, score in family_norm.items():
            for entity_id in self.family_entities.get(family_id, ()):
                seeds[entity_id] += 0.15 * (score + 0.01)
        ppr, scope = scoped_personalized_pagerank(graph, dict(seeds))
        graph_raw: dict[str, float] = defaultdict(float)
        for entity_id, score in ppr.items():
            families = self.entity_families.get(entity_id, set()) & allowed_families
            for family_id in families:
                graph_raw[family_id] += score / max(1, len(families))
        graph_norm = minmax(dict(graph_raw))
        candidates = set(dense_rank) | set(graph_norm)
        points = {
            family_id: (graph_norm.get(family_id, 0.0), family_norm.get(family_id, 0.0))
            for family_id in candidates
        }
        ranking, layers = skyline_rank(points, output_limit)
        return QueryRanking(
            family_ids=tuple(ranking),
            dense_scores={key: dense_all[key] for key in ranking},
            graph_scores={key: graph_norm.get(key, 0.0) for key in ranking},
            skyline_layers=layers,
            seed_entities=tuple(sorted(seeds, key=lambda key: (-seeds[key], key))[:entity_limit]),
            scope_entities=scope,
        )

    def retrieve(
        self,
        question: str,
        plan: dict[str, Any],
        *,
        family_limit: int = 24,
        context_bytes: int = 36000,
        document_ids: tuple[str, ...] = (),
    ) -> dict[str, Any]:
        question = " ".join(question.split())
        plan = {
            **plan,
            "subqueries": [" ".join(item.split()) for item in plan.get("subqueries", [])],
        }
        subqueries = list(dict.fromkeys([question, *plan.get("subqueries", [])]))
        entities_text = " ".join(plan.get("entities", []))
        expanded = " ".join(subqueries)
        profile = profile_question(expanded, self.document_ids, resolve_document_aliases=True)
        if document_ids:
            if not set(document_ids) <= self.document_ids:
                raise ValueError("Unknown BookRAG document scope")
            profile = replace(profile, target_documents=document_ids, explicit_document_filter=True)
        allowed_families = {
            family_id
            for family_id, family in self.family_index.families.items()
            if not profile.explicit_document_filter
            or family.document_id in profile.target_documents
        }
        per_query = []
        merged: dict[str, float] = defaultdict(float)
        anchors = defaultdict(list)
        for query in subqueries:
            entity_query = f"{query} {entities_text}".strip()
            ranking = self.rank_families(
                query,
                entity_query,
                allowed_families,
                output_limit=family_limit,
                enforce_graph_scope=bool(document_ids),
            )
            per_query.append((query, entity_query, ranking))
            for index, family_id in enumerate(ranking.family_ids):
                merged[family_id] += 1.0 / (20 + index)
                anchors[family_id].append(family_id)
        merged_rank = sorted(merged, key=lambda key: (-merged[key], key))
        candidates = [
            FamilyCandidate(
                family_id=family_id,
                document_id=self.family_index.families[family_id].document_id,
                score=merged[family_id],
                family_rank=index,
                node_rank=None,
                anchor_node_ids=tuple(anchors[family_id][:1]),
            )
            for index, family_id in enumerate(merged_rank[:family_limit])
        ]
        selection = self.selector.select(candidates, profile, profile.content_query, context_bytes)
        ranked_nodes = list(
            dict.fromkeys(
                node_id
                for family_id in merged_rank
                for node_id in self.family_index.families[family_id].member_node_ids
            )
        )
        partial = selection["selectionTrace"]["partialFamilies"]
        deferred = selection["selectionTrace"]["deferredFamilies"]
        trace = [
            {
                "query": query,
                "entityQuery": entity_query,
                "familyIds": list(ranking.family_ids),
                "seedEntityIds": list(ranking.seed_entities),
                "scopeEntityCount": len(ranking.scope_entities),
                "scores": [
                    {
                        "familyId": family_id,
                        "dense": ranking.dense_scores[family_id],
                        "graph": ranking.graph_scores[family_id],
                        "skylineLayer": ranking.skyline_layers[family_id],
                    }
                    for family_id in ranking.family_ids
                ],
            }
            for query, entity_query, ranking in per_query
        ]
        return {
            "rankedNodeIds": ranked_nodes,
            "rankedFamilyIds": merged_rank,
            "context": selection["context"],
            "contextBytes": selection["contextBytes"],
            "graphTrace": trace,
            "selectionTrace": selection["selectionTrace"],
            "groupCompleteness": {
                "complete": not partial and (not deferred),
                "selectedGroupCount": len(selection["selectionTrace"]["selectedFamilies"]),
                "incompleteGroups": sorted([*partial, *deferred]),
                "unexpandedLargeGroups": [],
                "selectedLargeSubsets": sorted(partial),
                "unexpandedWeakGroups": [],
            },
            "queryProfile": {
                "targetDocuments": list(profile.target_documents),
                "explicitDocumentFilter": profile.explicit_document_filter,
                "contentQuery": profile.content_query,
                "comparison": profile.comparison,
                "enumeration": profile.enumeration,
                "threshold": profile.threshold,
                "exception": profile.exception,
            },
            "config": {
                "strategy": "bookrag_paper_style_v1",
                "plannerCategory": plan.get("category"),
                "subqueryCount": len(subqueries),
                "denseFamilyLimit": 40,
                "entityLimit": 12,
                "familyCandidateLimit": family_limit,
                "contextByteLimit": context_bytes,
                "pprAlpha": 0.85,
                "pprHops": 2,
                "pprScopeCap": 256,
                "skyline": True,
                "embedding": self.embeddings.manifest,
            },
        }
