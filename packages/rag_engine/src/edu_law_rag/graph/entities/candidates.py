from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Self

from pydantic import Field, model_validator

from edu_law_rag.graph.entities.contracts import (
    ConsolidatedEntityCandidate,
    EntityCandidateSet,
    consolidate_entity_occurrences,
)
from edu_law_rag.graph.entities.extraction import (
    EntityDispositionDecision,
    EntityExtractionPass,
)
from edu_law_rag.graph.entities.runner import ClosedEntityRunKind, ClosedEntityRunReport
from edu_law_rag.graph.models import EntityType, GraphEntity
from edu_law_rag.graph.relations.candidates import RelationCandidateSet
from edu_law_rag.retrieval.contracts import ContractModel


class ClosedEntityCandidateSet(ContractModel):
    schema_version: str = "4.0"
    clean_tree_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    canonical_entity_set_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    extraction_report_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    model_name: str = Field(min_length=1)
    prompt_version: str = Field(min_length=1)
    source_context_count: int = Field(ge=1)
    raw_candidate_count: int = Field(ge=0)
    candidate_count: int = Field(ge=0)
    candidates: tuple[ConsolidatedEntityCandidate, ...] = ()

    @model_validator(mode="after")
    def validate_candidates(self) -> Self:
        if self.candidate_count != len(self.candidates):
            raise ValueError("v4 candidateCount does not match candidates")
        if self.raw_candidate_count < self.candidate_count:
            raise ValueError("v4 rawCandidateCount cannot be smaller than candidateCount")
        ids = [candidate.entity.entity_id for candidate in self.candidates]
        if ids != sorted(ids) or len(ids) != len(set(ids)):
            raise ValueError("v4 candidate entity IDs must be unique and sorted")
        if any(
            candidate.entity.model_name != self.model_name
            or candidate.entity.prompt_version != self.prompt_version
            for candidate in self.candidates
        ):
            raise ValueError("v4 candidate provenance does not match candidate set")
        return self


class ClosedEntityDisposition(ContractModel):
    extraction_pass: EntityExtractionPass
    context_id: str = Field(min_length=1)
    target_node_id: str = Field(min_length=1)
    decision: EntityDispositionDecision
    entity_ids: tuple[str, ...] = ()
    reason: str = Field(min_length=10, max_length=1_000)


