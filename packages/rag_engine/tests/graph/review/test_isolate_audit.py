import hashlib
import json
import threading
from collections.abc import Sequence
from pathlib import Path

import pytest
from edu_law_rag.graph.models import (
    EntityGraph,
    EntityParticipationStatus,
    EntityType,
    GraphEntity,
    GraphRelation,
    RelationType,
    ReviewStatus,
    SupportingEvidence,
    load_entity_graph,
    write_entity_graph,
)
from edu_law_rag.graph.publication.builder import (
    CandidateDecision,
    CandidateKind,
    DecisionStatus,
    EntityTreeMapping,
    GraphReviewManifest,
    RelationTreeMapping,
    TreeMappingArtifact,
)
from edu_law_rag.graph.publication.gradient_isolate_review import (
    IsolateRelationReviewSourceManifest,
    build_isolate_relation_candidates,
    build_isolate_relation_review_overrides,
)
from edu_law_rag.graph.publication.isolate_repair import apply_isolate_audit_repairs
from edu_law_rag.graph.relations.candidates import (
    ConsolidatedRelationCandidate,
    RelationCandidateSet,
)
from edu_law_rag.graph.review.candidate_review import GRAPH_REVIEW_PROMPT_VERSION_V2
from edu_law_rag.graph.review.isolate_audit import (
    IsolateAuditAssistant,
    IsolateAuditDecision,
    IsolateAuditDisposition,
    IsolateAuditOverrideSet,
    IsolateAuditProposalSet,
    IsolateEntityRole,
    IsolateScope,
    finalize_isolate_audit,
    prepare_isolate_audit_manifest,
    run_isolate_audit_review,
)
from edu_law_rag.providers.chat import ChatMessage, ProviderResponseCode, ProviderResponseError


class FakeJsonProvider:
    model = "DeepSeek-V4-Flash"

    def __init__(self, payloads: Sequence[dict[str, object]]) -> None:
        self._payloads = iter(payloads)
        self.messages: list[tuple[ChatMessage, ...]] = []

    def complete_json(self, messages: Sequence[ChatMessage]) -> str:
        self.messages.append(tuple(messages))
        return json.dumps(next(self._payloads), ensure_ascii=False)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _entity(
    entity_id: str,
    entity_type: EntityType,
    *,
    participation: EntityParticipationStatus,
) -> GraphEntity:
    return GraphEntity(
        entity_id=entity_id,
        entity_type=entity_type,
        canonical_name=entity_id.rsplit(":", 1)[-1],
        evidence=(SupportingEvidence(node_id="node:fixture", quote="Nội dung"),),
        confidence=1,
        review_status=ReviewStatus.APPROVED,
        participation_status=participation,
        model_name="fixture-model",
        prompt_version="fixture-v1",
    )


