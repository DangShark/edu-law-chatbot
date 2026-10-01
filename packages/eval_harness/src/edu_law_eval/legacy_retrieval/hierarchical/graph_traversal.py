from __future__ import annotations

from collections import deque
from enum import StrEnum
from pathlib import Path

import yaml
from edu_law_rag.graph.models import (
    EntityGraph,
    EntityParticipationStatus,
    GraphRelation,
    RelationType,
    ReviewStatus,
    evidence_document_ids,
    load_entity_graph,
)
from edu_law_rag.retrieval.contracts import ContractModel
from edu_law_rag.retrieval.legacy_paths import resolve_legacy_artifact
from edu_law_rag.retrieval.ranking import tokenize
from pydantic import Field, model_validator


class TraversalDirection(StrEnum):
    OUTGOING = "OUTGOING"
    INCOMING = "INCOMING"
    BOTH = "BOTH"


class TraversalLimitReason(StrEnum):
    NODE_LIMIT = "NODE_LIMIT"


class GraphTraversalConfig(ContractModel):
    schema_version: str = "1.0"
    graph_path: Path
    allowed_relations: tuple[RelationType, ...] = Field(min_length=1)
    direction: TraversalDirection = TraversalDirection.BOTH
    max_hops: int = Field(default=1, ge=1, le=2)
    max_nodes: int = Field(default=20, ge=1, le=20)

    @model_validator(mode="after")
    def validate_policy(self) -> GraphTraversalConfig:
        if len(self.allowed_relations) != len(set(self.allowed_relations)):
            raise ValueError("allowedRelations must not contain duplicates")
        if self.graph_path.is_absolute() or ".." in self.graph_path.parts:
            raise ValueError("graphPath must be repository-relative without '..'")
        if self.graph_path.suffix.casefold() != ".json":
            raise ValueError("graphPath must identify a JSON artifact")
        if self.schema_version == "2.0":
            semantic_relations = {
                RelationType.DEFINED_IN,
                RelationType.REFERS_TO,
                RelationType.APPLIES_TO,
                RelationType.SUPERSEDES,
                RelationType.REGULATES,
            }
            if set(self.allowed_relations) != semantic_relations:
                raise ValueError("graph traversal v2 requires the semantic relation allowlist")
        elif self.schema_version != "1.0":
            raise ValueError("graph traversal schema version is not supported")
        return self


class GraphTraversalStep(ContractModel):
    relation_id: str = Field(min_length=1)
    relation_type: RelationType
    source_entity_id: str = Field(min_length=1)
    target_entity_id: str = Field(min_length=1)
    direction: TraversalDirection
    hop: int = Field(ge=1, le=2)
    supporting_node_ids: tuple[str, ...] = Field(min_length=1)


class GraphTraversalHit(ContractModel):
    entity_id: str = Field(min_length=1)
    hop: int = Field(ge=0, le=2)
    path: tuple[GraphTraversalStep, ...] = ()

    @model_validator(mode="after")
    def validate_path_length(self) -> GraphTraversalHit:
        if len(self.path) != self.hop:
            raise ValueError("traversal hit path length must equal hop")
        return self


class GraphTraversalResult(ContractModel):
    schema_version: str = "1.0"
    seed_entity_ids: tuple[str, ...] = Field(min_length=1)
    allowed_relations: tuple[RelationType, ...] = Field(min_length=1)
    direction: TraversalDirection
    max_hops: int = Field(ge=1, le=2)
    max_nodes: int = Field(ge=1, le=20)
    visited_entity_ids: tuple[str, ...] = Field(min_length=1)
    hits: tuple[GraphTraversalHit, ...] = Field(min_length=1)
    was_truncated: bool = False
    limit_reason: TraversalLimitReason | None = None

    @model_validator(mode="after")
    def validate_result(self) -> GraphTraversalResult:
        hit_ids = tuple(hit.entity_id for hit in self.hits)
        if hit_ids != self.visited_entity_ids:
            raise ValueError("visitedEntityIds must match traversal hits")
        if len(hit_ids) != len(set(hit_ids)):
            raise ValueError("traversal hits must contain unique entities")
        if self.was_truncated != (self.limit_reason is not None):
            raise ValueError("truncated traversal must include exactly one limitReason")
        return self


def load_graph_traversal_config(path: Path) -> GraphTraversalConfig:
    payload = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError("graph traversal config must be a YAML object")
    return GraphTraversalConfig.model_validate(payload)


def _resolve_repository_path(repository_root: Path, path: Path) -> Path:
    root = repository_root.resolve()
    candidate = (path if path.is_absolute() else root / path).resolve()
    try:
        candidate.relative_to(root)
    except ValueError as exc:
        raise ValueError("graph traversal path must stay inside repository root") from exc
    return resolve_legacy_artifact(root, candidate)


def load_graph_traverser(*, config_path: Path, repository_root: Path) -> GraphTraverser:
    resolved_config = _resolve_repository_path(repository_root, config_path)
    config = load_graph_traversal_config(resolved_config)
    graph_path = _resolve_repository_path(repository_root, config.graph_path)
    return GraphTraverser(load_entity_graph(graph_path), config)


