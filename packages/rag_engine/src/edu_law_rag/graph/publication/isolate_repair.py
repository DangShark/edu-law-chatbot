from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Literal

from pydantic import Field, model_validator

from edu_law_rag.graph.models import (
    EntityParticipationStatus,
    GraphEntity,
    GraphRelation,
    RelationLayer,
    RelationType,
    ReviewStatus,
    SupportingEvidence,
    load_entity_graph,
    relation_endpoint_types,
    relation_layer,
    write_entity_graph,
)
from edu_law_rag.graph.publication.builder import (
    EXPECTED_DOCUMENT_IDS,
    RelationTreeMapping,
    TreeMappingArtifact,
)
from edu_law_rag.graph.review.isolate_audit import (
    ISOLATE_AUDIT_PROMPT_VERSION,
    IsolateAuditDisposition,
    IsolateAuditFinalSet,
    IsolateAuditManifest,
    IsolateEntityRole,
)
from edu_law_rag.retrieval.contracts import ContractModel


class IsolateRepairPublicationManifest(ContractModel):
    schema_version: str = "4.0"
    status: Literal["PUBLISHED_CLEAN"] = "PUBLISHED_CLEAN"
    clean_tree_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    document_ids: tuple[str, ...] = Field(min_length=3, max_length=3)
    source_graph_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    source_mapping_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    isolate_audit_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    graph_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    mapping_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    entity_count: int = Field(ge=0)
    relation_count: int = Field(ge=0)
    applied_repair_count: int = Field(ge=0)
    applied_case_ids: tuple[str, ...] = ()

    @model_validator(mode="after")
    def validate_applied_repairs(self) -> IsolateRepairPublicationManifest:
        if self.document_ids != EXPECTED_DOCUMENT_IDS:
            raise ValueError("isolate repair manifest must contain the locked corpus")
        if self.applied_repair_count != len(self.applied_case_ids):
            raise ValueError("appliedRepairCount does not match appliedCaseIds")
        if self.applied_case_ids != tuple(sorted(set(self.applied_case_ids))):
            raise ValueError("applied isolate repair cases must be unique and sorted")
        return self


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _assert_repository_path(path: Path, repository_root: Path) -> None:
    try:
        path.resolve().relative_to(repository_root.resolve())
    except ValueError as exc:
        raise ValueError("isolate repair path is outside the repository") from exc


def _write_contract(path: Path, value: ContractModel) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(value.model_dump_json(indent=2, by_alias=True) + "\n", encoding="utf-8")
    temporary.replace(path)


def _relation_endpoints(
    *,
    isolate: GraphEntity,
    endpoint: GraphEntity,
    decision_role: IsolateEntityRole | None,
    relation_type: RelationType,
) -> tuple[str, str]:
    source_type, target_type = relation_endpoint_types(relation_type)
    if source_type is not target_type:
        if (isolate.entity_type, endpoint.entity_type) == (source_type, target_type):
            return isolate.entity_id, endpoint.entity_id
        if (endpoint.entity_type, isolate.entity_type) == (source_type, target_type):
            return endpoint.entity_id, isolate.entity_id
        raise ValueError("isolate repair endpoints violate relation ontology")
    if decision_role is None:
        raise ValueError("same-type isolate repair requires explicit isolateEntityRole")
    if decision_role is IsolateEntityRole.SOURCE:
        return isolate.entity_id, endpoint.entity_id
    return endpoint.entity_id, isolate.entity_id


def _relation_id(
    relation_type: RelationType,
    source_entity_id: str,
    target_entity_id: str,
    evidence: tuple[SupportingEvidence, ...],
) -> str:
    payload = json.dumps(
        {
            "relationType": str(relation_type),
            "sourceEntityId": source_entity_id,
            "targetEntityId": target_entity_id,
            "evidence": [item.model_dump(mode="json", by_alias=True) for item in evidence],
        },
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )
    digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()[:24]
    return f"relation:isolate_repair:{digest}"


def _approved_evidence(
    isolate: GraphEntity, endpoint: GraphEntity
) -> tuple[SupportingEvidence, ...]:
    isolate_node_ids = {item.node_id for item in isolate.evidence}
    endpoint_node_ids = {item.node_id for item in endpoint.evidence}
    shared_node_ids = isolate_node_ids.intersection(endpoint_node_ids)
    selected = (
        tuple(
            item
            for item in (*isolate.evidence, *endpoint.evidence)
            if item.node_id in shared_node_ids
        )
        if shared_node_ids
        else isolate.evidence
    )
    unique = {(item.node_id, item.quote): item for item in selected}
    return tuple(unique[key] for key in sorted(unique))


def _refresh_participation(
    entities: tuple[GraphEntity, ...], relations: tuple[GraphRelation, ...]
) -> tuple[GraphEntity, ...]:
    connected = {
        entity_id
        for relation in relations
        if relation_layer(relation.relation_type) is RelationLayer.SEMANTIC
        for entity_id in (relation.source_entity_id, relation.target_entity_id)
    }
    return tuple(
        entity.model_copy(
            update={
                "participation_status": (
                    EntityParticipationStatus.SEMANTIC_CONNECTED
                    if entity.entity_id in connected
                    else EntityParticipationStatus.RETRIEVAL_ONLY
                )
            }
        )
        for entity in entities
    )


