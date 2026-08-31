from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Literal

from pydantic import Field, model_validator

from edu_law_rag.graph.models import (
    EntityType,
    GraphRelation,
    RelationType,
    ReviewStatus,
    load_entity_graph,
    write_entity_graph,
)
from edu_law_rag.graph.publication.builder import (
    EXPECTED_DOCUMENT_IDS,
    CandidateKind,
    DecisionStatus,
    GraphReviewManifest,
    RelationTreeMapping,
    TreeMappingArtifact,
    validate_review_coverage,
)
from edu_law_rag.graph.publication.isolate_repair import IsolateRepairPublicationManifest
from edu_law_rag.graph.relations.candidates import RelationCandidateSet
from edu_law_rag.retrieval.contracts import ContractModel


class OwnershipRepairPublicationManifest(ContractModel):
    schema_version: str = "4.1"
    status: Literal["PUBLISHED_CLEAN"] = "PUBLISHED_CLEAN"
    clean_tree_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    document_ids: tuple[str, ...] = Field(min_length=3, max_length=3)
    source_graph_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    source_mapping_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    source_publication_manifest_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    ownership_candidates_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    ownership_review_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    graph_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    mapping_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    entity_count: int = Field(ge=0)
    relation_count: int = Field(ge=0)
    applied_ownership_count: int = Field(ge=1)
    applied_relation_ids: tuple[str, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_publication(self) -> OwnershipRepairPublicationManifest:
        if self.document_ids != EXPECTED_DOCUMENT_IDS:
            raise ValueError("ownership repair manifest must contain the locked corpus")
        if self.applied_ownership_count != len(self.applied_relation_ids):
            raise ValueError("appliedOwnershipCount does not match appliedRelationIds")
        if self.applied_relation_ids != tuple(sorted(set(self.applied_relation_ids))):
            raise ValueError("applied ownership relation IDs must be unique and sorted")
        return self


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _write_contract(path: Path, value: ContractModel) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(value.model_dump_json(indent=2, by_alias=True) + "\n", encoding="utf-8")
    temporary.replace(path)


def _assert_repository_path(path: Path, repository_root: Path) -> None:
    try:
        path.resolve().relative_to(repository_root.resolve())
    except ValueError as exc:
        raise ValueError("ownership repair path is outside the repository") from exc


def _document_id(node_id: str) -> str:
    parts = node_id.split(":", 2)
    if len(parts) < 2 or parts[0] != "node":
        raise ValueError("ownership evidence has an invalid Tree node ID")
    return parts[1]


def apply_reviewed_ownership_repairs(
    *,
    graph_path: Path,
    mapping_path: Path,
    source_publication_manifest_path: Path,
    relation_candidates_path: Path,
    review_manifest_path: Path,
    graph_output_path: Path,
    mapping_output_path: Path,
    publication_manifest_path: Path,
    repository_root: Path,
) -> OwnershipRepairPublicationManifest:
    paths = (
        graph_path,
        mapping_path,
        source_publication_manifest_path,
        relation_candidates_path,
        review_manifest_path,
        graph_output_path,
        mapping_output_path,
        publication_manifest_path,
    )
    for path in paths:
        _assert_repository_path(path, repository_root)
    source_paths = {path.resolve() for path in paths[:5]}
    output_paths = tuple(path.resolve() for path in paths[5:])
    if len(set(output_paths)) != len(output_paths) or source_paths & set(output_paths):
        raise ValueError("ownership repair outputs must be distinct from inputs and each other")
    graph = load_entity_graph(graph_path)
    mapping = TreeMappingArtifact.model_validate_json(mapping_path.read_text(encoding="utf-8"))
    source_publication = IsolateRepairPublicationManifest.model_validate_json(
        source_publication_manifest_path.read_text(encoding="utf-8")
    )
    candidates = RelationCandidateSet.model_validate_json(
        relation_candidates_path.read_text(encoding="utf-8")
    )
    review = GraphReviewManifest.model_validate_json(
        review_manifest_path.read_text(encoding="utf-8")
    )
    if (
        source_publication.graph_sha256 != _sha256(graph_path)
        or source_publication.mapping_sha256 != _sha256(mapping_path)
        or source_publication.clean_tree_sha256 != graph.clean_tree_sha256
        or mapping.clean_tree_sha256 != graph.clean_tree_sha256
    ):
        raise ValueError("ownership repair source publication is inconsistent")
    if (
        candidates.clean_tree_sha256 != graph.clean_tree_sha256
        or review.clean_tree_sha256 != graph.clean_tree_sha256
        or review.relation_candidates_sha256 != _sha256(relation_candidates_path)
        or review.canonical_entity_set_sha256 != candidates.canonical_entity_set_sha256
    ):
        raise ValueError("ownership repair candidate/review provenance is inconsistent")
    relation_by_id = {
        candidate.relation.relation_id: candidate.relation for candidate in candidates.candidates
    }
    validate_review_coverage(
        review,
        entity_candidate_ids=set(),
        relation_candidate_ids=set(relation_by_id),
    )
    decisions = {
        decision.candidate_id: decision
        for decision in review.decisions
        if decision.candidate_kind is CandidateKind.RELATION
    }
    if any(
        decisions[relation_id].decision is not DecisionStatus.APPROVED
        for relation_id in relation_by_id
    ):
        raise ValueError("all ownership repair candidates must receive final approval")

    entities = {entity.entity_id: entity for entity in graph.entities}
    existing_ids = {relation.relation_id for relation in graph.relations}
    existing_ownership = {
        relation.source_entity_id
        for relation in graph.relations
        if relation.relation_type is RelationType.MAPPED_TO
    }
    approved: list[GraphRelation] = []
    relation_mappings: list[RelationTreeMapping] = []
    for relation_id in sorted(relation_by_id):
        relation = relation_by_id[relation_id]
        if relation_id in existing_ids or relation.relation_type is not RelationType.MAPPED_TO:
            raise ValueError("ownership repair must add new MAPPED_TO relations only")
        source = entities.get(relation.source_entity_id)
        target = entities.get(relation.target_entity_id)
        if (
            source is None
            or target is None
            or source.entity_type is not EntityType.PROVISION
            or target.entity_type is not EntityType.DOCUMENT
            or source.entity_id in existing_ownership
        ):
            raise ValueError("ownership repair endpoints violate the graph contract")
        source_documents = {_document_id(item.node_id) for item in source.evidence}
        target_documents = {_document_id(item.node_id) for item in target.evidence}
        evidence_nodes = {item.node_id for item in relation.evidence}
        if (
            len(source_documents) != 1
            or source_documents != target_documents
            or not evidence_nodes
            or not evidence_nodes.issubset({item.node_id for item in source.evidence})
        ):
            raise ValueError("ownership repair is not grounded in document-consistent evidence")
        approved_relation = relation.model_copy(update={"review_status": ReviewStatus.APPROVED})
        approved.append(approved_relation)
        relation_mappings.append(
            RelationTreeMapping(
                relation_id=relation_id,
                supporting_node_ids=tuple(sorted(evidence_nodes)),
            )
        )
        existing_ownership.add(source.entity_id)

    provisions = {
        entity.entity_id for entity in graph.entities if entity.entity_type is EntityType.PROVISION
    }
    if existing_ownership != provisions:
        raise ValueError("ownership repair did not close every PROVISION mapping")
    relations = tuple(sorted((*graph.relations, *approved), key=lambda item: item.relation_id))
    repaired_graph = graph.model_copy(update={"relations": relations})
    repaired_mapping = mapping.model_copy(
        update={
            "relation_mapping_count": len(mapping.relation_mappings) + len(relation_mappings),
            "relation_mappings": tuple(
                sorted(
                    (*mapping.relation_mappings, *relation_mappings),
                    key=lambda item: item.relation_id,
                )
            ),
        }
    )
    write_entity_graph(graph_output_path, repaired_graph)
    _write_contract(mapping_output_path, repaired_mapping)
    publication = OwnershipRepairPublicationManifest(
        clean_tree_sha256=graph.clean_tree_sha256,
        document_ids=EXPECTED_DOCUMENT_IDS,
        source_graph_sha256=_sha256(graph_path),
        source_mapping_sha256=_sha256(mapping_path),
        source_publication_manifest_sha256=_sha256(source_publication_manifest_path),
        ownership_candidates_sha256=_sha256(relation_candidates_path),
        ownership_review_sha256=_sha256(review_manifest_path),
        graph_sha256=_sha256(graph_output_path),
        mapping_sha256=_sha256(mapping_output_path),
        entity_count=len(repaired_graph.entities),
        relation_count=len(repaired_graph.relations),
        applied_ownership_count=len(approved),
        applied_relation_ids=tuple(sorted(relation.relation_id for relation in approved)),
    )
    _write_contract(publication_manifest_path, publication)
    return publication


__all__ = ["OwnershipRepairPublicationManifest", "apply_reviewed_ownership_repairs"]
