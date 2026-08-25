from __future__ import annotations

import unicodedata
from collections import defaultdict
from collections.abc import Iterable
from enum import StrEnum
from pathlib import Path
from typing import Self, TypeVar

import yaml
from pydantic import Field, model_validator

from edu_law_rag.content import ContentStrategy, ContentUnit, load_content_units
from edu_law_rag.contracts import (
    ContractModel,
    Evidence,
    RetrievalMethod,
    RetrievalRequest,
    RetrievalTraceStep,
    Retriever,
)
from edu_law_rag.graph import EntityGraph, EntityType, ReviewStatus, load_entity_graph
from edu_law_rag.graph_traversal import (
    GraphTraversalResult,
    GraphTraverser,
    load_graph_traversal_config,
    load_graph_traverser,
)
from edu_law_rag.indexing import load_index_config
from edu_law_rag.ranking import reciprocal_rank_fusion, token_overlap_rerank, tokenize
from edu_law_rag.tree_expansion import (
    TreeExpander,
    TreeExpansionResult,
    TreeOperator,
    load_tree_expander,
    load_tree_expansion_config,
)

T = TypeVar("T")

REGULATORY_TERM_EQUIVALENCES = (
    (
        "rút học phần",
        "rút bớt học phần",
        "rút môn học",
        "rút bớt môn học",
    ),
    (
        "học đồng thời hai chương trình",
        "học cùng lúc hai chương trình đào tạo",
        "học song song hai chương trình",
        "chương trình đào tạo thứ hai",
        "bằng kép",
    ),
)


class EntityResolutionMethod(StrEnum):
    ALIAS_EXACT = "ALIAS_EXACT"
    REGULATORY_EQUIVALENCE = "REGULATORY_EQUIVALENCE"
    TOKEN_OVERLAP = "TOKEN_OVERLAP"


class EntityResolutionMatch(ContractModel):
    entity_id: str = Field(min_length=1)
    entity_type: EntityType
    matched_phrase: str = Field(min_length=1)
    method: EntityResolutionMethod
    score: float = Field(gt=0, le=2)


class HierarchicalRetrievalConfig(ContractModel):
    schema_version: str = "1.0"
    clean_tree_path: Path
    graph_path: Path
    mapping_path: Path
    traversal_config_path: Path
    tree_expansion_config_path: Path
    standard_config_path: Path
    tree_operators: tuple[TreeOperator, ...] = Field(min_length=1)
    entity_seed_limit: int = Field(default=8, ge=1, le=20)
    tree_source_limit: int = Field(default=20, ge=1, le=20)
    standard_candidate_limit: int = Field(default=10, ge=1, le=100)
    final_candidate_limit: int = Field(default=20, ge=1, le=20)
    standard_weight: float = Field(default=1.0, gt=0)
    graph_weight: float = Field(default=1.0, gt=0)
    tree_weight: float = Field(default=0.5, gt=0)
    token_overlap_weight: float = Field(default=0.15, gt=0, le=1)

    @model_validator(mode="after")
    def validate_policy(self) -> Self:
        paths = (
            self.clean_tree_path,
            self.graph_path,
            self.mapping_path,
            self.traversal_config_path,
            self.tree_expansion_config_path,
            self.standard_config_path,
        )
        if any(path.is_absolute() or ".." in path.parts for path in paths):
            raise ValueError("hierarchical retrieval paths must be repository-relative")
        if len(self.tree_operators) != len(set(self.tree_operators)):
            raise ValueError("treeOperators must not contain duplicates")
        return self


def _normalize(text: str) -> str:
    return " ".join(unicodedata.normalize("NFC", text).casefold().split())


