from __future__ import annotations

import json
from pathlib import Path

import httpx
import pytest
from edu_law_data.candidates import TreeCandidateDataset
from edu_law_data.review_assistance import (
    REVIEW_PROMPT_VERSION,
    ConservativeOfflineAdjudicator,
    FindingSuggestion,
    NodeReviewSuggestion,
    QwenReviewAdjudicator,
    ReviewPacket,
    ReviewSuggestionResponseError,
    SuggestedFindingDecision,
    SuggestedNodeDecision,
    run_review_suggestions,
)
from edu_law_data.schemas import CleanDocument, ReviewStatus
from edu_law_data.suspicion_audit import (
    AUDIT_PROMPT_VERSION,
    FindingCategory,
    FindingEvidence,
    FindingReviewStatus,
    FindingSeverity,
    NodeSuspicionAuditReport,
    QwenAuditSettings,
    SuspicionAuditContext,
    SuspicionFinding,
)
from edu_law_data.tree_audit_workflow import (
    build_tree_audit_manifest,
    prepare_human_review,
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
    candidate = TreeCandidateDataset(
        documents=tuple(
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
    )
    path = tmp_path / "candidate.json"
    _write_json(path, candidate.model_dump(mode="json", by_alias=True))
    return path


class FindingAuditor:
    model = "audit-model"

    def audit(self, context: SuspicionAuditContext) -> NodeSuspicionAuditReport:
        target = next(node for node in context.nodes if node.node_id == context.target_node_id)
        findings: tuple[SuspicionFinding, ...] = ()
        if target.node_type.value == "ARTICLE":
            findings = (
                SuspicionFinding(
                    finding_id="finding:" + "a" * 24,
                    subject_node_id=target.node_id,
                    category=FindingCategory.MISSING_OR_TRUNCATED_CONTENT,
                    severity=FindingSeverity.HIGH,
                    confidence=0.9,
                    reason="Nghi thiếu nội dung.",
                    evidence=(
                        FindingEvidence(node_id=target.node_id, quote=target.source_text[:10]),
                    ),
                    review_status=FindingReviewStatus.UNREVIEWED,
                ),
            )
        return NodeSuspicionAuditReport(
            node_id=target.node_id,
            model=self.model,
            prompt_version=AUDIT_PROMPT_VERSION,
            findings=findings,
        )


class FakeAdjudicator:
    model = "independent-review-model"

    def __init__(self) -> None:
        self.calls: list[str] = []

    def adjudicate(self, packet: ReviewPacket) -> NodeReviewSuggestion:
        self.calls.append(packet.target_node_id)
        return NodeReviewSuggestion(
            node_id=packet.target_node_id,
            model=self.model,
            prompt_version=REVIEW_PROMPT_VERSION,
            node_decision=SuggestedNodeDecision.NO_CORRECTION_SUGGESTED,
            confidence=0.95,
            reason="Cấu trúc cục bộ nhất quán; vẫn chờ người thực hiện xác nhận.",
            context_node_ids=tuple(node.node_id for node in packet.context.nodes),
            initial_audit_failed=packet.initial_audit_failed,
            finding_suggestions=tuple(
                FindingSuggestion(
                    finding_id=finding.finding_id,
                    suggested_decision=SuggestedFindingDecision.SUGGEST_REJECT,
                    confidence=0.93,
                    reason="Node cha chỉ chứa tiêu đề; nội dung nằm ở node con.",
                    evidence=finding.evidence,
                )
                for finding in packet.findings
            ),
        )


def test_review_suggestions_are_resumable_and_never_modify_human_review(
    tmp_path: Path,
) -> None:
    candidate_path = _candidate_path(tmp_path)
    manifest_path = tmp_path / "audit-manifest.json"
    audit_path = tmp_path / "audit-report.json"
    review_path = tmp_path / "human-review.json"
    suggestions_path = tmp_path / "review-suggestions.json"
    build_tree_audit_manifest(
        candidate_path=candidate_path,
        manifest_path=manifest_path,
        sample_per_stratum=1,
    )
    run_tree_audit(
        candidate_path=candidate_path,
        manifest_path=manifest_path,
        report_path=audit_path,
        auditor=FindingAuditor(),
    )
    review = prepare_human_review(
        candidate_path=candidate_path,
        audit_path=audit_path,
        review_path=review_path,
    )
    original_review = review_path.read_bytes()
    adjudicator = FakeAdjudicator()

    partial = run_review_suggestions(
        candidate_path=candidate_path,
        audit_path=audit_path,
        human_review_path=review_path,
        output_path=suggestions_path,
        adjudicator=adjudicator,
        limit=2,
    )
    complete = run_review_suggestions(
        candidate_path=candidate_path,
        audit_path=audit_path,
        human_review_path=review_path,
        output_path=suggestions_path,
        adjudicator=adjudicator,
    )

    assert partial.completed is False
    assert complete.completed is True
    assert complete.processed_node_count == len(review.node_reviews)
    assert len(set(adjudicator.calls)) == len(review.node_reviews)
    assert review_path.read_bytes() == original_review
    assert all(item.model == adjudicator.model for item in complete.node_suggestions)
    assert complete.manual_review_node_ids


def test_review_suggestions_keep_mandatory_nodes_in_manual_queue(tmp_path: Path) -> None:
    candidate_path = _candidate_path(tmp_path)
    manifest_path = tmp_path / "audit-manifest.json"
    audit_path = tmp_path / "audit-report.json"
    review_path = tmp_path / "human-review.json"
    build_tree_audit_manifest(
        candidate_path=candidate_path,
        manifest_path=manifest_path,
        sample_per_stratum=1,
    )
    audit = run_tree_audit(
        candidate_path=candidate_path,
        manifest_path=manifest_path,
        report_path=audit_path,
        auditor=FindingAuditor(),
    )
    prepare_human_review(
        candidate_path=candidate_path,
        audit_path=audit_path,
        review_path=review_path,
    )

    report = run_review_suggestions(
        candidate_path=candidate_path,
        audit_path=audit_path,
        human_review_path=review_path,
        output_path=tmp_path / "suggestions.json",
        adjudicator=FakeAdjudicator(),
    )

    assert set(audit.mandatory_review_node_ids).issubset(report.manual_review_node_ids)
    assert report.authority == "NON_AUTHORITATIVE_REVIEW_ASSISTANCE"


def test_qwen_review_adjudicator_validates_finding_coverage_and_grounding() -> None:
    payload = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
    documents = TypeAdapter(tuple[CleanDocument, ...]).validate_python(payload["documents"])
    document = documents[2]
    target = next(node for node in document.nodes if node.node_type.value == "ARTICLE")
    context = SuspicionAuditContext(
        target_node_id=target.node_id,
        nodes=tuple(
            node
            for node in document.nodes
            if node.node_id == target.node_id or node.parent_node_id == target.node_id
        )[:5],
    )
    finding = SuspicionFinding(
        finding_id="finding:" + "b" * 24,
        subject_node_id=target.node_id,
        category=FindingCategory.MISSING_OR_TRUNCATED_CONTENT,
        severity=FindingSeverity.HIGH,
        confidence=0.91,
        reason="Nghi node Điều chỉ có tiêu đề.",
        evidence=(FindingEvidence(node_id=target.node_id, quote=target.source_text[:10]),),
        review_status=FindingReviewStatus.UNREVIEWED,
    )
    packet = ReviewPacket(
        target_node_id=target.node_id,
        context=context,
        findings=(finding,),
    )

    def handler(request: httpx.Request) -> httpx.Response:
        request_payload = json.loads(request.content)
        assert request_payload["enable_thinking"] is False
        assert "không phải phê duyệt của con người" in request_payload["messages"][0][
            "content"
        ]
        assert "NO_CORRECTION_SUGGESTED" in request_payload["messages"][0]["content"]
        assert "SUGGEST_REJECT" in request_payload["messages"][0]["content"]
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "content": json.dumps(
                                {
                                    "subjectNodeId": target.node_id,
                                    "nodeDecision": "NO_CORRECTION_SUGGESTED",
                                    "confidence": 0.94,
                                    "reason": (
                                        "Điều có các Khoản con nên local text chỉ có "
                                        "tiêu đề là hợp lệ."
                                    ),
                                    "findingSuggestions": [
                                        {
                                            "findingId": finding.finding_id,
                                            "suggestedDecision": "SUGGEST_REJECT",
                                            "confidence": 0.96,
                                            "reason": "Nội dung nằm trong các node Khoản con.",
                                            "evidence": [
                                                {
                                                    "nodeId": target.node_id,
                                                    "quote": target.source_text[:10],
                                                }
                                            ],
                                        }
                                    ],
                                },
                                ensure_ascii=False,
                            )
                        },
                        "finish_reason": "stop",
                    }
                ]
            },
        )

    settings = QwenAuditSettings.from_mapping(
        {
            "DASHSCOPE_API_KEY": "secret",
            "QWEN_AUDIT_BASE_URL": "https://example.com/compatible-mode/v1",
            "QWEN_AUDIT_MODEL": "qwen-review-model",
        }
    )
    adjudicator = QwenReviewAdjudicator(
        settings,
        httpx.Client(transport=httpx.MockTransport(handler)),
    )

    suggestion = adjudicator.adjudicate(packet)

    assert suggestion.node_id == target.node_id
    assert suggestion.finding_suggestions[0].suggested_decision is (
        SuggestedFindingDecision.SUGGEST_REJECT
    )
    assert suggestion.context_node_ids == tuple(node.node_id for node in context.nodes)
    adjudicator.close()