class ClosedEntityDispositionSet(ContractModel):
    schema_version: str = "4.0"
    clean_tree_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    extraction_report_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    model_name: str = Field(min_length=1)
    prompt_version: str = Field(min_length=1)
    source_context_count: int = Field(ge=1)
    target_count: int = Field(ge=1)
    disposition_count: int = Field(ge=1)
    decision_counts: dict[str, int]
    dispositions: tuple[ClosedEntityDisposition, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_closed_coverage(self) -> Self:
        if self.target_count != self.disposition_count:
            raise ValueError("v4 target and disposition counts must match")
        if self.disposition_count != len(self.dispositions):
            raise ValueError("v4 dispositionCount does not match dispositions")
        keys = [(item.extraction_pass.value, item.target_node_id) for item in self.dispositions]
        if keys != sorted(keys) or len(keys) != len(set(keys)):
            raise ValueError("v4 dispositions must be unique and sorted by pass/target")
        expected_counts = {
            decision.value: sum(item.decision is decision for item in self.dispositions)
            for decision in EntityDispositionDecision
        }
        if self.decision_counts != expected_counts:
            raise ValueError("v4 decisionCounts does not match dispositions")
        return self


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def scope_v4_entity_identity(entity: GraphEntity) -> GraphEntity:
    if entity.entity_type is not EntityType.PROVISION:
        return entity
    evidence_nodes = "|".join(sorted({item.node_id for item in entity.evidence}))
    identity = (
        f"{entity.entity_type.value}\0{entity.canonical_name.casefold()}\0{evidence_nodes}"
    ).encode()
    entity_id = f"entity:provision:{hashlib.sha256(identity).hexdigest()[:24]}"
    return entity.model_copy(update={"entity_id": entity_id})


def _assert_output_path(path: Path, repository_root: Path) -> None:
    approved_roots = (
        (repository_root / "data/graph_extraction").resolve(),
        (repository_root / "tmp").resolve(),
    )
    if not any(path.is_relative_to(root) for root in approved_roots):
        raise ValueError("v4 entity artifacts must use an approved directory")


def _write_contract(path: Path, contract: ContractModel) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(contract.model_dump_json(indent=2, by_alias=True) + "\n", encoding="utf-8")
    temporary.replace(path)


def build_closed_entity_candidate_set(
    *,
    extraction_report_path: Path,
    candidate_output_path: Path,
    disposition_output_path: Path,
    repository_root: Path,
) -> tuple[ClosedEntityCandidateSet, ClosedEntityDispositionSet]:
    repository_root = repository_root.resolve()
    extraction_report_path = extraction_report_path.resolve()
    candidate_output_path = candidate_output_path.resolve()
    disposition_output_path = disposition_output_path.resolve()
    for output in (candidate_output_path, disposition_output_path):
        _assert_output_path(output, repository_root)
    if len({extraction_report_path, candidate_output_path, disposition_output_path}) != 3:
        raise ValueError("v4 entity artifact paths must be distinct")
    report = ClosedEntityRunReport.model_validate_json(
        extraction_report_path.read_text(encoding="utf-8")
    )
    if (
        report.run_kind is not ClosedEntityRunKind.FULL
        or not report.completed
        or report.failed_context_count
    ):
        raise ValueError("v4 consolidation requires a completed full extraction")

    occurrences: dict[str, list[tuple[str, GraphEntity]]] = {}
    disposition_items: list[ClosedEntityDisposition] = []
    raw_count = 0
    for result in report.results:
        raw_count += len(result.entities)
        local_ids_by_target: dict[tuple[str, str], set[str]] = {}
        for entity in result.entities:
            scoped_entity = scope_v4_entity_identity(entity)
            for evidence in entity.evidence:
                local_ids_by_target.setdefault((entity.entity_id, evidence.node_id), set()).add(
                    scoped_entity.entity_id
                )
            occurrences.setdefault(scoped_entity.entity_id, []).append(
                (result.context_id, scoped_entity)
            )
        for item in result.dispositions:
            resolved_ids: list[str] = []
            for entity_id in item.entity_ids:
                scoped_ids = local_ids_by_target.get((entity_id, item.target_node_id), set())
                if len(scoped_ids) > 1:
                    raise ValueError("v4 disposition entity identity is ambiguous for target node")
                resolved_ids.append(next(iter(scoped_ids), entity_id))
            disposition_items.append(
                ClosedEntityDisposition(
                    extraction_pass=result.extraction_pass,
                    context_id=result.context_id,
                    target_node_id=item.target_node_id,
                    decision=item.decision,
                    entity_ids=tuple(resolved_ids),
                    reason=item.reason,
                )
            )
    candidates = tuple(
        consolidate_entity_occurrences(occurrences[entity_id]) for entity_id in sorted(occurrences)
    )
    report_hash = _sha256(extraction_report_path)
    candidate_set = ClosedEntityCandidateSet(
        clean_tree_sha256=report.clean_tree_sha256,
        canonical_entity_set_sha256=report.canonical_entity_set_sha256,
        extraction_report_sha256=report_hash,
        model_name=report.model_name,
        prompt_version=report.prompt_version,
        source_context_count=len(report.target_context_ids),
        raw_candidate_count=raw_count,
        candidate_count=len(candidates),
        candidates=candidates,
    )
    ordered_dispositions = tuple(
        sorted(
            disposition_items,
            key=lambda item: (
                item.extraction_pass.value,
                item.target_node_id,
                item.context_id,
            ),
        )
    )
    disposition_set = ClosedEntityDispositionSet(
        clean_tree_sha256=report.clean_tree_sha256,
        extraction_report_sha256=report_hash,
        model_name=report.model_name,
        prompt_version=report.prompt_version,
        source_context_count=len(report.target_context_ids),
        target_count=len(ordered_dispositions),
        disposition_count=len(ordered_dispositions),
        decision_counts={
            decision.value: sum(item.decision is decision for item in ordered_dispositions)
            for decision in EntityDispositionDecision
        },
        dispositions=ordered_dispositions,
    )
    _write_contract(candidate_output_path, candidate_set)
    _write_contract(disposition_output_path, disposition_set)
    return candidate_set, disposition_set


def build_entity_review_inputs_v4(
    *,
    candidate_set_path: Path,
    review_entity_output_path: Path,
    empty_relation_output_path: Path,
    repository_root: Path,
) -> tuple[EntityCandidateSet, RelationCandidateSet]:
    repository_root = repository_root.resolve()
    candidate_set_path = candidate_set_path.resolve()
    review_entity_output_path = review_entity_output_path.resolve()
    empty_relation_output_path = empty_relation_output_path.resolve()
    for output in (review_entity_output_path, empty_relation_output_path):
        _assert_output_path(output, repository_root)
    source = ClosedEntityCandidateSet.model_validate_json(
        candidate_set_path.read_text(encoding="utf-8")
    )
    review_entities = EntityCandidateSet(
        schema_version="1.0",
        clean_tree_sha256=source.clean_tree_sha256,
        extraction_report_sha256=source.extraction_report_sha256,
        model_name=source.model_name,
        prompt_version=source.prompt_version,
        source_context_count=source.source_context_count,
        raw_candidate_count=source.raw_candidate_count,
        candidate_count=source.candidate_count,
        candidates=source.candidates,
    )
    _write_contract(review_entity_output_path, review_entities)
    empty_relations = RelationCandidateSet(
        schema_version="1.0",
        clean_tree_sha256=source.clean_tree_sha256,
        entity_candidates_sha256=_sha256(review_entity_output_path),
        extraction_report_sha256=_sha256(candidate_set_path),
        model_name="DeepSeek-V4-Flash",
        prompt_version="entity-review-v4-no-relations",
        source_context_count=1,
        raw_candidate_count=0,
        candidate_count=0,
    )
    _write_contract(empty_relation_output_path, empty_relations)
    return review_entities, empty_relations


__all__ = [
    "ClosedEntityCandidateSet",
    "ClosedEntityDisposition",
    "ClosedEntityDispositionSet",
    "build_closed_entity_candidate_set",
    "build_entity_review_inputs_v4",
    "scope_v4_entity_identity",
]
