from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Self

from pydantic import Field, model_validator

from edu_law_rag.graph.models import GraphRelation, ReviewStatus
from edu_law_rag.graph.relations.runner import (
    RelationExtractionReport,
    RelationRunKind,
)
from edu_law_rag.retrieval.contracts import ContractModel


class ConsolidatedRelationCandidate(ContractModel):
    relation: GraphRelation
    source_context_ids: tuple[str, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_unreviewed_candidate(self) -> Self:
        if self.relation.review_status is not ReviewStatus.UNREVIEWED:
            raise ValueError("consolidated relation candidates must remain UNREVIEWED")
        if len(self.source_context_ids) != len(set(self.source_context_ids)):
            raise ValueError("candidate source context IDs must be unique")
        if self.source_context_ids != tuple(sorted(self.source_context_ids)):
            raise ValueError("candidate source context IDs must be sorted")
        return self


class RelationCandidateSet(ContractModel):
    schema_version: str = "1.0"
    clean_tree_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    entity_candidates_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    canonical_entity_set_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    extraction_report_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    model_name: str = Field(min_length=1)
    prompt_version: str = Field(min_length=1)
    source_context_count: int = Field(ge=1)
    raw_candidate_count: int = Field(ge=0)
    candidate_count: int = Field(ge=0)
    candidates: tuple[ConsolidatedRelationCandidate, ...] = ()

    @property
    def entity_source_sha256(self) -> str:
        value = self.canonical_entity_set_sha256 or self.entity_candidates_sha256
        if value is None:
            raise ValueError("relation candidates require one entity source hash")
        return value

    @model_validator(mode="after")
    def validate_counts_and_provenance(self) -> Self:
        has_candidates = self.entity_candidates_sha256 is not None
        has_canonical = self.canonical_entity_set_sha256 is not None
        if has_candidates == has_canonical:
            raise ValueError("relation candidates require exactly one entity source hash")
        if self.schema_version == "1.0" and not has_candidates:
            raise ValueError("relation candidates v1 require entityCandidatesSha256")
        if self.schema_version == "2.0" and not has_canonical:
            raise ValueError("relation candidates v2 require canonicalEntitySetSha256")
        if self.candidate_count != len(self.candidates):
            raise ValueError("candidateCount does not match candidates")
        if self.raw_candidate_count < self.candidate_count:
            raise ValueError("rawCandidateCount cannot be smaller than candidateCount")
        relation_ids = [candidate.relation.relation_id for candidate in self.candidates]
        if relation_ids != sorted(relation_ids) or len(relation_ids) != len(set(relation_ids)):
            raise ValueError("candidate relation IDs must be unique and sorted")
        if any(
            candidate.relation.model_name != self.model_name
            or candidate.relation.prompt_version != self.prompt_version
            for candidate in self.candidates
        ):
            raise ValueError("candidate provenance does not match the candidate set")
        return self


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _assert_output_path(path: Path, repository_root: Path) -> None:
    approved_roots = (
        (repository_root / "data/graph_extraction").resolve(),
        (repository_root / "tmp").resolve(),
    )
    if not any(path.is_relative_to(root) for root in approved_roots):
        raise ValueError("relation candidates must use an approved artifact directory")


def _consolidate_relation(
    occurrences: list[tuple[str, GraphRelation]],
) -> ConsolidatedRelationCandidate:
    first = occurrences[0][1]
    if any(
        relation.relation_type is not first.relation_type
        or relation.source_entity_id != first.source_entity_id
        or relation.target_entity_id != first.target_entity_id
        or relation.model_name != first.model_name
        or relation.prompt_version != first.prompt_version
        or relation.extraction_method != first.extraction_method
        for _, relation in occurrences[1:]
    ):
        raise ValueError("incompatible relation ID collision")
    evidence = {
        (item.node_id, item.quote): item
        for _, relation in occurrences
        for item in relation.evidence
    }
    relation = GraphRelation(
        relation_id=first.relation_id,
        relation_type=first.relation_type,
        source_entity_id=first.source_entity_id,
        target_entity_id=first.target_entity_id,
        evidence=tuple(evidence[key] for key in sorted(evidence)),
        confidence=min(relation.confidence for _, relation in occurrences),
        review_status=ReviewStatus.UNREVIEWED,
        extraction_method="LLM",
        model_name=first.model_name,
        prompt_version=first.prompt_version,
    )
    return ConsolidatedRelationCandidate(
        relation=relation,
        source_context_ids=tuple(sorted({context_id for context_id, _ in occurrences})),
    )


def build_relation_candidate_set(
    *,
    extraction_report_path: Path,
    output_path: Path,
    repository_root: Path,
) -> RelationCandidateSet:
    repository_root = repository_root.resolve()
    extraction_report_path = extraction_report_path.resolve()
    output_path = output_path.resolve()
    _assert_output_path(output_path, repository_root)
    if output_path == extraction_report_path:
        raise ValueError("relation candidate output cannot overwrite the extraction report")
    report = RelationExtractionReport.model_validate_json(
        extraction_report_path.read_text(encoding="utf-8")
    )
    if (
        report.run_kind is not RelationRunKind.FULL
        or not report.completed
        or report.failed_context_count
    ):
        raise ValueError("candidate consolidation requires a completed full extraction")

    by_relation_id: dict[str, list[tuple[str, GraphRelation]]] = {}
    raw_candidate_count = 0
    for result in report.results:
        raw_candidate_count += len(result.relations)
        for relation in result.relations:
            by_relation_id.setdefault(relation.relation_id, []).append(
                (result.context_id, relation)
            )
    consolidated = tuple(
        _consolidate_relation(by_relation_id[relation_id]) for relation_id in sorted(by_relation_id)
    )
    candidate_set = RelationCandidateSet(
        schema_version=report.schema_version,
        clean_tree_sha256=report.clean_tree_sha256,
        entity_candidates_sha256=(
            report.entity_source_sha256 if report.schema_version == "1.0" else None
        ),
        canonical_entity_set_sha256=(
            report.entity_source_sha256 if report.schema_version == "2.0" else None
        ),
        extraction_report_sha256=_sha256(extraction_report_path),
        model_name=report.model_name,
        prompt_version=report.prompt_version,
        source_context_count=len(report.target_context_ids),
        raw_candidate_count=raw_candidate_count,
        candidate_count=len(consolidated),
        candidates=consolidated,
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = output_path.with_suffix(output_path.suffix + ".tmp")
    temporary_path.write_text(
        candidate_set.model_dump_json(indent=2, by_alias=True, exclude_none=True) + "\n",
        encoding="utf-8",
    )
    temporary_path.replace(output_path)
    return candidate_set


__all__ = [
    "ConsolidatedRelationCandidate",
    "RelationCandidateSet",
    "build_relation_candidate_set",
]