def test_offline_adjudicator_rejects_local_text_false_positive_conservatively() -> None:
    payload = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
    documents = TypeAdapter(tuple[CleanDocument, ...]).validate_python(payload["documents"])
    document = documents[2]
    target = next(node for node in document.nodes if node.node_type.value == "ARTICLE")
    children = tuple(node for node in document.nodes if node.parent_node_id == target.node_id)
    context = SuspicionAuditContext(
        target_node_id=target.node_id,
        nodes=(target, *children[:4]),
    )
    finding = SuspicionFinding(
        finding_id="finding:" + "c" * 24,
        subject_node_id=target.node_id,
        category=FindingCategory.MISSING_OR_TRUNCATED_CONTENT,
        severity=FindingSeverity.HIGH,
        confidence=0.9,
        reason="Node Điều chỉ có tiêu đề dù có các Khoản con.",
        evidence=(FindingEvidence(node_id=target.node_id, quote=target.source_text[:10]),),
        review_status=FindingReviewStatus.UNREVIEWED,
    )

    suggestion = ConservativeOfflineAdjudicator().adjudicate(
        ReviewPacket(
            target_node_id=target.node_id,
            context=context,
            findings=(finding,),
        )
    )

    assert suggestion.node_decision is SuggestedNodeDecision.NO_CORRECTION_SUGGESTED
    assert suggestion.finding_suggestions[0].suggested_decision is (
        SuggestedFindingDecision.SUGGEST_REJECT
    )
    assert "nội dung cục bộ" in suggestion.reason


