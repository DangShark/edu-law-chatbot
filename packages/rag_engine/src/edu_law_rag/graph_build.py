from __future__ import annotations

import hashlib
import json
from enum import StrEnum
from pathlib import Path
from typing import Any, Literal, Self

from pydantic import Field, model_validator

from edu_law_rag.contracts import ContractModel
from edu_law_rag.entity_candidates import EntityCandidateSet
from edu_law_rag.graph import (
    EntityGraph,
    EntityType,
    GraphEntity,
    GraphRelation,
    RelationType,
    ReviewStatus,
    write_entity_graph,
)
from edu_law_rag.relation_candidates import RelationCandidateSet

EXPECTED_DOCUMENT_IDS = (
    "vnu_qd_3079_2010",
    "vnu_qd_3626_2022",
    "vnu_qd_5115_2014",
)


class CandidateKind(StrEnum):
    ENTITY = "ENTITY"
    RELATION = "RELATION"


class DecisionStatus(StrEnum):
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"


class CandidateDecision(ContractModel):
    candidate_kind: CandidateKind
    candidate_id: str = Field(min_length=1)
    decision: DecisionStatus
    reason_code: str = Field(pattern=r"^[A-Z][A-Z0-9_]{2,79}$")
    reason: str = Field(min_length=1, max_length=1_000)