class GraphTraverser:
    def __init__(self, graph: EntityGraph, config: GraphTraversalConfig) -> None:
        self._config = config
        self._entities = {entity.entity_id: entity for entity in graph.entities}
        self._outgoing: dict[str, list[GraphRelation]] = {}
        self._incoming: dict[str, list[GraphRelation]] = {}
        for relation in graph.relations:
            self._outgoing.setdefault(relation.source_entity_id, []).append(relation)
            self._incoming.setdefault(relation.target_entity_id, []).append(relation)

    def traverse(
        self,
        seed_entity_ids: tuple[str, ...],
        *,
        document_ids: tuple[str, ...] = (),
        question: str = "",
    ) -> GraphTraversalResult:
        if not seed_entity_ids:
            raise ValueError("graph traversal requires at least one seed entity")
        if len(seed_entity_ids) != len(set(seed_entity_ids)):
            raise ValueError("graph traversal seed entities must be unique")
        # Callers provide a stable relevance order; BFS must not erase that priority.
        seeds = seed_entity_ids
        if len(seeds) > self._config.max_nodes:
            raise ValueError("seed entity count exceeds maxNodes")
        for entity_id in seeds:
            entity = self._entities.get(entity_id)
            if entity is None:
                raise ValueError(f"unknown graph entity: {entity_id}")
            if entity.review_status is not ReviewStatus.APPROVED:
                raise ValueError(f"seed entity must be APPROVED: {entity_id}")
            if document_ids and evidence_document_ids(entity.evidence).isdisjoint(document_ids):
                raise ValueError(f"seed entity is outside document scope: {entity_id}")

        allowed = set(self._config.allowed_relations)
        visited = set(seeds)
        paths: dict[str, tuple[GraphTraversalStep, ...]] = {entity_id: () for entity_id in seeds}
        hits = [GraphTraversalHit(entity_id=entity_id, hop=0, path=()) for entity_id in seeds]
        queue = deque((entity_id, 0) for entity_id in seeds)
        was_truncated = False

        while queue and not was_truncated:
            current_id, current_hop = queue.popleft()
            if current_hop >= self._config.max_hops:
                continue
            if (
                self._entities[current_id].participation_status
                is EntityParticipationStatus.RETRIEVAL_ONLY
            ):
                continue
            for relation, direction, neighbor_id in self._neighbors(current_id, question):
                neighbor = self._entities[neighbor_id]
                if (
                    relation.relation_type not in allowed
                    or relation.review_status is not ReviewStatus.APPROVED
                    or neighbor.review_status is not ReviewStatus.APPROVED
                    or neighbor_id in visited
                    or (
                        bool(document_ids)
                        and (
                            evidence_document_ids(neighbor.evidence).isdisjoint(document_ids)
                            or evidence_document_ids(relation.evidence).isdisjoint(document_ids)
                        )
                    )
                ):
                    continue
                if len(visited) >= self._config.max_nodes:
                    was_truncated = True
                    break
                next_hop = current_hop + 1
                step = GraphTraversalStep(
                    relation_id=relation.relation_id,
                    relation_type=relation.relation_type,
                    source_entity_id=relation.source_entity_id,
                    target_entity_id=relation.target_entity_id,
                    direction=direction,
                    hop=next_hop,
                    supporting_node_ids=tuple(
                        sorted({evidence.node_id for evidence in relation.evidence})
                        if not document_ids
                        else sorted(
                            {
                                evidence.node_id
                                for evidence in relation.evidence
                                if evidence_document_ids((evidence,)).intersection(document_ids)
                            }
                        )
                    ),
                )
                path = paths[current_id] + (step,)
                visited.add(neighbor_id)
                paths[neighbor_id] = path
                hits.append(
                    GraphTraversalHit(
                        entity_id=neighbor_id,
                        hop=next_hop,
                        path=path,
                    )
                )
                queue.append((neighbor_id, next_hop))

        return GraphTraversalResult(
            seed_entity_ids=seeds,
            allowed_relations=self._config.allowed_relations,
            direction=self._config.direction,
            max_hops=self._config.max_hops,
            max_nodes=self._config.max_nodes,
            visited_entity_ids=tuple(hit.entity_id for hit in hits),
            hits=tuple(hits),
            was_truncated=was_truncated,
            limit_reason=(TraversalLimitReason.NODE_LIMIT if was_truncated else None),
        )

    def _neighbors(
        self, entity_id: str, question: str = ""
    ) -> tuple[tuple[GraphRelation, TraversalDirection, str], ...]:
        candidates: list[tuple[GraphRelation, TraversalDirection, str]] = []
        if self._config.direction in {
            TraversalDirection.OUTGOING,
            TraversalDirection.BOTH,
        }:
            candidates.extend(
                (relation, TraversalDirection.OUTGOING, relation.target_entity_id)
                for relation in self._outgoing.get(entity_id, ())
            )
        if self._config.direction in {
            TraversalDirection.INCOMING,
            TraversalDirection.BOTH,
        }:
            candidates.extend(
                (relation, TraversalDirection.INCOMING, relation.source_entity_id)
                for relation in self._incoming.get(entity_id, ())
            )
        query_tokens = set(tokenize(question))

        def relevance(relation: GraphRelation, neighbor_id: str) -> float:
            if not query_tokens:
                return 0.0
            neighbor = self._entities[neighbor_id]
            text = " ".join(
                (neighbor.canonical_name, *neighbor.aliases, *(e.quote for e in relation.evidence))
            )
            tokens = set(tokenize(text))
            return len(query_tokens & tokens) / len(query_tokens | tokens)

        return tuple(
            sorted(
                candidates,
                key=lambda item: (
                    -relevance(item[0], item[2]),
                    item[0].relation_type.value,
                    item[0].relation_id,
                    item[1].value,
                    item[2],
                ),
            )
        )


__all__ = [
    "GraphTraversalConfig",
    "GraphTraversalHit",
    "GraphTraversalResult",
    "GraphTraversalStep",
    "GraphTraverser",
    "TraversalDirection",
    "TraversalLimitReason",
    "load_graph_traversal_config",
    "load_graph_traverser",
]
