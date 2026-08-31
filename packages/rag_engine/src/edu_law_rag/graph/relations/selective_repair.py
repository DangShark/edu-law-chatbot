from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Self

from pydantic import Field, model_validator

from edu_law_rag.graph.entities.contracts import ExtractionNode
from edu_law_rag.graph.models import V2_RELATION_TYPES, EntityGraph, EntityType
from edu_law_rag.graph.relations.extraction import (
    RelationEntityRef,
    RelationExtractionContext,
)
from edu_law_rag.retrieval.contracts import ContractModel


class SelectiveRelationRepairCase(ContractModel):
    case_id: str = Field(pattern=r"^[a-z0-9][a-z0-9:_-]{2,159}$")
    target_entity_id: str = Field(min_length=1)
    endpoint_entity_id: str = Field(min_length=1)
    node_ids: tuple[str, ...] = Field(min_length=1, max_length=16)

    @model_validator(mode="after")
    def validate_case(self) -> Self:
        if self.target_entity_id == self.endpoint_entity_id:
            raise ValueError("selective relation repair endpoints must be distinct")
        if len(self.node_ids) != len(set(self.node_ids)):
            raise ValueError("selective relation repair node IDs must be unique")
        return self


class SelectiveRelationRepairCaseSet(ContractModel):
    schema_version: str = "1.0"
    clean_tree_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    source_graph_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    cases: tuple[SelectiveRelationRepairCase, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_cases(self) -> Self:
        case_ids = [case.case_id for case in self.cases]
        target_ids = [case.target_entity_id for case in self.cases]
        if case_ids != sorted(case_ids) or len(case_ids) != len(set(case_ids)):
            raise ValueError("selective relation repair case IDs must be unique and sorted")
        if len(target_ids) != len(set(target_ids)):
            raise ValueError("selective relation repair targets must be unique")
        return self


def load_selective_relation_repair_cases(
    path: Path,
) -> SelectiveRelationRepairCaseSet:
    return SelectiveRelationRepairCaseSet.model_validate_json(path.read_text(encoding="utf-8"))


def build_selective_relation_repair_contexts(
    *,
    clean_tree_path: Path,
    source_graph_path: Path,
    graph: EntityGraph,
    cases: SelectiveRelationRepairCaseSet,
    max_context_characters: int,
) -> tuple[RelationExtractionContext, ...]:
    if cases.clean_tree_sha256 != _sha256(clean_tree_path) or cases.source_graph_sha256 != _sha256(
        source_graph_path
    ):
        raise ValueError("selective relation repair source hashes do not match")

    tree = json.loads(clean_tree_path.read_text(encoding="utf-8"))
    documents = tree.get("documents")
    if not isinstance(documents, list):
        raise ValueError("clean Tree documents are invalid")
    documents_by_id = {str(document["documentId"]): document for document in documents}
    nodes_by_id = {
        str(node["nodeId"]): node for document in documents for node in document.get("nodes", [])
    }
    entities_by_id = {entity.entity_id: entity for entity in graph.entities}
    document_entities = tuple(
        entity for entity in graph.entities if entity.entity_type is EntityType.DOCUMENT
    )

    contexts: list[RelationExtractionContext] = []
    for case in cases.cases:
        target = entities_by_id.get(case.target_entity_id)
        endpoint = entities_by_id.get(case.endpoint_entity_id)
        if target is None or endpoint is None:
            raise ValueError("selective relation repair references an unknown entity")
        if (
            target.entity_type is not EntityType.LEGAL_CONCEPT
            or endpoint.entity_type is not EntityType.PROVISION
        ):
            raise ValueError(
                "selective relation repair requires LEGAL_CONCEPT and PROVISION endpoints"
            )

        selected_nodes = tuple(
            nodes_by_id[node_id] for node_id in sorted(case.node_ids) if node_id in nodes_by_id
        )
        if len(selected_nodes) != len(case.node_ids):
            raise ValueError("selective relation repair references an unknown Tree node")
        document_ids = {str(node.get("documentId")) for node in selected_nodes}
        if len(document_ids) != 1:
            raise ValueError("selective relation repair nodes must share one document")
        document_id = next(iter(document_ids))
        document = documents_by_id.get(document_id)
        if document is None:
            raise ValueError("selective relation repair document is unknown")

        selected_node_ids = set(case.node_ids)
        if not any(item.node_id in selected_node_ids for item in target.evidence) or not any(
            item.node_id in selected_node_ids for item in endpoint.evidence
        ):
            raise ValueError("selective relation repair must include evidence for both endpoints")
        if any(
            _document_id_from_node_id(item.node_id) != document_id
            for entity in (target, endpoint)
            for item in entity.evidence
        ):
            raise ValueError("selective relation repair endpoints must share one document")

        document_entity = next(
            (
                entity
                for entity in document_entities
                if any(
                    _document_id_from_node_id(item.node_id) == document_id
                    for item in entity.evidence
                )
            ),
            None,
        )
        if document_entity is None:
            raise ValueError("selective relation repair document entity is missing")
        included = sorted((document_entity, target, endpoint), key=lambda entity: entity.entity_id)
        context = RelationExtractionContext(
            context_id=f"relation-repair-selective:{_stable_id(case.case_id)}",
            document_id=document_id,
            document_number=str(document["documentNumber"]),
            document_entity_id=document_entity.entity_id,
            allowed_relation_types=V2_RELATION_TYPES,
            local_entity_ids=tuple(sorted((target.entity_id, endpoint.entity_id))),
            audit_entity_ids=(target.entity_id,),
            entities=tuple(
                RelationEntityRef(
                    entity_id=entity.entity_id,
                    entity_type=entity.entity_type,
                    canonical_name=entity.canonical_name,
                    aliases=entity.aliases,
                )
                for entity in included
            ),
            nodes=tuple(_extraction_node(node) for node in selected_nodes),
        )
        if len(context.model_dump_json(by_alias=True)) > max_context_characters:
            raise ValueError(
                f"selective relation context exceeds {max_context_characters} characters"
            )
        contexts.append(context)
    return tuple(contexts)


def _extraction_node(node: dict[str, object]) -> ExtractionNode:
    provenance = node.get("provenance")
    hierarchy_path = node.get("hierarchyPath")
    if not isinstance(provenance, dict):
        raise ValueError("clean Tree node provenance is invalid")
    if not isinstance(hierarchy_path, list) or not all(
        isinstance(item, str) for item in hierarchy_path
    ):
        raise ValueError("clean Tree node hierarchyPath is invalid")
    return ExtractionNode(
        node_id=str(node["nodeId"]),
        node_type=str(node["nodeType"]),
        hierarchy_path=tuple(hierarchy_path),
        normalized_text=str(node["normalizedText"]),
        page_start=int(provenance["canonicalPageStart"]),
        page_end=int(provenance["canonicalPageEnd"]),
    )


def _document_id_from_node_id(node_id: str) -> str:
    parts = node_id.split(":", 2)
    if len(parts) < 2 or parts[0] != "node":
        raise ValueError("entity evidence node ID is invalid")
    return parts[1]


def _stable_id(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()[:16]


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


__all__ = [
    "SelectiveRelationRepairCase",
    "SelectiveRelationRepairCaseSet",
    "build_selective_relation_repair_contexts",
    "load_selective_relation_repair_cases",
]