class EntityAliasResolver:
    """Resolve reviewed graph entities without another model or network call."""

    def __init__(self, graph: EntityGraph) -> None:
        self._entities = tuple(
            entity
            for entity in graph.entities
            if entity.review_status is ReviewStatus.APPROVED
        )

    def resolve(self, question: str, *, limit: int) -> tuple[EntityResolutionMatch, ...]:
        if limit < 1:
            raise ValueError("entity resolution limit must be positive")
        normalized_question = _normalize(question)
        query_tokens = set(tokenize(question))
        question_variants = self._question_variants(normalized_question)
        best_by_entity: dict[str, EntityResolutionMatch] = {}
        for entity in self._entities:
            for phrase in (entity.canonical_name, *entity.aliases):
                phrase_tokens = set(tokenize(phrase))
                if not phrase_tokens:
                    continue
                normalized_phrase = _normalize(phrase)
                if normalized_phrase in normalized_question:
                    score = min(2.0, 1.0 + len(phrase_tokens) / 100)
                    method = EntityResolutionMethod.ALIAS_EXACT
                elif any(
                    normalized_phrase in variant for variant in question_variants[1:]
                ):
                    score = min(2.0, 0.95 + len(phrase_tokens) / 100)
                    method = EntityResolutionMethod.REGULATORY_EQUIVALENCE
                else:
                    overlap = len(query_tokens & phrase_tokens) / len(phrase_tokens)
                    if len(query_tokens & phrase_tokens) < 2 or overlap < 0.75:
                        continue
                    score = overlap
                    method = EntityResolutionMethod.TOKEN_OVERLAP
                candidate = EntityResolutionMatch(
                    entity_id=entity.entity_id,
                    entity_type=entity.entity_type,
                    matched_phrase=phrase,
                    method=method,
                    score=score,
                )
                current = best_by_entity.get(entity.entity_id)
                if current is None or (candidate.score, len(candidate.matched_phrase)) > (
                    current.score,
                    len(current.matched_phrase),
                ):
                    best_by_entity[entity.entity_id] = candidate
        type_order = {
            EntityType.LEGAL_CONCEPT: 0,
            EntityType.COHORT_PERIOD: 1,
            EntityType.PROVISION: 2,
            EntityType.DOCUMENT: 3,
        }
        return tuple(
            sorted(
                best_by_entity.values(),
                key=lambda item: (
                    -item.score,
                    type_order[item.entity_type],
                    item.entity_id,
                ),
            )[:limit]
        )

    @staticmethod
    def _question_variants(normalized_question: str) -> tuple[str, ...]:
        variants = [normalized_question]
        for group in REGULATORY_TERM_EQUIVALENCES:
            triggers = tuple(term for term in group if term in normalized_question)
            for trigger in triggers:
                variants.extend(
                    normalized_question.replace(trigger, replacement)
                    for replacement in group
                    if replacement != trigger
                )
        return tuple(dict.fromkeys(variants))


