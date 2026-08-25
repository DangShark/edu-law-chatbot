from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest
from edu_law_data.candidates import TreeCandidateDataset
from edu_law_data.schemas import CleanDocument, ReviewStatus
from edu_law_data.suspicion_audit import (
    AUDIT_PROMPT_VERSION,
    FindingCategory,
    FindingEvidence,
    FindingReviewStatus,
    FindingSeverity,
    NodeSuspicionAuditReport,
    SuspicionAuditContext,
    SuspicionAuditResponseError,
    SuspicionFinding,
)
from edu_law_data.tree_audit_workflow import (
    AuditFailureCode,
    CleanTreeQualityReport,
    DatasetReviewDecision,
    FindingDecision,
    HumanNodeDecision,
    NodeAuditFailure,
    ReviewGateError,
    TreeAuditReport,
    build_tree_audit_manifest,
    prepare_human_review,
    publish_clean_tree,
    run_tree_audit,
)
from pydantic import TypeAdapter

FIXTURE_PATH = Path(__file__).parent / "fixtures" / "clean" / "golden_documents.json"


def _write_json(path: Path, value: object) -> None:
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def _candidate_path(tmp_path: Path) -> Path:
    payload = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
    documents = TypeAdapter(tuple[CleanDocument, ...]).validate_python(payload["documents"])
    unreviewed_documents = tuple(
        document.model_copy(
            update={
                "nodes": tuple(
                    node.model_copy(update={"review_status": ReviewStatus.UNREVIEWED})
                    for node in document.nodes
                )
            }
        )
        for document in documents
    )
    candidate = TreeCandidateDataset(documents=unreviewed_documents)
    path = tmp_path / "candidate.json"
    _write_json(path, candidate.model_dump(mode="json", by_alias=True))
    return path


class FakeAuditor:
    model = "fake-qwen"

    def __init__(self, *, with_finding: bool = False) -> None:
        self.calls: list[str] = []
        self.with_finding = with_finding

    def audit(self, context: SuspicionAuditContext) -> NodeSuspicionAuditReport:
        self.calls.append(context.target_node_id)
        findings: tuple[SuspicionFinding, ...] = ()
        if self.with_finding and len(self.calls) == 1:
            target = next(
                node for node in context.nodes if node.node_id == context.target_node_id
            )
            quote = target.source_text[: min(20, len(target.source_text))]
            findings = (
                SuspicionFinding(
                    finding_id="finding:" + "a" * 24,
                    subject_node_id=context.target_node_id,
                    category=FindingCategory.BOUNDARY_ERROR,
                    severity=FindingSeverity.HIGH,
                    confidence=0.9,
                    reason="Ranh giới node cần được đối chiếu.",
                    evidence=(FindingEvidence(node_id=target.node_id, quote=quote),),
                    review_status=FindingReviewStatus.UNREVIEWED,
                ),
            )
        return NodeSuspicionAuditReport(
            node_id=context.target_node_id,
            model=self.model,
            prompt_version=AUDIT_PROMPT_VERSION,
            findings=findings,
        )


class InvalidFirstResponseAuditor(FakeAuditor):
    def audit(self, context: SuspicionAuditContext) -> NodeSuspicionAuditReport:
        if not self.calls:
            self.calls.append(context.target_node_id)
            raise SuspicionAuditResponseError("invalid grounded evidence")
        return super().audit(context)


def test_builds_deterministic_full_coverage_audit_manifest(tmp_path: Path) -> None:
    candidate_path = _candidate_path(tmp_path)
    manifest_path = tmp_path / "audit-manifest.json"

    first = build_tree_audit_manifest(
        candidate_path=candidate_path,
        manifest_path=manifest_path,
        sample_per_stratum=1,
    )
    first_bytes = manifest_path.read_bytes()
    second = build_tree_audit_manifest(
        candidate_path=candidate_path,
        manifest_path=manifest_path,
        sample_per_stratum=1,
    )

    candidate = TreeCandidateDataset.model_validate_json(
        candidate_path.read_text(encoding="utf-8")
    )
    all_node_ids = {
        node.node_id for document in candidate.documents for node in document.nodes
    }
    expected_order = tuple(
        sorted(all_node_ids, key=lambda value: hashlib.sha256(value.encode()).hexdigest())
    )
    assert set(first.target_node_ids) == all_node_ids
    assert first.target_node_ids == expected_order
    assert first.model_dump() == second.model_dump()
    assert manifest_path.read_bytes() == first_bytes
    assert first.mandatory_review_node_ids