def _write_fixture(
    repository_root: Path, *, schema_version: str = "4.0"
) -> tuple[Path, Path, Path]:
    tree_path = repository_root / "output/archives/legacy-processed/clean-tree.json"
    tree_path.parent.mkdir(parents=True, exist_ok=True)
    tree_path.write_text(
        json.dumps(
            {
                "schemaVersion": "1.0",
                "status": "PUBLISHED_CLEAN",
                "documents": [
                    {
                        "documentId": "fixture_document",
                        "nodes": [
                            {
                                "schemaVersion": "1.0",
                                "nodeId": "node:fixture",
                                "documentId": "fixture_document",
                                "nodeType": "ARTICLE",
                                "documentPartType": "ATTACHED_REGULATION",
                                "label": "Điều 1",
                                "order": 1,
                                "parentNodeId": None,
                                "hierarchyPath": ["Quy chế", "Điều 1"],
                                "sourceText": "Nội dung nguồn trong Điều 1.",
                                "normalizedText": "Nội dung quy định trong Điều 1.",
                                "reviewStatus": "REVIEWED",
                                "provenance": {"canonicalPageStart": 1},
                            }
                        ],
                    }
                ],
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    document = _entity(
        "entity:document:1",
        EntityType.DOCUMENT,
        participation=EntityParticipationStatus.RETRIEVAL_ONLY,
    )
    provision = _entity(
        "entity:provision:1",
        EntityType.PROVISION,
        participation=EntityParticipationStatus.SEMANTIC_CONNECTED,
    )
    concept = _entity(
        "entity:concept:1",
        EntityType.LEGAL_CONCEPT,
        participation=EntityParticipationStatus.RETRIEVAL_ONLY,
    )
    cohort = _entity(
        "entity:cohort:1",
        EntityType.COHORT_PERIOD,
        participation=EntityParticipationStatus.SEMANTIC_CONNECTED,
    )
    graph = EntityGraph(
        schema_version=schema_version,
        clean_tree_sha256=_sha256(tree_path),
        entities=(document, provision, concept, cohort),
        relations=(
            GraphRelation(
                relation_id="relation:mapped:1",
                relation_type=RelationType.MAPPED_TO,
                source_entity_id=provision.entity_id,
                target_entity_id=document.entity_id,
                evidence=provision.evidence,
                confidence=1,
                review_status=ReviewStatus.APPROVED,
                model_name="fixture-model",
                prompt_version="fixture-v1",
            ),
            GraphRelation(
                relation_id="relation:applies:1",
                relation_type=RelationType.APPLIES_TO,
                source_entity_id=provision.entity_id,
                target_entity_id=cohort.entity_id,
                evidence=provision.evidence,
                confidence=1,
                review_status=ReviewStatus.APPROVED,
                model_name="fixture-model",
                prompt_version="fixture-v1",
            ),
        ),
    )
    graph_path = repository_root / "output/archives/legacy-processed/clean-graph-v4.json"
    write_entity_graph(graph_path, graph)
    mapping = TreeMappingArtifact(
        schema_version=schema_version,
        clean_tree_sha256=graph.clean_tree_sha256,
        entity_mapping_count=len(graph.entities),
        relation_mapping_count=len(graph.relations),
        entity_mappings=tuple(
            EntityTreeMapping(
                entity_id=entity.entity_id,
                supporting_node_ids=("node:fixture",),
            )
            for entity in graph.entities
        ),
        relation_mappings=tuple(
            RelationTreeMapping(
                relation_id=relation.relation_id,
                supporting_node_ids=("node:fixture",),
            )
            for relation in graph.relations
        ),
    )
    mapping_path = repository_root / "output/archives/legacy-processed/entity-tree-mapping-v4.json"
    mapping_path.write_text(
        mapping.model_dump_json(indent=2, by_alias=True) + "\n", encoding="utf-8"
    )
    return tree_path, graph_path, mapping_path


def test_manifest_uses_union_of_full_and_semantic_isolates_once(tmp_path: Path) -> None:
    tree_path, graph_path, mapping_path = _write_fixture(tmp_path)
    output_path = tmp_path / "data/reports/isolate-audit-cases-v4.json"

    manifest = prepare_isolate_audit_manifest(
        clean_tree_path=tree_path,
        graph_path=graph_path,
        mapping_path=mapping_path,
        output_path=output_path,
        repository_root=tmp_path,
    )

    assert manifest.graph_sha256 == _sha256(graph_path)
    assert manifest.mapping_sha256 == _sha256(mapping_path)
    assert manifest.full_isolate_count == 1
    assert manifest.semantic_isolate_count == 2
    assert manifest.case_count == 2
    by_entity = {case.entity.entity_id: case for case in manifest.cases}
    assert by_entity["entity:concept:1"].scopes == (
        IsolateScope.FULL,
        IsolateScope.SEMANTIC,
    )
    assert by_entity["entity:document:1"].scopes == (IsolateScope.SEMANTIC,)
    assert by_entity["entity:document:1"].structural_relation_ids == ("relation:mapped:1",)
    assert by_entity["entity:concept:1"].source_nodes[0].normalized_text == (
        "Nội dung quy định trong Điều 1."
    )
    concept_candidates = {
        candidate.entity_id: candidate
        for candidate in by_entity["entity:concept:1"].candidate_entities
    }
    assert concept_candidates["entity:provision:1"].allowed_relation_types == (
        RelationType.DEFINED_IN,
        RelationType.REGULATES,
    )


def test_isolate_manifest_accepts_matching_v5_graph_and_mapping(tmp_path: Path) -> None:
    tree_path, graph_path, mapping_path = _write_fixture(
        tmp_path, schema_version="5.0"
    )

    manifest = prepare_isolate_audit_manifest(
        clean_tree_path=tree_path,
        graph_path=graph_path,
        mapping_path=mapping_path,
        output_path=tmp_path / "data/reports/isolate-audit-cases-v5.json",
        repository_root=tmp_path,
    )

    assert manifest.case_count == 2
    assert manifest.schema_version == "5.0"


def test_final_audit_requires_exact_case_coverage_and_selects_only_repairable(
    tmp_path: Path,
) -> None:
    tree_path, graph_path, mapping_path = _write_fixture(tmp_path)
    manifest_path = tmp_path / "data/reports/isolate-audit-cases-v4.json"
    manifest = prepare_isolate_audit_manifest(
        clean_tree_path=tree_path,
        graph_path=graph_path,
        mapping_path=mapping_path,
        output_path=manifest_path,
        repository_root=tmp_path,
    )
    decisions = tuple(
        IsolateAuditDecision(
            case_id=case.case_id,
            disposition=(
                IsolateAuditDisposition.MISSED_RELATION
                if case.entity.entity_id == "entity:concept:1"
                else IsolateAuditDisposition.JUSTIFIED_RETRIEVAL_ONLY
            ),
            suggested_relation_type=(
                RelationType.DEFINED_IN if case.entity.entity_id == "entity:concept:1" else None
            ),
            candidate_endpoint_entity_id=(
                "entity:provision:1" if case.entity.entity_id == "entity:concept:1" else None
            ),
            reason="Bằng chứng fixture đủ để khóa disposition cho entity này.",
            confidence=0.99,
        )
        for case in manifest.cases
    )
    proposal = IsolateAuditProposalSet(
        graph_sha256=manifest.graph_sha256,
        manifest_sha256=_sha256(manifest_path),
        model_name="DeepSeek-V4-Flash",
        decision_count=len(decisions),
        decisions=decisions,
    )
    proposal_path = tmp_path / "data/graph_extraction/isolate-proposals-v4.json"
    proposal_path.parent.mkdir(parents=True, exist_ok=True)
    proposal_path.write_text(
        proposal.model_dump_json(indent=2, by_alias=True) + "\n", encoding="utf-8"
    )
    final_path = tmp_path / "data/reports/isolate-audit-final-v4.json"

    final = finalize_isolate_audit(
        manifest_path=manifest_path,
        proposal_path=proposal_path,
        output_path=final_path,
        reviewer="codex-human-review-proxy",
        confirmed=True,
        repository_root=tmp_path,
    )

    assert final.unclassified_isolate_count == 0
    assert final.repair_entity_ids == ("entity:concept:1",)
    assert final.disposition_counts == {
        "JUSTIFIED_RETRIEVAL_ONLY": 1,
        "MISSED_RELATION": 1,
    }

    incomplete = proposal.model_copy(update={"decision_count": 1, "decisions": decisions[:1]})
    proposal_path.write_text(
        incomplete.model_dump_json(indent=2, by_alias=True) + "\n", encoding="utf-8"
    )
    with pytest.raises(ValueError, match="exact isolate coverage"):
        finalize_isolate_audit(
            manifest_path=manifest_path,
            proposal_path=proposal_path,
            output_path=final_path,
            reviewer="codex-human-review-proxy",
            confirmed=True,
            repository_root=tmp_path,
        )


def test_final_audit_applies_hash_bound_reviewer_overrides(tmp_path: Path) -> None:
    tree_path, graph_path, mapping_path = _write_fixture(tmp_path)
    manifest_path = tmp_path / "data/reports/isolate-audit-cases-v4.json"
    manifest = prepare_isolate_audit_manifest(
        clean_tree_path=tree_path,
        graph_path=graph_path,
        mapping_path=mapping_path,
        output_path=manifest_path,
        repository_root=tmp_path,
    )
    decisions = tuple(
        IsolateAuditDecision(
            case_id=case.case_id,
            disposition=IsolateAuditDisposition.JUSTIFIED_RETRIEVAL_ONLY,
            reason="Đề xuất ban đầu giữ entity để retrieval trực tiếp từ Tree.",
            confidence=0.8,
        )
        for case in manifest.cases
    )
    proposal = IsolateAuditProposalSet(
        graph_sha256=manifest.graph_sha256,
        manifest_sha256=_sha256(manifest_path),
        model_name="DeepSeek-V4-Flash",
        decision_count=len(decisions),
        decisions=decisions,
    )
    proposal_path = tmp_path / "data/graph_extraction/isolate-proposals-v4.json"
    proposal_path.parent.mkdir(parents=True, exist_ok=True)
    proposal_path.write_text(
        proposal.model_dump_json(indent=2, by_alias=True) + "\n", encoding="utf-8"
    )
    concept_case = next(
        case for case in manifest.cases if case.entity.entity_id == "entity:concept:1"
    )
    override_set = IsolateAuditOverrideSet(
        proposal_sha256=_sha256(proposal_path),
        reviewer="codex-human-review-proxy",
        overrides=(
            IsolateAuditDecision(
                case_id=concept_case.case_id,
                disposition=IsolateAuditDisposition.MISSED_RELATION,
                suggested_relation_type=RelationType.DEFINED_IN,
                candidate_endpoint_entity_id="entity:provision:1",
                reason="Reviewer đối chiếu evidence và xác nhận quan hệ định nghĩa.",
                confidence=1,
            ),
        ),
    )
    override_path = tmp_path / "data/graph_extraction/isolate-overrides-v4.json"
    override_path.write_text(
        override_set.model_dump_json(indent=2, by_alias=True) + "\n",
        encoding="utf-8",
    )

    final = finalize_isolate_audit(
        manifest_path=manifest_path,
        proposal_path=proposal_path,
        override_set_path=override_path,
        output_path=tmp_path / "data/reports/isolate-audit-final-v4.json",
        reviewer="codex-human-review-proxy",
        confirmed=True,
        repository_root=tmp_path,
    )

    assert final.review_overrides_sha256 == _sha256(override_path)
    assert final.repair_entity_ids == ("entity:concept:1",)


def test_final_audit_rejects_missed_relation_without_eligible_endpoint(
    tmp_path: Path,
) -> None:
    tree_path, graph_path, mapping_path = _write_fixture(tmp_path)
    manifest_path = tmp_path / "data/reports/isolate-audit-cases-v4.json"
    manifest = prepare_isolate_audit_manifest(
        clean_tree_path=tree_path,
        graph_path=graph_path,
        mapping_path=mapping_path,
        output_path=manifest_path,
        repository_root=tmp_path,
    )
    decisions = tuple(
        IsolateAuditDecision(
            case_id=case.case_id,
            disposition=IsolateAuditDisposition.MISSED_RELATION,
            suggested_relation_type=RelationType.DEFINED_IN,
            candidate_endpoint_entity_id="entity:unknown",
            reason="Cố tình dùng endpoint không thuộc catalog của isolate audit.",
            confidence=0.9,
        )
        for case in manifest.cases
    )
    proposal = IsolateAuditProposalSet(
        graph_sha256=manifest.graph_sha256,
        manifest_sha256=_sha256(manifest_path),
        model_name="DeepSeek-V4-Flash",
        decision_count=len(decisions),
        decisions=decisions,
    )
    proposal_path = tmp_path / "data/graph_extraction/isolate-proposals-v4.json"
    proposal_path.parent.mkdir(parents=True, exist_ok=True)
    proposal_path.write_text(
        proposal.model_dump_json(indent=2, by_alias=True) + "\n", encoding="utf-8"
    )

    with pytest.raises(ValueError, match="eligible endpoint"):
        finalize_isolate_audit(
            manifest_path=manifest_path,
            proposal_path=proposal_path,
            output_path=tmp_path / "data/reports/isolate-audit-final-v4.json",
            reviewer="codex-human-review-proxy",
            confirmed=True,
            repository_root=tmp_path,
        )


def test_final_audit_requires_explicit_confirmation(tmp_path: Path) -> None:
    tree_path, graph_path, mapping_path = _write_fixture(tmp_path)
    manifest_path = tmp_path / "data/reports/isolate-audit-cases-v4.json"
    prepare_isolate_audit_manifest(
        clean_tree_path=tree_path,
        graph_path=graph_path,
        mapping_path=mapping_path,
        output_path=manifest_path,
        repository_root=tmp_path,
    )
    proposal_path = tmp_path / "data/graph_extraction/isolate-proposals-v4.json"
    proposal_path.parent.mkdir(parents=True, exist_ok=True)
    proposal_path.write_text(json.dumps({}), encoding="utf-8")

    with pytest.raises(ValueError, match="confirmation"):
        finalize_isolate_audit(
            manifest_path=manifest_path,
            proposal_path=proposal_path,
            output_path=tmp_path / "data/reports/isolate-audit-final-v4.json",
            reviewer="codex-human-review-proxy",
            confirmed=False,
            repository_root=tmp_path,
        )


def test_isolate_review_assistant_and_runner_require_exact_grounded_decisions(
    tmp_path: Path,
) -> None:
    tree_path, graph_path, mapping_path = _write_fixture(tmp_path)
    manifest_path = tmp_path / "data/reports/isolate-audit-cases-v4.json"
    manifest = prepare_isolate_audit_manifest(
        clean_tree_path=tree_path,
        graph_path=graph_path,
        mapping_path=mapping_path,
        output_path=manifest_path,
        repository_root=tmp_path,
    )
    payloads: list[dict[str, object]] = []
    for case in manifest.cases:
        if case.entity.entity_id == "entity:concept:1":
            decision: dict[str, object] = {
                "caseId": case.case_id,
                "disposition": "MISSED_RELATION",
                "suggestedRelationType": "DEFINED_IN",
                "candidateEndpointEntityId": "entity:provision:1",
                "reason": "Khái niệm có endpoint Điều khoản phù hợp ngay trong cùng node.",
                "confidence": 0.98,
            }
        else:
            decision = {
                "caseId": case.case_id,
                "disposition": "JUSTIFIED_RETRIEVAL_ONLY",
                "suggestedRelationType": None,
                "candidateEndpointEntityId": None,
                "reason": "Document chỉ cần ánh xạ trực tiếp tới Tree trong fixture này.",
                "confidence": 0.96,
            }
        payloads.append({"decisions": [decision]})
    provider = FakeJsonProvider(payloads)
    output_path = tmp_path / "data/graph_extraction/isolate-proposals-v4.json"

    proposal = run_isolate_audit_review(
        manifest_path=manifest_path,
        output_path=output_path,
        assistant=IsolateAuditAssistant(provider),
        repository_root=tmp_path,
        batch_size=1,
    )

    assert proposal.decision_count == manifest.case_count
    assert output_path.is_file()
    assert len(provider.messages) == manifest.case_count
    assert "không ép tổng isolate về 0" in provider.messages[0][0].content.casefold()


def test_isolate_review_assistant_rejects_unknown_candidate_endpoint(
    tmp_path: Path,
) -> None:
    tree_path, graph_path, mapping_path = _write_fixture(tmp_path)
    manifest_path = tmp_path / "data/reports/isolate-audit-cases-v4.json"
    manifest = prepare_isolate_audit_manifest(
        clean_tree_path=tree_path,
        graph_path=graph_path,
        mapping_path=mapping_path,
        output_path=manifest_path,
        repository_root=tmp_path,
    )
    concept_case = next(
        case for case in manifest.cases if case.entity.entity_id == "entity:concept:1"
    )
    provider = FakeJsonProvider(
        [
            {
                "decisions": [
                    {
                        "caseId": concept_case.case_id,
                        "disposition": "MISSED_RELATION",
                        "suggestedRelationType": "DEFINED_IN",
                        "candidateEndpointEntityId": "entity:unknown",
                        "reason": "Endpoint này không có trong candidate catalog của case.",
                        "confidence": 0.8,
                    }
                ]
            }
        ]
    )

    with pytest.raises(ValueError, match="eligible endpoint"):
        IsolateAuditAssistant(provider).review_cases(
            manifest.model_copy(
                update={
                    "full_isolate_count": 1,
                    "semantic_isolate_count": 1,
                    "case_count": 1,
                    "cases": (concept_case,),
                }
            ),
            manifest_sha256=_sha256(manifest_path),
        )


def test_isolate_review_runner_splits_invalid_batch_and_checkpoints_valid_cases(
    tmp_path: Path,
) -> None:
    tree_path, graph_path, mapping_path = _write_fixture(tmp_path)
    manifest_path = tmp_path / "data/reports/isolate-audit-cases-v4.json"
    manifest = prepare_isolate_audit_manifest(
        clean_tree_path=tree_path,
        graph_path=graph_path,
        mapping_path=mapping_path,
        output_path=manifest_path,
        repository_root=tmp_path,
    )
    valid_payloads = [
        {
            "decisions": [
                {
                    "caseId": case.case_id,
                    "disposition": "JUSTIFIED_RETRIEVAL_ONLY",
                    "suggestedRelationType": None,
                    "candidateEndpointEntityId": None,
                    "reason": "Fixture case remains retrievable through its exact Tree mapping.",
                    "confidence": 0.96,
                }
            ]
        }
        for case in manifest.cases
    ]
    provider = FakeJsonProvider(
        [
            {"decisions": []},
            *valid_payloads,
        ]
    )
    output_path = tmp_path / "data/graph_extraction/isolate-proposals-v4.json"

    proposal = run_isolate_audit_review(
        manifest_path=manifest_path,
        output_path=output_path,
        assistant=IsolateAuditAssistant(provider),
        repository_root=tmp_path,
        batch_size=2,
    )

    assert proposal.decision_count == manifest.case_count
    assert len(provider.messages) == 3
    checkpoint = IsolateAuditProposalSet.model_validate_json(
        output_path.read_text(encoding="utf-8")
    )
    assert checkpoint.decision_count == manifest.case_count


def test_isolate_review_runner_splits_truncated_provider_response(
    tmp_path: Path,
) -> None:
    tree_path, graph_path, mapping_path = _write_fixture(tmp_path)
    manifest_path = tmp_path / "data/reports/isolate-audit-cases-v4.json"
    manifest = prepare_isolate_audit_manifest(
        clean_tree_path=tree_path,
        graph_path=graph_path,
        mapping_path=mapping_path,
        output_path=manifest_path,
        repository_root=tmp_path,
    )
    valid_payloads = [
        {
            "decisions": [
                {
                    "caseId": case.case_id,
                    "disposition": "JUSTIFIED_RETRIEVAL_ONLY",
                    "suggestedRelationType": None,
                    "candidateEndpointEntityId": None,
                    "reason": "Fixture case remains retrievable through its exact Tree mapping.",
                    "confidence": 0.96,
                }
            ]
        }
        for case in manifest.cases
    ]

    class TruncatedOnceProvider(FakeJsonProvider):
        def complete_json(self, messages: Sequence[ChatMessage]) -> str:
            if not self.messages:
                self.messages.append(tuple(messages))
                raise ProviderResponseError(
                    "fixture truncated response", code=ProviderResponseCode.TRUNCATED
                )
            return super().complete_json(messages)

    provider = TruncatedOnceProvider(valid_payloads)
    output_path = tmp_path / "data/graph_extraction/isolate-proposals-v4.json"
    proposal = run_isolate_audit_review(
        manifest_path=manifest_path,
        output_path=output_path,
        assistant=IsolateAuditAssistant(provider),
        repository_root=tmp_path,
        batch_size=2,
    )
    assert proposal.decision_count == manifest.case_count
    assert len(provider.messages) == 3


def test_isolate_review_runner_checkpoints_concurrent_batches(
    tmp_path: Path,
) -> None:
    tree_path, graph_path, mapping_path = _write_fixture(tmp_path)
    manifest_path = tmp_path / "data/reports/isolate-audit-cases-v4.json"
    manifest = prepare_isolate_audit_manifest(
        clean_tree_path=tree_path,
        graph_path=graph_path,
        mapping_path=mapping_path,
        output_path=manifest_path,
        repository_root=tmp_path,
    )
    assert manifest.case_count == 2
    rendezvous = threading.Barrier(2)

    class ConcurrentProvider:
        model = "DeepSeek-V4-Flash"

        def complete_json(self, messages: Sequence[ChatMessage]) -> str:
            rendezvous.wait(timeout=3)
            payload = json.loads(messages[1].content)
            return json.dumps(
                {
                    "decisions": [
                        {
                            "caseId": case["caseId"],
                            "disposition": "JUSTIFIED_RETRIEVAL_ONLY",
                            "suggestedRelationType": None,
                            "candidateEndpointEntityId": None,
                            "reason": "Fixture case remains retrievable through Tree mapping.",
                            "confidence": 0.96,
                        }
                        for case in payload["cases"]
                    ]
                }
            )

    output_path = tmp_path / "data/graph_extraction/isolate-proposals-v4.json"
    proposal = run_isolate_audit_review(
        manifest_path=manifest_path,
        output_path=output_path,
        assistant=IsolateAuditAssistant(ConcurrentProvider()),
        repository_root=tmp_path,
        batch_size=1,
        max_concurrency=2,
    )
    assert proposal.decision_count == manifest.case_count
    checkpoint = IsolateAuditProposalSet.model_validate_json(output_path.read_bytes())
    assert checkpoint.decisions == proposal.decisions


def test_isolate_repair_candidates_require_reviewable_relation_endpoints(
    tmp_path: Path,
) -> None:
    tree_path, graph_path, mapping_path = _write_fixture(tmp_path)
    manifest_path = tmp_path / "data/reports/isolate-audit-cases-v4.json"
    manifest = prepare_isolate_audit_manifest(
        clean_tree_path=tree_path,
        graph_path=graph_path,
        mapping_path=mapping_path,
        output_path=manifest_path,
        repository_root=tmp_path,
    )
    decisions = tuple(
        IsolateAuditDecision(
            case_id=case.case_id,
            disposition=(
                IsolateAuditDisposition.MISSED_RELATION
                if case.entity.entity_id == "entity:concept:1"
                else IsolateAuditDisposition.JUSTIFIED_RETRIEVAL_ONLY
            ),
            suggested_relation_type=(
                RelationType.DEFINED_IN
                if case.entity.entity_id == "entity:concept:1"
                else None
            ),
            candidate_endpoint_entity_id=(
                "entity:provision:1"
                if case.entity.entity_id == "entity:concept:1"
                else None
            ),
            reason="Fixture candidate has a direct definition in the article.",
            confidence=0.95,
        )
        for case in manifest.cases
    )
    proposal = IsolateAuditProposalSet(
        schema_version=manifest.schema_version,
        graph_sha256=manifest.graph_sha256,
        manifest_sha256=_sha256(manifest_path),
        model_name="DeepSeek-V4-Flash",
        decision_count=len(decisions),
        decisions=decisions,
    )
    candidates, skipped = build_isolate_relation_candidates(
        graph=load_entity_graph(graph_path),
        audit=manifest,
        proposal=proposal,
        canonical_entities_sha256="a" * 64,
        proposal_sha256="b" * 64,
    )
    assert skipped == ()
    assert candidates.candidate_count == 1
    relation = candidates.candidates[0].relation
    assert relation.relation_type is RelationType.DEFINED_IN
    assert relation.source_entity_id == "entity:concept:1"
    assert relation.target_entity_id == "entity:provision:1"
    assert relation.review_status is ReviewStatus.UNREVIEWED


@pytest.mark.parametrize("schema_version", ["4.0", "5.0"])
def test_apply_isolate_repairs_updates_graph_mapping_and_participation(
    tmp_path: Path, schema_version: str,
) -> None:
    tree_path, graph_path, mapping_path = _write_fixture(
        tmp_path, schema_version=schema_version
    )
    manifest_path = tmp_path / "data/reports/isolate-audit-cases-v4.json"
    manifest = prepare_isolate_audit_manifest(
        clean_tree_path=tree_path,
        graph_path=graph_path,
        mapping_path=mapping_path,
        output_path=manifest_path,
        repository_root=tmp_path,
    )
    decisions = tuple(
        IsolateAuditDecision(
            case_id=case.case_id,
            disposition=(
                IsolateAuditDisposition.MISSED_RELATION
                if case.entity.entity_id == "entity:concept:1"
                else IsolateAuditDisposition.JUSTIFIED_RETRIEVAL_ONLY
            ),
            suggested_relation_type=(
                RelationType.DEFINED_IN if case.entity.entity_id == "entity:concept:1" else None
            ),
            candidate_endpoint_entity_id=(
                "entity:provision:1" if case.entity.entity_id == "entity:concept:1" else None
            ),
            reason="Reviewer đã đối chiếu bằng chứng trực tiếp trong fixture.",
            confidence=1,
        )
        for case in manifest.cases
    )
    proposal = IsolateAuditProposalSet(
        graph_sha256=manifest.graph_sha256,
        manifest_sha256=_sha256(manifest_path),
        model_name="DeepSeek-V4-Flash",
        decision_count=len(decisions),
        decisions=decisions,
    )
    proposal_path = tmp_path / "data/graph_extraction/isolate-proposals-v4.json"
    proposal_path.parent.mkdir(parents=True, exist_ok=True)
    proposal_path.write_text(
        proposal.model_dump_json(indent=2, by_alias=True) + "\n", encoding="utf-8"
    )
    final_path = tmp_path / "data/reports/isolate-audit-final-v4.json"
    final = finalize_isolate_audit(
        manifest_path=manifest_path,
        proposal_path=proposal_path,
        output_path=final_path,
        reviewer="codex-human-review-proxy",
        confirmed=True,
        repository_root=tmp_path,
    )
    output_graph = tmp_path / "output/archives/legacy-processed/clean-graph-v4-repaired.json"
    output_mapping = (
        tmp_path / "output/archives/legacy-processed/entity-tree-mapping-v4-repaired.json"
    )
    output_manifest = tmp_path / "output/archives/legacy-processed/isolate-repair-v4.manifest.json"

    publication = apply_isolate_audit_repairs(
        graph_path=graph_path,
        mapping_path=mapping_path,
        audit_manifest_path=manifest_path,
        final_audit_path=final_path,
        graph_output_path=output_graph,
        mapping_output_path=output_mapping,
        publication_manifest_path=output_manifest,
        repository_root=tmp_path,
    )

    repaired_graph = EntityGraph.model_validate_json(output_graph.read_text("utf-8"))
    repaired_mapping = TreeMappingArtifact.model_validate_json(output_mapping.read_text("utf-8"))
    repaired = next(
        relation
        for relation in repaired_graph.relations
        if relation.relation_type is RelationType.DEFINED_IN
    )
    concept = next(
        entity for entity in repaired_graph.entities if entity.entity_id == "entity:concept:1"
    )
    assert repaired.source_entity_id == "entity:concept:1"
    assert repaired.target_entity_id == "entity:provision:1"
    assert repaired.review_status is ReviewStatus.APPROVED
    assert concept.participation_status is EntityParticipationStatus.SEMANTIC_CONNECTED
    assert publication.applied_repair_count == 1
    assert publication.schema_version == schema_version
    assert final.schema_version == schema_version
    assert publication.clean_tree_sha256 == repaired_graph.clean_tree_sha256
    assert publication.document_ids == (
        "vnu_qd_3079_2010",
        "vnu_qd_3626_2022",
        "vnu_qd_5115_2014",
    )
    assert publication.entity_count == len(repaired_graph.entities)
    assert publication.relation_count == len(repaired_graph.relations)
    assert repaired_mapping.relation_mapping_count == len(repaired_graph.relations)


def test_same_type_isolate_repair_requires_explicit_direction() -> None:
    decision = IsolateAuditDecision(
        case_id="isolate:entity:provision:1",
        disposition=IsolateAuditDisposition.MISSED_RELATION,
        suggested_relation_type=RelationType.REFERS_TO,
        candidate_endpoint_entity_id="entity:provision:2",
        isolate_entity_role=IsolateEntityRole.SOURCE,
        reason="Reviewer xác nhận Điều khoản isolate dẫn chiếu Điều khoản endpoint.",
        confidence=1,
    )

    assert decision.isolate_entity_role is IsolateEntityRole.SOURCE


def test_relation_review_overrides_are_exactly_bound_and_fail_closed() -> None:
    hashes = {key: key * 64 for key in "abcd"}
    case_ids = tuple(f"isolate:entity:{index}" for index in range(4))
    proposal = IsolateAuditProposalSet(
        graph_sha256=hashes["a"],
        manifest_sha256=hashes["b"],
        model_name="DeepSeek-V4-Flash",
        decision_count=4,
        decisions=tuple(
            IsolateAuditDecision(
                case_id=case_id,
                disposition=(
                    IsolateAuditDisposition.MISSING_ENTITY_ENDPOINT
                    if index == 2
                    else IsolateAuditDisposition.MISSED_RELATION
                ),
                suggested_relation_type=RelationType.DEFINED_IN,
                candidate_endpoint_entity_id=(None if index == 2 else "entity:provision:1"),
                reason="Original isolate proposal has insufficient independent review.",
                confidence=0.8,
            )
            for index, case_id in enumerate(case_ids)
        ),
    )
    candidates = RelationCandidateSet(
        schema_version="2.0",
        clean_tree_sha256=hashes["a"],
        canonical_entity_set_sha256=hashes["b"],
        extraction_report_sha256=hashes["c"],
        model_name="DeepSeek-V4-Flash",
        prompt_version="isolate-audit-v4",
        source_context_count=4,
        raw_candidate_count=3,
        candidate_count=2,
        candidates=tuple(
            ConsolidatedRelationCandidate(
                relation=GraphRelation(
                    relation_id=f"relation:{index}",
                    relation_type=RelationType.DEFINED_IN,
                    source_entity_id=f"entity:concept:{index}",
                    target_entity_id="entity:provision:1",
                    evidence=(SupportingEvidence(node_id="node:fixture", quote="Nội dung"),),
                    confidence=0.8,
                    review_status=ReviewStatus.UNREVIEWED,
                    model_name="DeepSeek-V4-Flash",
                    prompt_version="isolate-audit-v4",
                ),
                source_context_ids=(case_ids[index],),
            )
            for index in range(2)
        ),
    )
    sources = IsolateRelationReviewSourceManifest(
        ownership_closure_manifest_sha256=hashes["a"],
        isolate_audit_manifest_sha256=hashes["b"],
        isolate_proposal_sha256=hashes["c"],
        canonical_entities_sha256=hashes["b"],
        relation_candidates_sha256=hashes["d"],
        proposed_repair_count=3,
        reviewable_relation_count=2,
        skipped_case_ids=(case_ids[3],),
    )
    review = GraphReviewManifest(
        schema_version="2.0",
        clean_tree_sha256=hashes["a"],
        canonical_entity_set_sha256=hashes["b"],
        relation_candidates_sha256=hashes["d"],
        assistant_report_sha256=hashes["a"],
        assistant_model_names=("DeepSeek-V4-Flash",),
        assistant_prompt_version=GRAPH_REVIEW_PROMPT_VERSION_V2,
        review_policy_version="graph-review-v2",
        reviewer="codex-human-review-proxy",
        decisions=tuple(
            CandidateDecision(
                candidate_kind=CandidateKind.RELATION,
                candidate_id=f"relation:{index}",
                decision=(
                    DecisionStatus.APPROVED if index == 0 else DecisionStatus.REJECTED
                ),
                reason_code="SUPPORTED_BY_EVIDENCE" if index == 0 else "WEAK_EVIDENCE",
                reason="Direct support" if index == 0 else "Only a topical mention",
            )
            for index in range(2)
        ),
    )
    overrides = build_isolate_relation_review_overrides(
        proposal=proposal,
        source_manifest=sources,
        candidates=candidates,
        relation_review=review,
        proposal_sha256=hashes["c"],
        reviewer="codex-human-review-proxy",
    )
    assert tuple(item.case_id for item in overrides.overrides) == case_ids[1:]
    assert all(
        item.disposition is IsolateAuditDisposition.JUSTIFIED_RETRIEVAL_ONLY
        for item in overrides.overrides
    )
    with pytest.raises(ValueError, match="sources or reviewer"):
        build_isolate_relation_review_overrides(
            proposal=proposal,
            source_manifest=sources,
            candidates=candidates,
            relation_review=review.model_copy(update={"relation_candidates_sha256": hashes["a"]}),
            proposal_sha256=hashes["c"],
            reviewer="codex-human-review-proxy",
        )