class HierarchicalRetriever:
    def __init__(
        self,
        *,
        standard_retriever: Retriever,
        graph_traverser: GraphTraverser,
        tree_expander: TreeExpander,
        entity_resolver: EntityAliasResolver,
        content_units: tuple[ContentUnit, ...],
        config: HierarchicalRetrievalConfig,
    ) -> None:
        self._standard = standard_retriever
        self._graph = graph_traverser
        self._tree = tree_expander
        self._resolver = entity_resolver
        self._config = config
        self._units = {unit.node_id: unit for unit in content_units}
        self._positions = {
            unit.node_id: position for position, unit in enumerate(content_units)
        }

    def has_supporting_tree_node(self, node_id: str) -> bool:
        return node_id in self._units

    def structural_key(self, node_id: str) -> tuple[int, str]:
        try:
            return self._positions[node_id], node_id
        except KeyError as exc:
            raise KeyError(f"node is not an article evidence unit: {node_id}") from exc

    async def retrieve(self, request: RetrievalRequest) -> tuple[Evidence, ...]:
        standard_request = request.model_copy(
            update={"top_k": self._config.standard_candidate_limit}
        )
        standard = await self._standard.retrieve(standard_request)
        standard_by_id = {item.node_id: item for item in standard}
        standard_ids = tuple(standard_by_id)

        resolution = self._resolver.resolve(
            request.question, limit=self._config.entity_seed_limit
        )
        mapped_seeds = self._tree.mapped_entity_ids(
            tuple(node_id for node_id in standard_ids if self._is_tree_node(node_id)),
            limit=self._config.entity_seed_limit,
        ) if standard_ids else ()
        seed_entity_ids = self._unique(
            (*(match.entity_id for match in resolution), *mapped_seeds)
        )[: self._config.entity_seed_limit]

        graph_result: GraphTraversalResult | None = None
        if seed_entity_ids:
            graph_result = self._graph.traverse(seed_entity_ids)
        graph_nodes, graph_trace = self._map_graph_hits(graph_result, resolution)

        tree_sources = self._unique((*standard_ids, *graph_nodes))[
            : self._config.tree_source_limit
        ]
        tree_nodes: tuple[str, ...] = ()
        tree_trace: dict[str, tuple[RetrievalTraceStep, ...]] = {}
        if tree_sources:
            expansion = self._tree.expand(tree_sources, self._config.tree_operators)
            tree_nodes, tree_trace = self._map_tree_hits(expansion)

        rankings = {
            "STANDARD": tuple(node_id for node_id in standard_ids if node_id in self._units),
            "GRAPH": graph_nodes,
            "TREE": tree_nodes,
        }
        if not any(rankings.values()):
            return ()
        fused = reciprocal_rank_fusion(
            rankings,
            method_weights={
                "STANDARD": self._config.standard_weight,
                "GRAPH": self._config.graph_weight,
                "TREE": self._config.tree_weight,
            },
            limit=self._config.final_candidate_limit,
        )
        reranked = token_overlap_rerank(
            request.question,
            fused,
            tuple(self._units.values()),
            limit=min(request.top_k, self._config.final_candidate_limit),
            overlap_weight=self._config.token_overlap_weight,
        )
        graph_rank = {node_id: rank for rank, node_id in enumerate(graph_nodes, 1)}
        tree_rank = {node_id: rank for rank, node_id in enumerate(tree_nodes, 1)}
        output = [
            self._to_evidence(
                node_id=hit.node_id,
                score=hit.score,
                fused_methods=hit.methods,
                standard=standard_by_id.get(hit.node_id),
                graph_steps=graph_trace.get(hit.node_id, ()),
                tree_steps=tree_trace.get(hit.node_id, ()),
                graph_rank=graph_rank.get(hit.node_id),
                tree_rank=tree_rank.get(hit.node_id),
                relevance_rank=relevance_rank,
            )
            for relevance_rank, hit in enumerate(reranked, 1)
        ]
        output.sort(key=lambda item: self.structural_key(item.node_id))
        return tuple(output)

    def _map_graph_hits(
        self,
        result: GraphTraversalResult | None,
        resolution: tuple[EntityResolutionMatch, ...],
    ) -> tuple[tuple[str, ...], dict[str, tuple[RetrievalTraceStep, ...]]]:
        if result is None:
            return (), {}
        resolution_by_id = {item.entity_id: item for item in resolution}
        ordered: list[str] = []
        traces: defaultdict[str, list[RetrievalTraceStep]] = defaultdict(list)
        limit_reason = result.limit_reason.value if result.limit_reason is not None else "NONE"
        bound = (
            f"maxHops={result.max_hops}; maxNodes={result.max_nodes}; "
            f"wasTruncated={str(result.was_truncated).lower()}; "
            f"limitReason={limit_reason}"
        )
        for rank, hit in enumerate(result.hits, 1):
            supporting = self._tree.supporting_node_ids(hit.entity_id)
            for raw_node_id in supporting:
                node_id = self._article_id(raw_node_id)
                if node_id is None:
                    continue
                if node_id not in ordered:
                    ordered.append(node_id)
                if hit.path:
                    relation_ids = ",".join(step.relation_id for step in hit.path)
                    evidence_ids = ",".join(
                        self._unique(
                            node
                            for step in hit.path
                            for node in step.supporting_node_ids
                        )
                    )
                    reason = (
                        f"entityId={hit.entity_id}; relationPath={relation_ids}; "
                        f"mappedNode={raw_node_id}; supportingNodeIds={evidence_ids}; "
                        f"{bound}"
                    )
                else:
                    match = resolution_by_id.get(hit.entity_id)
                    matched = match.matched_phrase if match is not None else "STANDARD_MAPPING"
                    method = match.method.value if match is not None else "STANDARD_MAPPING"
                    reason = (
                        f"entityId={hit.entity_id}; resolutionMethod={method}; "
                        f"matched={matched}; "
                        f"mappedNode={raw_node_id}; {bound}"
                    )
                step = RetrievalTraceStep(
                    method=RetrievalMethod.GRAPH,
                    rank=rank,
                    score=1 / (hit.hop + 1),
                    reason=reason,
                )
                if step not in traces[node_id]:
                    traces[node_id].append(step)
        return tuple(ordered), {key: tuple(value) for key, value in traces.items()}

    def _map_tree_hits(
        self, result: TreeExpansionResult
    ) -> tuple[tuple[str, ...], dict[str, tuple[RetrievalTraceStep, ...]]]:
        ordered: list[str] = []
        traces: defaultdict[str, list[RetrievalTraceStep]] = defaultdict(list)
        limit_reason = result.limit_reason.value if result.limit_reason is not None else "NONE"
        bound = (
            f"maxExpandedNodes={result.max_expanded_nodes}; "
            f"wasTruncated={str(result.was_truncated).lower()}; "
            f"limitReason={limit_reason}"
        )
        for rank, hit in enumerate(result.hits, 1):
            node_id = self._article_id(hit.node_id)
            if node_id is None:
                continue
            for trace in hit.traces:
                source_article_id = self._article_id(trace.source_node_id)
                if source_article_id == node_id:
                    continue
                if node_id not in ordered:
                    ordered.append(node_id)
                details = [
                    f"operator={trace.operator.value}",
                    f"sourceNode={trace.source_node_id}",
                    f"mappedNode={hit.node_id}",
                    bound,
                ]
                if trace.relation_id is not None:
                    details.extend(
                        (
                            f"relationId={trace.relation_id}",
                            f"sourceEntityId={trace.source_entity_id}",
                            f"targetEntityId={trace.target_entity_id}",
                            "supportingNodeIds=" + ",".join(trace.supporting_node_ids),
                        )
                    )
                step = RetrievalTraceStep(
                    method=RetrievalMethod.TREE,
                    rank=rank,
                    score=1 / rank,
                    reason="; ".join(details),
                )
                if step not in traces[node_id]:
                    traces[node_id].append(step)
        return tuple(ordered), {key: tuple(value) for key, value in traces.items()}

    def _to_evidence(
        self,
        *,
        node_id: str,
        score: float,
        fused_methods: tuple[str, ...],
        standard: Evidence | None,
        graph_steps: tuple[RetrievalTraceStep, ...],
        tree_steps: tuple[RetrievalTraceStep, ...],
        graph_rank: int | None,
        tree_rank: int | None,
        relevance_rank: int,
    ) -> Evidence:
        unit = self._units[node_id]
        methods: list[RetrievalMethod] = []
        trace: list[RetrievalTraceStep] = []
        if standard is not None:
            methods.extend(standard.retrieval_methods)
            trace.extend(standard.trace)
        if "GRAPH" in fused_methods:
            methods.append(RetrievalMethod.GRAPH)
            trace.extend(graph_steps)
            if not graph_steps and graph_rank is not None:
                trace.append(
                    RetrievalTraceStep(
                        method=RetrievalMethod.GRAPH,
                        rank=graph_rank,
                        score=1 / graph_rank,
                        reason=f"mappedNode={node_id}",
                    )
                )
        if "TREE" in fused_methods:
            methods.append(RetrievalMethod.TREE)
            trace.extend(tree_steps)
            if not tree_steps and tree_rank is not None:
                trace.append(
                    RetrievalTraceStep(
                        method=RetrievalMethod.TREE,
                        rank=tree_rank,
                        score=1 / tree_rank,
                        reason=f"mappedNode={node_id}",
                    )
                )
        if "RERANK" in fused_methods:
            methods.append(RetrievalMethod.RERANK)
            trace.append(
                RetrievalTraceStep(
                    method=RetrievalMethod.RERANK,
                    rank=relevance_rank,
                    score=score,
                    reason="token-overlap final rerank",
                )
            )
        return Evidence(
            node_id=unit.node_id,
            document_id=unit.document_id,
            text=unit.text,
            hierarchy_path=unit.hierarchy_path,
            page_start=unit.page_start,
            page_end=unit.page_end,
            retrieval_methods=self._unique(methods),
            score=score,
            trace=tuple(trace),
        )

    def _article_id(self, node_id: str) -> str | None:
        article_id = self._tree.article_ancestor_id(node_id)
        return article_id if article_id in self._units else None

    def _is_tree_node(self, node_id: str) -> bool:
        try:
            self._tree.node(node_id)
        except KeyError:
            return False
        return True

    @staticmethod
    def _unique(items: Iterable[T]) -> tuple[T, ...]:
        result: list[T] = []
        for item in items:
            if item not in result:
                result.append(item)
        return tuple(result)