def test_fake_provider_audit_is_bounded_resumable_and_context_is_local(
    tmp_path: Path,
) -> None:
    candidate_path = _candidate_path(tmp_path)
    manifest_path = tmp_path / "audit-manifest.json"
    report_path = tmp_path / "audit-report.json"
    manifest = build_tree_audit_manifest(
        candidate_path=candidate_path,
        manifest_path=manifest_path,
        sample_per_stratum=1,
    )
    auditor = FakeAuditor()

    partial = run_tree_audit(
        candidate_path=candidate_path,
        manifest_path=manifest_path,
        report_path=report_path,
        auditor=auditor,
        limit=2,
    )
    complete = run_tree_audit(
        candidate_path=candidate_path,
        manifest_path=manifest_path,
        report_path=report_path,
        auditor=auditor,
    )

    assert partial.completed is False
    assert partial.audited_node_count == 2
    assert complete.completed is True
    assert complete.audited_node_count == len(manifest.target_node_ids)
    assert len(auditor.calls) == len(manifest.target_node_ids)
    assert len(set(auditor.calls)) == len(auditor.calls)


def test_audit_resume_allows_model_rotation_and_preserves_per_node_provenance(
    tmp_path: Path,
) -> None:
    candidate_path = _candidate_path(tmp_path)
    manifest_path = tmp_path / "audit-manifest.json"
    report_path = tmp_path / "audit-report.json"
    manifest = build_tree_audit_manifest(
        candidate_path=candidate_path,
        manifest_path=manifest_path,
        sample_per_stratum=1,
    )
    first_auditor = FakeAuditor()
    replacement_auditor = FakeAuditor()
    replacement_auditor.model = "replacement-qwen"

    partial = run_tree_audit(
        candidate_path=candidate_path,
        manifest_path=manifest_path,
        report_path=report_path,
        auditor=first_auditor,
        limit=2,
    )
    complete = run_tree_audit(
        candidate_path=candidate_path,
        manifest_path=manifest_path,
        report_path=report_path,
        auditor=replacement_auditor,
    )

    assert partial.models == ("fake-qwen",)
    assert complete.models == ("fake-qwen", "replacement-qwen")
    assert complete.model == "fake-qwen"
    assert tuple(report.model for report in complete.node_reports[:2]) == (
        "fake-qwen",
        "fake-qwen",
    )
    assert {
        report.model for report in complete.node_reports[2:]
    } == {"replacement-qwen"}
    assert replacement_auditor.calls == list(manifest.target_node_ids[2:])

    legacy_payload = partial.model_dump(mode="json", by_alias=True)
    legacy_payload.pop("models")
    migrated = TreeAuditReport.model_validate(legacy_payload)
    assert migrated.models == ("fake-qwen",)


def test_invalid_model_output_becomes_mandatory_human_review_and_batch_continues(
    tmp_path: Path,
) -> None:
    candidate_path = _candidate_path(tmp_path)
    manifest_path = tmp_path / "audit-manifest.json"
    report_path = tmp_path / "audit-report.json"
    review_path = tmp_path / "review.json"
    build_tree_audit_manifest(
        candidate_path=candidate_path,
        manifest_path=manifest_path,
        sample_per_stratum=1,
    )
    auditor = InvalidFirstResponseAuditor()

    report = run_tree_audit(
        candidate_path=candidate_path,
        manifest_path=manifest_path,
        report_path=report_path,
        auditor=auditor,
    )
    review = prepare_human_review(
        candidate_path=candidate_path,
        audit_path=report_path,
        review_path=review_path,
    )

    assert report.completed is True
    assert report.processed_node_count == report.total_target_nodes
    assert report.audited_node_count == report.total_target_nodes - 1
    assert report.failed_node_count == 1
    assert report.node_failures[0].node_id == auditor.calls[0]
    assert report.node_failures[0].model == auditor.model
    assert report.node_failures[0].node_id in {
        item.node_id for item in review.node_reviews
    }


