# Ported from the source-grounded HierarchicalRAG legal adapter; see README.md.
"""Paper-style HierarchicalRAG operators over the frozen legal Tree/Graph/Mapping."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass, replace
from enum import StrEnum
from pathlib import Path
from typing import Any

import networkx as nx
import numpy as np
import yaml

from edu_law_rag.retrieval.hierarchical_rag.families import EvidenceFamilyIndex
from edu_law_rag.retrieval.hierarchical_rag.profile import QueryProfile, profile_question
from edu_law_rag.retrieval.hierarchical_rag.selection import (
    CoverageAwareSelector,
    FacetRanking,
    FamilyCandidate,
    HierarchyOrder,
    SelectionPolicy,
)
from edu_law_rag.retrieval.hierarchical_rag.vectors import EmbeddingStore, stable_id

RELATION_WEIGHTS = {
    "REGULATES": 0.9,
    "DEFINED_IN": 0.8,
    "APPLIES_TO": 1.0,
    "REFERS_TO": 0.7,
    "SUPERSEDES": 0.9,
    "EXCEPTION_TO": 1.1,
    # ADR-0100: fixed before measurement; the cross-version link is symmetric.
    "CORRESPONDS_TO": 1.0,
}
RECIPROCAL_RELATIONS = {"REGULATES", "DEFINED_IN", "APPLIES_TO", "CORRESPONDS_TO"}
HIERARCHICAL_RAG_RANKING_CONFIG = Path("configs/retrieval/hierarchical-rag-ranking-v1.yaml")


# (subquery, regulations of the question) → regulations the subquery may retrieve from.
SubqueryScope = Callable[[str, tuple[str, ...]], tuple[str, ...]]


class HierarchicalRAGRankingProfile(StrEnum):
    """SKYLINE_LEGACY is the paper-style fusion; GRAPH_PRIOR_V1 is ADR-0101."""

    SKYLINE_LEGACY = "SKYLINE_LEGACY"
    GRAPH_PRIOR_V1 = "GRAPH_PRIOR_V1"


@dataclass(frozen=True)
class RankingSettings:
    """ADR-0101 knobs; the defaults reproduce the legacy skyline behavior exactly.

    graph_weight (β) adds the normalized PPR score to the text score; question and
    subquery weights scale each planner query's contribution when rankings merge;
    correspondence_weight (λ) lets a family pull its CORRESPONDS_TO counterparts in
    the other target regulations of a multi-regulation comparison.
    """

    profile: HierarchicalRAGRankingProfile = HierarchicalRAGRankingProfile.SKYLINE_LEGACY
    graph_weight: float = 0.0
    question_weight: float = 1.0
    subquery_weight: float = 1.0
    correspondence_weight: float = 0.0
    graph_pool: bool = False

    @classmethod
    def load(cls, root: Path) -> RankingSettings:
        """The dev-selected GRAPH_PRIOR_V1 weights (ADR-0101 receipt in the YAML)."""
        payload = yaml.safe_load(
            (root / HIERARCHICAL_RAG_RANKING_CONFIG).read_text(encoding="utf-8")
        )
        return cls(
            profile=HierarchicalRAGRankingProfile(payload["profile"]),
            graph_weight=float(payload["graphWeight"]),
            question_weight=float(payload["questionWeight"]),
            subquery_weight=float(payload["subqueryWeight"]),
            correspondence_weight=float(payload["correspondenceWeight"]),
            graph_pool=bool(payload.get("graphPool", False)),
        )

    def __post_init__(self) -> None:
        values = (self.graph_weight, self.question_weight, self.subquery_weight,
                  self.correspondence_weight)
        if any(value < 0 for value in values) or self.question_weight == 0:
            raise ValueError("Ranking weights must be non-negative; question weight positive")
        legacy = (0.0, 1.0, 1.0, 0.0)
        if self.profile is HierarchicalRAGRankingProfile.SKYLINE_LEGACY and (
            values != legacy or self.graph_pool
        ):
            raise ValueError("SKYLINE_LEGACY takes no ADR-0101 weights")


def ranking_bundle_path(root: Path) -> Path:
    """The bundle the selected GRAPH_PRIOR_V1 settings were measured on (ADR-0102)."""
    payload = yaml.safe_load((root / HIERARCHICAL_RAG_RANKING_CONFIG).read_text(encoding="utf-8"))
    path = Path(payload["bundlePath"])
    if path.is_absolute() or ".." in path.parts or path.parts[:2] != ("data", "indexes"):
        raise ValueError("Ranking bundle must be a relative path under data/indexes")
    return path


def prior_rank(
    scores: dict[str, tuple[float, float]], limit: int, graph_weight: float,
) -> tuple[list[str], dict[str, int]]:
    """Text-first order with a bounded graph prior over (graph, text) relevance."""
    ordered = sorted(
        scores, key=lambda item: (-(scores[item][1] + graph_weight * scores[item][0]), item)
    )[:limit]
    return (ordered, {item: index for index, item in enumerate(ordered)})


def pooled_rank(
    scores: dict[str, tuple[float, float]], limit: int, graph_weight: float,
) -> tuple[list[str], dict[str, int]]:
    """ADR-0101 D2: the text-first head, then skyline (graph-found) families it left out.

    The result can hold up to 2 x limit families; ordering of the head is unchanged.
    """
    head, _ = prior_rank(scores, limit, graph_weight)
    kept = set(head)
    ordered = [*head, *(item for item in skyline_rank(scores, limit)[0] if item not in kept)]
    return (ordered, {item: index for index, item in enumerate(ordered)})


@dataclass(frozen=True)
class TextScores:
    """Text_Reasoning of one query: dense and BM25 family rankings fused by RRF."""

    dense_all: dict[str, float]
    dense_rank: list[str]
    lexical_rank: list[str]
    text_norm: dict[str, float]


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
    """HierarchicalRAG operator implementation with no access to evaluation labels."""

    def __init__(
        self,
        records: dict[str, Any],
        allowed: set[str],
        bundle: dict[str, Any],
        embeddings: EmbeddingStore,
        *,
        selection_policy: SelectionPolicy = SelectionPolicy.FUSED,
        hierarchy_order: HierarchyOrder = HierarchyOrder.LEGACY,
        ranking: RankingSettings | None = None,
        document_filter: bool = True,
        subquery_scope: SubqueryScope | None = None,
    ) -> None:
        """``document_filter=False`` is the ADR-0111 E3 ``NO_DOC_FILTER`` ablation: neither the
        caller scope nor regulations named in the question restrict retrieval.
        ``subquery_scope`` (``ADAPTIVE_HIERARCHICAL_RAG_VERSION_SCOPE=SUBQUERY_V1``) maps a
        subquery and
        the question's regulations to the regulations that subquery may retrieve from."""
        self.document_filter = document_filter
        self.subquery_scope = subquery_scope
        self.ranking = ranking or RankingSettings()
        self.records = records
        self.allowed = allowed
        self.bundle = bundle
        self.embeddings = embeddings
        self.selection_policy = SelectionPolicy(selection_policy)
        self.family_index = EvidenceFamilyIndex(records, allowed, include_ancestor_text=True)
        self.selector = CoverageAwareSelector(records, self.family_index, order=hierarchy_order)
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
        self.family_correspondents = self._family_correspondents()

    def _family_correspondents(self) -> dict[str, set[str]]:
        """Cross-version family links from PROVISION-level CORRESPONDS_TO edges (ADR-0100)."""
        links: dict[str, set[str]] = defaultdict(set)
        entities = self.bundle["entities"]
        for source, target, relation, _ in self.bundle["edges"]:
            if relation != "CORRESPONDS_TO" or entities[source]["type"] != "PROVISION":
                continue
            for left in self.entity_families.get(source, ()):
                for right in self.entity_families.get(target, ()):
                    families = self.family_index.families
                    if families[left].document_id != families[right].document_id:
                        links[left].add(right)
                        links[right].add(left)
        return dict(links)

    def _add_correspondence(
        self, merged: dict[str, float], anchors: dict[str, list[str]], targets: set[str],
    ) -> None:
        """λ·(best counterpart score) in another target regulation (graph traversal).

        A counterpart absent from every query ranking is admitted by the edge itself,
        so a provision found in one version can bring its unranked version elsewhere.
        """
        snapshot = dict(merged)
        families = self.family_index.families
        bonus: dict[str, tuple[float, str]] = {}
        for family_id, score in snapshot.items():
            for other in self.family_correspondents.get(family_id, ()):
                document = families[other].document_id
                if document not in targets or document == families[family_id].document_id:
                    continue
                if score > bonus.get(other, (0.0, ""))[0]:
                    bonus[other] = (score, family_id)
        for family_id, (score, _) in sorted(bonus.items()):
            merged[family_id] += self.ranking.correspondence_weight * score
            if not anchors[family_id]:
                anchors[family_id].append(family_id)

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

    def text_scores(
        self, query: str, allowed_families: set[str], *, dense_limit: int = 40,
    ) -> TextScores:
        dense_all = self._dense_scores(query, "families", self.family_ids, self.family_matrix)
        dense_rank = sorted(allowed_families, key=lambda key: (-dense_all[key], key))[:dense_limit]
        lexical_rank, lexical_scores = self.family_index.rank_with_scores(query)
        lexical_rank = [
            key for key in lexical_rank if key in allowed_families and lexical_scores[key] > 0
        ][:dense_limit]
        text_rrf: dict[str, float] = defaultdict(float)
        for ranking in (dense_rank, lexical_rank):
            for index, family_id in enumerate(ranking):
                text_rrf[family_id] += 1.0 / (20 + index)
        return TextScores(dense_all, dense_rank, lexical_rank, minmax(dict(text_rrf)))

    def query_scope(
        self, question: str, plan: dict[str, Any], document_ids: tuple[str, ...] = (),
    ) -> tuple[list[str], QueryProfile, set[str]]:
        """Normalized queries (question first), the question profile and allowed families."""
        question = " ".join(question.split())
        planner_queries = [" ".join(item.split()) for item in plan.get("subqueries", [])]
        subqueries = list(dict.fromkeys([question, *planner_queries]))
        profile = profile_question(
            " ".join(subqueries), self.document_ids,
            resolve_document_aliases=self.document_filter,
        )
        if document_ids and self.document_filter:
            if not set(document_ids) <= self.document_ids:
                raise ValueError("Unknown HierarchicalRAG document scope")
            profile = replace(profile, target_documents=document_ids, explicit_document_filter=True)
        allowed_families = {
            family_id
            for family_id, family in self.family_index.families.items()
            if not profile.explicit_document_filter
            or family.document_id in profile.target_documents
        }
        return subqueries, profile, allowed_families

    def subquery_families(
        self, query: str, profile: QueryProfile, allowed_families: set[str],
    ) -> set[str]:
        """``M_V(e | V_s)`` (ADR-0111 VER-002): narrow the question scope to the subquery's
        regulations. Without an injected scope or an explicit question scope it is unchanged."""
        if self.subquery_scope is None or not profile.explicit_document_filter:
            return allowed_families
        scope = set(self.subquery_scope(query, profile.target_documents))
        return {family_id for family_id in allowed_families
                if self.family_index.families[family_id].document_id in scope}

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
        text = self.text_scores(query, allowed_families, dense_limit=dense_limit)
        dense_all, dense_rank, lexical_rank, text_norm = (
            text.dense_all, text.dense_rank, text.lexical_rank, text.text_norm)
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
        candidates = set(dense_rank) | set(lexical_rank) | set(graph_norm)
        points = {
            family_id: (graph_norm.get(family_id, 0.0), text_norm.get(family_id, 0.0))
            for family_id in candidates
        }
        if self.ranking.profile is HierarchicalRAGRankingProfile.GRAPH_PRIOR_V1:
            rank = pooled_rank if self.ranking.graph_pool else prior_rank
            ranking, layers = rank(points, output_limit, self.ranking.graph_weight)
        else:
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
        subqueries, profile, allowed_families = self.query_scope(question, plan, document_ids)
        entities_text = " ".join(plan.get("entities", []))
        per_query = []
        for query in subqueries:
            entity_query = f"{query} {entities_text}".strip()
            allowed = self.subquery_families(query, profile, allowed_families)
            ranking = self.rank_families(
                query,
                entity_query,
                allowed,
                output_limit=family_limit,
                enforce_graph_scope=bool(document_ids) or allowed != allowed_families,
            )
            per_query.append((query, entity_query, ranking))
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
        return self.select_from_trace(
            question,
            plan,
            trace,
            family_limit=family_limit,
            context_bytes=context_bytes,
            document_ids=document_ids,
        )

    def select_from_trace(
        self,
        question: str,
        plan: dict[str, Any],
        trace: list[dict[str, Any]],
        *,
        family_limit: int = 24,
        context_bytes: int = 36000,
        document_ids: tuple[str, ...] = (),
        selection_policy: SelectionPolicy | None = None,
    ) -> dict[str, Any]:
        """Select evidence from bounded query rankings without rerunning retrieval.

        This is also the replay boundary: no labels or case identifiers enter
        the production selector. A trace must exactly match the planner queries.
        """
        question = " ".join(question.split())
        planner_queries = list(
            dict.fromkeys(" ".join(item.split()) for item in plan.get("subqueries", []))
        )
        subqueries = list(dict.fromkeys([question, *planner_queries]))
        if [item["query"] for item in trace] != subqueries:
            raise ValueError("Selection trace does not match planner queries")
        profile = profile_question(
            " ".join(subqueries), self.document_ids,
            resolve_document_aliases=self.document_filter,
        )
        if document_ids and self.document_filter:
            if not set(document_ids) <= self.document_ids:
                raise ValueError("Unknown HierarchicalRAG document scope")
            profile = replace(profile, target_documents=document_ids, explicit_document_filter=True)
        merged: dict[str, float] = defaultdict(float)
        anchors = defaultdict(list)
        for item in trace:
            ranking_ids = item["familyIds"]
            if len(set(ranking_ids)) != len(ranking_ids) or len(ranking_ids) > (
                family_limit * (2 if self.ranking.graph_pool else 1)
            ):
                raise ValueError("Invalid bounded family ranking")
            for index, family_id in enumerate(ranking_ids):
                if family_id not in self.family_index.families:
                    raise ValueError("Unknown family in ranking")
                if (
                    profile.explicit_document_filter
                    and self.family_index.families[family_id].document_id
                    not in profile.target_documents
                ):
                    raise ValueError("Ranking violates document scope")
                weight = (
                    self.ranking.question_weight if item["query"] == question
                    else self.ranking.subquery_weight
                )
                merged[family_id] += weight / (20 + index)
                anchors[family_id].append(family_id)
        if self.ranking.correspondence_weight > 0 and len(profile.target_documents) >= 2 and (
            profile.comparison
        ):
            self._add_correspondence(merged, anchors, set(profile.target_documents))
        merged_rank = sorted(
            merged, key=lambda key: (self.selector.demoted(key), -merged[key], key)
        )
        candidates = [
            FamilyCandidate(
                family_id=family_id,
                document_id=self.family_index.families[family_id].document_id,
                score=merged[family_id],
                family_rank=index,
                node_rank=None,
                anchor_node_ids=tuple(anchors[family_id][:1]),
            )
            # Each subquery ranking is already bounded. Keep the entire union
            # available to the budgeted atomic selector; a second cutoff loses
            # complementary proof even when text budget remains.
            for index, family_id in enumerate(merged_rank)
        ]
        facets = tuple(
            FacetRanking(item["query"], tuple(item["familyIds"]))
            for item in trace
            if item["query"] in planner_queries and item["query"] != question
        )
        selection = self.selector.select(
            candidates,
            profile,
            profile.content_query,
            context_bytes,
            policy=selection_policy if selection_policy is not None else self.selection_policy,
            facets=facets,
        )
        ranked_nodes = list(
            dict.fromkeys(
                node_id
                for family_id in merged_rank
                for node_id in self.family_index.families[family_id].member_node_ids
            )
        )
        partial = selection["selectionTrace"]["partialFamilies"]
        deferred = selection["selectionTrace"]["deferredFamilies"]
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
                "strategy": "hierarchical_rag_paper_style_v1",
                "plannerCategory": plan.get("category"),
                "subqueryCount": len(subqueries),
                "denseFamilyLimit": 40,
                "entityLimit": 12,
                "familyCandidateLimit": family_limit,
                "contextByteLimit": context_bytes,
                "pprAlpha": 0.85,
                "pprHops": 2,
                "pprScopeCap": 256,
                "skyline": self.ranking.profile is HierarchicalRAGRankingProfile.SKYLINE_LEGACY,
                "embedding": self.embeddings.manifest,
                **({} if self.ranking.profile is HierarchicalRAGRankingProfile.SKYLINE_LEGACY else {
                    "ranking": {
                        "profile": self.ranking.profile.value,
                        "graphWeight": self.ranking.graph_weight,
                        "questionWeight": self.ranking.question_weight,
                        "subqueryWeight": self.ranking.subquery_weight,
                        "correspondenceWeight": self.ranking.correspondence_weight,
                        "graphPool": self.ranking.graph_pool,
                    },
                }),
            },
        }
