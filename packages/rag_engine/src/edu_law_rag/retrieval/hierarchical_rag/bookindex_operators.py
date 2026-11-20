"""Paper-style HierarchicalRAG operators over BookIndex v3 (ADR-0109, profile ``BOOKINDEX_V3``).

Per planner query (the question first, then its subqueries — the paper's Decompose):

1. Extract: link the query and planner entities to LRG concepts (:mod:`concept_linking`).
2. Selector (soft scope): Select_by_Entity takes every family of the Articles that hold a rule
   about a linked concept (GT-Link); Select_by_Section takes the subtrees chosen by the planner.
   The scope is united with the text candidates, so a concept the linker missed cannot remove
   evidence that text retrieval found.
3. Reasoner: Graph_Reasoning runs personalized PageRank on the LRG neighborhood of the linked
   concepts and maps the scores to families through the GT-Link; Text_Reasoning is the shared
   dense + BM25 + RRF scoring; Skyline_Ranker keeps the Pareto layers over both scores.
4. Filter_Range: for GLOBAL_AGGREGATION with chosen sections, the section families lead the
   question ranking in reading order.

Packing reuses :meth:`PaperStyleRetriever.select_from_trace` unchanged. Nothing here calls an
LLM or reads evaluation labels.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence
from enum import StrEnum
from typing import Any

from edu_law_rag.retrieval.hierarchical_rag.bookindex import BookIndex, concept_node
from edu_law_rag.retrieval.hierarchical_rag.concept_linking import ConceptLinker
from edu_law_rag.retrieval.hierarchical_rag.operators import (
    PaperStyleRetriever,
    TextScores,
    minmax,
    pooled_rank,
    scoped_personalized_pagerank,
    skyline_rank,
)


class HierarchicalRAGProfile(StrEnum):
    """PAPER_V1 is the measured branch on Graph v2; BOOKINDEX_V3 is ADR-0109 (OFF);
    GRAPH_V3_WALK is the ADR-0114 Hierarchical branch walking Graph v3 (OFF); GRAPH_NATIVE_V1
    is ADR-0115."""

    PAPER_V1 = "PAPER_V1"
    BOOKINDEX_V3 = "BOOKINDEX_V3"
    GRAPH_V3_WALK = "GRAPH_V3_WALK"
    # ADR-0115: no regulation-text retrieval; anchors from Graph + Tree + Link (OFF).
    GRAPH_NATIVE_V1 = "GRAPH_NATIVE_V1"


class BookIndexAblation(StrEnum):
    """FULL is ADR-0109; the others are the paper's Table 7 variants for offline E0."""

    FULL = "FULL"
    NO_SELECTOR = "NO_SELECTOR"
    NO_GRAPH = "NO_GRAPH"
    NO_TEXT = "NO_TEXT"


class BookIndexFusion(StrEnum):
    """SKYLINE is the paper's Skyline_Ranker; TEXT_FIRST_POOL keeps the text order for the head
    and appends the families only the graph or a Selector found (T157 E0, ADR-0109)."""

    SKYLINE = "SKYLINE"
    TEXT_FIRST_POOL = "TEXT_FIRST_POOL"


class Origin(StrEnum):
    """The operator that first brought a family into a query's candidates."""

    TEXT = "TEXT"
    SECTION_SELECT = "SECTION_SELECT"
    ENTITY_SELECT = "ENTITY_SELECT"
    GRAPH_PPR = "GRAPH_PPR"


GLOBAL_AGGREGATION = "GLOBAL_AGGREGATION"