def _resolve(repository_root: Path, path: Path) -> Path:
    root = repository_root.resolve()
    candidate = (root / path).resolve()
    try:
        candidate.relative_to(root)
    except ValueError as exc:
        raise ValueError("hierarchical retrieval path must stay in repository") from exc
    return candidate


def load_hierarchical_config(path: Path) -> HierarchicalRetrievalConfig:
    payload = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError("hierarchical retrieval config must be a YAML object")
    return HierarchicalRetrievalConfig.model_validate(payload)


def load_hierarchical_retriever(
    *,
    repository_root: Path,
    config_path: Path,
    standard_retriever: Retriever,
) -> HierarchicalRetriever:
    config = load_hierarchical_config(_resolve(repository_root, config_path))
    clean_tree_path = _resolve(repository_root, config.clean_tree_path)
    graph_path = _resolve(repository_root, config.graph_path)
    tree_config = load_tree_expansion_config(
        _resolve(repository_root, config.tree_expansion_config_path)
    )
    traversal_config = load_graph_traversal_config(
        _resolve(repository_root, config.traversal_config_path)
    )
    standard_config = load_index_config(
        _resolve(repository_root, config.standard_config_path)
    )
    if (
        tree_config.clean_tree_path != config.clean_tree_path
        or tree_config.graph_path != config.graph_path
        or tree_config.mapping_path != config.mapping_path
        or traversal_config.graph_path != config.graph_path
        or standard_config.clean_tree_path != config.clean_tree_path
    ):
        raise ValueError("hierarchical component configs reference different artifacts")
    graph = load_entity_graph(graph_path)
    tree_expander = load_tree_expander(
        repository_root=repository_root,
        config_path=config.tree_expansion_config_path,
    )
    graph_traverser = load_graph_traverser(
        repository_root=repository_root,
        config_path=config.traversal_config_path,
    )
    units = load_content_units(clean_tree_path, ContentStrategy.ARTICLE_ONLY)
    return HierarchicalRetriever(
        standard_retriever=standard_retriever,
        graph_traverser=graph_traverser,
        tree_expander=tree_expander,
        entity_resolver=EntityAliasResolver(graph),
        content_units=units,
        config=config,
    )


__all__ = [
    "EntityAliasResolver",
    "EntityResolutionMatch",
    "EntityResolutionMethod",
    "HierarchicalRetrievalConfig",
    "HierarchicalRetriever",
    "load_hierarchical_config",
    "load_hierarchical_retriever",
]
