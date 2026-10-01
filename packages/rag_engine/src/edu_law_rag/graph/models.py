from __future__ import annotations

import json
from enum import StrEnum
from pathlib import Path
from typing import Literal

import networkx as nx
from pydantic import Field, model_validator

from edu_law_rag.retrieval.contracts import ContractModel


class EntityType(StrEnum):
    DOCUMENT = "DOCUMENT"
    PROVISION = "PROVISION"
    LEGAL_CONCEPT = "LEGAL_CONCEPT"
    COHORT_PERIOD = "COHORT_PERIOD"


class RelationType(StrEnum):
    MAPPED_TO = "MAPPED_TO"
    DEFINED_IN = "DEFINED_IN"
    REFERS_TO = "REFERS_TO"
    APPLIES_TO = "APPLIES_TO"
    SUPERSEDES = "SUPERSEDES"
    REGULATES = "REGULATES"


class RelationLayer(StrEnum):
    STRUCTURAL = "STRUCTURAL"
    SEMANTIC = "SEMANTIC"


class VirtualRelationType(StrEnum):
    SUPPORTED_BY = "SUPPORTED_BY"


class EntityParticipationStatus(StrEnum):
    SEMANTIC_CONNECTED = "SEMANTIC_CONNECTED"
    RETRIEVAL_ONLY = "RETRIEVAL_ONLY"


class ReviewStatus(StrEnum):
    UNREVIEWED = "UNREVIEWED"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"


V2_RELATION_TYPES = tuple(RelationType)


_RELATION_ENDPOINT_TYPES: dict[RelationType, tuple[EntityType, EntityType]] = {
    RelationType.MAPPED_TO: (EntityType.PROVISION, EntityType.DOCUMENT),
    RelationType.DEFINED_IN: (EntityType.LEGAL_CONCEPT, EntityType.PROVISION),
    RelationType.REFERS_TO: (EntityType.PROVISION, EntityType.PROVISION),
    RelationType.APPLIES_TO: (EntityType.PROVISION, EntityType.COHORT_PERIOD),
    RelationType.SUPERSEDES: (EntityType.DOCUMENT, EntityType.DOCUMENT),
    RelationType.REGULATES: (EntityType.PROVISION, EntityType.LEGAL_CONCEPT),
}


def relation_endpoint_types(
    relation_type: RelationType,
) -> tuple[EntityType, EntityType]:
    return _RELATION_ENDPOINT_TYPES[relation_type]


def relation_layer(relation_type: RelationType) -> RelationLayer:
    if relation_type is RelationType.MAPPED_TO:
        return RelationLayer.STRUCTURAL
    return RelationLayer.SEMANTIC


def is_traversable_relation(relation_type: RelationType) -> bool:
    return relation_layer(relation_type) is RelationLayer.SEMANTIC


class SupportingEvidence(ContractModel):
    node_id: str = Field(min_length=1)
    quote: str = Field(min_length=1)


def evidence_document_ids(evidence: tuple[SupportingEvidence, ...]) -> frozenset[str]:
    """Read canonical node document identities without inferring scope from names."""
    return frozenset(
        parts[1]
        for item in evidence
        if len(parts := item.node_id.split(":", 2)) >= 2 and parts[0] == "node" and parts[1]
    )


class GraphEntity(ContractModel):
    entity_id: str = Field(min_length=1)
    entity_type: EntityType
    canonical_name: str = Field(min_length=1)
    aliases: tuple[str, ...] = ()
    evidence: tuple[SupportingEvidence, ...] = Field(min_length=1)
    confidence: float = Field(ge=0, le=1)
    review_status: ReviewStatus = ReviewStatus.UNREVIEWED
    participation_status: EntityParticipationStatus | None = None
    extraction_method: Literal["LLM"] = "LLM"
    model_name: str = Field(min_length=1)
    prompt_version: str = Field(min_length=1)

    @model_validator(mode="after")
    def validate_aliases(self) -> GraphEntity:
        normalized = [alias.casefold() for alias in self.aliases]
        if len(normalized) != len(set(normalized)):
            raise ValueError("entity aliases must be unique ignoring case")
        return self


class GraphRelation(ContractModel):
    relation_id: str = Field(min_length=1)
    relation_type: RelationType
    source_entity_id: str = Field(min_length=1)
    target_entity_id: str = Field(min_length=1)
    evidence: tuple[SupportingEvidence, ...] = Field(min_length=1)
    confidence: float = Field(ge=0, le=1)
    review_status: ReviewStatus = ReviewStatus.UNREVIEWED
    extraction_method: Literal["LLM"] = "LLM"
    model_name: str = Field(min_length=1)
    prompt_version: str = Field(min_length=1)


class EntityGraph(ContractModel):
    schema_version: str = "1.0"
    clean_tree_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    entities: tuple[GraphEntity, ...] = ()
    relations: tuple[GraphRelation, ...] = ()

    @model_validator(mode="after")
    def validate_references(self) -> EntityGraph:
        entity_ids = [entity.entity_id for entity in self.entities]
        if len(entity_ids) != len(set(entity_ids)):
            raise ValueError("entity IDs must be unique")
        relation_ids = [relation.relation_id for relation in self.relations]
        if len(relation_ids) != len(set(relation_ids)):
            raise ValueError("relation IDs must be unique")
        known = set(entity_ids)
        for relation in self.relations:
            if relation.source_entity_id not in known or relation.target_entity_id not in known:
                raise ValueError("relation endpoint must reference a known entity")
        return self


def to_networkx(graph: EntityGraph) -> nx.MultiDiGraph:
    result = nx.MultiDiGraph(
        schema_version=graph.schema_version,
        clean_tree_sha256=graph.clean_tree_sha256,
    )
    for entity in graph.entities:
        attributes = entity.model_dump(mode="json", by_alias=True)
        result.add_node(entity.entity_id, **attributes)
    for relation in graph.relations:
        attributes = relation.model_dump(mode="json", by_alias=True)
        result.add_edge(
            relation.source_entity_id,
            relation.target_entity_id,
            key=relation.relation_id,
            **attributes,
        )
    return result


def write_entity_graph(path: Path, graph: EntityGraph) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = path.with_suffix(path.suffix + ".tmp")
    temporary_path.write_text(
        graph.model_dump_json(indent=2, by_alias=True) + "\n", encoding="utf-8"
    )
    temporary_path.replace(path)


def load_entity_graph(path: Path) -> EntityGraph:
    return EntityGraph.model_validate(json.loads(path.read_text(encoding="utf-8")))


__all__ = [
    "EntityGraph",
    "EntityParticipationStatus",
    "EntityType",
    "GraphEntity",
    "GraphRelation",
    "RelationType",
    "RelationLayer",
    "ReviewStatus",
    "SupportingEvidence",
    "V2_RELATION_TYPES",
    "VirtualRelationType",
    "evidence_document_ids",
    "is_traversable_relation",
    "load_entity_graph",
    "relation_endpoint_types",
    "relation_layer",
    "to_networkx",
    "write_entity_graph",
]