def test_review_assistance_rejects_incomplete_human_review_coverage(tmp_path: Path) -> None:
    candidate_path = _candidate_path(tmp_path)
    manifest_path = tmp_path / "audit-manifest.json"
    audit_path = tmp_path / "audit-report.json"
    review_path = tmp_path / "human-review.json"
    build_tree_audit_manifest(
        candidate_path=candidate_path,
        manifest_path=manifest_path,
        sample_per_stratum=1,
    )
    run_tree_audit(
        candidate_path=candidate_path,
        manifest_path=manifest_path,
        report_path=audit_path,
        auditor=FindingAuditor(),
    )
    review = prepare_human_review(
        candidate_path=candidate_path,
        audit_path=audit_path,
        review_path=review_path,
    )
    forged = review.model_copy(update={"node_reviews": review.node_reviews[:-1]})
    _write_json(review_path, forged.model_dump(mode="json", by_alias=True))

    with pytest.raises(ValueError, match="coverage"):
        run_review_suggestions(
            candidate_path=candidate_path,
            audit_path=audit_path,
            human_review_path=review_path,
            output_path=tmp_path / "suggestions.json",
            adjudicator=FakeAdjudicator(),
        )


def test_resume_revalidates_existing_suggestion_finding_coverage(tmp_path: Path) -> None:
    candidate_path = _candidate_path(tmp_path)
    manifest_path = tmp_path / "audit-manifest.json"
    audit_path = tmp_path / "audit-report.json"
    review_path = tmp_path / "human-review.json"
    suggestions_path = tmp_path / "suggestions.json"
    build_tree_audit_manifest(
        candidate_path=candidate_path,
        manifest_path=manifest_path,
        sample_per_stratum=1,
    )
    run_tree_audit(
        candidate_path=candidate_path,
        manifest_path=manifest_path,
        report_path=audit_path,
        auditor=FindingAuditor(),
    )
    prepare_human_review(
        candidate_path=candidate_path,
        audit_path=audit_path,
        review_path=review_path,
    )
    run_review_suggestions(
        candidate_path=candidate_path,
        audit_path=audit_path,
        human_review_path=review_path,
        output_path=suggestions_path,
        adjudicator=FakeAdjudicator(),
    )
    payload = json.loads(suggestions_path.read_text(encoding="utf-8"))
    suggestion = next(item for item in payload["nodeSuggestions"] if item["findingSuggestions"])
    suggestion["findingSuggestions"] = []
    _write_json(suggestions_path, payload)

    with pytest.raises(ReviewSuggestionResponseError, match="every finding"):
        run_review_suggestions(
            candidate_path=candidate_path,
            audit_path=audit_path,
            human_review_path=review_path,
            output_path=suggestions_path,
            adjudicator=FakeAdjudicator(),
        )
