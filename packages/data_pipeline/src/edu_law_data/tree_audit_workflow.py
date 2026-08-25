from __future__ import annotations

import hashlib
import json
import re
from collections import Counter, defaultdict
from collections.abc import Sequence
from datetime import datetime
from enum import StrEnum
from pathlib import Path
from typing import Literal, Protocol, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator
from pydantic.alias_generators import to_camel

from edu_law_data.candidates import TreeCandidateDataset
from edu_law_data.schemas import CleanDocument, LegalNode, ReviewStatus
from edu_law_data.suspicion_audit import (
    AUDIT_PROMPT_VERSION,
    NodeSuspicionAuditReport,
    SuspicionAuditContext,
    SuspicionAuditResponseError,
)
from edu_law_data.tree import validate_tree

WORKFLOW_SCHEMA_VERSION: Literal["1.0"] = "1.0"
SHA256_PATTERN = r"^[0-9a-f]{64}$"


class ReviewGateError(ValueError):
    """Raised when an explicit human-review requirement is not satisfied."""


class WorkflowModel(BaseModel):
    model_config = ConfigDict(
        alias_generator=to_camel,
        extra="forbid",
        frozen=True,
        populate_by_name=True,
    )


class AuditFailureCode(StrEnum):
    INVALID_MODEL_OUTPUT = "INVALID_MODEL_OUTPUT"
    CONTEXT_INVALIDATED_AFTER_CORRECTION = "CONTEXT_INVALIDATED_AFTER_CORRECTION"


class AuditContextPolicy(WorkflowModel):
    sibling_radius: int = Field(default=1, ge=0, le=3)
    max_children: int = Field(default=4, ge=0, le=10)
    sample_per_stratum: int = Field(default=1, ge=1, le=10)


