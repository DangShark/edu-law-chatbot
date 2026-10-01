from __future__ import annotations

from enum import StrEnum
from typing import Self

from pydantic import Field, model_validator

from edu_law_rag.graph.models import GraphEntity, ReviewStatus
from edu_law_rag.retrieval.contracts import ContractModel


class GraphExtractionProvider(StrEnum):
    FPT_MARKETPLACE = "FPT_MARKETPLACE"
    DEEPSEEK_API = "DEEPSEEK_API"


class ExtractionNode(ContractModel):
    node_id: str = Field(min_length=1)
    node_type: str = Field(min_length=1)
    hierarchy_path: tuple[str, ...] = Field(min_length=1)
    normalized_text: str = Field(min_length=1, max_length=20_000)
    page_start: int = Field(ge=1)
    page_end: int = Field(ge=1)


class ConsolidatedEntityCandidate(ContractModel):
    entity: GraphEntity
    source_context_ids: tuple[str, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_unreviewed_candidate(self) -> Self:
        if self.entity.review_status is not ReviewStatus.UNREVIEWED:
            raise ValueError("consolidated entity candidates must remain UNREVIEWED")
        if len(self.source_context_ids) != len(set(self.source_context_ids)):
            raise ValueError("candidate source context IDs must be unique")
        if self.source_context_ids != tuple(sorted(self.source_context_ids)):
            raise ValueError("candidate source context IDs must be sorted")
        return self


class EntityCandidateSet(ContractModel):
    schema_version: str = "1.0"
    clean_tree_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    extraction_report_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    model_name: str = Field(min_length=1)
    prompt_version: str = Field(min_length=1)
    source_context_count: int = Field(ge=1)
    raw_candidate_count: int = Field(ge=0)
    candidate_count: int = Field(ge=0)
    candidates: tuple[ConsolidatedEntityCandidate, ...] = ()

    @model_validator(mode="after")
    def validate_counts_and_provenance(self) -> Self:
        if self.candidate_count != len(self.candidates):
            raise ValueError("candidateCount does not match candidates")
        if self.raw_candidate_count < self.candidate_count:
            raise ValueError("rawCandidateCount cannot be smaller than candidateCount")
        entity_ids = [candidate.entity.entity_id for candidate in self.candidates]
        if entity_ids != sorted(entity_ids) or len(entity_ids) != len(set(entity_ids)):
            raise ValueError("candidate entity IDs must be unique and sorted")
        if any(
            candidate.entity.model_name != self.model_name
            or candidate.entity.prompt_version != self.prompt_version
            for candidate in self.candidates
        ):
            raise ValueError("candidate provenance does not match the candidate set")
        return self


def consolidate_entity_occurrences(
    occurrences: list[tuple[str, GraphEntity]],
) -> ConsolidatedEntityCandidate:
    first = occurrences[0][1]
    if any(
        entity.entity_type is not first.entity_type
        or entity.canonical_name.casefold() != first.canonical_name.casefold()
        or entity.model_name != first.model_name
        or entity.prompt_version != first.prompt_version
        or entity.extraction_method != first.extraction_method
        for _, entity in occurrences[1:]
    ):
        raise ValueError("incompatible entity ID collision")

    canonical_name = min(
        (entity.canonical_name for _, entity in occurrences),
        key=lambda value: (value.casefold(), value),
    )
    alias_by_key: dict[str, str] = {}
    for _, entity in occurrences:
        for alias in entity.aliases:
            if alias.casefold() != canonical_name.casefold():
                existing = alias_by_key.get(alias.casefold())
                if existing is None or alias < existing:
                    alias_by_key[alias.casefold()] = alias
    evidence = {
        (item.node_id, item.quote): item for _, entity in occurrences for item in entity.evidence
    }
    consolidated = GraphEntity(
        entity_id=first.entity_id,
        entity_type=first.entity_type,
        canonical_name=canonical_name,
        aliases=tuple(sorted(alias_by_key.values(), key=lambda value: (value.casefold(), value))),
        evidence=tuple(evidence[key] for key in sorted(evidence)),
        confidence=min(entity.confidence for _, entity in occurrences),
        review_status=ReviewStatus.UNREVIEWED,
        extraction_method="LLM",
        model_name=first.model_name,
        prompt_version=first.prompt_version,
    )
    return ConsolidatedEntityCandidate(
        entity=consolidated,
        source_context_ids=tuple(sorted({context_id for context_id, _ in occurrences})),
    )


__all__ = [
    "ConsolidatedEntityCandidate",
    "EntityCandidateSet",
    "ExtractionNode",
    "GraphExtractionProvider",
    "consolidate_entity_occurrences",
]
