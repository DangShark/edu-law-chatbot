from __future__ import annotations

import hashlib
import json
from collections import defaultdict
from enum import StrEnum
from pathlib import Path
from typing import Self

from pydantic import Field, model_validator

from edu_law_rag.graph.models import RelationType, SupportingEvidence
from edu_law_rag.graph.publication.builder import (
    CandidateKind,
    DecisionStatus,
    GraphReviewManifest,
    validate_review_coverage,
)
from edu_law_rag.graph.relations.candidates import (
    ConsolidatedRelationCandidate,
    RelationCandidateSet,
)
from edu_law_rag.retrieval.contracts import ContractModel

REGULATES_SAMPLING_VERSION = "regulates-stratified-v1"
REGULATES_PRECISION_THRESHOLD = 0.95


class ConfidenceBand(StrEnum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"


class RegulatesPrecisionStratum(ContractModel):
    document_id: str = Field(min_length=1)
    confidence_band: ConfidenceBand
    population_count: int = Field(ge=1)
    sample_count: int = Field(ge=1)

    @model_validator(mode="after")
    def validate_counts(self) -> Self:
        if self.sample_count > self.population_count:
            raise ValueError("stratum sample count cannot exceed its population")
        return self


class RegulatesPrecisionSampleItem(ContractModel):
    candidate_id: str = Field(min_length=1)
    document_id: str = Field(min_length=1)
    confidence_band: ConfidenceBand
    confidence: float = Field(ge=0, le=1)
    source_entity_id: str = Field(min_length=1)
    target_entity_id: str = Field(min_length=1)
    evidence: tuple[SupportingEvidence, ...] = Field(min_length=1)


class RegulatesPrecisionSample(ContractModel):
    schema_version: str = "1.0"
    clean_tree_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    relation_candidates_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    review_manifest_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    sampling_version: str = REGULATES_SAMPLING_VERSION
    requested_sample_size: int = Field(ge=1)
    approved_population_count: int = Field(ge=1)
    sample_count: int = Field(ge=1)
    strata: tuple[RegulatesPrecisionStratum, ...] = Field(min_length=1)
    items: tuple[RegulatesPrecisionSampleItem, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_sample(self) -> Self:
        if self.sampling_version != REGULATES_SAMPLING_VERSION:
            raise ValueError("unsupported REGULATES sampling version")
        if self.sample_count != len(self.items):
            raise ValueError("sampleCount does not match items")
        if self.sample_count != sum(item.sample_count for item in self.strata):
            raise ValueError("sampleCount does not match strata")
        if self.approved_population_count != sum(item.population_count for item in self.strata):
            raise ValueError("approvedPopulationCount does not match strata")
        identities = [item.candidate_id for item in self.items]
        if identities != sorted(identities) or len(identities) != len(set(identities)):
            raise ValueError("sample candidate IDs must be unique and sorted")
        stratum_keys = [(item.document_id, item.confidence_band.value) for item in self.strata]
        if stratum_keys != sorted(stratum_keys) or len(stratum_keys) != len(set(stratum_keys)):
            raise ValueError("sample strata must be unique and sorted")
        return self


class RegulatesPrecisionJudgment(ContractModel):
    candidate_id: str = Field(min_length=1)
    is_correct: bool
    reason_code: str = Field(pattern=r"^[A-Z][A-Z0-9_]{2,79}$")
    reason: str = Field(min_length=1, max_length=1_000)


class RegulatesPrecisionJudgmentSet(ContractModel):
    schema_version: str = "1.0"
    sample_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    reviewer: str = Field(min_length=1)
    judgments: tuple[RegulatesPrecisionJudgment, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_judgments(self) -> Self:
        identities = [item.candidate_id for item in self.judgments]
        if identities != sorted(identities) or len(identities) != len(set(identities)):
            raise ValueError("precision judgments must be unique and sorted")
        return self


class RegulatesPrecisionReport(ContractModel):
    schema_version: str = "1.0"
    sample_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    judgments_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    relation_candidates_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    review_manifest_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    reviewer: str = Field(min_length=1)
    threshold: float = Field(ge=0, le=1)
    sample_count: int = Field(ge=1)
    correct_count: int = Field(ge=0)
    incorrect_count: int = Field(ge=0)
    precision: float = Field(ge=0, le=1)
    passed: bool
    judgments: tuple[RegulatesPrecisionJudgment, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_result(self) -> Self:
        if self.threshold != REGULATES_PRECISION_THRESHOLD:
            raise ValueError("REGULATES precision threshold must remain 0.95")
        if self.sample_count != len(self.judgments):
            raise ValueError("precision sample count does not match judgments")
        if self.correct_count + self.incorrect_count != self.sample_count:
            raise ValueError("precision result counts do not cover the sample")
        expected = self.correct_count / self.sample_count
        if abs(self.precision - expected) > 1e-12:
            raise ValueError("precision does not match judgment counts")
        if self.passed != (expected >= self.threshold):
            raise ValueError("precision pass status does not match the threshold")
        return self


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _write_contract(path: Path, value: ContractModel) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(
        value.model_dump_json(indent=2, by_alias=True, exclude_none=True) + "\n",
        encoding="utf-8",
    )
    temporary.replace(path)


def _assert_output_path(path: Path, repository_root: Path, *, report: bool) -> None:
    roots = [repository_root / "tmp"]
    roots.append(repository_root / ("data/reports" if report else "data/graph_extraction"))
    resolved = path.resolve()
    if not any(resolved.is_relative_to(root.resolve()) for root in roots):
        raise ValueError("precision artifact must use an approved output directory")


def _confidence_band(confidence: float) -> ConfidenceBand:
    if confidence < 0.8:
        return ConfidenceBand.LOW
    if confidence < 0.9:
        return ConfidenceBand.MEDIUM
    return ConfidenceBand.HIGH


def _tree_node_documents(clean_tree_path: Path) -> dict[str, str]:
    payload = json.loads(clean_tree_path.read_text(encoding="utf-8"))
    result: dict[str, str] = {}
    for document in payload.get("documents", []):
        document_id = document.get("documentId")
        if not isinstance(document_id, str) or not document_id:
            raise ValueError("clean tree document is missing documentId")
        for node in document.get("nodes", []):
            node_id = node.get("nodeId")
            if not isinstance(node_id, str) or not node_id:
                raise ValueError("clean tree node is missing nodeId")
            if node_id in result:
                raise ValueError("clean tree node IDs must be unique")
            result[node_id] = document_id
    return result


def _candidate_document_id(
    candidate: ConsolidatedRelationCandidate, node_documents: dict[str, str]
) -> str:
    document_ids = sorted({node_documents[item.node_id] for item in candidate.relation.evidence})
    if len(document_ids) != 1:
        raise ValueError("REGULATES sample candidate must belong to exactly one document")
    return document_ids[0]


def _rank(candidate_id: str) -> str:
    return hashlib.sha256(f"{REGULATES_SAMPLING_VERSION}:{candidate_id}".encode()).hexdigest()


def prepare_regulates_precision_sample(
    *,
    clean_tree_path: Path,
    relation_candidates_path: Path,
    review_manifest_path: Path,
    output_path: Path,
    repository_root: Path,
    requested_sample_size: int = 60,
) -> RegulatesPrecisionSample:
    if requested_sample_size < 1:
        raise ValueError("requested sample size must be positive")
    _assert_output_path(output_path, repository_root.resolve(), report=False)
    candidates = RelationCandidateSet.model_validate_json(
        relation_candidates_path.read_text(encoding="utf-8")
    )
    review = GraphReviewManifest.model_validate_json(
        review_manifest_path.read_text(encoding="utf-8")
    )
    if candidates.schema_version != "2.0" or review.schema_version != "2.0":
        raise ValueError("REGULATES precision sampling requires v2 artifacts")
    if candidates.clean_tree_sha256 != _sha256(clean_tree_path):
        raise ValueError("relation candidates do not match the clean tree")
    if review.clean_tree_sha256 != candidates.clean_tree_sha256:
        raise ValueError("review manifest does not match the clean tree")
    if review.relation_candidates_sha256 != _sha256(relation_candidates_path):
        raise ValueError("review manifest does not match relation candidates")
    validate_review_coverage(
        review,
        entity_candidate_ids=set(),
        relation_candidate_ids={item.relation.relation_id for item in candidates.candidates},
    )
    approved_ids = {
        item.candidate_id
        for item in review.decisions
        if item.candidate_kind is CandidateKind.RELATION
        and item.decision is DecisionStatus.APPROVED
    }
    population = [
        item
        for item in candidates.candidates
        if item.relation.relation_type is RelationType.REGULATES
        and item.relation.relation_id in approved_ids
    ]
    if not population:
        raise ValueError("precision sampling requires approved REGULATES relations")

    node_documents = _tree_node_documents(clean_tree_path)
    by_stratum: dict[tuple[str, ConfidenceBand], list[ConsolidatedRelationCandidate]] = defaultdict(
        list
    )
    for candidate in population:
        document_id = _candidate_document_id(candidate, node_documents)
        by_stratum[(document_id, _confidence_band(candidate.relation.confidence))].append(candidate)
    for members in by_stratum.values():
        members.sort(key=lambda item: (_rank(item.relation.relation_id), item.relation.relation_id))

    target = min(requested_sample_size, len(population))
    selected: list[ConsolidatedRelationCandidate] = []
    ordered_keys = sorted(by_stratum, key=lambda item: (item[0], item[1].value))
    offsets = {key: 0 for key in ordered_keys}
    while len(selected) < target:
        made_progress = False
        for key in ordered_keys:
            offset = offsets[key]
            if offset < len(by_stratum[key]) and len(selected) < target:
                selected.append(by_stratum[key][offset])
                offsets[key] += 1
                made_progress = True
        if not made_progress:
            break

    items = []
    sample_counts: dict[tuple[str, ConfidenceBand], int] = defaultdict(int)
    for candidate in selected:
        relation = candidate.relation
        document_id = _candidate_document_id(candidate, node_documents)
        band = _confidence_band(relation.confidence)
        sample_counts[(document_id, band)] += 1
        items.append(
            RegulatesPrecisionSampleItem(
                candidate_id=relation.relation_id,
                document_id=document_id,
                confidence_band=band,
                confidence=relation.confidence,
                source_entity_id=relation.source_entity_id,
                target_entity_id=relation.target_entity_id,
                evidence=relation.evidence,
            )
        )
    sample = RegulatesPrecisionSample(
        clean_tree_sha256=_sha256(clean_tree_path),
        relation_candidates_sha256=_sha256(relation_candidates_path),
        review_manifest_sha256=_sha256(review_manifest_path),
        requested_sample_size=requested_sample_size,
        approved_population_count=len(population),
        sample_count=len(items),
        strata=tuple(
            RegulatesPrecisionStratum(
                document_id=key[0],
                confidence_band=key[1],
                population_count=len(by_stratum[key]),
                sample_count=sample_counts[key],
            )
            for key in ordered_keys
            if sample_counts[key]
        ),
        items=tuple(sorted(items, key=lambda item: item.candidate_id)),
    )
    _write_contract(output_path, sample)
    return sample


def finalize_regulates_precision_review(
    *,
    sample_path: Path,
    judgments_path: Path,
    output_path: Path,
    repository_root: Path,
    confirmed: bool,
) -> RegulatesPrecisionReport:
    if not confirmed:
        raise ValueError("precision review requires explicit reviewer confirmation")
    _assert_output_path(output_path, repository_root.resolve(), report=True)
    sample = RegulatesPrecisionSample.model_validate_json(sample_path.read_text(encoding="utf-8"))
    judgments = RegulatesPrecisionJudgmentSet.model_validate_json(
        judgments_path.read_text(encoding="utf-8")
    )
    if judgments.sample_sha256 != _sha256(sample_path):
        raise ValueError("precision judgments do not match the sample")
    expected = {item.candidate_id for item in sample.items}
    actual = {item.candidate_id for item in judgments.judgments}
    if actual != expected:
        raise ValueError("precision judgments must exactly cover the sample")
    correct_count = sum(item.is_correct for item in judgments.judgments)
    precision = correct_count / len(judgments.judgments)
    report = RegulatesPrecisionReport(
        sample_sha256=_sha256(sample_path),
        judgments_sha256=_sha256(judgments_path),
        relation_candidates_sha256=sample.relation_candidates_sha256,
        review_manifest_sha256=sample.review_manifest_sha256,
        reviewer=judgments.reviewer,
        threshold=REGULATES_PRECISION_THRESHOLD,
        sample_count=len(judgments.judgments),
        correct_count=correct_count,
        incorrect_count=len(judgments.judgments) - correct_count,
        precision=precision,
        passed=precision >= REGULATES_PRECISION_THRESHOLD,
        judgments=judgments.judgments,
    )
    _write_contract(output_path, report)
    return report


__all__ = [
    "ConfidenceBand",
    "REGULATES_PRECISION_THRESHOLD",
    "REGULATES_SAMPLING_VERSION",
    "RegulatesPrecisionJudgment",
    "RegulatesPrecisionJudgmentSet",
    "RegulatesPrecisionReport",
    "RegulatesPrecisionSample",
    "RegulatesPrecisionSampleItem",
    "RegulatesPrecisionStratum",
    "finalize_regulates_precision_review",
    "prepare_regulates_precision_sample",
]
