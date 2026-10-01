from __future__ import annotations

import hashlib
from pathlib import Path

from edu_law_rag.graph.entities.candidates import (
    ClosedEntityDisposition,
    ClosedEntityDispositionSet,
)
from edu_law_rag.graph.entities.canonicalization import CanonicalEntitySet
from edu_law_rag.graph.entities.catalog import build_entity_identity_source_v4
from edu_law_rag.graph.entities.contracts import (
    ConsolidatedEntityCandidate,
    EntityCandidateSet,
)
from edu_law_rag.graph.entities.extraction import (
    EntityDispositionDecision,
    EntityExtractionPass,
)
from edu_law_rag.graph.models import (
    EntityType,
    GraphEntity,
    ReviewStatus,
    SupportingEvidence,
    load_entity_graph,
)
from edu_law_rag.graph.publication.builder import (
    CandidateDecision,
    CandidateKind,
    DecisionStatus,
    GraphReviewManifest,
)


def _entity(
    entity_id: str,
    name: str,
    node_id: str,
    *,
    status: ReviewStatus,
    entity_type: EntityType = EntityType.LEGAL_CONCEPT,
) -> GraphEntity:
    return GraphEntity(
        entity_id=entity_id,
        entity_type=entity_type,
        canonical_name=name,
        evidence=(SupportingEvidence(node_id=node_id, quote=f"Evidence for {name}."),),
        confidence=0.9,
        review_status=status,
        model_name="fixture-model",
        prompt_version="fixture-prompt",
    )


def _write_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(value.model_dump_json(indent=2, by_alias=True) + "\n", encoding="utf-8")  # type: ignore[attr-defined]


def test_identity_source_merges_exact_ids_and_excludes_semantic_rejections(
    tmp_path: Path,
) -> None:
    tree_path = tmp_path / "output/archives/legacy-processed/clean-tree.json"
    tree_path.parent.mkdir(parents=True)
    tree_path.write_text('{"documents":[]}', encoding="utf-8")
    tree_hash = hashlib.sha256(tree_path.read_bytes()).hexdigest()
    shared_id = "entity:legal_concept:shared"
    base_entity = _entity(
        shared_id,
        "Điểm trung bình",
        "node:base",
        status=ReviewStatus.APPROVED,
    )
    retired_base_entity = _entity(
        "entity:legal_concept:retired",
        "Khái niệm cũ không còn coverage",
        "node:retired",
        status=ReviewStatus.APPROVED,
    )
    base_path = tmp_path / "data/graph_extraction/canonical-entities-v2.json"
    _write_json(
        base_path,
        CanonicalEntitySet(
            clean_tree_sha256=tree_hash,
            source_graph_sha256="a" * 64,
            final_review_sha256="b" * 64,
            entities=(retired_base_entity, base_entity),
        ),
    )
    approved = _entity(
        shared_id,
        "Điểm trung bình",
        "node:new",
        status=ReviewStatus.UNREVIEWED,
    )
    rejected = _entity(
        "entity:legal_concept:rejected",
        "Tiêu đề điều",
        "node:rejected",
        status=ReviewStatus.UNREVIEWED,
    )
    candidate_path = tmp_path / "data/graph_extraction/entity-candidates-v4-review.json"
    candidate_set = EntityCandidateSet(
        clean_tree_sha256=tree_hash,
        extraction_report_sha256="c" * 64,
        model_name="fixture-model",
        prompt_version="fixture-prompt",
        source_context_count=2,
        raw_candidate_count=2,
        candidate_count=2,
        candidates=(
            ConsolidatedEntityCandidate(entity=rejected, source_context_ids=("context:rejected",)),
            ConsolidatedEntityCandidate(entity=approved, source_context_ids=("context:shared",)),
        ),
    )
    _write_json(candidate_path, candidate_set)
    disposition_path = tmp_path / "data/graph_extraction/entity-dispositions-v4.json"
    _write_json(
        disposition_path,
        ClosedEntityDispositionSet(
            clean_tree_sha256=tree_hash,
            extraction_report_sha256="c" * 64,
            model_name="fixture-model",
            prompt_version="fixture-prompt",
            source_context_count=1,
            target_count=1,
            disposition_count=1,
            decision_counts={
                "PROPOSED_ENTITY": 0,
                "COVERED_BY_EXISTING_ENTITY": 1,
                "NO_ENTITY_REQUIRED": 0,
                "ENTITY_REVIEW": 0,
            },
            dispositions=(
                ClosedEntityDisposition(
                    extraction_pass=EntityExtractionPass.CONCEPT,
                    context_id="context:shared",
                    target_node_id="node:new",
                    decision=EntityDispositionDecision.COVERED_BY_EXISTING_ENTITY,
                    entity_ids=(shared_id,),
                    reason="Fixture confirms the existing entity remains covered.",
                ),
            ),
        ),
    )
    candidate_hash = hashlib.sha256(candidate_path.read_bytes()).hexdigest()
    review_path = tmp_path / "data/graph_extraction/entity-review-final-v4.json"
    _write_json(
        review_path,
        GraphReviewManifest(
            clean_tree_sha256=tree_hash,
            entity_candidates_sha256=candidate_hash,
            relation_candidates_sha256="d" * 64,
            assistant_report_sha256="e" * 64,
            assistant_model_names=("DeepSeek-V4-Flash",),
            assistant_prompt_version="graph-review-v1-deepseek-json",
            review_policy_version="graph-review-v1",
            reviewer="fixture-reviewer",
            decisions=(
                CandidateDecision(
                    candidate_kind=CandidateKind.ENTITY,
                    candidate_id=rejected.entity_id,
                    decision=DecisionStatus.REJECTED,
                    reason_code="NOT_A_LEGAL_CONCEPT",
                    reason="Fixture rejects a heading-only concept.",
                ),
                CandidateDecision(
                    candidate_kind=CandidateKind.ENTITY,
                    candidate_id=approved.entity_id,
                    decision=DecisionStatus.APPROVED,
                    reason_code="GROUNDED_ENTITY",
                    reason="Fixture approves a grounded concept.",
                ),
            ),
        ),
    )
    graph_path = tmp_path / "data/graph_extraction/entity-identity-source-v4.json"
    manifest_path = tmp_path / "data/graph_extraction/entity-identity-source-v4.manifest.json"

    manifest = build_entity_identity_source_v4(
        clean_tree_path=tree_path,
        base_canonical_path=base_path,
        candidate_set_path=candidate_path,
        disposition_set_path=disposition_path,
        semantic_review_path=review_path,
        graph_output_path=graph_path,
        manifest_output_path=manifest_path,
        repository_root=tmp_path,
    )

    graph = load_entity_graph(graph_path)
    assert [entity.entity_id for entity in graph.entities] == [shared_id]
    assert graph.entities[0].review_status is ReviewStatus.APPROVED
    assert {evidence.node_id for evidence in graph.entities[0].evidence} == {
        "node:base",
        "node:new",
    }
    assert manifest.base_entity_count == 2
    assert manifest.retained_base_entity_count == 1
    assert manifest.retired_base_entity_count == 1
    assert manifest.approved_candidate_count == 1
    assert manifest.rejected_candidate_count == 1
    assert manifest.exact_id_merge_count == 1
    assert manifest.output_entity_count == 1
