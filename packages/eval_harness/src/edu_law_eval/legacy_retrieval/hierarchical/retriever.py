from __future__ import annotations

import re
import unicodedata
from collections import defaultdict
from collections.abc import Iterable
from enum import StrEnum
from pathlib import Path
from typing import Self, TypeVar

import yaml
from edu_law_rag.graph.entities.canonicalization import EntityRedirectMap
from edu_law_rag.graph.models import (
    EntityGraph,
    EntityType,
    GraphEntity,
    ReviewStatus,
    evidence_document_ids,
    load_entity_graph,
)
from edu_law_rag.retrieval.content import ContentStrategy, ContentUnit, load_content_units
from edu_law_rag.retrieval.contracts import (
    ContractModel,
    Evidence,
    RetrievalMethod,
    RetrievalRequest,
    RetrievalTraceStep,
    Retriever,
)
from edu_law_rag.retrieval.legacy_paths import resolve_legacy_artifact
from edu_law_rag.retrieval.ranking import (
    FusedHit,
    reciprocal_rank_fusion,
    token_overlap_rerank,
    tokenize,
)
from edu_law_rag.retrieval.standard.index import load_index_config
from pydantic import Field, model_validator

from edu_law_eval.legacy_retrieval.hierarchical.graph_traversal import (
    GraphTraversalResult,
    GraphTraverser,
    load_graph_traversal_config,
    load_graph_traverser,
)
from edu_law_eval.legacy_retrieval.hierarchical.tree_expansion import (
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
    ambiguity_entity_ids: tuple[str, ...] = ()


class HierarchicalRetrievalConfig(ContractModel):
    schema_version: str = "1.0"
    clean_tree_path: Path
    graph_path: Path
    mapping_path: Path
    entity_redirects_path: Path | None = None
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
    token_overlap_weight: float = Field(default=0.15, ge=0, le=1)

    @model_validator(mode="after")
    def validate_policy(self) -> Self:
        paths = (
            self.clean_tree_path,
            self.graph_path,
            self.mapping_path,
            *((self.entity_redirects_path,) if self.entity_redirects_path else ()),
            self.traversal_config_path,
            self.tree_expansion_config_path,
            self.standard_config_path,
        )
        if any(path.is_absolute() or ".." in path.parts for path in paths):
            raise ValueError("hierarchical retrieval paths must be repository-relative")
        if len(self.tree_operators) != len(set(self.tree_operators)):
            raise ValueError("treeOperators must not contain duplicates")
        if self.schema_version == "1.0":
            if self.entity_redirects_path is not None:
                raise ValueError("hierarchical v1 must not use entity redirects")
        elif self.schema_version == "2.0":
            if self.entity_redirects_path is None:
                raise ValueError("hierarchical v2 requires entity redirects")
        else:
            raise ValueError("hierarchical retrieval schema version is not supported")
        return self


def _normalize(text: str) -> str:
    return " ".join(unicodedata.normalize("NFC", text).casefold().split())


def _matches_alias(question: str, phrase: str, entity: GraphEntity) -> bool:
    if phrase not in question or not re.search(
        r"(?<!\w)" + re.escape(phrase) + r"(?!\w)", question
    ):
        return False
    if len(phrase) == 1 and phrase.isalpha():
        # Course/variable identifiers are not evidence of a grading symbol.
        context = r"(?:ký hiệu|điểm(?: chữ)?|mức đánh giá|xếp loại)\s+"
        return bool(re.search(context + re.escape(phrase) + r"(?!\w)", question))
    if entity.entity_type is EntityType.PROVISION and re.fullmatch(r"(?:điểm|khoản)\s+\w+", phrase):
        if not re.search(r"(?<!\w)điều\s+\d+(?!\w)", question):
            return False
        locations = re.findall(r"(?:khoản\s+\d+|điều\s+\d+)", _normalize(entity.canonical_name))
        return all(
            re.search(r"(?<!\w)" + re.escape(loc) + r"(?!\w)", question) for loc in locations
        )
    return True


_PROVISION_HEADING_PREFIX = re.compile(
    r"^(?:(?:điểm|khoản)\s+\S+\s+)*điều\s+\d+\s*(?:[-–:]\s*)?",
    flags=re.IGNORECASE,
)


def _resolver_phrases(entity: GraphEntity) -> tuple[str, ...]:
    phrases = [entity.canonical_name, *entity.aliases]
    if entity.entity_type is EntityType.PROVISION:
        heading = _PROVISION_HEADING_PREFIX.sub("", entity.canonical_name, count=1)
        heading = re.split(r"\s+[-–]\s+", heading, maxsplit=1)[0].strip()
        if len(tokenize(heading)) >= 2:
            phrases.append(heading)
    return tuple(dict.fromkeys(phrase for phrase in phrases if phrase.strip()))


_LOCKED_CORPUS_YEARS = frozenset({"2010", "2014", "2022"})


def _document_year(document_id: str) -> str | None:
    match = re.search(r"_(\d{4})$", document_id)
    return match.group(1) if match is not None else None


def _select_comparative_document_coverage(
    question: str,
    candidates: tuple[FusedHit, ...],
    units_by_id: dict[str, ContentUnit],
    *,
    limit: int,
    document_ids: tuple[str, ...] = (),
) -> tuple[FusedHit, ...]:
    explicit_years = tuple(
        dict.fromkeys(
            year for year in re.findall(r"\b\d{4}\b", question) if year in _LOCKED_CORPUS_YEARS
        )
    )
    target_documents = document_ids
    if not target_documents and len(explicit_years) >= 2:
        target_documents = tuple(
            dict.fromkeys(
                units_by_id[item.node_id].document_id
                for item in candidates
                if _document_year(units_by_id[item.node_id].document_id) in explicit_years
            )
        )
    if len(target_documents) < 2 or limit < len(target_documents):
        return candidates[:limit]
    selected_indices = list(range(min(limit, len(candidates))))

    def document_at(index: int) -> str:
        return units_by_id[candidates[index].node_id].document_id

    for missing_document in (
        document_id
        for document_id in target_documents
        if document_id not in {document_at(index) for index in selected_indices}
    ):
        replacements = tuple(
            index
            for index in range(len(candidates))
            if document_at(index) == missing_document and index not in selected_indices
        )
        replacement_index = next(
            (index for index in replacements if "STANDARD" in candidates[index].methods),
            replacements[0] if replacements else None,
        )
        if replacement_index is None:
            continue
        selected_documents = [document_at(index) for index in selected_indices]
        removable_positions = tuple(
            position
            for position in range(len(selected_indices))
            if selected_documents[position] not in target_documents
            or selected_documents.count(selected_documents[position]) > 1
        )
        removable_position = (
            max(
                removable_positions,
                key=lambda position: (
                    selected_documents[position] not in target_documents,
                    selected_documents.count(selected_documents[position]),
                    position,
                ),
            )
            if removable_positions
            else None
        )
        if removable_position is not None:
            selected_indices[removable_position] = replacement_index
    return tuple(candidates[index] for index in sorted(selected_indices))


class EntityAliasResolver:
    """Resolve reviewed graph entities without another model or network call."""

    def __init__(
        self,
        graph: EntityGraph,
        *,
        redirect_map: EntityRedirectMap | None = None,
    ) -> None:
        self._entities = tuple(
            entity for entity in graph.entities if entity.review_status is ReviewStatus.APPROVED
        )
        active_ids = {entity.entity_id for entity in self._entities}
        redirects = {
            redirect.source_entity_id: redirect.target_entity_id
            for redirect in (redirect_map.redirects if redirect_map is not None else ())
        }
        if set(redirects) & active_ids:
            raise ValueError("redirect source entities must not remain active")
        if any(target not in active_ids or target in redirects for target in redirects.values()):
            raise ValueError("redirect targets must be active canonical entities")
        self._active_ids = frozenset(active_ids)
        self._redirects = redirects
        self._phrases_by_entity = {
            entity.entity_id: _resolver_phrases(entity) for entity in self._entities
        }
        self._documents_by_entity = {
            entity.entity_id: evidence_document_ids(entity.evidence) for entity in self._entities
        }
        owners_by_phrase: dict[str, set[str]] = {}
        for entity in self._entities:
            for phrase in self._phrases_by_entity[entity.entity_id]:
                owners_by_phrase.setdefault(_normalize(phrase), set()).add(entity.entity_id)
        self._owners_by_phrase = {
            phrase: frozenset(owner_ids) for phrase, owner_ids in owners_by_phrase.items()
        }

    def resolve(
        self, question: str, *, limit: int, document_ids: tuple[str, ...] = ()
    ) -> tuple[EntityResolutionMatch, ...]:
        if limit < 1:
            raise ValueError("entity resolution limit must be positive")
        normalized_question = _normalize(question)
        query_tokens = set(tokenize(question))
        question_variants = self._question_variants(normalized_question)
        eligible_ids = {
            entity.entity_id
            for entity in self._entities
            if not document_ids
            or self._documents_by_entity[entity.entity_id].intersection(document_ids)
        }
        best_by_entity: dict[str, EntityResolutionMatch] = {}
        for entity in self._entities:
            if entity.entity_id not in eligible_ids:
                continue
            for phrase in self._phrases_by_entity[entity.entity_id]:
                phrase_tokens = set(tokenize(phrase))
                if not phrase_tokens:
                    continue
                normalized_phrase = _normalize(phrase)
                if _matches_alias(normalized_question, normalized_phrase, entity):
                    score = min(2.0, 1.0 + len(phrase_tokens) / 100)
                    method = EntityResolutionMethod.ALIAS_EXACT
                elif any(
                    _matches_alias(variant, normalized_phrase, entity)
                    for variant in question_variants[1:]
                ):
                    score = min(2.0, 0.95 + len(phrase_tokens) / 100)
                    method = EntityResolutionMethod.REGULATORY_EQUIVALENCE
                else:
                    if len(phrase_tokens) < 2 or re.fullmatch(
                        r"(?:điểm|khoản)\s+\w+", normalized_phrase
                    ):
                        continue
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
        ranked = sorted(
            best_by_entity.values(),
            key=lambda item: (
                -item.score,
                type_order[item.entity_type],
                item.entity_id,
            ),
        )
        selected: list[EntityResolutionMatch] = []
        handled_ambiguous_phrases: set[str] = set()
        for candidate in ranked:
            phrase = _normalize(candidate.matched_phrase)
            owners = self._owners_by_phrase.get(phrase, frozenset()) & eligible_ids
            if len(owners) < 2:
                if len(selected) < limit:
                    selected.append(candidate)
                continue
            if phrase in handled_ambiguous_phrases:
                continue
            handled_ambiguous_phrases.add(phrase)
            group = [
                match
                for match in ranked
                if _normalize(match.matched_phrase) == phrase and match.entity_id in owners
            ]
            if {match.entity_id for match in group} != owners:
                continue
            if len(selected) + len(group) <= limit:
                ambiguity_ids = tuple(sorted(owners))
                selected.extend(
                    match.model_copy(update={"ambiguity_entity_ids": ambiguity_ids})
                    for match in group
                )
        return tuple(selected)

    def canonicalize_entity_ids(self, entity_ids: tuple[str, ...]) -> tuple[str, ...]:
        canonical: list[str] = []
        for entity_id in entity_ids:
            target_id = self._redirects.get(entity_id, entity_id)
            if target_id in self._active_ids and target_id not in canonical:
                canonical.append(target_id)
        return tuple(canonical)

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
        self._positions = {unit.node_id: position for position, unit in enumerate(content_units)}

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
        if request.document_ids:
            standard = tuple(e for e in standard if e.document_id in request.document_ids)
        standard = tuple(sorted(standard, key=lambda e: -e.score))
        standard_by_id = {item.node_id: item for item in standard}
        standard_ids = tuple(standard_by_id)

        resolution = self._resolver.resolve(
            request.question,
            limit=self._config.entity_seed_limit,
            document_ids=request.document_ids,
        )
        mapped_seeds = (
            self._tree.mapped_entity_ids(
                tuple(node_id for node_id in standard_ids if self._is_tree_node(node_id)),
                limit=self._config.entity_seed_limit,
                document_ids=request.document_ids,
            )
            if standard_ids
            else ()
        )
        seed_entity_ids = self._resolver.canonicalize_entity_ids(
            self._unique((*(match.entity_id for match in resolution), *mapped_seeds))
        )[: self._config.entity_seed_limit]

        graph_result: GraphTraversalResult | None = None
        if seed_entity_ids:
            graph_result = self._graph.traverse(
                seed_entity_ids, document_ids=request.document_ids, question=request.question
            )
        graph_nodes, graph_trace = self._map_graph_hits(
            graph_result, resolution, document_ids=request.document_ids
        )

        tree_sources = self._unique((*standard_ids, *graph_nodes))[: self._config.tree_source_limit]
        tree_nodes: tuple[str, ...] = ()
        tree_trace: dict[str, tuple[RetrievalTraceStep, ...]] = {}
        if tree_sources:
            expansion = self._tree.expand(
                tree_sources,
                self._config.tree_operators,
                article_only=True,
                document_ids=request.document_ids,
            )
            tree_nodes, tree_trace = self._map_tree_hits(expansion)

        rankings = {
            "STANDARD": tuple(node_id for node_id in standard_ids if node_id in self._units),
            "GRAPH": graph_nodes,
            "TREE": tree_nodes,
        }
        if not any(rankings.values()):
            return ()
        if request.document_ids:
            rankings = {
                method: tuple(n for n in ids if self._units[n].document_id in request.document_ids)
                for method, ids in rankings.items()
            }
        fused = reciprocal_rank_fusion(
            rankings,
            method_weights={
                "STANDARD": self._config.standard_weight,
                "GRAPH": self._config.graph_weight,
                "TREE": self._config.tree_weight,
            },
            limit=self._config.final_candidate_limit,
        )
        if request.document_ids:
            allowed_documents = set(request.document_ids)
            fused = tuple(
                hit for hit in fused if self._units[hit.node_id].document_id in allowed_documents
            )
        # Zero disables reranking, including score normalization and RERANK traces.
        reranked_pool = fused
        if self._config.token_overlap_weight > 0:
            reranked_pool = token_overlap_rerank(
                request.question,
                fused,
                tuple(self._units.values()),
                limit=self._config.final_candidate_limit,
                overlap_weight=self._config.token_overlap_weight,
            )
        reranked = _select_comparative_document_coverage(
            request.question,
            reranked_pool,
            self._units,
            limit=min(request.top_k, self._config.final_candidate_limit),
            document_ids=request.document_ids,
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
        *,
        document_ids: tuple[str, ...] = (),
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
                if document_ids and self._units[node_id].document_id not in document_ids:
                    continue
                if node_id not in ordered:
                    ordered.append(node_id)
                if hit.path:
                    relation_ids = ",".join(step.relation_id for step in hit.path)
                    relation_types = ",".join(step.relation_type.value for step in hit.path)
                    evidence_ids = ",".join(
                        self._unique(node for step in hit.path for node in step.supporting_node_ids)
                    )
                    reason = (
                        f"entityId={hit.entity_id}; relationPath={relation_ids}; "
                        f"relationTypes={relation_types}; "
                        f"mappedNode={raw_node_id}; supportingNodeIds={evidence_ids}; "
                        f"{bound}"
                    )
                else:
                    match = resolution_by_id.get(hit.entity_id)
                    matched = match.matched_phrase if match is not None else "STANDARD_MAPPING"
                    method = match.method.value if match is not None else "STANDARD_MAPPING"
                    ambiguity = (
                        ",".join(match.ambiguity_entity_ids)
                        if match is not None and match.ambiguity_entity_ids
                        else "NONE"
                    )
                    reason = (
                        f"entityId={hit.entity_id}; resolutionMethod={method}; "
                        f"matched={matched}; ambiguityEntityIds={ambiguity}; "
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
                    f"expansionReason={trace.reason}",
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
            covered_node_ids=unit.covered_node_ids,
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
    return resolve_legacy_artifact(root, candidate)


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
    standard_config = load_index_config(_resolve(repository_root, config.standard_config_path))
    if (
        tree_config.clean_tree_path != config.clean_tree_path
        or tree_config.graph_path != config.graph_path
        or tree_config.mapping_path != config.mapping_path
        or traversal_config.graph_path != config.graph_path
        or standard_config.clean_tree_path != config.clean_tree_path
    ):
        raise ValueError("hierarchical component configs reference different artifacts")
    graph = load_entity_graph(graph_path)
    redirect_map = (
        EntityRedirectMap.model_validate_json(
            _resolve(repository_root, config.entity_redirects_path).read_text(encoding="utf-8")
        )
        if config.entity_redirects_path is not None
        else None
    )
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
        entity_resolver=EntityAliasResolver(graph, redirect_map=redirect_map),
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
