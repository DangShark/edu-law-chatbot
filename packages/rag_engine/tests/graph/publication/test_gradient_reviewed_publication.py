"""Graph v5 reviewed-candidate and publication-gate tests."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest
from edu_law_rag.graph.entities.canonicalization import CanonicalEntitySet, EntityRedirectMap
from edu_law_rag.graph.entities.contracts import (
    ConsolidatedEntityCandidate,
    EntityCandidateSet,
)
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
    GraphUnresolvedReport,
    RelationTreeMapping,
    TreeMappingArtifact,
)
from edu_law_rag.graph.publication.gradient_candidate import (
    materialize_gradient_reviewed_candidate,
)
from edu_law_rag.graph.publication.gradient_isolate import (
    finalize_gradient_isolate_review,
    prepare_gradient_isolate_audit,
    run_gradient_isolate_review,
)
from edu_law_rag.graph.publication.gradient_ownership import (
    apply_gradient_ownership_repairs,
    prepare_gradient_ownership_batch,
    prepare_gradient_ownership_review_sources,
    run_gradient_ownership_extraction,
)
from edu_law_rag.graph.publication.gradient_publish import (
    _apply_precision_corrections,
    _validate_final_graph,
    publish_gradient_v5,
)
from edu_law_rag.graph.quality.audit import build_processed_artifact_quality_report
from edu_law_rag.graph.relations.candidates import (
    ConsolidatedRelationCandidate,
    RelationCandidateSet,
)
from edu_law_rag.graph.relations.extraction import RelationExtractionContext
from edu_law_rag.graph.review.precision import (
    RegulatesPrecisionJudgment,
    RegulatesPrecisionJudgmentSet,
    RegulatesPrecisionReport,
    finalize_regulates_precision_review,
    prepare_regulates_precision_sample,
)

DOCUMENT_IDS = (
    "vnu_qd_3079_2010",
    "vnu_qd_3626_2022",
    "vnu_qd_5115_2014",
)


class _OwnershipProvider:
    model = "DeepSeek-V4-Flash"

    def complete_json(self, messages):
        context = json.loads(messages[1].content)
        provision_id = context["auditEntityIds"][0]
        node = context["nodes"][0]
        return json.dumps(
            {
                "relations": [
                    {
                        "relationType": "MAPPED_TO",
                        "sourceEntityId": provision_id,
                        "targetEntityId": context["documentEntityId"],
                        "evidence": [
                            {
                                "nodeId": node["nodeId"],
                                "quote": node["normalizedText"],
                            }
                        ],
                        "confidence": 0.99,
                    }
                ],
                "dispositions": [
                    {
                        "entityId": provision_id,
                        "decision": "PROPOSED_RELATION",
                        "reason": "Provision belongs to the supplied logical document.",
                    }
                ],
            }
        )


class _EmptyOnceOwnershipProvider(_OwnershipProvider):
    def __init__(self) -> None:
        self.calls = 0

    def complete_json(self, messages):
        self.calls += 1
        if self.calls == 1:
            context = json.loads(messages[1].content)
            return json.dumps(
                {
                    "relations": [],
                    "dispositions": [
                        {
                            "entityId": context["auditEntityIds"][0],
                            "decision": "ENTITY_REVIEW",
                            "reason": "Incorrect model objection to a reviewed provision.",
                        }
                    ],
                }
            )
        return super().complete_json(messages)


class _IsolateProvider:
    model = "DeepSeek-V4-Flash"

    def complete_json(self, messages):
        manifest = json.loads(messages[1].content)
        return json.dumps(
            {
                "decisions": [
                    {
                        "caseId": case["caseId"],
                        "disposition": "JUSTIFIED_RETRIEVAL_ONLY",
                        "suggestedRelationType": None,
                        "candidateEndpointEntityId": None,
                        "reason": "Fixture evidence supports direct Tree retrieval only.",
                        "confidence": 0.99,
                    }
                    for case in manifest["cases"]
                ]
            }
        )


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _write_model(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(value.model_dump_json(indent=2, by_alias=True) + "\n", encoding="utf-8")


def _write_inputs(root: Path, *, reject_relation_endpoint: bool = False) -> Path:
    tree_path = root / "data/processed/clean-tree-v1-1.json"
    documents = []
    entities: list[GraphEntity] = []
    entity_mappings = []
    for index, document_id in enumerate(DOCUMENT_IDS):
        root_id = f"node:{document_id}"
        article_id = f"{root_id}:attached_regulation:article_1"
        documents.append(
            {
                "documentId": document_id,
                "documentNumber": document_id,
                "nodes": [
                    {
                        "nodeId": root_id,
                        "documentId": document_id,
                        "nodeType": "DOCUMENT",
                        "reviewStatus": "APPROVED",
                        "parentNodeId": None,
                        "hierarchyPath": [document_id],
                        "normalizedText": f"Văn bản {document_id}.",
                        "provenance": {"canonicalPageStart": 1, "canonicalPageEnd": 1},
                    },
                    {
                        "nodeId": article_id,
                        "documentId": document_id,
                        "nodeType": "ARTICLE",
                        "reviewStatus": "APPROVED",
                        "parentNodeId": root_id,
                        "hierarchyPath": [document_id, "Điều 1"],
                        "normalizedText": f"Điều 1 của {document_id}.",
                        "provenance": {"canonicalPageStart": 2, "canonicalPageEnd": 2},
                    },
                ],
            }
        )
        document = GraphEntity(
            entity_id=f"entity:v5:document:{index}",
            entity_type=EntityType.DOCUMENT,
            canonical_name=f"Văn bản {document_id}",
            evidence=(SupportingEvidence(node_id=root_id, quote=f"Văn bản {document_id}."),),
            confidence=0.99,
            model_name="DeepSeek-V4-Flash",
            prompt_version="fixture+gradient-er-v5",
        )
        provision = GraphEntity(
            entity_id=f"entity:v5:provision:{index}",
            entity_type=EntityType.PROVISION,
            canonical_name=f"Điều 1 {document_id}",
            evidence=(
                SupportingEvidence(
                    node_id=article_id,
                    quote=f"Điều 1 của {document_id}.",
                ),
            ),
            confidence=0.95,
            model_name="DeepSeek-V4-Flash",
            prompt_version="fixture+gradient-er-v5",
        )
        entities.extend((document, provision))
        entity_mappings.extend(
            (
                EntityTreeMapping(entity_id=document.entity_id, supporting_node_ids=(root_id,)),
                EntityTreeMapping(
                    entity_id=provision.entity_id,
                    supporting_node_ids=(article_id,),
                ),
            )
        )
    concept = GraphEntity(
        entity_id="entity:v5:legal-concept:0",
        entity_type=EntityType.LEGAL_CONCEPT,
        canonical_name="Khái niệm fixture",
        evidence=entities[1].evidence,
        confidence=0.94,
        model_name="DeepSeek-V4-Flash",
        prompt_version="fixture+gradient-er-v5",
    )
    entities.append(concept)
    entity_mappings.append(
        EntityTreeMapping(
            entity_id=concept.entity_id,
            supporting_node_ids=(entities[1].evidence[0].node_id,),
        )
    )
    tree_path.parent.mkdir(parents=True)
    tree_path.write_text(
        json.dumps({"status": "PUBLISHED_CLEAN", "documents": documents}, ensure_ascii=False),
        encoding="utf-8",
    )
    tree_hash = _sha256(tree_path)
    ownership_relation = GraphRelation(
        relation_id="relation:v5:mapped:0",
        relation_type=RelationType.MAPPED_TO,
        source_entity_id="entity:v5:provision:0",
        target_entity_id="entity:v5:document:0",
        evidence=entities[1].evidence,
        confidence=0.95,
        model_name="DeepSeek-V4-Flash",
        prompt_version="fixture",
    )
    regulates_relation = GraphRelation(
        relation_id="relation:v5:regulates:0",
        relation_type=RelationType.REGULATES,
        source_entity_id="entity:v5:provision:0",
        target_entity_id=concept.entity_id,
        evidence=entities[1].evidence,
        confidence=0.93,
        model_name="DeepSeek-V4-Flash",
        prompt_version="fixture",
    )
    relations = (ownership_relation, regulates_relation)
    graph = EntityGraph(
        schema_version="5.0",
        clean_tree_sha256=tree_hash,
        entities=tuple(sorted(entities, key=lambda item: item.entity_id)),
        relations=relations,
    )
    mapping = TreeMappingArtifact(
        schema_version="5.0",
        clean_tree_sha256=tree_hash,
        entity_mapping_count=len(entity_mappings),
        relation_mapping_count=len(relations),
        entity_mappings=tuple(sorted(entity_mappings, key=lambda item: item.entity_id)),
        relation_mappings=(
            *(
                RelationTreeMapping(
                    relation_id=relation.relation_id,
                    supporting_node_ids=(entities[1].evidence[0].node_id,),
                )
                for relation in relations
            ),
        ),
    )
    run_dir = root / "data/graph_extraction/bookrag-v5/er-runs/fixture"
    graph_path = run_dir / "graph-v5-candidate.json"
    mapping_path = run_dir / "entity-tree-mapping-v5-candidate.json"
    write_entity_graph(graph_path, graph)
    _write_model(mapping_path, mapping)
    candidate_manifest_path = run_dir / "candidate-manifest.json"
    candidate_manifest_path.write_text(
        json.dumps(
            {
                "status": "CANDIDATE_READY_FOR_REVIEW",
                "reviewStatus": "UNREVIEWED",
                "rawInputSha256": "a" * 64,
                "artifactSha256": {
                    graph_path.name: _sha256(graph_path),
                    mapping_path.name: _sha256(mapping_path),
                },
            }
        ),
        encoding="utf-8",
    )
    review_dir = run_dir / "review"
    entity_path = review_dir / "entity-candidates.json"
    relation_path = review_dir / "relation-candidates.json"
    entity_set = EntityCandidateSet(
        clean_tree_sha256=tree_hash,
        extraction_report_sha256="a" * 64,
        model_name="DeepSeek-V4-Flash",
        prompt_version="fixture+gradient-er-v5",
        source_context_count=len(graph.entities),
        raw_candidate_count=len(graph.entities),
        candidate_count=len(graph.entities),
        candidates=tuple(
            ConsolidatedEntityCandidate(
                entity=entity,
                source_context_ids=(f"context:{entity.entity_id}",),
            )
            for entity in graph.entities
        ),
    )
    _write_model(entity_path, entity_set)
    relation_set = RelationCandidateSet(
        clean_tree_sha256=tree_hash,
        entity_candidates_sha256=_sha256(entity_path),
        extraction_report_sha256="a" * 64,
        model_name="DeepSeek-V4-Flash",
        prompt_version="fixture",
        source_context_count=len(relations),
        raw_candidate_count=len(relations),
        candidate_count=len(relations),
        candidates=tuple(
            ConsolidatedRelationCandidate(
                relation=relation,
                source_context_ids=("context:relation",),
            )
            for relation in relations
        ),
    )
    _write_model(relation_path, relation_set)
    decisions = [
        CandidateDecision(
            candidate_kind=CandidateKind.ENTITY,
            candidate_id=entity.entity_id,
            decision=(
                DecisionStatus.REJECTED
                if reject_relation_endpoint
                and entity.entity_id == "entity:v5:legal-concept:0"
                else DecisionStatus.APPROVED
            ),
            reason_code="SUPPORTED_BY_EVIDENCE",
            reason="Fixture entity review.",
        )
        for entity in graph.entities
    ]
    decisions.extend(
        CandidateDecision(
            candidate_kind=CandidateKind.RELATION,
            candidate_id=relation.relation_id,
            decision=DecisionStatus.APPROVED,
            reason_code="SUPPORTED_BY_EVIDENCE",
            reason="Fixture relation review.",
        )
        for relation in relations
    )
    final_review = GraphReviewManifest(
        clean_tree_sha256=tree_hash,
        entity_candidates_sha256=_sha256(entity_path),
        relation_candidates_sha256=_sha256(relation_path),
        assistant_report_sha256="b" * 64,
        assistant_model_names=("DeepSeek-V4-Flash",),
        assistant_prompt_version="graph-review-v5-entities-six-relations-deepseek-json",
        review_policy_version="graph-review-v5",
        reviewer="fixture-reviewer",
        decisions=tuple(
            sorted(decisions, key=lambda item: (item.candidate_kind.value, item.candidate_id))
        ),
    )
    _write_model(review_dir / "final-review.json", final_review)
    return candidate_manifest_path


def test_materializes_reviewed_candidate_without_claiming_clean_publication(
    tmp_path: Path,
) -> None:
    candidate_manifest_path = _write_inputs(tmp_path)

    manifest = materialize_gradient_reviewed_candidate(
        repository_root=tmp_path,
        candidate_manifest_path=candidate_manifest_path,
    )

    review_dir = candidate_manifest_path.parent / "review"
    graph = load_entity_graph(review_dir / "reviewed-graph-v5.json")
    redirects = EntityRedirectMap.model_validate_json(
        (review_dir / "entity-redirects-v5.json").read_bytes()
    )
    canonical = CanonicalEntitySet.model_validate_json(
        (review_dir / "canonical-entities-v5-reviewed.json").read_bytes()
    )
    projected_relations = RelationCandidateSet.model_validate_json(
        (review_dir / "relation-candidates-v5-reviewed-entities.json").read_bytes()
    )
    projected_review = GraphReviewManifest.model_validate_json(
        (review_dir / "relation-review-v5-projection.json").read_bytes()
    )
    assert manifest.status == "REVIEWED_CANDIDATE"
    assert manifest.approved_entity_count == 7
    assert manifest.approved_relation_count == 2
    assert manifest.ownership_gap_entity_ids == (
        "entity:v5:provision:1",
        "entity:v5:provision:2",
    )
    assert all(entity.review_status is ReviewStatus.APPROVED for entity in graph.entities)
    assert all(relation.review_status is ReviewStatus.APPROVED for relation in graph.relations)
    assert redirects.redirects == ()
    assert len(canonical.entities) == 7
    assert projected_relations.schema_version == "2.0"
    assert projected_review.schema_version == "2.0"
    assert all(
        decision.candidate_kind is CandidateKind.RELATION
        for decision in projected_review.decisions
    )
    assert manifest.graph_sha256 == _sha256(review_dir / "reviewed-graph-v5.json")

    retained_entity_ids = {
        entity.entity_id
        for entity in graph.entities
        if entity.entity_id not in {"entity:v5:provision:1", "entity:v5:provision:2"}
    }
    incomplete_graph = graph.model_copy(
        update={
            "entities": tuple(
                entity for entity in graph.entities if entity.entity_id in retained_entity_ids
            )
        }
    )
    incomplete_mapping = TreeMappingArtifact.model_validate_json(
        (review_dir / "reviewed-mapping-v5.json").read_bytes()
    ).model_copy(
        update={
            "entity_mapping_count": len(retained_entity_ids),
            "entity_mappings": tuple(
                item
                for item in TreeMappingArtifact.model_validate_json(
                    (review_dir / "reviewed-mapping-v5.json").read_bytes()
                ).entity_mappings
                if item.entity_id in retained_entity_ids
            ),
        }
    )
    tree = json.loads((tmp_path / "data/processed/clean-tree-v1-1.json").read_bytes())
    tree_nodes = {
        node["nodeId"]: node for document in tree["documents"] for node in document["nodes"]
    }
    with pytest.raises(ValueError, match="exactly one provision per legal Tree node"):
        _validate_final_graph(
            graph=incomplete_graph,
            mapping=incomplete_mapping,
            nodes=tree_nodes,
        )


def test_rejects_approved_relation_with_rejected_endpoint(tmp_path: Path) -> None:
    candidate_manifest_path = _write_inputs(tmp_path, reject_relation_endpoint=True)

    with pytest.raises(ValueError, match="approved relation has a rejected endpoint"):
        materialize_gradient_reviewed_candidate(
            repository_root=tmp_path,
            candidate_manifest_path=candidate_manifest_path,
        )


def test_final_graph_accepts_source_ordered_mapping_for_same_evidence_set() -> None:
    evidence_document = SupportingEvidence(node_id="node:document", quote="Document")
    evidence_provision = SupportingEvidence(node_id="node:provision", quote="Provision")
    entities = tuple(
        GraphEntity(
            entity_id=entity_id,
            entity_type=entity_type,
            canonical_name=entity_id,
            evidence=evidence,
            confidence=1,
            review_status=ReviewStatus.APPROVED,
            participation_status=EntityParticipationStatus.RETRIEVAL_ONLY,
            model_name="fixture",
            prompt_version="fixture",
        )
        for entity_id, entity_type, evidence in (
            ("entity:document", EntityType.DOCUMENT, (evidence_document,)),
            ("entity:provision", EntityType.PROVISION, (evidence_provision,)),
            (
                "entity:concept",
                EntityType.LEGAL_CONCEPT,
                (evidence_document, evidence_provision),
            ),
        )
    )
    relation = GraphRelation(
        relation_id="relation:ownership",
        relation_type=RelationType.MAPPED_TO,
        source_entity_id="entity:provision",
        target_entity_id="entity:document",
        evidence=(evidence_provision,),
        confidence=1,
        review_status=ReviewStatus.APPROVED,
        model_name="fixture",
        prompt_version="fixture",
    )
    graph = EntityGraph(
        schema_version="5.0",
        clean_tree_sha256="a" * 64,
        entities=entities,
        relations=(relation,),
    )
    mapping = TreeMappingArtifact(
        schema_version="5.0",
        clean_tree_sha256="a" * 64,
        entity_mapping_count=3,
        relation_mapping_count=1,
        entity_mappings=(
            EntityTreeMapping(
                entity_id="entity:concept",
                supporting_node_ids=("node:provision", "node:document"),
            ),
            EntityTreeMapping(
                entity_id="entity:document", supporting_node_ids=("node:document",)
            ),
            EntityTreeMapping(
                entity_id="entity:provision", supporting_node_ids=("node:provision",)
            ),
        ),
        relation_mappings=(
            RelationTreeMapping(
                relation_id="relation:ownership", supporting_node_ids=("node:provision",)
            ),
        ),
    )
    nodes = {
        "node:document": {
            "nodeId": "node:document",
            "nodeType": "DOCUMENT",
            "documentId": "vnu_qd_3079_2010",
            "normalizedText": "Document",
        },
        "node:provision": {
            "nodeId": "node:provision",
            "nodeType": "ARTICLE",
            "documentId": "vnu_qd_3079_2010",
            "normalizedText": "Provision",
        },
    }
    assert _validate_final_graph(graph=graph, mapping=mapping, nodes=nodes) == (1, 1, 0)
    duplicate_mapping = mapping.model_copy(
        update={
            "entity_mappings": (
                mapping.entity_mappings[0].model_copy(
                    update={"supporting_node_ids": ("node:provision", "node:provision")}
                ),
                *mapping.entity_mappings[1:],
            )
        }
    )
    with pytest.raises(ValueError, match="entity mapping differs from evidence"):
        _validate_final_graph(graph=graph, mapping=duplicate_mapping, nodes=nodes)


def test_precision_false_positive_is_removed_from_publication_artifacts(
    tmp_path: Path,
) -> None:
    candidate_manifest_path = _write_inputs(tmp_path)
    run_directory = candidate_manifest_path.parent
    graph_path = run_directory / "graph-v5-candidate.json"
    mapping_path = run_directory / "entity-tree-mapping-v5-candidate.json"
    graph = load_entity_graph(graph_path)
    mapping = TreeMappingArtifact.model_validate_json(mapping_path.read_bytes())
    unresolved = GraphUnresolvedReport(
        schema_version="5.0",
        clean_tree_sha256=graph.clean_tree_sha256,
        unresolved_count=0,
    )
    judgment = RegulatesPrecisionJudgment(
        candidate_id="relation:v5:regulates:0",
        is_correct=False,
        reason_code="NO_DIRECT_LEGAL_EFFECT",
        reason="The source only mentions the target concept.",
    )
    precision = RegulatesPrecisionReport(
        sample_sha256="a" * 64,
        judgments_sha256="b" * 64,
        relation_candidates_sha256="c" * 64,
        review_manifest_sha256="d" * 64,
        reviewer="codex-human-review-proxy",
        threshold=0.95,
        sample_count=1,
        correct_count=0,
        incorrect_count=1,
        precision=0,
        passed=False,
        judgments=(judgment,),
    )

    corrected_graph, corrected_mapping, corrected_unresolved, rejected_ids = (
        _apply_precision_corrections(
            graph_path=graph_path,
            mapping_path=mapping_path,
            graph=graph,
            mapping=mapping,
            unresolved=unresolved,
            precision=precision,
        )
    )

    assert rejected_ids == ("relation:v5:regulates:0",)
    assert {relation.relation_id for relation in corrected_graph.relations} == {
        "relation:v5:mapped:0"
    }
    assert corrected_mapping.relation_mapping_count == 1
    assert corrected_unresolved.unresolved_count == 1
    assert corrected_unresolved.schema_version == "5.0"
    assert corrected_unresolved.items[0].reason_code == "REGULATES_PRECISION_FALSE_POSITIVE"
    concept = next(
        entity
        for entity in corrected_graph.entities
        if entity.entity_id == "entity:v5:legal-concept:0"
    )
    assert concept.participation_status.value == "RETRIEVAL_ONLY"

    unknown = judgment.model_copy(update={"candidate_id": "relation:v5:missing"})
    with pytest.raises(ValueError, match="not a published REGULATES relation"):
        _apply_precision_corrections(
            graph_path=graph_path,
            mapping_path=mapping_path,
            graph=graph,
            mapping=mapping,
            unresolved=unresolved,
            precision=precision.model_copy(update={"judgments": (unknown,)}),
        )


def test_rejects_review_that_drops_required_tree_provision(tmp_path: Path) -> None:
    candidate_manifest_path = _write_inputs(tmp_path)
    review_path = candidate_manifest_path.parent / "review/final-review.json"
    review = GraphReviewManifest.model_validate_json(review_path.read_bytes())
    _write_model(
        review_path,
        review.model_copy(
            update={
                "decisions": tuple(
                    decision.model_copy(update={"decision": DecisionStatus.REJECTED})
                    if decision.candidate_kind is CandidateKind.ENTITY
                    and decision.candidate_id == "entity:v5:provision:2"
                    else decision
                    for decision in review.decisions
                )
            }
        ),
    )

    with pytest.raises(ValueError, match="one approved PROVISION per legal Tree node"):
        materialize_gradient_reviewed_candidate(
            repository_root=tmp_path,
            candidate_manifest_path=candidate_manifest_path,
        )


def test_prepares_one_llm_ownership_context_per_reviewed_gap(tmp_path: Path) -> None:
    candidate_manifest_path = _write_inputs(tmp_path)
    materialize_gradient_reviewed_candidate(
        repository_root=tmp_path,
        candidate_manifest_path=candidate_manifest_path,
    )

    manifest = prepare_gradient_ownership_batch(
        repository_root=tmp_path,
        candidate_manifest_path=candidate_manifest_path,
    )

    context_path = candidate_manifest_path.parent / "review/ownership/contexts.jsonl"
    contexts = tuple(
        RelationExtractionContext.model_validate_json(line)
        for line in context_path.read_text(encoding="utf-8").splitlines()
    )
    assert manifest.context_count == 2
    assert {context.audit_entity_ids[0] for context in contexts} == {
        "entity:v5:provision:1",
        "entity:v5:provision:2",
    }
    assert all(len(context.entities) == 2 for context in contexts)
    assert all(
        context.document_entity_id in context.local_entity_ids for context in contexts
    )
    assert manifest.context_batch_sha256 == _sha256(context_path)


def test_runs_journaled_ownership_extraction_to_unreviewed_candidates(
    tmp_path: Path,
) -> None:
    candidate_manifest_path = _write_inputs(tmp_path)
    materialize_gradient_reviewed_candidate(
        repository_root=tmp_path,
        candidate_manifest_path=candidate_manifest_path,
    )

    manifest = run_gradient_ownership_extraction(
        repository_root=tmp_path,
        candidate_manifest_path=candidate_manifest_path,
        provider=_OwnershipProvider(),
        workers=2,
    )

    run_directory = (
        candidate_manifest_path.parent
        / "review/ownership"
        / manifest.config_sha256[:16]
    )
    candidates = RelationCandidateSet.model_validate_json(
        (run_directory / "relation-candidates.json").read_bytes()
    )
    sources = prepare_gradient_ownership_review_sources(
        repository_root=tmp_path,
        candidate_manifest_path=candidate_manifest_path,
        ownership_run_manifest_path=run_directory / "run-manifest.json",
    )
    assert manifest.relation_candidate_count == 2
    assert candidates.schema_version == "2.0"
    assert sources.relation_candidates_sha256 == manifest.relation_candidates_sha256
    assert all(
        candidate.relation.relation_type is RelationType.MAPPED_TO
        and candidate.relation.review_status is ReviewStatus.UNREVIEWED
        for candidate in candidates.candidates
    )


def test_retries_empty_ownership_response_before_materializing_candidates(
    tmp_path: Path,
) -> None:
    candidate_manifest_path = _write_inputs(tmp_path)
    materialize_gradient_reviewed_candidate(
        repository_root=tmp_path,
        candidate_manifest_path=candidate_manifest_path,
    )
    provider = _EmptyOnceOwnershipProvider()

    run = run_gradient_ownership_extraction(
        repository_root=tmp_path,
        candidate_manifest_path=candidate_manifest_path,
        provider=provider,
        workers=1,
        retry_failed=True,
    )

    assert run.context_count == 2
    assert run.relation_candidate_count == 2
    assert provider.calls == 3


def test_applies_only_reviewed_ownership_candidates_and_closes_all_gaps(
    tmp_path: Path,
) -> None:
    candidate_manifest_path = _write_inputs(tmp_path)
    materialize_gradient_reviewed_candidate(
        repository_root=tmp_path,
        candidate_manifest_path=candidate_manifest_path,
    )
    run = run_gradient_ownership_extraction(
        repository_root=tmp_path,
        candidate_manifest_path=candidate_manifest_path,
        provider=_OwnershipProvider(),
        workers=2,
    )
    run_directory = candidate_manifest_path.parent / "review/ownership" / run.config_sha256[:16]
    relation_path = run_directory / "relation-candidates.json"
    canonical_path = candidate_manifest_path.parent / "review/canonical-entities-v5-reviewed.json"
    candidates = RelationCandidateSet.model_validate_json(relation_path.read_bytes())
    review = GraphReviewManifest(
        schema_version="2.0",
        clean_tree_sha256=candidates.clean_tree_sha256,
        canonical_entity_set_sha256=_sha256(canonical_path),
        relation_candidates_sha256=_sha256(relation_path),
        assistant_report_sha256="c" * 64,
        assistant_model_names=("DeepSeek-V4-Flash",),
        assistant_prompt_version="graph-review-v2-canonical-regulates-deepseek-json",
        review_policy_version="graph-review-v2",
        reviewer="fixture-reviewer",
        decisions=tuple(
            CandidateDecision(
                candidate_kind=CandidateKind.RELATION,
                candidate_id=candidate.relation.relation_id,
                decision=DecisionStatus.APPROVED,
                reason_code="SUPPORTED_BY_EVIDENCE",
                reason="Ownership is grounded in the matching source document.",
            )
            for candidate in candidates.candidates
        ),
    )
    _write_model(run_directory / "final-review.json", review)

    closure = apply_gradient_ownership_repairs(
        repository_root=tmp_path,
        candidate_manifest_path=candidate_manifest_path,
        ownership_run_manifest_path=run_directory / "run-manifest.json",
    )

    graph = load_entity_graph(run_directory / "ownership-closed-graph-v5.json")
    mapped = [
        relation for relation in graph.relations if relation.relation_type is RelationType.MAPPED_TO
    ]
    assert closure.status == "OWNERSHIP_CLOSED_REVIEWED_CANDIDATE"
    assert closure.added_ownership_count == 2

    isolate_manifest = prepare_gradient_isolate_audit(
        repository_root=tmp_path,
        ownership_closure_manifest_path=run_directory
        / "ownership-closure.manifest.json",
    )
    assert isolate_manifest.schema_version == "5.0"
    assert isolate_manifest.full_isolate_count == 0
    assert isolate_manifest.semantic_isolate_count == 5
    proposal = run_gradient_isolate_review(
        repository_root=tmp_path,
        ownership_closure_manifest_path=run_directory
        / "ownership-closure.manifest.json",
        provider=_IsolateProvider(),
    )
    assert proposal.decision_count == 5
    final, isolate_publication = finalize_gradient_isolate_review(
        repository_root=tmp_path,
        ownership_closure_manifest_path=run_directory
        / "ownership-closure.manifest.json",
        reviewer="codex-human-review-proxy",
        confirmed=True,
    )
    assert final.decision_count == 5
    assert isolate_publication.schema_version == "5.0"
    assert isolate_publication.applied_repair_count == 0
    assert len(mapped) == 3
    assert all(relation.review_status is ReviewStatus.APPROVED for relation in mapped)

    review_directory = candidate_manifest_path.parent / "review"
    sample_path = review_directory / "regulates-precision-sample-v5.json"
    sample = prepare_regulates_precision_sample(
        clean_tree_path=tmp_path / "data/processed/clean-tree-v1-1.json",
        relation_candidates_path=review_directory
        / "relation-candidates-v5-reviewed-entities.json",
        review_manifest_path=review_directory / "relation-review-v5-projection.json",
        output_path=sample_path,
        repository_root=tmp_path,
        requested_sample_size=60,
    )
    precision_path = tmp_path / "data/reports/regulates-precision-v5.json"
    judgment = RegulatesPrecisionJudgment(
        candidate_id="relation:v5:regulates:0",
        is_correct=True,
        reason_code="SUPPORTED_BY_EVIDENCE",
        reason="Fixture review confirms the sampled relation.",
    )
    judgments_path = review_directory / "regulates-precision-judgments-v5.json"
    judgments = RegulatesPrecisionJudgmentSet(
        sample_sha256=_sha256(sample_path),
        reviewer="codex-human-review-proxy",
        judgments=(judgment,),
    )
    _write_model(judgments_path, judgments)
    precision = finalize_regulates_precision_review(
        sample_path=sample_path,
        judgments_path=judgments_path,
        output_path=precision_path,
        repository_root=tmp_path,
        confirmed=True,
    )
    assert sample.sample_count == 1

    with pytest.raises(ValueError, match="explicit confirmation"):
        publish_gradient_v5(
            repository_root=tmp_path,
            ownership_closure_manifest_path=run_directory
            / "ownership-closure.manifest.json",
            precision_review_path=precision_path,
            confirmed=False,
        )
    bad_precision_path = tmp_path / "data/reports/regulates-precision-v5-bad.json"
    _write_model(
        bad_precision_path,
        precision.model_copy(update={"relation_candidates_sha256": "f" * 64}),
    )
    with pytest.raises(ValueError, match="passing hash-bound precision review"):
        publish_gradient_v5(
            repository_root=tmp_path,
            ownership_closure_manifest_path=run_directory
            / "ownership-closure.manifest.json",
            precision_review_path=bad_precision_path,
            confirmed=True,
        )
    bad_sample_path = tmp_path / "data/reports/regulates-precision-v5-bad-sample.json"
    _write_model(
        bad_sample_path,
        precision.model_copy(update={"sample_sha256": "f" * 64}),
    )
    with pytest.raises(ValueError, match="passing hash-bound precision review"):
        publish_gradient_v5(
            repository_root=tmp_path,
            ownership_closure_manifest_path=run_directory
            / "ownership-closure.manifest.json",
            precision_review_path=bad_sample_path,
            confirmed=True,
        )

    original_judgments = judgments_path.read_bytes()
    judgments_path.write_bytes(original_judgments + b" ")
    with pytest.raises(ValueError, match="passing hash-bound precision review"):
        publish_gradient_v5(
            repository_root=tmp_path,
            ownership_closure_manifest_path=run_directory
            / "ownership-closure.manifest.json",
            precision_review_path=precision_path,
            confirmed=True,
        )
    judgments_path.write_bytes(original_judgments)

    publication = publish_gradient_v5(
        repository_root=tmp_path,
        ownership_closure_manifest_path=run_directory
        / "ownership-closure.manifest.json",
        precision_review_path=precision_path,
        confirmed=True,
    )

    processed = tmp_path / "data/processed"
    published_graph = load_entity_graph(processed / "clean-graph-v5.json")
    assert publication.status == "PUBLISHED_CLEAN"
    assert publication.graph_sha256 == _sha256(processed / "clean-graph-v5.json")
    assert publication.mapping_sha256 == _sha256(
        processed / "entity-tree-mapping-v5.json"
    )
    assert len(published_graph.entities) == 7
    assert len(published_graph.relations) == 4
    published_mapping = TreeMappingArtifact.model_validate_json(
        (processed / "entity-tree-mapping-v5.json").read_bytes()
    )
    source_document = next(
        entity
        for entity in published_graph.entities
        if entity.entity_id == "entity:v5:document:0"
    )
    duplicate_document = source_document.model_copy(
        update={"entity_id": "entity:v5:document:duplicate"}
    )
    duplicate_graph = published_graph.model_copy(
        update={
            "entities": tuple(
                sorted(
                    (*published_graph.entities, duplicate_document),
                    key=lambda item: item.entity_id,
                )
            )
        }
    )
    duplicate_mapping = published_mapping.model_copy(
        update={
            "entity_mapping_count": published_mapping.entity_mapping_count + 1,
            "entity_mappings": tuple(
                sorted(
                    (
                        *published_mapping.entity_mappings,
                        EntityTreeMapping(
                            entity_id=duplicate_document.entity_id,
                            supporting_node_ids=(duplicate_document.evidence[0].node_id,),
                        ),
                    ),
                    key=lambda item: item.entity_id,
                )
            ),
        }
    )
    tree = json.loads((processed / "clean-tree-v1-1.json").read_bytes())
    tree_nodes = {
        node["nodeId"]: node for document in tree["documents"] for node in document["nodes"]
    }
    with pytest.raises(ValueError, match="exactly one document entity per Tree document"):
        _validate_final_graph(
            graph=duplicate_graph,
            mapping=duplicate_mapping,
            nodes=tree_nodes,
        )
    repeated = publish_gradient_v5(
        repository_root=tmp_path,
        ownership_closure_manifest_path=run_directory
        / "ownership-closure.manifest.json",
        precision_review_path=precision_path,
        confirmed=True,
    )
    assert repeated == publication
    quality = build_processed_artifact_quality_report(
        clean_tree_path=processed / "clean-tree-v1-1.json",
        graph_path=processed / "clean-graph-v5.json",
        mapping_path=processed / "entity-tree-mapping-v5.json",
        manifest_path=processed / "graph-build-v5.manifest.json",
        output_path=tmp_path / "data/reports/processed-artifact-quality-v5.json",
        repository_root=tmp_path,
    )
    assert quality.status == "PASS"

    ownership_report_path = run_directory / "extraction-report.json"
    ownership_report_path.write_bytes(ownership_report_path.read_bytes() + b" ")
    with pytest.raises(ValueError, match="ownership provenance"):
        publish_gradient_v5(
            repository_root=tmp_path,
            ownership_closure_manifest_path=run_directory
            / "ownership-closure.manifest.json",
            precision_review_path=precision_path,
            confirmed=True,
        )