class TreeAuditManifest(WorkflowModel):
    schema_version: Literal["1.0"] = WORKFLOW_SCHEMA_VERSION
    candidate_sha256: str = Field(pattern=SHA256_PATTERN)
    prompt_version: str
    target_order_policy: Literal["SHA256_RANKED"] = "SHA256_RANKED"
    context_policy: AuditContextPolicy
    target_node_ids: tuple[str, ...] = Field(min_length=1)
    mandatory_review_node_ids: tuple[str, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_unique_ids(self) -> Self:
        if len(self.target_node_ids) != len(set(self.target_node_ids)):
            raise ValueError("audit manifest contains duplicate targetNodeIds")
        if len(self.mandatory_review_node_ids) != len(
            set(self.mandatory_review_node_ids)
        ):
            raise ValueError("audit manifest contains duplicate mandatoryReviewNodeIds")
        if not set(self.mandatory_review_node_ids).issubset(self.target_node_ids):
            raise ValueError("mandatory review nodes must be audit targets")
        return self


class NodeAuditFailure(WorkflowModel):
    node_id: str
    model: str | None = None
    error_code: AuditFailureCode = AuditFailureCode.INVALID_MODEL_OUTPUT


class TreeAuditReport(WorkflowModel):
    schema_version: Literal["1.0"] = WORKFLOW_SCHEMA_VERSION
    candidate_sha256: str = Field(pattern=SHA256_PATTERN)
    manifest_sha256: str = Field(pattern=SHA256_PATTERN)
    # `model` remains the first model for backward compatibility. `models` is the
    # authoritative provenance when a resumable audit rotates providers/models.
    model: str = Field(min_length=1)
    models: tuple[str, ...] = ()
    prompt_version: str
    total_target_nodes: int = Field(ge=1)
    audited_node_count: int = Field(ge=0)
    failed_node_count: int = Field(default=0, ge=0)
    completed: bool
    mandatory_review_node_ids: tuple[str, ...]
    node_reports: tuple[NodeSuspicionAuditReport, ...]
    node_failures: tuple[NodeAuditFailure, ...] = ()

    @property
    def processed_node_count(self) -> int:
        return self.audited_node_count + self.failed_node_count

    @model_validator(mode="after")
    def validate_report_counts(self) -> Self:
        models = self.models or (self.model,)
        if not self.models:
            object.__setattr__(self, "models", models)
        if len(models) != len(set(models)):
            raise ValueError("audit report contains duplicate models")
        if any(not model for model in models):
            raise ValueError("audit report contains an empty model ID")
        if self.model != models[0]:
            raise ValueError("model must match the first entry in models")
        node_ids = [report.node_id for report in self.node_reports]
        if len(node_ids) != len(set(node_ids)):
            raise ValueError("audit report contains duplicate node reports")
        if self.audited_node_count != len(self.node_reports):
            raise ValueError("auditedNodeCount does not match nodeReports")
        failure_ids = [failure.node_id for failure in self.node_failures]
        if len(failure_ids) != len(set(failure_ids)):
            raise ValueError("audit report contains duplicate node failures")
        if self.failed_node_count != len(self.node_failures):
            raise ValueError("failedNodeCount does not match nodeFailures")
        if set(node_ids).intersection(failure_ids):
            raise ValueError("a node cannot have both an audit report and failure")
        if self.processed_node_count > self.total_target_nodes:
            raise ValueError("processed node count exceeds totalTargetNodes")
        if self.completed != (self.processed_node_count == self.total_target_nodes):
            raise ValueError("completed does not match audit coverage")
        finding_ids = [
            finding.finding_id
            for report in self.node_reports
            for finding in report.findings
        ]
        if len(finding_ids) != len(set(finding_ids)):
            raise ValueError("audit report contains duplicate finding IDs")
        used_models = {
            *(report.model for report in self.node_reports),
            *(
                failure.model
                for failure in self.node_failures
                if failure.model is not None
            ),
        }
        if not used_models.issubset(models):
            raise ValueError("node audit model is missing from batch provenance")
        return self
class DatasetReviewDecision(StrEnum):
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REQUIRES_CORRECTION = "REQUIRES_CORRECTION"


class HumanNodeDecision(StrEnum):
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REQUIRES_CORRECTION = "REQUIRES_CORRECTION"


class FindingDecision(StrEnum):
    PENDING = "PENDING"
    CONFIRMED = "CONFIRMED"
    REJECTED = "REJECTED"


class HumanNodeReview(WorkflowModel):
    node_id: str
    decision: HumanNodeDecision = HumanNodeDecision.PENDING
    note: str = ""


class HumanFindingReview(WorkflowModel):
    finding_id: str = Field(pattern=r"^finding:[0-9a-f]{24}$")
    target_node_id: str
    category: str
    decision: FindingDecision = FindingDecision.PENDING
    note: str = ""


class HumanReviewManifest(WorkflowModel):
    schema_version: Literal["1.0"] = WORKFLOW_SCHEMA_VERSION
    candidate_sha256: str = Field(pattern=SHA256_PATTERN)
    audit_sha256: str = Field(pattern=SHA256_PATTERN)
    reviewer: str = ""
    reviewed_at: str = ""
    dataset_decision: DatasetReviewDecision = DatasetReviewDecision.PENDING
    node_reviews: tuple[HumanNodeReview, ...]
    finding_reviews: tuple[HumanFindingReview, ...]

    @model_validator(mode="after")
    def validate_unique_review_ids(self) -> Self:
        node_ids = [item.node_id for item in self.node_reviews]
        finding_ids = [item.finding_id for item in self.finding_reviews]
        if len(node_ids) != len(set(node_ids)):
            raise ValueError("human review contains duplicate node IDs")
        if len(finding_ids) != len(set(finding_ids)):
            raise ValueError("human review contains duplicate finding IDs")
        return self


class PublishedCleanTreeDataset(WorkflowModel):
    schema_version: Literal["1.0"] = WORKFLOW_SCHEMA_VERSION
    status: Literal["PUBLISHED_CLEAN"] = "PUBLISHED_CLEAN"
    candidate_sha256: str = Field(pattern=SHA256_PATTERN)
    audit_sha256: str = Field(pattern=SHA256_PATTERN)
    review_sha256: str = Field(pattern=SHA256_PATTERN)
    documents: tuple[CleanDocument, ...] = Field(min_length=1)


class CleanTreeQualityReport(WorkflowModel):
    schema_version: Literal["1.0"] = WORKFLOW_SCHEMA_VERSION
    publish_status: Literal["PASSED"] = "PASSED"
    candidate_sha256: str = Field(pattern=SHA256_PATTERN)
    audit_sha256: str = Field(pattern=SHA256_PATTERN)
    review_sha256: str = Field(pattern=SHA256_PATTERN)
    published_sha256: str = Field(pattern=SHA256_PATTERN)
    model: str
    models: tuple[str, ...] = ()
    prompt_version: str
    total_documents: int = Field(ge=1)
    total_nodes: int = Field(ge=1)
    reviewed_node_count: int = Field(ge=1)
    reviewed_finding_count: int = Field(ge=0)
    invalid_model_output_count: int = Field(ge=0)
    audit_failure_counts: dict[str, int] = Field(default_factory=dict)
    unresolved_finding_count: Literal[0] = 0


class SuspicionAuditor(Protocol):
    @property
    def model(self) -> str: ...

    def audit(self, context: SuspicionAuditContext) -> NodeSuspicionAuditReport: ...


def _canonical_json_bytes(model: BaseModel) -> bytes:
    return (
        json.dumps(
            model.model_dump(mode="json", by_alias=True),
            ensure_ascii=False,
            indent=2,
            sort_keys=True,
        )
        + "\n"
    ).encode("utf-8")


def _write_model_atomic(path: Path, model: BaseModel) -> bytes:
    payload = _canonical_json_bytes(model)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = path.with_suffix(f"{path.suffix}.tmp")
    temporary_path.write_bytes(payload)
    temporary_path.replace(path)
    return payload


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _load_candidate(path: Path) -> TreeCandidateDataset:
    candidate = TreeCandidateDataset.model_validate_json(path.read_text(encoding="utf-8"))
    document_ids = [document.document_id for document in candidate.documents]
    if len(document_ids) != 3 or len(set(document_ids)) != 3:
        raise ValueError("clean Tree workflow requires exactly three unique documents")
    for document in candidate.documents:
        validate_tree(document)
    return candidate


def _ordered_nodes(candidate: TreeCandidateDataset) -> tuple[LegalNode, ...]:
    return tuple(node for document in candidate.documents for node in document.nodes)


def _is_markdown_table(text: str) -> bool:
    return bool(re.search(r"(?m)^\s*\|.*\|\s*$", text))


def _mandatory_review_ids(
    nodes: Sequence[LegalNode], *, sample_per_stratum: int
) -> tuple[str, ...]:
    selected: set[str] = set()
    strata: dict[tuple[str, str, str], list[LegalNode]] = defaultdict(list)
    for node in nodes:
        provenance = node.provenance
        strata[
            (
                node.document_id,
                node.node_type.value,
                provenance.extraction_method.value,
            )
        ].append(node)
        if (
            node.review_status is ReviewStatus.NEEDS_REVIEW
            or "[KHÔNG ĐỌC ĐƯỢC]" in node.source_text
            or "$$" in node.source_text
            or _is_markdown_table(node.source_text)
            or provenance.canonical_page_start != provenance.canonical_page_end
            or re.search(r":occurrence_[2-9]\d*$", node.node_id)
        ):
            selected.add(node.node_id)

    for stratum_nodes in strata.values():
        ranked = sorted(
            stratum_nodes,
            key=lambda item: hashlib.sha256(item.node_id.encode("utf-8")).hexdigest(),
        )
        selected.update(node.node_id for node in ranked[:sample_per_stratum])
    return tuple(node.node_id for node in nodes if node.node_id in selected)


def build_tree_audit_manifest(
    *,
    candidate_path: Path,
    manifest_path: Path,
    sibling_radius: int = 1,
    max_children: int = 4,
    sample_per_stratum: int = 1,
) -> TreeAuditManifest:
    """Validate a candidate and create the deterministic, full-coverage audit plan."""
    candidate = _load_candidate(candidate_path)
    policy = AuditContextPolicy(
        sibling_radius=sibling_radius,
        max_children=max_children,
        sample_per_stratum=sample_per_stratum,
    )
    nodes = _ordered_nodes(candidate)
    manifest = TreeAuditManifest(
        candidate_sha256=_sha256(candidate_path),
        prompt_version=AUDIT_PROMPT_VERSION,
        context_policy=policy,
        target_node_ids=tuple(
            node.node_id
            for node in sorted(
                nodes,
                key=lambda item: hashlib.sha256(item.node_id.encode("utf-8")).hexdigest(),
            )
        ),
        mandatory_review_node_ids=_mandatory_review_ids(
            nodes, sample_per_stratum=sample_per_stratum
        ),
    )
    _write_model_atomic(manifest_path, manifest)
    return manifest


def build_audit_context(
    candidate: TreeCandidateDataset,
    target_node_id: str,
    policy: AuditContextPolicy,
) -> SuspicionAuditContext:
    document = next(
        (
            item
            for item in candidate.documents
            if any(node.node_id == target_node_id for node in item.nodes)
        ),
        None,
    )
    if document is None:
        raise ValueError(f"audit target is not present in candidate: {target_node_id}")
    nodes = document.nodes
    positions = {node.node_id: index for index, node in enumerate(nodes)}
    target = nodes[positions[target_node_id]]
    selected_ids = {target.node_id}
    if target.parent_node_id is not None:
        selected_ids.add(target.parent_node_id)

    siblings = [
        node
        for node in nodes
        if node.parent_node_id == target.parent_node_id and node.node_id != target.node_id
    ]
    siblings.sort(key=lambda node: positions[node.node_id])
    target_position = positions[target.node_id]
    before = [node for node in siblings if positions[node.node_id] < target_position]
    after = [node for node in siblings if positions[node.node_id] > target_position]
    selected_ids.update(node.node_id for node in before[-policy.sibling_radius :])
    selected_ids.update(node.node_id for node in after[: policy.sibling_radius])

    children = [node for node in nodes if node.parent_node_id == target.node_id]
    selected_ids.update(node.node_id for node in children[: policy.max_children])
    context_nodes = tuple(node for node in nodes if node.node_id in selected_ids)
    return SuspicionAuditContext(target_node_id=target_node_id, nodes=context_nodes)


def _new_audit_report(
    *, manifest: TreeAuditManifest, manifest_sha256: str, model: str,
    previous_models: tuple[str, ...] = (),
    reports: tuple[NodeSuspicionAuditReport, ...],
    failures: tuple[NodeAuditFailure, ...],
) -> TreeAuditReport:
    audited_count = len(reports)
    failed_count = len(failures)
    models = tuple(
        dict.fromkeys(
            (
                *previous_models,
                *(report.model for report in reports),
                *(
                    failure.model
                    for failure in failures
                    if failure.model is not None
                ),
                model,
            )
        )
    )
    return TreeAuditReport(
        candidate_sha256=manifest.candidate_sha256,
        manifest_sha256=manifest_sha256,
        model=models[0],
        models=models,
        prompt_version=manifest.prompt_version,
        total_target_nodes=len(manifest.target_node_ids),
        audited_node_count=audited_count,
        failed_node_count=failed_count,
        completed=audited_count + failed_count == len(manifest.target_node_ids),
        mandatory_review_node_ids=manifest.mandatory_review_node_ids,
        node_reports=reports,
        node_failures=failures,
    )


def _validate_audit_candidate_coverage(
    candidate: TreeCandidateDataset, audit: TreeAuditReport
) -> None:
    expected_node_ids = tuple(node.node_id for node in _ordered_nodes(candidate))
    actual_node_ids = {
        *(report.node_id for report in audit.node_reports),
        *(failure.node_id for failure in audit.node_failures),
    }
    if audit.total_target_nodes != len(expected_node_ids):
        raise ReviewGateError("audit coverage count does not match the candidate")
    if audit.completed and actual_node_ids != set(expected_node_ids):
        raise ReviewGateError("audit coverage does not match candidate nodes")
    if not set(audit.mandatory_review_node_ids).issubset(expected_node_ids):
        raise ReviewGateError("mandatory review coverage references an unknown node")
    expected_node_id_set = set(expected_node_ids)
    for node_report in audit.node_reports:
        if (
            node_report.model not in audit.models
            or node_report.prompt_version != audit.prompt_version
        ):
            raise ReviewGateError("node audit metadata does not match the batch report")
        for finding in node_report.findings:
            if any(
                evidence.node_id not in expected_node_id_set
                for evidence in finding.evidence
            ):
                raise ReviewGateError("finding evidence is outside candidate coverage")


def run_tree_audit(
    *,
    candidate_path: Path,
    manifest_path: Path,
    report_path: Path,
    auditor: SuspicionAuditor,
    limit: int | None = None,
) -> TreeAuditReport:
    """Run or resume a bounded audit, persisting every accepted provider response."""
    candidate = _load_candidate(candidate_path)
    if limit is not None and limit < 1:
        raise ValueError("limit must be at least one")
    manifest = TreeAuditManifest.model_validate_json(
        manifest_path.read_text(encoding="utf-8")
    )
    candidate_sha256 = _sha256(candidate_path)
    manifest_sha256 = _sha256(manifest_path)
    if manifest.candidate_sha256 != candidate_sha256:
        raise ValueError("audit manifest does not match candidate SHA-256")
    all_node_ids = tuple(node.node_id for node in _ordered_nodes(candidate))
    if (
        len(manifest.target_node_ids) != len(all_node_ids)
        or set(manifest.target_node_ids) != set(all_node_ids)
    ):
        raise ValueError("audit manifest does not cover every candidate node")
    if manifest.prompt_version != AUDIT_PROMPT_VERSION:
        raise ValueError("audit manifest prompt version is stale")

    existing_reports: tuple[NodeSuspicionAuditReport, ...] = ()
    existing_failures: tuple[NodeAuditFailure, ...] = ()
    existing_models: tuple[str, ...] = ()
    if report_path.exists():
        existing = TreeAuditReport.model_validate_json(report_path.read_text(encoding="utf-8"))
        if (
            existing.candidate_sha256 != candidate_sha256
            or existing.manifest_sha256 != manifest_sha256
            or existing.prompt_version != manifest.prompt_version
            or existing.mandatory_review_node_ids != manifest.mandatory_review_node_ids
        ):
            raise ValueError("existing audit report is incompatible with this run")
        existing_reports = existing.node_reports
        existing_failures = existing.node_failures
        existing_models = existing.models
        processed_ids = {
            *(report.node_id for report in existing_reports),
            *(failure.node_id for failure in existing_failures),
        }
        expected_prefix = set(manifest.target_node_ids[: existing.processed_node_count])
        if processed_ids != expected_prefix:
            raise ValueError("existing audit report is not a stable target prefix")

    audited_ids = {
        *(report.node_id for report in existing_reports),
        *(failure.node_id for failure in existing_failures),
    }
    remaining_ids = [
        node_id for node_id in manifest.target_node_ids if node_id not in audited_ids
    ]
    if limit is not None:
        remaining_ids = remaining_ids[:limit]
    reports = list(existing_reports)
    failures = list(existing_failures)
    current = _new_audit_report(
        manifest=manifest,
        manifest_sha256=manifest_sha256,
        model=auditor.model,
        previous_models=existing_models,
        reports=tuple(reports),
        failures=tuple(failures),
    )
    _write_model_atomic(report_path, current)

    for node_id in remaining_ids:
        context = build_audit_context(candidate, node_id, manifest.context_policy)
        try:
            node_report = auditor.audit(context)
        except SuspicionAuditResponseError:
            failures.append(NodeAuditFailure(node_id=node_id, model=auditor.model))
        else:
            if (
                node_report.node_id != node_id
                or node_report.model != auditor.model
                or node_report.prompt_version != manifest.prompt_version
            ):
                raise ValueError("auditor returned metadata that does not match the audit target")
            reports.append(node_report)
        current = _new_audit_report(
            manifest=manifest,
            manifest_sha256=manifest_sha256,
            model=auditor.model,
            previous_models=existing_models,
            reports=tuple(reports),
            failures=tuple(failures),
        )
        _write_model_atomic(report_path, current)
    return current


def required_human_node_ids(audit: TreeAuditReport) -> tuple[str, ...]:
    required = set(audit.mandatory_review_node_ids)
    required.update(failure.node_id for failure in audit.node_failures)
    for node_report in audit.node_reports:
        if node_report.findings:
            required.add(node_report.node_id)
        for finding in node_report.findings:
            required.update(evidence.node_id for evidence in finding.evidence)
    ordered_targets = [
        *audit.mandatory_review_node_ids,
        *(failure.node_id for failure in audit.node_failures),
        *(report.node_id for report in audit.node_reports if report.findings),
    ]
    seen: set[str] = set()
    result: list[str] = []
    for node_id in ordered_targets:
        if node_id in required and node_id not in seen:
            result.append(node_id)
            seen.add(node_id)
    return tuple(result)


def prepare_human_review(
    *, candidate_path: Path, audit_path: Path, review_path: Path
) -> HumanReviewManifest:
    """Create a review template without overwriting compatible human decisions."""
    candidate = _load_candidate(candidate_path)
    audit = TreeAuditReport.model_validate_json(audit_path.read_text(encoding="utf-8"))
    if not audit.completed:
        raise ReviewGateError("audit is incomplete; human review cannot start")
    candidate_sha256 = _sha256(candidate_path)
    audit_sha256 = _sha256(audit_path)
    if audit.candidate_sha256 != candidate_sha256:
        raise ReviewGateError("audit does not match candidate SHA-256")
    _validate_audit_candidate_coverage(candidate, audit)
    candidate_node_ids = {node.node_id for node in _ordered_nodes(candidate)}
    required_node_ids = required_human_node_ids(audit)
    if not set(required_node_ids).issubset(candidate_node_ids):
        raise ReviewGateError("audit review targets are outside the candidate")

    template = HumanReviewManifest(
        candidate_sha256=candidate_sha256,
        audit_sha256=audit_sha256,
        node_reviews=tuple(HumanNodeReview(node_id=node_id) for node_id in required_node_ids),
        finding_reviews=tuple(
            HumanFindingReview(
                finding_id=finding.finding_id,
                target_node_id=node_report.node_id,
                category=finding.category.value,
            )
            for node_report in audit.node_reports
            for finding in node_report.findings
        ),
    )
    if review_path.exists():
        existing = HumanReviewManifest.model_validate_json(
            review_path.read_text(encoding="utf-8")
        )
        if (
            existing.candidate_sha256 != template.candidate_sha256
            or existing.audit_sha256 != template.audit_sha256
            or {item.node_id for item in existing.node_reviews}
            != {item.node_id for item in template.node_reviews}
            or {item.finding_id for item in existing.finding_reviews}
            != {item.finding_id for item in template.finding_reviews}
        ):
            raise ReviewGateError("existing human review is incompatible with this audit")
        return existing
    _write_model_atomic(review_path, template)
    return template


def _validate_human_gate(
    *, audit: TreeAuditReport, review: HumanReviewManifest
) -> None:
    if not audit.completed:
        raise ReviewGateError("audit is incomplete")
    if not review.reviewer.strip() or not review.reviewed_at.strip():
        raise ReviewGateError("human review metadata is pending")
    try:
        datetime.fromisoformat(review.reviewed_at)
    except ValueError as exc:
        raise ReviewGateError("reviewedAt must be an ISO-8601 timestamp") from exc
    if review.dataset_decision is DatasetReviewDecision.PENDING:
        raise ReviewGateError("dataset review decision is pending")
    if any(item.decision is HumanNodeDecision.PENDING for item in review.node_reviews):
        raise ReviewGateError("mandatory node review is pending")
    if any(item.decision is FindingDecision.PENDING for item in review.finding_reviews):
        raise ReviewGateError("finding review is pending")
    needs_correction = (
        review.dataset_decision is DatasetReviewDecision.REQUIRES_CORRECTION
        or any(
            item.decision is HumanNodeDecision.REQUIRES_CORRECTION
            for item in review.node_reviews
        )
        or any(
            item.decision is FindingDecision.CONFIRMED
            for item in review.finding_reviews
        )
    )
    if needs_correction:
        raise ReviewGateError("candidate must be corrected and re-audited before publish")

    expected_nodes = set(required_human_node_ids(audit))
    reviewed_nodes = {item.node_id for item in review.node_reviews}
    if reviewed_nodes != expected_nodes:
        raise ReviewGateError("human node review coverage does not match audit requirements")
    expected_findings = {
        finding.finding_id
        for report in audit.node_reports
        for finding in report.findings
    }
    reviewed_findings = {item.finding_id for item in review.finding_reviews}
    if reviewed_findings != expected_findings:
        raise ReviewGateError("human finding review coverage does not match audit findings")
    expected_finding_metadata = {
        finding.finding_id: (report.node_id, finding.category.value)
        for report in audit.node_reports
        for finding in report.findings
    }
    if any(
        expected_finding_metadata[item.finding_id]
        != (item.target_node_id, item.category)
        for item in review.finding_reviews
    ):
        raise ReviewGateError("human finding review metadata does not match audit findings")


def publish_clean_tree(
    *,
    candidate_path: Path,
    audit_path: Path,
    review_path: Path,
    output_path: Path,
    quality_report_path: Path,
) -> PublishedCleanTreeDataset:
    """Publish only an explicitly approved, hash-bound candidate Tree."""
    candidate = _load_candidate(candidate_path)
    audit = TreeAuditReport.model_validate_json(audit_path.read_text(encoding="utf-8"))
    review = HumanReviewManifest.model_validate_json(review_path.read_text(encoding="utf-8"))
    candidate_sha256 = _sha256(candidate_path)
    audit_sha256 = _sha256(audit_path)
    review_sha256 = _sha256(review_path)
    if audit.candidate_sha256 != candidate_sha256:
        raise ReviewGateError("audit does not match candidate SHA-256")
    _validate_audit_candidate_coverage(candidate, audit)
    if (
        review.candidate_sha256 != candidate_sha256
        or review.audit_sha256 != audit_sha256
    ):
        raise ReviewGateError("human review does not match candidate/audit SHA-256")
    _validate_human_gate(audit=audit, review=review)

    reviewed_node_ids = {item.node_id for item in review.node_reviews}
    documents = tuple(
        document.model_copy(
            update={
                "nodes": tuple(
                    node.model_copy(update={"review_status": ReviewStatus.REVIEWED})
                    if node.node_id in reviewed_node_ids
                    else node
                    for node in document.nodes
                )
            }
        )
        for document in candidate.documents
    )
    for document in documents:
        validate_tree(document)
    published = PublishedCleanTreeDataset(
        candidate_sha256=candidate_sha256,
        audit_sha256=audit_sha256,
        review_sha256=review_sha256,
        documents=documents,
    )
    published_bytes = _write_model_atomic(output_path, published)
    quality_report = CleanTreeQualityReport(
        candidate_sha256=candidate_sha256,
        audit_sha256=audit_sha256,
        review_sha256=review_sha256,
        published_sha256=hashlib.sha256(published_bytes).hexdigest(),
        model=audit.model,
        models=audit.models,
        prompt_version=audit.prompt_version,
        total_documents=len(documents),
        total_nodes=sum(len(document.nodes) for document in documents),
        reviewed_node_count=len(review.node_reviews),
        reviewed_finding_count=len(review.finding_reviews),
        invalid_model_output_count=sum(
            failure.error_code is AuditFailureCode.INVALID_MODEL_OUTPUT
            for failure in audit.node_failures
        ),
        audit_failure_counts=dict(
            sorted(Counter(failure.error_code.value for failure in audit.node_failures).items())
        ),
    )
    _write_model_atomic(quality_report_path, quality_report)
    return published


__all__ = [
    "AuditFailureCode",
    "CleanTreeQualityReport",
    "DatasetReviewDecision",
    "FindingDecision",
    "HumanNodeDecision",
    "HumanReviewManifest",
    "PublishedCleanTreeDataset",
    "ReviewGateError",
    "TreeAuditManifest",
    "TreeAuditReport",
    "build_audit_context",
    "build_tree_audit_manifest",
    "prepare_human_review",
    "publish_clean_tree",
    "required_human_node_ids",
    "run_tree_audit",
]
