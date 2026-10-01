"""Reject reviewed false-positive relations without inventing replacement edges."""

import hashlib
from pathlib import Path
from typing import Literal

from pydantic import Field

from edu_law_rag.graph.models import (
    EntityGraph,
    EntityParticipationStatus,
    RelationLayer,
    load_entity_graph,
    relation_layer,
)
from edu_law_rag.graph.publication.builder import TreeMappingArtifact
from edu_law_rag.retrieval.contracts import ContractModel


class ReviewPatchManifest(ContractModel):
    schema_version: str = "1.0"
    review_method: Literal["ASSISTANT_SOURCE_REVIEW"] = "ASSISTANT_SOURCE_REVIEW"
    status: Literal["PUBLISHED_CORRECTION"] = "PUBLISHED_CORRECTION"
    clean_tree_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    source_tree_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    source_graph_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    source_mapping_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    review_patch_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    graph_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    mapping_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    document_ids: tuple[str, ...]
    entity_count: int
    relation_count: int
    rejected_relation_ids: tuple[str, ...]


def apply_relation_rejections(
    *,
    graph_path: Path,
    mapping_path: Path,
    expected_graph_sha256: str,
    expected_mapping_sha256: str,
    rejected_relation_ids: tuple[str, ...],
) -> tuple[EntityGraph, TreeMappingArtifact]:
    for path, expected in (
        (graph_path, expected_graph_sha256),
        (mapping_path, expected_mapping_sha256),
    ):
        if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            raise ValueError("review patch source hash mismatch")
    graph = load_entity_graph(graph_path)
    mapping = TreeMappingArtifact.model_validate_json(mapping_path.read_text(encoding="utf-8"))
    if graph.clean_tree_sha256 != mapping.clean_tree_sha256:
        raise ValueError("review patch Tree hash mismatch")
    relation_ids = {relation.relation_id for relation in graph.relations}
    if {row.relation_id for row in mapping.relation_mappings} != relation_ids:
        raise ValueError("source relation mapping coverage mismatch")
    if {row.entity_id for row in mapping.entity_mappings} != {e.entity_id for e in graph.entities}:
        raise ValueError("source entity mapping coverage mismatch")
    rejected = set(rejected_relation_ids)
    if not rejected or len(rejected) != len(rejected_relation_ids) or not rejected <= relation_ids:
        raise ValueError("review patch requires unique existing relation IDs")
    relations = tuple(r for r in graph.relations if r.relation_id not in rejected)
    mapped = tuple(r for r in mapping.relation_mappings if r.relation_id not in rejected)
    connected = {
        endpoint
        for r in relations
        if relation_layer(r.relation_type) is RelationLayer.SEMANTIC
        for endpoint in (r.source_entity_id, r.target_entity_id)
    }
    entities = tuple(
        e.model_copy(
            update={
                "participation_status": (
                    EntityParticipationStatus.SEMANTIC_CONNECTED
                    if e.entity_id in connected
                    else EntityParticipationStatus.RETRIEVAL_ONLY
                )
            }
        )
        for e in graph.entities
    )
    return (
        graph.model_copy(update={"relations": relations, "entities": entities}),
        mapping.model_copy(
            update={"relation_mappings": mapped, "relation_mapping_count": len(mapped)}
        ),
    )
