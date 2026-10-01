import hashlib
from pathlib import Path

import pytest
from edu_law_rag.graph.models import (
    EntityGraph,
    EntityType,
    GraphEntity,
    GraphRelation,
    RelationType,
    ReviewStatus,
    SupportingEvidence,
    write_entity_graph,
)
from edu_law_rag.graph.publication.builder import (
    CandidateDecision,
    CandidateKind,
    DecisionStatus,
    EntityTreeMapping,
    GraphReviewManifest,
    TreeMappingArtifact,
)
from edu_law_rag.graph.publication.isolate_repair import IsolateRepairPublicationManifest
from edu_law_rag.graph.publication.ownership_repair import apply_reviewed_ownership_repairs
from edu_law_rag.graph.relations.candidates import (
    ConsolidatedRelationCandidate,
    RelationCandidateSet,
)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _write(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(value.model_dump_json(indent=2, by_alias=True) + "\n", encoding="utf-8")


def test_publish_reviewed_ownership_repair_preserves_semantics_and_closes_mapping(
    tmp_path: Path,
) -> None:
    tree_hash = "a" * 64
    document = GraphEntity(
        entity_id="entity:document:1",
        entity_type=EntityType.DOCUMENT,
        canonical_name="Quyết định 3079",
        evidence=(SupportingEvidence(node_id="node:vnu_qd_3079_2010", quote="3079"),),
        confidence=1,
        review_status=ReviewStatus.APPROVED,
        model_name="DeepSeek-V4-Flash",
        prompt_version="fixture-v1",
    )
    provision = GraphEntity(
        entity_id="entity:provision:1",
        entity_type=EntityType.PROVISION,
        canonical_name="Điều 1",
        evidence=(
            SupportingEvidence(
                node_id="node:vnu_qd_3079_2010:attached_regulation:article_1",
                quote="Điều 1",
            ),
        ),
        confidence=1,
        review_status=ReviewStatus.APPROVED,
        model_name="DeepSeek-V4-Flash",
        prompt_version="fixture-v1",
    )
    graph_path = tmp_path / "output/archives/legacy-processed/clean-graph-v4-repaired.json"
    mapping_path = (
        tmp_path / "output/archives/legacy-processed/entity-tree-mapping-v4-repaired.json"
    )
    source_manifest_path = (
        tmp_path / "output/archives/legacy-processed/isolate-repair-v4.manifest.json"
    )
    write_entity_graph(
        graph_path,
        EntityGraph(
            schema_version="4.0", clean_tree_sha256=tree_hash, entities=(document, provision)
        ),
    )
    mapping = TreeMappingArtifact(
        schema_version="4.0",
        clean_tree_sha256=tree_hash,
        entity_mapping_count=2,
        relation_mapping_count=0,
        entity_mappings=(
            EntityTreeMapping(
                entity_id=document.entity_id, supporting_node_ids=(document.evidence[0].node_id,)
            ),
            EntityTreeMapping(
                entity_id=provision.entity_id, supporting_node_ids=(provision.evidence[0].node_id,)
            ),
        ),
    )
    _write(mapping_path, mapping)
    source_manifest = IsolateRepairPublicationManifest(
        clean_tree_sha256=tree_hash,
        document_ids=("vnu_qd_3079_2010", "vnu_qd_3626_2022", "vnu_qd_5115_2014"),
        source_graph_sha256="b" * 64,
        source_mapping_sha256="c" * 64,
        isolate_audit_sha256="d" * 64,
        graph_sha256=_sha256(graph_path),
        mapping_sha256=_sha256(mapping_path),
        entity_count=2,
        relation_count=0,
        applied_repair_count=0,
    )
    _write(source_manifest_path, source_manifest)
    relation = GraphRelation(
        relation_id="relation:mapped_to:1",
        relation_type=RelationType.MAPPED_TO,
        source_entity_id=provision.entity_id,
        target_entity_id=document.entity_id,
        evidence=provision.evidence,
        confidence=0.99,
        review_status=ReviewStatus.UNREVIEWED,
        model_name="DeepSeek-V4-Flash",
        prompt_version="relation-repair-v1",
    )
    candidates_path = tmp_path / "data/graph_extraction/ownership-candidates.json"
    candidates = RelationCandidateSet(
        schema_version="2.0",
        clean_tree_sha256=tree_hash,
        canonical_entity_set_sha256="e" * 64,
        extraction_report_sha256="f" * 64,
        model_name="DeepSeek-V4-Flash",
        prompt_version="relation-repair-v1",
        source_context_count=1,
        raw_candidate_count=1,
        candidate_count=1,
        candidates=(
            ConsolidatedRelationCandidate(relation=relation, source_context_ids=("context:1",)),
        ),
    )
    _write(candidates_path, candidates)
    review_path = tmp_path / "data/graph_extraction/ownership-review.json"
    review = GraphReviewManifest(
        schema_version="2.0",
        clean_tree_sha256=tree_hash,
        canonical_entity_set_sha256="e" * 64,
        relation_candidates_sha256=_sha256(candidates_path),
        assistant_report_sha256="1" * 64,
        assistant_model_names=("DeepSeek-V4-Flash",),
        assistant_prompt_version="graph-review-v2-canonical-regulates-deepseek-json",
        review_policy_version="graph-review-v2",
        reviewer="codex-human-review-proxy",
        decisions=(
            CandidateDecision(
                candidate_kind=CandidateKind.RELATION,
                candidate_id=relation.relation_id,
                decision=DecisionStatus.APPROVED,
                reason_code="SUPPORTED_BY_EVIDENCE",
                reason="Provision and document provenance match.",
            ),
        ),
    )
    _write(review_path, review)
    output_graph = tmp_path / "output/archives/legacy-processed/clean-graph-v4-final.json"
    output_mapping = tmp_path / "output/archives/legacy-processed/entity-tree-mapping-v4-final.json"
    output_manifest = (
        tmp_path / "output/archives/legacy-processed/clean-graph-v4-final.manifest.json"
    )

    publication = apply_reviewed_ownership_repairs(
        graph_path=graph_path,
        mapping_path=mapping_path,
        source_publication_manifest_path=source_manifest_path,
        relation_candidates_path=candidates_path,
        review_manifest_path=review_path,
        graph_output_path=output_graph,
        mapping_output_path=output_mapping,
        publication_manifest_path=output_manifest,
        repository_root=tmp_path,
    )

    repaired = EntityGraph.model_validate_json(output_graph.read_text(encoding="utf-8"))
    assert len(repaired.relations) == 1
    assert repaired.relations[0].review_status is ReviewStatus.APPROVED
    assert publication.applied_ownership_count == 1
    assert publication.relation_count == 1

    with pytest.raises(ValueError, match="ownership repair outputs must be distinct"):
        apply_reviewed_ownership_repairs(
            graph_path=graph_path,
            mapping_path=mapping_path,
            source_publication_manifest_path=source_manifest_path,
            relation_candidates_path=candidates_path,
            review_manifest_path=review_path,
            graph_output_path=graph_path,
            mapping_output_path=output_mapping,
            publication_manifest_path=output_manifest,
            repository_root=tmp_path,
        )