def test_deterministic_validation_runs_before_auditor(tmp_path: Path) -> None:
    candidate_path = _candidate_path(tmp_path)
    candidate = TreeCandidateDataset.model_validate_json(
        candidate_path.read_text(encoding="utf-8")
    )
    document = candidate.documents[2]
    nodes = list(document.nodes)
    child_index = next(index for index, node in enumerate(nodes) if node.parent_node_id)
    nodes[child_index] = nodes[child_index].model_copy(
        update={"parent_node_id": nodes[child_index].node_id}
    )
    broken = candidate.model_copy(
        update={
            "documents": (
                *candidate.documents[:2],
                document.model_copy(update={"nodes": tuple(nodes)}),
            )
        }
    )
    _write_json(candidate_path, broken.model_dump(mode="json", by_alias=True))
    manifest_path = tmp_path / "audit-manifest.json"
    _write_json(
        manifest_path,
        {
            "schemaVersion": "1.0",
            "candidateSha256": "0" * 64,
            "promptVersion": AUDIT_PROMPT_VERSION,
            "contextPolicy": {
                "siblingRadius": 1,
                "maxChildren": 4,
                "samplePerStratum": 1,
            },
            "targetNodeIds": [node.node_id for node in nodes],
            "mandatoryReviewNodeIds": [nodes[0].node_id],
        },
    )
    auditor = FakeAuditor()

    with pytest.raises(ValueError, match="cycle"):
        run_tree_audit(
            candidate_path=candidate_path,
            manifest_path=manifest_path,
            report_path=tmp_path / "report.json",
            auditor=auditor,
        )

    assert auditor.calls == []


def test_publish_requires_explicit_human_decisions_and_is_deterministic(
    tmp_path: Path,
) -> None:
    candidate_path = _candidate_path(tmp_path)
    manifest_path = tmp_path / "audit-manifest.json"
    audit_path = tmp_path / "audit-report.json"
    review_path = tmp_path / "review.json"
    output_path = tmp_path / "clean-tree.json"
    quality_path = tmp_path / "quality.json"
    build_tree_audit_manifest(
        candidate_path=candidate_path,
        manifest_path=manifest_path,
        sample_per_stratum=1,
    )
    run_tree_audit(
        candidate_path=candidate_path,
        manifest_path=manifest_path,
        report_path=audit_path,
        auditor=FakeAuditor(with_finding=True),
    )
    review = prepare_human_review(
        candidate_path=candidate_path,
        audit_path=audit_path,
        review_path=review_path,
    )

    with pytest.raises(ReviewGateError, match="pending"):
        publish_clean_tree(
            candidate_path=candidate_path,
            audit_path=audit_path,
            review_path=review_path,
            output_path=output_path,
            quality_report_path=quality_path,
        )

    approved = review.model_copy(
        update={
            "reviewer": "student",
            "reviewed_at": "2026-08-21T10:00:00+07:00",
            "dataset_decision": DatasetReviewDecision.APPROVED,
            "node_reviews": tuple(
                item.model_copy(update={"decision": HumanNodeDecision.APPROVED})
                for item in review.node_reviews
            ),
            "finding_reviews": tuple(
                item.model_copy(update={"decision": FindingDecision.REJECTED})
                for item in review.finding_reviews
            ),
        }
    )
    _write_json(review_path, approved.model_dump(mode="json", by_alias=True))

    first = publish_clean_tree(
        candidate_path=candidate_path,
        audit_path=audit_path,
        review_path=review_path,
        output_path=output_path,
        quality_report_path=quality_path,
    )
    first_bytes = output_path.read_bytes()
    second = publish_clean_tree(
        candidate_path=candidate_path,
        audit_path=audit_path,
        review_path=review_path,
        output_path=output_path,
        quality_report_path=quality_path,
    )

    assert first.model_dump() == second.model_dump()
    assert output_path.read_bytes() == first_bytes
    assert first.status == "PUBLISHED_CLEAN"
    reviewed_ids = {item.node_id for item in approved.node_reviews}
    output_statuses = {
        node.node_id: node.review_status
        for document in first.documents
        for node in document.nodes
    }
    assert all(output_statuses[node_id] is ReviewStatus.REVIEWED for node_id in reviewed_ids)