class GraphReviewManifest(ContractModel):
    schema_version: str = "1.0"
    clean_tree_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    entity_candidates_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    relation_candidates_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    assistant_report_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    review_overrides_sha256: str | None = Field(
        default=None, pattern=r"^[0-9a-f]{64}$"
    )
    assistant_model_names: tuple[str, ...] = Field(min_length=1)
    assistant_prompt_version: str = Field(min_length=1)
    review_method: Literal["LLM_ASSISTED_HUMAN_PROXY"] = "LLM_ASSISTED_HUMAN_PROXY"
    review_policy_version: str = Field(min_length=1)
    reviewer: str = Field(min_length=1)
    decisions: tuple[CandidateDecision, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_decision_identity(self) -> Self:
        identities = [
            (decision.candidate_kind.value, decision.candidate_id)
            for decision in self.decisions
        ]
        if identities != sorted(identities) or len(identities) != len(set(identities)):
            raise ValueError("review decisions must have unique and sorted identities")
        return self


def validate_review_coverage(
    manifest: GraphReviewManifest,
    *,
    entity_candidate_ids: set[str],
    relation_candidate_ids: set[str],
) -> None:
    actual_entities = {
        decision.candidate_id
        for decision in manifest.decisions
        if decision.candidate_kind is CandidateKind.ENTITY
    }
    actual_relations = {
        decision.candidate_id
        for decision in manifest.decisions
        if decision.candidate_kind is CandidateKind.RELATION
    }
    if (
        actual_entities != entity_candidate_ids
        or actual_relations != relation_candidate_ids
    ):
        raise ValueError("review manifest must provide full candidate coverage")


class EntityTreeMapping(ContractModel):
    entity_id: str = Field(min_length=1)
    supporting_node_ids: tuple[str, ...] = Field(min_length=1)


class RelationTreeMapping(ContractModel):
    relation_id: str = Field(min_length=1)
    supporting_node_ids: tuple[str, ...] = Field(min_length=1)


class TreeMappingArtifact(ContractModel):
    schema_version: str = "1.0"
    clean_tree_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    entity_mapping_count: int = Field(ge=0)
    relation_mapping_count: int = Field(ge=0)
    entity_mappings: tuple[EntityTreeMapping, ...] = ()
    relation_mappings: tuple[RelationTreeMapping, ...] = ()

    @model_validator(mode="after")
    def validate_counts(self) -> Self:
        if self.entity_mapping_count != len(self.entity_mappings):
            raise ValueError("entityMappingCount does not match entityMappings")
        if self.relation_mapping_count != len(self.relation_mappings):
            raise ValueError("relationMappingCount does not match relationMappings")
        return self


class UnresolvedCandidate(ContractModel):
    candidate_kind: CandidateKind
    candidate_id: str = Field(min_length=1)
    reason_code: str = Field(pattern=r"^[A-Z][A-Z0-9_]{2,79}$")
    reason: str = Field(min_length=1, max_length=1_000)


class GraphUnresolvedReport(ContractModel):
    schema_version: str = "1.0"
    clean_tree_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    unresolved_count: int = Field(ge=0)
    items: tuple[UnresolvedCandidate, ...] = ()

    @model_validator(mode="after")
    def validate_count(self) -> Self:
        if self.unresolved_count != len(self.items):
            raise ValueError("unresolvedCount does not match items")
        return self


class GraphBuildManifest(ContractModel):
    schema_version: str = "1.0"
    status: Literal["PUBLISHED_CLEAN"] = "PUBLISHED_CLEAN"
    clean_tree_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    entity_candidates_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    relation_candidates_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    review_manifest_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    graph_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    mapping_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    unresolved_report_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    document_ids: tuple[str, ...] = Field(min_length=3, max_length=3)
    entity_candidate_count: int = Field(ge=0)
    relation_candidate_count: int = Field(ge=0)
    approved_entity_count: int = Field(ge=0)
    approved_relation_count: int = Field(ge=0)
    unresolved_count: int = Field(ge=0)

    @model_validator(mode="after")
    def validate_corpus(self) -> Self:
        if self.document_ids != EXPECTED_DOCUMENT_IDS:
            raise ValueError("graph manifest must contain the three locked documents")
        return self


class GraphBuildResult(ContractModel):
    graph: EntityGraph
    mapping: TreeMappingArtifact
    unresolved: GraphUnresolvedReport
    manifest: GraphBuildManifest


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _write_contract(path: Path, value: ContractModel) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(
        value.model_dump_json(indent=2, by_alias=True) + "\n", encoding="utf-8"
    )
    temporary.replace(path)


def _assert_artifact_paths(
    *, repository_root: Path, source_paths: tuple[Path, ...], output_paths: tuple[Path, ...]
) -> None:
    graph_source = (repository_root / "data/graph_extraction").resolve()
    processed = (repository_root / "data/processed").resolve()
    reports = (repository_root / "data/reports").resolve()
    temporary = (repository_root / "tmp").resolve()
    clean_tree = (repository_root / "data/processed/clean-tree.json").resolve()
    if source_paths[0] != clean_tree:
        raise ValueError("graph build requires the published clean Tree path")
    if any(
        not (path.is_relative_to(graph_source) or path.is_relative_to(temporary))
        for path in source_paths[1:]
    ):
        raise ValueError("graph build inputs must use approved artifact directories")
    if any(
        not (
            path.is_relative_to(processed)
            or path.is_relative_to(reports)
            or path.is_relative_to(temporary)
        )
        for path in output_paths
    ):
        raise ValueError("graph build outputs must use approved artifact directories")
    if len(set(output_paths)) != len(output_paths):
        raise ValueError("graph build output paths must be distinct")


def _load_tree(path: Path) -> tuple[dict[str, dict[str, Any]], tuple[str, ...]]:
    payload: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    if payload.get("status") != "PUBLISHED_CLEAN":
        raise ValueError("graph build requires a PUBLISHED_CLEAN tree")
    documents = payload.get("documents")
    if not isinstance(documents, list):
        raise ValueError("clean Tree documents must be a list")
    document_ids = tuple(sorted(str(document.get("documentId")) for document in documents))
    if document_ids != EXPECTED_DOCUMENT_IDS:
        raise ValueError("clean Tree must contain the three locked documents")
    nodes: dict[str, dict[str, Any]] = {}
    for document in documents:
        for node in document.get("nodes", []):
            node_id = node.get("nodeId")
            if not isinstance(node_id, str) or node_id in nodes:
                raise ValueError("clean Tree node IDs must be present and unique")
            nodes[node_id] = node
    return nodes, document_ids


def _validate_evidence(
    candidate: GraphEntity | GraphRelation, nodes: dict[str, dict[str, Any]]
) -> tuple[str, ...]:
    node_ids: set[str] = set()
    for evidence in candidate.evidence:
        node = nodes.get(evidence.node_id)
        if node is None:
            raise ValueError("candidate evidence references an unknown tree node")
        normalized_text = node.get("normalizedText")
        if not isinstance(normalized_text, str) or evidence.quote not in normalized_text:
            raise ValueError("candidate evidence is not verbatim in the clean Tree")
        node_ids.add(evidence.node_id)
    return tuple(sorted(node_ids))


def _validate_relation_policy(
    relation: GraphRelation, entities_by_id: dict[str, GraphEntity]
) -> None:
    source = entities_by_id.get(relation.source_entity_id)
    target = entities_by_id.get(relation.target_entity_id)
    if source is None or target is None:
        raise ValueError("relation endpoint must reference an entity candidate")
    expected = {
        RelationType.MAPPED_TO: (EntityType.PROVISION, EntityType.DOCUMENT),
        RelationType.DEFINED_IN: (EntityType.LEGAL_CONCEPT, EntityType.PROVISION),
        RelationType.REFERS_TO: (EntityType.PROVISION, EntityType.PROVISION),
        RelationType.APPLIES_TO: (EntityType.PROVISION, EntityType.COHORT_PERIOD),
        RelationType.SUPERSEDES: (EntityType.DOCUMENT, EntityType.DOCUMENT),
    }[relation.relation_type]
    if (source.entity_type, target.entity_type) != expected:
        raise ValueError("relation endpoints violate the locked ontology")
    if source.entity_id == target.entity_id:
        raise ValueError("reviewed graph cannot contain self-loop relations")


def build_reviewed_graph(
    *,
    clean_tree_path: Path,
    entity_candidates_path: Path,
    relation_candidates_path: Path,
    review_manifest_path: Path,
    graph_output_path: Path,
    mapping_output_path: Path,
    unresolved_output_path: Path,
    build_manifest_output_path: Path,
    repository_root: Path,
) -> GraphBuildResult:
    repository_root = repository_root.resolve()
    sources = tuple(
        path.resolve()
        for path in (
            clean_tree_path,
            entity_candidates_path,
            relation_candidates_path,
            review_manifest_path,
        )
    )
    outputs = tuple(
        path.resolve()
        for path in (
            graph_output_path,
            mapping_output_path,
            unresolved_output_path,
            build_manifest_output_path,
        )
    )
    _assert_artifact_paths(
        repository_root=repository_root, source_paths=sources, output_paths=outputs
    )
    tree_path, entity_path, relation_path, review_path = sources
    nodes, document_ids = _load_tree(tree_path)
    tree_hash = _sha256(tree_path)
    entity_hash = _sha256(entity_path)
    relation_hash = _sha256(relation_path)
    entity_set = EntityCandidateSet.model_validate_json(
        entity_path.read_text(encoding="utf-8")
    )
    relation_set = RelationCandidateSet.model_validate_json(
        relation_path.read_text(encoding="utf-8")
    )
    review = GraphReviewManifest.model_validate_json(
        review_path.read_text(encoding="utf-8")
    )
    if entity_set.clean_tree_sha256 != tree_hash:
        raise ValueError("entity candidates do not match the clean Tree hash")
    if relation_set.clean_tree_sha256 != tree_hash:
        raise ValueError("relation candidates do not match the clean Tree hash")
    if relation_set.entity_candidates_sha256 != entity_hash:
        raise ValueError("relation candidates do not match entity candidates")
    if (
        review.clean_tree_sha256 != tree_hash
        or review.entity_candidates_sha256 != entity_hash
        or review.relation_candidates_sha256 != relation_hash
    ):
        raise ValueError("review manifest source hashes do not match graph inputs")

    entities_by_id = {
        candidate.entity.entity_id: candidate.entity
        for candidate in entity_set.candidates
    }
    relations_by_id = {
        candidate.relation.relation_id: candidate.relation
        for candidate in relation_set.candidates
    }
    validate_review_coverage(
        review,
        entity_candidate_ids=set(entities_by_id),
        relation_candidate_ids=set(relations_by_id),
    )
    decisions = {
        (decision.candidate_kind, decision.candidate_id): decision
        for decision in review.decisions
    }

    entity_mappings: list[EntityTreeMapping] = []
    approved_entities: list[GraphEntity] = []
    unresolved: list[UnresolvedCandidate] = []
    for entity_id, entity in sorted(entities_by_id.items()):
        supporting_node_ids = _validate_evidence(entity, nodes)
        decision = decisions[(CandidateKind.ENTITY, entity_id)]
        if decision.decision is DecisionStatus.REJECTED:
            unresolved.append(
                UnresolvedCandidate(
                    candidate_kind=CandidateKind.ENTITY,
                    candidate_id=entity_id,
                    reason_code=decision.reason_code,
                    reason=decision.reason,
                )
            )
            continue
        approved_entities.append(
            entity.model_copy(update={"review_status": ReviewStatus.APPROVED})
        )
        entity_mappings.append(
            EntityTreeMapping(
                entity_id=entity_id, supporting_node_ids=supporting_node_ids
            )
        )

    approved_entity_ids = {entity.entity_id for entity in approved_entities}
    approved_document_ids = {
        str(nodes[mapping.supporting_node_ids[0]]["documentId"])
        for mapping in entity_mappings
        if entities_by_id[mapping.entity_id].entity_type is EntityType.DOCUMENT
        and nodes[mapping.supporting_node_ids[0]].get("nodeType") == "DOCUMENT"
    }
    if tuple(sorted(approved_document_ids)) != EXPECTED_DOCUMENT_IDS:
        raise ValueError("all three DOCUMENT entities must be approved and mapped to roots")

    relation_mappings: list[RelationTreeMapping] = []
    approved_relations: list[GraphRelation] = []
    for relation_id, relation in sorted(relations_by_id.items()):
        supporting_node_ids = _validate_evidence(relation, nodes)
        decision = decisions[(CandidateKind.RELATION, relation_id)]
        if decision.decision is DecisionStatus.REJECTED:
            unresolved.append(
                UnresolvedCandidate(
                    candidate_kind=CandidateKind.RELATION,
                    candidate_id=relation_id,
                    reason_code=decision.reason_code,
                    reason=decision.reason,
                )
            )
            continue
        _validate_relation_policy(relation, entities_by_id)
        if (
            relation.source_entity_id not in approved_entity_ids
            or relation.target_entity_id not in approved_entity_ids
        ):
            unresolved.append(
                UnresolvedCandidate(
                    candidate_kind=CandidateKind.RELATION,
                    candidate_id=relation_id,
                    reason_code="ENDPOINT_NOT_APPROVED",
                    reason=(
                        "An approved relation cannot enter retrieval because an "
                        "endpoint was rejected."
                    ),
                )
            )
            continue
        approved_relations.append(
            relation.model_copy(update={"review_status": ReviewStatus.APPROVED})
        )
        relation_mappings.append(
            RelationTreeMapping(
                relation_id=relation_id, supporting_node_ids=supporting_node_ids
            )
        )

    graph = EntityGraph(
        clean_tree_sha256=tree_hash,
        entities=tuple(approved_entities),
        relations=tuple(approved_relations),
    )
    mapping = TreeMappingArtifact(
        clean_tree_sha256=tree_hash,
        entity_mapping_count=len(entity_mappings),
        relation_mapping_count=len(relation_mappings),
        entity_mappings=tuple(entity_mappings),
        relation_mappings=tuple(relation_mappings),
    )
    unresolved_report = GraphUnresolvedReport(
        clean_tree_sha256=tree_hash,
        unresolved_count=len(unresolved),
        items=tuple(
            sorted(unresolved, key=lambda item: (item.candidate_kind.value, item.candidate_id))
        ),
    )
    graph_path, mapping_path, unresolved_path, manifest_path = outputs
    write_entity_graph(graph_path, graph)
    _write_contract(mapping_path, mapping)
    _write_contract(unresolved_path, unresolved_report)
    manifest = GraphBuildManifest(
        clean_tree_sha256=tree_hash,
        entity_candidates_sha256=entity_hash,
        relation_candidates_sha256=relation_hash,
        review_manifest_sha256=_sha256(review_path),
        graph_sha256=_sha256(graph_path),
        mapping_sha256=_sha256(mapping_path),
        unresolved_report_sha256=_sha256(unresolved_path),
        document_ids=document_ids,
        entity_candidate_count=len(entities_by_id),
        relation_candidate_count=len(relations_by_id),
        approved_entity_count=len(approved_entities),
        approved_relation_count=len(approved_relations),
        unresolved_count=len(unresolved),
    )
    _write_contract(manifest_path, manifest)
    return GraphBuildResult(
        graph=graph,
        mapping=mapping,
        unresolved=unresolved_report,
        manifest=manifest,
    )


__all__ = [
    "CandidateDecision",
    "CandidateKind",
    "DecisionStatus",
    "EntityTreeMapping",
    "GraphBuildManifest",
    "GraphBuildResult",
    "GraphReviewManifest",
    "GraphUnresolvedReport",
    "RelationTreeMapping",
    "TreeMappingArtifact",
    "UnresolvedCandidate",
    "build_reviewed_graph",
    "validate_review_coverage",
]