def apply_isolate_audit_repairs(
    *,
    graph_path: Path,
    mapping_path: Path,
    audit_manifest_path: Path,
    final_audit_path: Path,
    graph_output_path: Path,
    mapping_output_path: Path,
    publication_manifest_path: Path,
    repository_root: Path,
) -> IsolateRepairPublicationManifest:
    paths = (
        graph_path,
        mapping_path,
        audit_manifest_path,
        final_audit_path,
        graph_output_path,
        mapping_output_path,
        publication_manifest_path,
    )
    for path in paths:
        _assert_repository_path(path, repository_root)
    graph = load_entity_graph(graph_path)
    mapping = TreeMappingArtifact.model_validate_json(mapping_path.read_text("utf-8"))
    audit_manifest = IsolateAuditManifest.model_validate_json(
        audit_manifest_path.read_text("utf-8")
    )
    final_audit = IsolateAuditFinalSet.model_validate_json(final_audit_path.read_text("utf-8"))
    if audit_manifest.graph_sha256 != _sha256(graph_path):
        raise ValueError("isolate repair source Graph differs from audit manifest")
    if audit_manifest.mapping_sha256 != _sha256(mapping_path):
        raise ValueError("isolate repair source mapping differs from audit manifest")
    if final_audit.graph_sha256 != audit_manifest.graph_sha256:
        raise ValueError("final isolate audit Graph differs from audit manifest")
    if final_audit.manifest_sha256 != _sha256(audit_manifest_path):
        raise ValueError("final isolate audit manifest hash differs from source")
    missing_endpoints = [
        decision.case_id
        for decision in final_audit.decisions
        if decision.disposition is IsolateAuditDisposition.MISSING_ENTITY_ENDPOINT
    ]
    if missing_endpoints:
        raise ValueError("missing endpoint repairs require a new entity extraction cycle")

    entities_by_id = {entity.entity_id: entity for entity in graph.entities}
    cases_by_id = {case.case_id: case for case in audit_manifest.cases}
    existing_identities = {
        (
            relation.relation_type,
            relation.source_entity_id,
            relation.target_entity_id,
        )
        for relation in graph.relations
    }
    repairs: list[GraphRelation] = []
    repair_mappings: list[RelationTreeMapping] = []
    applied_case_ids: list[str] = []
    for decision in final_audit.decisions:
        if decision.disposition is not IsolateAuditDisposition.MISSED_RELATION:
            continue
        case = cases_by_id[decision.case_id]
        endpoint_id = decision.candidate_endpoint_entity_id
        relation_type = decision.suggested_relation_type
        assert endpoint_id is not None and relation_type is not None
        isolate = entities_by_id[case.entity.entity_id]
        endpoint = entities_by_id[endpoint_id]
        source_id, target_id = _relation_endpoints(
            isolate=isolate,
            endpoint=endpoint,
            decision_role=decision.isolate_entity_role,
            relation_type=relation_type,
        )
        identity = (relation_type, source_id, target_id)
        if identity in existing_identities:
            raise ValueError("isolate repair duplicates an existing relation")
        evidence = _approved_evidence(isolate, endpoint)
        relation = GraphRelation(
            relation_id=_relation_id(relation_type, source_id, target_id, evidence),
            relation_type=relation_type,
            source_entity_id=source_id,
            target_entity_id=target_id,
            evidence=evidence,
            confidence=decision.confidence,
            review_status=ReviewStatus.APPROVED,
            model_name="DeepSeek-V4-Flash",
            prompt_version=f"{ISOLATE_AUDIT_PROMPT_VERSION}+human-review",
        )
        repairs.append(relation)
        repair_mappings.append(
            RelationTreeMapping(
                relation_id=relation.relation_id,
                supporting_node_ids=tuple(sorted({item.node_id for item in relation.evidence})),
            )
        )
        existing_identities.add(identity)
        applied_case_ids.append(decision.case_id)

    relations = tuple(sorted((*graph.relations, *repairs), key=lambda item: item.relation_id))
    repaired_graph = graph.model_copy(
        update={
            "entities": _refresh_participation(graph.entities, relations),
            "relations": relations,
        }
    )
    repaired_mapping = mapping.model_copy(
        update={
            "relation_mapping_count": len(mapping.relation_mappings) + len(repair_mappings),
            "relation_mappings": tuple(
                sorted(
                    (*mapping.relation_mappings, *repair_mappings),
                    key=lambda item: item.relation_id,
                )
            ),
        }
    )
    write_entity_graph(graph_output_path, repaired_graph)
    _write_contract(mapping_output_path, repaired_mapping)
    publication = IsolateRepairPublicationManifest(
        schema_version=repaired_graph.schema_version,
        clean_tree_sha256=repaired_graph.clean_tree_sha256,
        document_ids=EXPECTED_DOCUMENT_IDS,
        source_graph_sha256=_sha256(graph_path),
        source_mapping_sha256=_sha256(mapping_path),
        isolate_audit_sha256=_sha256(final_audit_path),
        graph_sha256=_sha256(graph_output_path),
        mapping_sha256=_sha256(mapping_output_path),
        entity_count=len(repaired_graph.entities),
        relation_count=len(repaired_graph.relations),
        applied_repair_count=len(applied_case_ids),
        applied_case_ids=tuple(sorted(applied_case_ids)),
    )
    _write_contract(publication_manifest_path, publication)
    return publication


__all__ = ["IsolateRepairPublicationManifest", "apply_isolate_audit_repairs"]