def test_quality_report_distinguishes_invalid_output_from_invalidated_cache(
    tmp_path: Path,
) -> None:
    candidate_path = _candidate_path(tmp_path)
    manifest_path = tmp_path / "audit-manifest.json"
    audit_path = tmp_path / "audit-report.json"
    review_path = tmp_path / "review.json"
    quality_path = tmp_path / "quality.json"
    build_tree_audit_manifest(
        candidate_path=candidate_path,
        manifest_path=manifest_path,
        sample_per_stratum=1,
    )
    original = run_tree_audit(
        candidate_path=candidate_path,
        manifest_path=manifest_path,
        report_path=audit_path,
        auditor=FakeAuditor(),
    )
    invalidated = original.model_copy(
        update={
            "models": (*original.models, "verified-cache-reuse-v1"),
            "audited_node_count": original.audited_node_count - 1,
            "failed_node_count": 1,
            "node_reports": original.node_reports[1:],
            "node_failures": (
                NodeAuditFailure(
                    node_id=original.node_reports[0].node_id,
                    model="verified-cache-reuse-v1",
                    error_code=AuditFailureCode.CONTEXT_INVALIDATED_AFTER_CORRECTION,
                ),
            ),
        }
    )
    _write_json(audit_path, invalidated.model_dump(mode="json", by_alias=True))
    review = prepare_human_review(
        candidate_path=candidate_path,
        audit_path=audit_path,
        review_path=review_path,
    )
    approved = review.model_copy(
        update={
            "reviewer": "student",
            "reviewed_at": "2026-08-22T10:00:00+07:00",
            "dataset_decision": DatasetReviewDecision.APPROVED,
            "node_reviews": tuple(
                item.model_copy(update={"decision": HumanNodeDecision.APPROVED})
                for item in review.node_reviews
            ),
        }
    )
    _write_json(review_path, approved.model_dump(mode="json", by_alias=True))

    publish_clean_tree(
        candidate_path=candidate_path,
        audit_path=audit_path,
        review_path=review_path,
        output_path=tmp_path / "clean.json",
        quality_report_path=quality_path,
    )
    quality = CleanTreeQualityReport.model_validate_json(
        quality_path.read_text(encoding="utf-8")
    )

    assert quality.invalid_model_output_count == 0
    assert quality.audit_failure_counts == {
        AuditFailureCode.CONTEXT_INVALIDATED_AFTER_CORRECTION.value: 1
    }


def test_confirmed_finding_blocks_publish_until_candidate_is_corrected(
    tmp_path: Path,
) -> None:
    candidate_path = _candidate_path(tmp_path)
    manifest_path = tmp_path / "audit-manifest.json"
    audit_path = tmp_path / "audit-report.json"
    review_path = tmp_path / "review.json"
    build_tree_audit_manifest(
        candidate_path=candidate_path,
        manifest_path=manifest_path,
        sample_per_stratum=1,
    )
    run_tree_audit(
        candidate_path=candidate_path,
        manifest_path=manifest_path,
        report_path=audit_path,
        auditor=FakeAuditor(with_finding=True),
    )
    review = prepare_human_review(
        candidate_path=candidate_path,
        audit_path=audit_path,
        review_path=review_path,
    )
    confirmed = review.model_copy(
        update={
            "reviewer": "student",
            "reviewed_at": "2026-08-21T10:00:00+07:00",
            "dataset_decision": DatasetReviewDecision.APPROVED,
            "node_reviews": tuple(
                item.model_copy(update={"decision": HumanNodeDecision.APPROVED})
                for item in review.node_reviews
            ),
            "finding_reviews": tuple(
                item.model_copy(update={"decision": FindingDecision.CONFIRMED})
                for item in review.finding_reviews
            ),
        }
    )
    _write_json(review_path, confirmed.model_dump(mode="json", by_alias=True))

    with pytest.raises(ReviewGateError, match="corrected and re-audited"):
        publish_clean_tree(
            candidate_path=candidate_path,
            audit_path=audit_path,
            review_path=review_path,
            output_path=tmp_path / "clean.json",
            quality_report_path=tmp_path / "quality.json",
        )


def test_human_review_rejects_a_forged_full_coverage_report(tmp_path: Path) -> None:
    candidate_path = _candidate_path(tmp_path)
    manifest_path = tmp_path / "audit-manifest.json"
    audit_path = tmp_path / "audit-report.json"
    build_tree_audit_manifest(
        candidate_path=candidate_path,
        manifest_path=manifest_path,
        sample_per_stratum=1,
    )
    run_tree_audit(
        candidate_path=candidate_path,
        manifest_path=manifest_path,
        report_path=audit_path,
        auditor=FakeAuditor(),
    )
    payload = json.loads(audit_path.read_text(encoding="utf-8"))
    payload["nodeReports"][0]["nodeId"] = "node:outside_the_locked_candidate"
    _write_json(audit_path, payload)

    with pytest.raises(ReviewGateError, match="coverage"):
        prepare_human_review(
            candidate_path=candidate_path,
            audit_path=audit_path,
            review_path=tmp_path / "review.json",
        )