class BookIndexOperators:
    strategy = "bookindex_v3"

    def __init__(
        self,
        base: PaperStyleRetriever,
        index: BookIndex,
        linker: ConceptLinker,
        *,
        ablation: BookIndexAblation = BookIndexAblation.FULL,
        fusion: BookIndexFusion = BookIndexFusion.SKYLINE,
    ) -> None:
        self.base = base
        self.index = index
        self.linker = linker
        self.ablation = BookIndexAblation(ablation)
        self.fusion = BookIndexFusion(fusion)
        self._family_of = base.family_index.family_for_node
        self._article_families: dict[str, tuple[str, ...]] = {
            node_id: self._families_in(index.section_nodes(node_id))
            for node_id, node in index.tree.nodes.items() if node.node_type == "ARTICLE"
        }

    def _families_in(self, node_ids: Sequence[str]) -> tuple[str, ...]:
        family_of = self.base.family_index.family_for_node
        return tuple(dict.fromkeys(family_of[node] for node in node_ids if node in family_of))

    def link_concepts(self, query: str, entities: Sequence[str]) -> list[str]:
        """Extract: concepts of the query in first-mention order (a subclass may weigh them)."""
        return [link.concept_id for link in self.linker.link(query, entities)]

    def select_by_entity(self, concepts: Sequence[str], allowed: set[str]) -> list[str]:
        """Families of every Article holding a rule about a linked concept (GT-Link)."""
        families: list[str] = []
        for concept_id in concepts:
            for node_id in sorted(self.index.concept_nodes.get(concept_id, ())):
                article = self.index.ancestor(node_id, "ARTICLE")
                members = (self._article_families.get(article, ()) if article is not None
                           else self._families_in((node_id,)))
                families.extend(family for family in members if family in allowed)
        return list(dict.fromkeys(families))

    def select_by_section(self, sections: Sequence[str], allowed: set[str]) -> list[str]:
        families: list[str] = []
        for section_id in sections:
            families.extend(family for family in self._families_in(
                self.index.section_nodes(section_id)) if family in allowed)
        return list(dict.fromkeys(families))

    def graph_scores(self, concepts: Sequence[str], allowed: set[str]) -> dict[str, float]:
        """Graph_Reasoning: PPR from the linked concepts, mapped to families by the GT-Link."""
        seeds = {concept_node(concept_id): 1.0 for concept_id in concepts}
        ranking, _ = scoped_personalized_pagerank(self.index.traversal, seeds)
        raw: dict[str, float] = defaultdict(float)
        for node_id, score in ranking.items():
            tree_node = self.index.rule_node.get(node_id, node_id)
            family = self._family_of.get(tree_node)
            if family is not None and family in allowed:
                raw[family] += score
        return minmax(dict(raw))

    def rank_query(
        self,
        query: str,
        concepts: Sequence[str],
        sections: Sequence[str],
        allowed: set[str],
        *,
        limit: int,
        filter_range: bool = False,
    ) -> dict[str, Any]:
        text: TextScores = self.base.text_scores(query, allowed)
        origins: dict[str, Origin] = {}
        for family in (*text.dense_rank, *text.lexical_rank):
            origins.setdefault(family, Origin.TEXT)
        scoped_sections = self.select_by_section(sections, allowed)
        if self.ablation is not BookIndexAblation.NO_SELECTOR:
            for family in scoped_sections:
                origins.setdefault(family, Origin.SECTION_SELECT)
            for family in self.select_by_entity(concepts, allowed):
                origins.setdefault(family, Origin.ENTITY_SELECT)
        graph = ({} if self.ablation is BookIndexAblation.NO_GRAPH
                 else self.graph_scores(concepts, allowed))
        for family in sorted(graph, key=lambda key: (-graph[key], key))[:limit]:
            origins.setdefault(family, Origin.GRAPH_PPR)
        points = {
            family: (
                graph.get(family, 0.0),
                0.0 if self.ablation is BookIndexAblation.NO_TEXT
                else text.text_norm.get(family, 0.0),
            )
            for family in origins
        }
        if self.fusion is BookIndexFusion.TEXT_FIRST_POOL:
            ranking, layers = pooled_rank(points, limit, 0.0)
            # The shared selector accepts a doubled ranking only for a graph-pool profile.
            ranking = ranking[:limit * (2 if self.base.ranking.graph_pool else 1)]
        else:
            ranking, layers = skyline_rank(points, limit)
        if filter_range and scoped_sections:
            # Paper's P_global: the selected range leads, in reading order.
            head = scoped_sections[:limit]
            ranking = [*head, *(family for family in ranking if family not in head)][:limit]
        return {
            "familyIds": ranking,
            "scores": [
                {"familyId": family, "dense": text.dense_all[family], "graph": points[family][0],
                 "text": points[family][1], "skylineLayer": layers.get(family, -1),
                 "origin": origins[family].value}
                for family in ranking
            ],
            "candidateCount": len(origins),
        }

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
        subqueries, profile, allowed = self.base.query_scope(question, plan, document_ids)
        entities = [str(item) for item in plan.get("entities", [])]
        sections = [str(item) for item in plan.get("sections", [])]
        unknown = [item for item in sections if item not in self.index.tree.nodes]
        if unknown:
            raise ValueError("Planner sections must be Tree nodes")
        global_range = plan.get("category") == GLOBAL_AGGREGATION
        trace: list[dict[str, Any]] = []
        links_by_query: dict[str, list[str]] = {}
        for query in subqueries:
            concepts = self.link_concepts(query, entities)
            links_by_query[query] = concepts
            ranked = self.rank_query(
                query, concepts, sections, self.base.subquery_families(query, profile, allowed),
                limit=family_limit, filter_range=global_range and query == question,
            )
            trace.append({
                "query": query,
                "entityQuery": f"{query} {' '.join(entities)}".strip(),
                "familyIds": ranked["familyIds"],
                "seedEntityIds": [concept_node(concept) for concept in concepts],
                "scopeEntityCount": ranked["candidateCount"],
                "scores": ranked["scores"],
            })
        result = self.base.select_from_trace(
            question, plan, trace, family_limit=family_limit, context_bytes=context_bytes,
            document_ids=document_ids,
        )
        origins: dict[str, str] = {}
        for item in trace:
            for score in item["scores"]:
                current = origins.get(score["familyId"])
                # A structural origin is more informative than TEXT when queries disagree.
                if current is None or current == Origin.TEXT.value:
                    origins[score["familyId"]] = score["origin"]
        selected = result["selectionTrace"]["selectedFamilies"]
        result["bookIndex"] = {
            "ablation": self.ablation.value,
            "fusion": self.fusion.value,
            "linkedConcepts": links_by_query,
            "sections": sections,
            "familyOrigins": {family: origins.get(family, Origin.TEXT.value)
                              for family in selected},
        }
        result["config"] = {**result["config"], "strategy": self.strategy,
                            "ruleGraph": self.index.graph.release_id}
        return result
