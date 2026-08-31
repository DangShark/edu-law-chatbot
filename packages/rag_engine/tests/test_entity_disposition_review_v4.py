from __future__ import annotations

import json
from pathlib import Path

import pytest
from edu_law_rag.graph.entities.disposition_review import (
    DispositionCaseEntity,
    DispositionReviewCase,
    DispositionReviewDecision,
    DispositionReviewManifest,
    EntityDispositionReviewAssistant,
    EntityDispositionReviewResponseError,
    ReviewTargetNode,
    run_entity_disposition_review,
)
from edu_law_rag.graph.entities.extraction import (
    EntityDispositionDecision,
    EntityExtractionPass,
)
from edu_law_rag.graph.models import EntityType, SupportingEvidence


class FakeJsonProvider:
    model = "DeepSeek-V4-Flash"

    def __init__(self, payload: dict[str, object]) -> None:
        self.payload = payload
        self.messages: tuple[object, ...] = ()

    def complete_json(self, messages: tuple[object, ...]) -> str:
        self.messages = messages
        return json.dumps(self.payload, ensure_ascii=False)


def _manifest() -> DispositionReviewManifest:
    target_id = "node:vnu_qd_3626_2022:attached_regulation:article_29:clause_2"
    entity = DispositionCaseEntity(
        entity_id="entity:legal_concept:transfer",
        entity_type=EntityType.LEGAL_CONCEPT,
        canonical_name="Chuyển trường",
        aliases=(),
        evidence=(
            SupportingEvidence(
                node_id="node:vnu_qd_3626_2022:attached_regulation:article_29",
                quote="Điều 29. Chuyển trường",
            ),
        ),
        evidence_node_ids=("node:vnu_qd_3626_2022:attached_regulation:article_29",),
    )
    return DispositionReviewManifest(
        clean_tree_sha256="a" * 64,
        candidate_set_sha256="b" * 64,
        disposition_set_sha256="c" * 64,
        semantic_review_sha256="d" * 64,
        entity_source_sha256="e" * 64,
        case_count=1,
        cases=(
            DispositionReviewCase(
                case_id="disposition-review:concept:transfer",
                extraction_pass=EntityExtractionPass.CONCEPT,
                context_id="entity-v4:concept:transfer",
                target=ReviewTargetNode(
                    node_id=target_id,
                    node_type="CLAUSE",
                    document_id="vnu_qd_3626_2022",
                    hierarchy_path=("Điều 29", "Khoản 2"),
                    normalized_text="2. Sinh viên được xem xét chuyển đến học tại ĐHQGHN.",
                ),
                original_decision=EntityDispositionDecision.ENTITY_REVIEW,
                original_entity_ids=(),
                rejected_entity_ids=(),
                original_reason="Cần rà soát khái niệm chuyển trường trong khoản này.",
                eligible_entities=(entity,),
            ),
        ),
    )


def test_disposition_reviewer_accepts_grounded_existing_entity_and_new_evidence() -> None:
    manifest = _manifest()
    target_id = manifest.cases[0].target.node_id
    provider = FakeJsonProvider(
        {
            "decisions": [
                {
                    "caseId": manifest.cases[0].case_id,
                    "decision": "COVERED_BY_ENTITY",
                    "selectedEntityIds": ["entity:legal_concept:transfer"],
                    "evidenceAdditions": [
                        {
                            "entityId": "entity:legal_concept:transfer",
                            "nodeId": target_id,
                            "quote": "Sinh viên được xem xét chuyển đến học tại ĐHQGHN",
                        }
                    ],
                    "reason": "Khoản này trực tiếp quy định việc chuyển đến học tại ĐHQGHN.",
                    "confidence": 0.97,
                }
            ]
        }
    )

    result = EntityDispositionReviewAssistant(provider).review(manifest)

    assert result.decisions[0].decision is DispositionReviewDecision.COVERED_BY_ENTITY
    assert result.decisions[0].evidence_additions[0].node_id == target_id
    assert "không tạo entity mới" in provider.messages[0].content.casefold()


def test_disposition_reviewer_rejects_non_verbatim_evidence() -> None:
    manifest = _manifest()
    provider = FakeJsonProvider(
        {
            "decisions": [
                {
                    "caseId": manifest.cases[0].case_id,
                    "decision": "COVERED_BY_ENTITY",
                    "selectedEntityIds": ["entity:legal_concept:transfer"],
                    "evidenceAdditions": [
                        {
                            "entityId": "entity:legal_concept:transfer",
                            "nodeId": manifest.cases[0].target.node_id,
                            "quote": "nội dung không có trong nguồn",
                        }
                    ],
                    "reason": "Có vẻ phù hợp nhưng trích dẫn không tồn tại trong node.",
                    "confidence": 0.4,
                }
            ]
        }
    )

    with pytest.raises(EntityDispositionReviewResponseError, match="verbatim"):
        EntityDispositionReviewAssistant(provider).review(manifest)


def test_disposition_reviewer_requires_exact_case_coverage() -> None:
    manifest = _manifest()
    provider = FakeJsonProvider({"decisions": []})

    with pytest.raises(EntityDispositionReviewResponseError, match="coverage"):
        EntityDispositionReviewAssistant(provider).review(manifest)


def test_disposition_review_runner_writes_resumable_checkpoint(tmp_path: Path) -> None:
    manifest = _manifest()
    manifest_path = tmp_path / "data/graph_extraction/cases.json"
    output_path = tmp_path / "data/graph_extraction/proposals.json"
    manifest_path.parent.mkdir(parents=True)
    manifest_path.write_text(
        manifest.model_dump_json(indent=2, by_alias=True) + "\n",
        encoding="utf-8",
    )
    provider = FakeJsonProvider(
        {
            "decisions": [
                {
                    "caseId": manifest.cases[0].case_id,
                    "decision": "NO_ENTITY_REQUIRED",
                    "selectedEntityIds": [],
                    "evidenceAdditions": [],
                    "reason": "Node thử nghiệm không cần entity thuộc pass hiện tại.",
                    "confidence": 0.95,
                }
            ]
        }
    )

    result = run_entity_disposition_review(
        manifest_path=manifest_path,
        output_path=output_path,
        assistant=EntityDispositionReviewAssistant(provider),
        repository_root=tmp_path,
        batch_size=1,
    )

    assert result.decision_count == 1
    assert output_path.is_file()
    assert output_path.with_suffix(".json.checkpoint").is_file()
