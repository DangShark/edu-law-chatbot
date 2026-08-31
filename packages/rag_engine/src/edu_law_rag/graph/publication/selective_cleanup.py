from __future__ import annotations

import hashlib
from enum import StrEnum
from pathlib import Path
from typing import Literal, Self

from pydantic import Field, model_validator

from edu_law_rag.graph.entities.canonicalization import EntityRedirect, EntityRedirectMap
from edu_law_rag.graph.models import (
    EntityGraph,
    EntityParticipationStatus,
    GraphEntity,
    RelationLayer,
    ReviewStatus,
    load_entity_graph,
    relation_layer,
    write_entity_graph,
)
from edu_law_rag.graph.publication.builder import (
    CandidateKind,
    DecisionStatus,
    EntityTreeMapping,
    GraphReviewManifest,
    RelationTreeMapping,
    TreeMappingArtifact,
)
from edu_law_rag.graph.relations.candidates import RelationCandidateSet
from edu_law_rag.retrieval.contracts import ContractModel


class CleanupAction(StrEnum):
    KEEP_RETRIEVAL_ONLY = "KEEP_RETRIEVAL_ONLY"
    MERGE = "MERGE"
    RETIRE_NOISE = "RETIRE_NOISE"
    ADD_APPROVED_RELATION = "ADD_APPROVED_RELATION"


class SelectiveIsolateCleanupDecision(ContractModel):
    entity_id: str = Field(min_length=1)
    action: CleanupAction
    target_entity_id: str | None = None
    relation_id: str | None = None
    reason: str = Field(min_length=10, max_length=1000)

    @model_validator(mode="after")
    def validate_action_fields(self) -> Self:
        if self.action is CleanupAction.MERGE:
            if self.target_entity_id is None or self.relation_id is not None:
                raise ValueError("MERGE requires only targetEntityId")
            if self.target_entity_id == self.entity_id:
                raise ValueError("MERGE cannot target the same entity")
        elif self.action is CleanupAction.ADD_APPROVED_RELATION:
            if self.relation_id is None or self.target_entity_id is not None:
                raise ValueError("ADD_APPROVED_RELATION requires only relationId")
        elif self.target_entity_id is not None or self.relation_id is not None:
            raise ValueError("KEEP/RETIRE decisions cannot name a target or relation")
        return self


class SelectiveIsolateCleanupPlan(ContractModel):
    schema_version: str = "1.0"
    source_graph_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    source_mapping_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    source_redirects_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    relation_candidates_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    relation_review_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    decisions: tuple[SelectiveIsolateCleanupDecision, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_decisions(self) -> Self:
        entity_ids = [decision.entity_id for decision in self.decisions]
        if entity_ids != sorted(entity_ids) or len(entity_ids) != len(set(entity_ids)):
            raise ValueError("cleanup decisions must have unique sorted entity IDs")
        return self


class SelectiveIsolateCleanupManifest(ContractModel):
    schema_version: str = "1.0"
    status: Literal["PUBLISHED_CLEAN"] = "PUBLISHED_CLEAN"
    clean_tree_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    document_ids: tuple[str, ...] = Field(min_length=3, max_length=3)
    source_graph_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    source_mapping_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    source_redirects_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    relation_candidates_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    relation_review_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    cleanup_plan_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    graph_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    mapping_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    redirects_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    source_full_isolate_count: int = Field(ge=1)
    output_full_isolate_count: int = Field(ge=0)
    kept_retrieval_only_count: int = Field(ge=0)
    merged_entity_count: int = Field(ge=0)
    retired_entity_count: int = Field(ge=0)
    applied_relation_count: int = Field(ge=0)
    entity_count: int = Field(ge=1)
    relation_count: int = Field(ge=0)
    kept_entity_ids: tuple[str, ...] = ()
    merged_entity_ids: tuple[str, ...] = ()
    retired_entity_ids: tuple[str, ...] = ()
    applied_relation_ids: tuple[str, ...] = ()


def publish_selective_isolate_cleanup(
    *,
    source_graph_path: Path,
    source_mapping_path: Path,
    source_redirects_path: Path,
    relation_candidates_path: Path,
    relation_review_path: Path,
    cleanup_plan_path: Path,
    graph_output_path: Path,
    mapping_output_path: Path,
    redirects_output_path: Path,
    manifest_output_path: Path,
    repository_root: Path,
) -> SelectiveIsolateCleanupManifest:
    repository_root = repository_root.resolve()
    inputs = tuple(
        path.resolve()
        for path in (
            source_graph_path,
            source_mapping_path,
            source_redirects_path,
            relation_candidates_path,
            relation_review_path,
            cleanup_plan_path,
        )
    )
    outputs = tuple(
        path.resolve()
        for path in (
            graph_output_path,
            mapping_output_path,
            redirects_output_path,
            manifest_output_path,
        )
    )
    _assert_output_paths(outputs, inputs=inputs, repository_root=repository_root)
    (
        source_graph_path,
        source_mapping_path,
        source_redirects_path,
        relation_candidates_path,
        relation_review_path,
        cleanup_plan_path,
    ) = inputs
    graph_output_path, mapping_output_path, redirects_output_path, manifest_output_path = outputs

    graph = load_entity_graph(source_graph_path)
    mapping = TreeMappingArtifact.model_validate_json(
        source_mapping_path.read_text(encoding="utf-8")
    )
    redirects = EntityRedirectMap.model_validate_json(
        source_redirects_path.read_text(encoding="utf-8")
    )
    candidates = RelationCandidateSet.model_validate_json(
        relation_candidates_path.read_text(encoding="utf-8")
    )
    review = GraphReviewManifest.model_validate_json(
        relation_review_path.read_text(encoding="utf-8")
    )
    plan = SelectiveIsolateCleanupPlan.model_validate_json(
        cleanup_plan_path.read_text(encoding="utf-8")
    )
    input_hashes = tuple(_sha256(path) for path in inputs[:5])
    if input_hashes != (
        plan.source_graph_sha256,
        plan.source_mapping_sha256,
        plan.source_redirects_sha256,
        plan.relation_candidates_sha256,
        plan.relation_review_sha256,
    ):
        raise ValueError("selective isolate cleanup input hashes do not match the plan")
    if (
        graph.clean_tree_sha256 != mapping.clean_tree_sha256
        or candidates.clean_tree_sha256 != graph.clean_tree_sha256
        or review.clean_tree_sha256 != graph.clean_tree_sha256
        or review.relation_candidates_sha256 != plan.relation_candidates_sha256
    ):
        raise ValueError("selective isolate cleanup provenance is inconsistent")

    entities_by_id = {entity.entity_id: entity for entity in graph.entities}
    relations_by_id = {relation.relation_id: relation for relation in graph.relations}
    entity_mappings = {
        item.entity_id: set(item.supporting_node_ids) for item in mapping.entity_mappings
    }
    relation_mappings = {
        item.relation_id: set(item.supporting_node_ids) for item in mapping.relation_mappings
    }
    if set(entities_by_id) != set(entity_mappings) or set(relations_by_id) != set(
        relation_mappings
    ):
        raise ValueError("source Graph and mapping must have exact coverage")

    source_isolates = _full_isolate_ids(graph)
    decision_ids = {decision.entity_id for decision in plan.decisions}
    if decision_ids != source_isolates:
        raise ValueError("cleanup plan must cover every source full isolate exactly once")

    candidate_relations = {
        item.relation.relation_id: item.relation for item in candidates.candidates
    }
    review_decisions = {
        decision.candidate_id: decision
        for decision in review.decisions
        if decision.candidate_kind is CandidateKind.RELATION
    }
    if set(candidate_relations) != set(review_decisions):
        raise ValueError("selective relation review must cover every candidate")

    new_redirects = {item.source_entity_id: item for item in redirects.redirects}
    kept_ids: list[str] = []
    merged_ids: list[str] = []
    retired_ids: list[str] = []
    applied_relation_ids: list[str] = []
    for decision in plan.decisions:
        entity = entities_by_id[decision.entity_id]
        if decision.action is CleanupAction.KEEP_RETRIEVAL_ONLY:
            kept_ids.append(entity.entity_id)
            continue
        if decision.action is CleanupAction.RETIRE_NOISE:
            entities_by_id.pop(entity.entity_id)
            entity_mappings.pop(entity.entity_id)
            retired_ids.append(entity.entity_id)
            continue
        if decision.action is CleanupAction.MERGE:
            target = entities_by_id.get(decision.target_entity_id or "")
            if target is None or target.entity_type is not entity.entity_type:
                raise ValueError("cleanup merge target must be an active entity of same type")
            if entity.entity_id in new_redirects:
                raise ValueError("cleanup merge source already has a redirect")
            entities_by_id[target.entity_id] = _merge_entity(target, entity)
            entity_mappings[target.entity_id].update(entity_mappings.pop(entity.entity_id))
            entities_by_id.pop(entity.entity_id)
            new_redirects[entity.entity_id] = EntityRedirect(
                source_entity_id=entity.entity_id,
                target_entity_id=target.entity_id,
                case_ids=(f"selective-isolate-cleanup:{entity.entity_id}",),
            )
            merged_ids.append(entity.entity_id)
            continue
        relation_id = decision.relation_id or ""
        relation = candidate_relations.get(relation_id)
        review_decision = review_decisions.get(relation_id)
        if (
            relation is None
            or review_decision is None
            or review_decision.decision is not DecisionStatus.APPROVED
            or entity.entity_id not in {relation.source_entity_id, relation.target_entity_id}
            or relation_id in relations_by_id
        ):
            raise ValueError("cleanup relation must be new, approved, and incident to target")
        approved = relation.model_copy(update={"review_status": ReviewStatus.APPROVED})
        relations_by_id[relation_id] = approved
        relation_mappings[relation_id] = {evidence.node_id for evidence in approved.evidence}
        applied_relation_ids.append(relation_id)

    semantic_connected_ids = {
        endpoint
        for relation in relations_by_id.values()
        if relation_layer(relation.relation_type) is RelationLayer.SEMANTIC
        for endpoint in (relation.source_entity_id, relation.target_entity_id)
    }
    output_graph = EntityGraph(
        schema_version="4.1",
        clean_tree_sha256=graph.clean_tree_sha256,
        entities=tuple(
            entity.model_copy(
                update={
                    "participation_status": (
                        EntityParticipationStatus.SEMANTIC_CONNECTED
                        if entity.entity_id in semantic_connected_ids
                        else EntityParticipationStatus.RETRIEVAL_ONLY
                    )
                }
            )
            for entity in (entities_by_id[entity_id] for entity_id in sorted(entities_by_id))
        ),
        relations=tuple(relations_by_id[item] for item in sorted(relations_by_id)),
    )
    output_mapping = TreeMappingArtifact(
        schema_version="4.1",
        clean_tree_sha256=graph.clean_tree_sha256,
        entity_mapping_count=len(entity_mappings),
        relation_mapping_count=len(relation_mappings),
        entity_mappings=tuple(
            EntityTreeMapping(
                entity_id=entity_id,
                supporting_node_ids=tuple(sorted(entity_mappings[entity_id])),
            )
            for entity_id in sorted(entity_mappings)
        ),
        relation_mappings=tuple(
            RelationTreeMapping(
                relation_id=relation_id,
                supporting_node_ids=tuple(sorted(relation_mappings[relation_id])),
            )
            for relation_id in sorted(relation_mappings)
        ),
    )
    output_redirects = EntityRedirectMap(
        source_graph_sha256=plan.source_graph_sha256,
        final_review_sha256=_sha256(cleanup_plan_path),
        redirects=tuple(new_redirects[item] for item in sorted(new_redirects)),
    )
    output_isolates = _full_isolate_ids(output_graph)
    if output_isolates != set(kept_ids):
        raise ValueError("cleanup output isolates must equal explicit KEEP decisions")

    write_entity_graph(graph_output_path, output_graph)
    _write_contract(mapping_output_path, output_mapping)
    _write_contract(redirects_output_path, output_redirects)
    manifest = SelectiveIsolateCleanupManifest(
        clean_tree_sha256=graph.clean_tree_sha256,
        document_ids=(
            "vnu_qd_3079_2010",
            "vnu_qd_3626_2022",
            "vnu_qd_5115_2014",
        ),
        source_graph_sha256=plan.source_graph_sha256,
        source_mapping_sha256=plan.source_mapping_sha256,
        source_redirects_sha256=plan.source_redirects_sha256,
        relation_candidates_sha256=plan.relation_candidates_sha256,
        relation_review_sha256=plan.relation_review_sha256,
        cleanup_plan_sha256=_sha256(cleanup_plan_path),
        graph_sha256=_sha256(graph_output_path),
        mapping_sha256=_sha256(mapping_output_path),
        redirects_sha256=_sha256(redirects_output_path),
        source_full_isolate_count=len(source_isolates),
        output_full_isolate_count=len(output_isolates),
        kept_retrieval_only_count=len(kept_ids),
        merged_entity_count=len(merged_ids),
        retired_entity_count=len(retired_ids),
        applied_relation_count=len(applied_relation_ids),
        entity_count=len(output_graph.entities),
        relation_count=len(output_graph.relations),
        kept_entity_ids=tuple(sorted(kept_ids)),
        merged_entity_ids=tuple(sorted(merged_ids)),
        retired_entity_ids=tuple(sorted(retired_ids)),
        applied_relation_ids=tuple(sorted(applied_relation_ids)),
    )
    _write_contract(manifest_output_path, manifest)
    return manifest


def _merge_entity(target: GraphEntity, source: GraphEntity) -> GraphEntity:
    aliases_by_key = {
        alias.casefold(): alias
        for alias in (*target.aliases, source.canonical_name, *source.aliases)
        if alias.casefold() != target.canonical_name.casefold()
    }
    evidence = {(item.node_id, item.quote): item for item in (*target.evidence, *source.evidence)}
    return target.model_copy(
        update={
            "aliases": tuple(aliases_by_key[key] for key in sorted(aliases_by_key)),
            "evidence": tuple(evidence[key] for key in sorted(evidence)),
            "confidence": min(target.confidence, source.confidence),
        }
    )


def _full_isolate_ids(graph: EntityGraph) -> set[str]:
    degrees = {entity.entity_id: 0 for entity in graph.entities}
    for relation in graph.relations:
        degrees[relation.source_entity_id] += 1
        degrees[relation.target_entity_id] += 1
    return {entity_id for entity_id, degree in degrees.items() if degree == 0}


def _assert_output_paths(
    outputs: tuple[Path, ...], *, inputs: tuple[Path, ...], repository_root: Path
) -> None:
    approved_roots = (
        (repository_root / "data/processed").resolve(),
        (repository_root / "data/graph_extraction").resolve(),
        (repository_root / "tmp").resolve(),
    )
    if len(outputs) != len(set(outputs)) or set(outputs).intersection(inputs):
        raise ValueError("cleanup outputs must be distinct from inputs")
    if any(not any(path.is_relative_to(root) for root in approved_roots) for path in outputs):
        raise ValueError("cleanup outputs must use approved artifact directories")


def _write_contract(path: Path, contract: ContractModel) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = path.with_suffix(path.suffix + ".tmp")
    temporary_path.write_text(
        contract.model_dump_json(indent=2, by_alias=True, exclude_none=True) + "\n",
        encoding="utf-8",
    )
    temporary_path.replace(path)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


__all__ = [
    "CleanupAction",
    "SelectiveIsolateCleanupDecision",
    "SelectiveIsolateCleanupManifest",
    "SelectiveIsolateCleanupPlan",
    "publish_selective_isolate_cleanup",
]
