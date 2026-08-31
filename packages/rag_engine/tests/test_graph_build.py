import hashlib
import json
from collections.abc import Sequence
from pathlib import Path

import pytest
from edu_law_rag.entity_candidates import (
    ConsolidatedEntityCandidate,
    EntityCandidateSet,
)
from edu_law_rag.graph.entities.canonicalization import CanonicalEntitySet, EntityRedirectMap
from edu_law_rag.graph.entities.catalog import EntityIdentitySourceManifestV4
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
    TreeMappingArtifact,
    build_reviewed_graph,
    build_reviewed_graph_v2,
    build_reviewed_graph_v3,
    build_reviewed_graph_v4,
    validate_review_coverage,
)
from edu_law_rag.graph.relations.candidates import (
    ConsolidatedRelationCandidate,
    RelationCandidateSet,
)
from edu_law_rag.graph.relations.extraction import (
    RELATION_EXTRACTION_PROMPT_VERSION_V3,
    RelationAuditDisposition,
    RelationDispositionDecision,
    RelationExtractionResult,
)
from edu_law_rag.graph.relations.runner import RelationExtractionReport, RelationRunKind
from edu_law_rag.graph.review.candidate_review import (
    GRAPH_REVIEW_PROMPT_VERSION_V2,
    GraphReviewAssistant,
    GraphReviewConfig,
    GraphReviewResponseError,
    finalize_graph_review,
    prepare_graph_review_batches,
    run_graph_review,
)
from edu_law_rag.graph.review.precision import (
    RegulatesPrecisionJudgment,
    RegulatesPrecisionJudgmentSet,
    RegulatesPrecisionReport,
    finalize_regulates_precision_review,
    prepare_regulates_precision_sample,
)
from edu_law_rag.providers.chat import ChatMessage


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _write_json(path: Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


def _write_build_inputs(root: Path, *, reject_relation: bool = False) -> dict[str, Path]:
    tree_path = root / "data/processed/clean-tree.json"
    document_specs = (
        ("vnu_qd_3079_2010", "3079/QĐ-ĐHQGHN"),
        ("vnu_qd_5115_2014", "5115/QĐ-ĐHQGHN"),
        ("vnu_qd_3626_2022", "3626/QĐ-ĐHQGHN"),
    )
    documents = []
    for document_id, document_number in document_specs:
        root_id = f"node:{document_id}"
        nodes = [
            {
                "nodeId": root_id,
                "documentId": document_id,
                "nodeType": "DOCUMENT",
                "normalizedText": document_number,
            }
        ]
        if document_id == "vnu_qd_3626_2022":
            nodes.append(
                {
                    "nodeId": f"{root_id}:attached_regulation:article_1",
                    "documentId": document_id,
                    "nodeType": "ARTICLE",
                    "normalizedText": "Điều 1. Quy định về phạm vi đào tạo.",
                }
            )
        documents.append({"documentId": document_id, "nodes": nodes})
    _write_json(
        tree_path,
        {"schemaVersion": "1.0", "status": "PUBLISHED_CLEAN", "documents": documents},
    )
    tree_hash = _sha256(tree_path)

    entities = []
    for document_id, document_number in document_specs:
        entities.append(
            GraphEntity(
                entity_id=f"entity:document:{document_id}",
                entity_type=EntityType.DOCUMENT,
                canonical_name=document_number,
                evidence=(
                    SupportingEvidence(node_id=f"node:{document_id}", quote=document_number),
                ),
                confidence=1.0,
                review_status=ReviewStatus.UNREVIEWED,
                model_name="DeepSeek-V4-Flash",
                prompt_version="entity-extraction-v3-deepseek-json",
            )
        )
    provision = GraphEntity(
        entity_id="entity:provision:article_1_3626",
        entity_type=EntityType.PROVISION,
        canonical_name="Điều 1 Quyết định 3626/QĐ-ĐHQGHN",
        evidence=(
            SupportingEvidence(
                node_id="node:vnu_qd_3626_2022:attached_regulation:article_1",
                quote="Điều 1. Quy định về phạm vi đào tạo.",
            ),
        ),
        confidence=0.95,
        review_status=ReviewStatus.UNREVIEWED,
        model_name="DeepSeek-V4-Flash",
        prompt_version="entity-extraction-v3-deepseek-json",
    )
    entities.append(provision)
    entity_set = EntityCandidateSet(
        clean_tree_sha256=tree_hash,
        extraction_report_sha256="d" * 64,
        model_name="DeepSeek-V4-Flash",
        prompt_version="entity-extraction-v3-deepseek-json",
        source_context_count=4,
        raw_candidate_count=4,
        candidate_count=4,
        candidates=tuple(
            ConsolidatedEntityCandidate(
                entity=entity,
                source_context_ids=(f"context:{index}",),
            )
            for index, entity in enumerate(sorted(entities, key=lambda item: item.entity_id))
        ),
    )
    entity_path = root / "data/graph_extraction/entity-candidates.json"
    entity_path.parent.mkdir(parents=True, exist_ok=True)
    entity_path.write_text(entity_set.model_dump_json(by_alias=True), encoding="utf-8")

    relation = GraphRelation(
        relation_id="relation:mapped_to:article_1_3626:document_3626",
        relation_type=RelationType.MAPPED_TO,
        source_entity_id=provision.entity_id,
        target_entity_id="entity:document:vnu_qd_3626_2022",
        evidence=provision.evidence,
        confidence=0.94,
        review_status=ReviewStatus.UNREVIEWED,
        model_name="DeepSeek-V4-Flash",
        prompt_version="relation-extraction-v5-deepseek-json",
    )
    relation_set = RelationCandidateSet(
        clean_tree_sha256=tree_hash,
        entity_candidates_sha256=_sha256(entity_path),
        extraction_report_sha256="e" * 64,
        model_name="DeepSeek-V4-Flash",
        prompt_version="relation-extraction-v5-deepseek-json",
        source_context_count=1,
        raw_candidate_count=1,
        candidate_count=1,
        candidates=(
            ConsolidatedRelationCandidate(
                relation=relation, source_context_ids=("relation-context:0",)
            ),
        ),
    )
    relation_path = root / "data/graph_extraction/relation-candidates.json"
    relation_path.write_text(relation_set.model_dump_json(by_alias=True), encoding="utf-8")

    decisions = [
        CandidateDecision(
            candidate_kind=CandidateKind.ENTITY,
            candidate_id=entity.entity_id,
            decision=DecisionStatus.APPROVED,
            reason_code="SUPPORTED_BY_EVIDENCE",
            reason="The entity type and identity are directly supported by its evidence.",
        )
        for entity in sorted(entities, key=lambda item: item.entity_id)
    ]
    decisions.append(
        CandidateDecision(
            candidate_kind=CandidateKind.RELATION,
            candidate_id=relation.relation_id,
            decision=(DecisionStatus.REJECTED if reject_relation else DecisionStatus.APPROVED),
            reason_code=("UNSUPPORTED_SEMANTICS" if reject_relation else "SUPPORTED_BY_EVIDENCE"),
            reason="The review decision is grounded in the cited provision text.",
        )
    )
    review = GraphReviewManifest(
        clean_tree_sha256=tree_hash,
        entity_candidates_sha256=_sha256(entity_path),
        relation_candidates_sha256=_sha256(relation_path),
        assistant_report_sha256="f" * 64,
        assistant_model_names=("DeepSeek-V4-Flash",),
        assistant_prompt_version="graph-review-v1-deepseek-json",
        review_policy_version="graph-review-v1",
        reviewer="codex-human-review-proxy",
        decisions=tuple(decisions),
    )
    review_path = root / "data/graph_extraction/graph-review.json"
    review_path.write_text(review.model_dump_json(by_alias=True), encoding="utf-8")
    return {
        "tree": tree_path,
        "entities": entity_path,
        "relations": relation_path,
        "review": review_path,
        "graph": root / "data/processed/clean-graph.json",
        "mapping": root / "data/processed/entity-tree-mapping.json",
        "unresolved": root / "data/reports/graph-unresolved.json",
        "manifest": root / "data/processed/clean-graph.manifest.json",
    }


def _write_v2_review_inputs(root: Path, paths: dict[str, Path]) -> Path:
    entity_set = EntityCandidateSet.model_validate_json(
        paths["entities"].read_text(encoding="utf-8")
    )
    source_graph_path = paths["graph"]
    source_entities = tuple(
        candidate.entity.model_copy(update={"review_status": ReviewStatus.APPROVED})
        for candidate in entity_set.candidates
    )
    write_entity_graph(
        source_graph_path,
        EntityGraph(
            clean_tree_sha256=entity_set.clean_tree_sha256,
            entities=source_entities,
        ),
    )
    canonical_path = root / "data/graph_extraction/canonical-entities-v2.json"
    canonical = CanonicalEntitySet(
        clean_tree_sha256=entity_set.clean_tree_sha256,
        source_graph_sha256=_sha256(source_graph_path),
        final_review_sha256="b" * 64,
        entities=source_entities,
    )
    canonical_path.write_text(canonical.model_dump_json(by_alias=True), encoding="utf-8")
    relation_set = RelationCandidateSet.model_validate_json(
        paths["relations"].read_text(encoding="utf-8")
    )
    paths["relations"].write_text(
        relation_set.model_copy(
            update={
                "schema_version": "2.0",
                "entity_candidates_sha256": None,
                "canonical_entity_set_sha256": _sha256(canonical_path),
            }
        ).model_dump_json(by_alias=True, exclude_none=True),
        encoding="utf-8",
    )
    redirect_path = root / "data/graph_extraction/entity-redirects-v2.json"
    redirect_path.write_text(
        EntityRedirectMap(
            source_graph_sha256=_sha256(source_graph_path),
            final_review_sha256=canonical.final_review_sha256,
        ).model_dump_json(by_alias=True),
        encoding="utf-8",
    )
    paths["source_graph"] = source_graph_path
    paths["redirects"] = redirect_path
    return canonical_path


def _write_passing_precision_report(root: Path, *, relation_path: Path, review_path: Path) -> Path:
    precision_path = root / "data/reports/regulates-precision-v2.json"
    precision_path.parent.mkdir(parents=True, exist_ok=True)
    judgment = RegulatesPrecisionJudgment(
        candidate_id="relation:precision:audit",
        is_correct=True,
        reason_code="DIRECT_NORMATIVE_EFFECT",
        reason="The sampled relation has a direct normative effect.",
    )
    report = RegulatesPrecisionReport(
        sample_sha256="d" * 64,
        judgments_sha256="e" * 64,
        relation_candidates_sha256=_sha256(relation_path),
        review_manifest_sha256=_sha256(review_path),
        reviewer="codex-human-review-proxy",
        threshold=0.95,
        sample_count=1,
        correct_count=1,
        incorrect_count=0,
        precision=1.0,
        passed=True,
        judgments=(judgment,),
    )
    precision_path.write_text(report.model_dump_json(by_alias=True), encoding="utf-8")
    return precision_path


def test_review_manifest_requires_one_decision_for_every_candidate() -> None:
    manifest = GraphReviewManifest(
        clean_tree_sha256="a" * 64,
        entity_candidates_sha256="b" * 64,
        relation_candidates_sha256="c" * 64,
        assistant_report_sha256="d" * 64,
        assistant_model_names=("DeepSeek-V4-Flash",),
        assistant_prompt_version="graph-review-v1-deepseek-json",
        review_policy_version="graph-review-v1",
        reviewer="codex-human-review-proxy",
        decisions=(
            CandidateDecision(
                candidate_kind=CandidateKind.ENTITY,
                candidate_id="entity:document:one",
                decision=DecisionStatus.APPROVED,
                reason_code="SUPPORTED_BY_EVIDENCE",
                reason="Entity type and identity are supported by the cited tree node.",
            ),
            CandidateDecision(
                candidate_kind=CandidateKind.RELATION,
                candidate_id="relation:mapped_to:one:document",
                decision=DecisionStatus.REJECTED,
                reason_code="UNSUPPORTED_SEMANTICS",
                reason="The quote does not support the claimed relation semantics.",
            ),
        ),
    )

    validate_review_coverage(
        manifest,
        entity_candidate_ids={"entity:document:one"},
        relation_candidate_ids={"relation:mapped_to:one:document"},
    )


def test_review_manifest_rejects_missing_candidate_decision() -> None:
    manifest = GraphReviewManifest(
        clean_tree_sha256="a" * 64,
        entity_candidates_sha256="b" * 64,
        relation_candidates_sha256="c" * 64,
        assistant_report_sha256="d" * 64,
        assistant_model_names=("DeepSeek-V4-Flash",),
        assistant_prompt_version="graph-review-v1-deepseek-json",
        review_policy_version="graph-review-v1",
        reviewer="codex-human-review-proxy",
        decisions=(
            CandidateDecision(
                candidate_kind=CandidateKind.ENTITY,
                candidate_id="entity:document:one",
                decision=DecisionStatus.APPROVED,
                reason_code="SUPPORTED_BY_EVIDENCE",
                reason="Entity type and identity are supported by the cited tree node.",
            ),
        ),
    )

    try:
        validate_review_coverage(
            manifest,
            entity_candidate_ids={"entity:document:one"},
            relation_candidate_ids={"relation:mapped_to:one:document"},
        )
    except ValueError as exc:
        assert "full candidate coverage" in str(exc)
    else:
        raise AssertionError("missing decisions must fail closed")


def test_build_reviewed_graph_maps_evidence_and_is_byte_stable(tmp_path: Path) -> None:
    paths = _write_build_inputs(tmp_path)

    first = build_reviewed_graph(
        clean_tree_path=paths["tree"],
        entity_candidates_path=paths["entities"],
        relation_candidates_path=paths["relations"],
        review_manifest_path=paths["review"],
        graph_output_path=paths["graph"],
        mapping_output_path=paths["mapping"],
        unresolved_output_path=paths["unresolved"],
        build_manifest_output_path=paths["manifest"],
        repository_root=tmp_path,
    )
    first_hashes = tuple(
        _sha256(paths[name]) for name in ("graph", "mapping", "unresolved", "manifest")
    )
    second = build_reviewed_graph(
        clean_tree_path=paths["tree"],
        entity_candidates_path=paths["entities"],
        relation_candidates_path=paths["relations"],
        review_manifest_path=paths["review"],
        graph_output_path=paths["graph"],
        mapping_output_path=paths["mapping"],
        unresolved_output_path=paths["unresolved"],
        build_manifest_output_path=paths["manifest"],
        repository_root=tmp_path,
    )

    graph = load_entity_graph(paths["graph"])
    assert len(graph.entities) == 4
    assert len(graph.relations) == 1
    assert all(item.review_status is ReviewStatus.APPROVED for item in graph.entities)
    assert graph.relations[0].review_status is ReviewStatus.APPROVED
    assert first.mapping.entity_mapping_count == 4
    assert first.mapping.relation_mapping_count == 1
    assert first.unresolved.unresolved_count == 0
    assert first.manifest.document_ids == (
        "vnu_qd_3079_2010",
        "vnu_qd_3626_2022",
        "vnu_qd_5115_2014",
    )
    assert second == first
    assert (
        tuple(_sha256(paths[name]) for name in ("graph", "mapping", "unresolved", "manifest"))
        == first_hashes
    )


def test_build_reviewed_graph_excludes_rejected_relation_from_retrieval(
    tmp_path: Path,
) -> None:
    paths = _write_build_inputs(tmp_path, reject_relation=True)

    result = build_reviewed_graph(
        clean_tree_path=paths["tree"],
        entity_candidates_path=paths["entities"],
        relation_candidates_path=paths["relations"],
        review_manifest_path=paths["review"],
        graph_output_path=paths["graph"],
        mapping_output_path=paths["mapping"],
        unresolved_output_path=paths["unresolved"],
        build_manifest_output_path=paths["manifest"],
        repository_root=tmp_path,
    )

    assert load_entity_graph(paths["graph"]).relations == ()
    assert result.mapping.relation_mapping_count == 0
    assert result.unresolved.unresolved_count == 1
    assert result.unresolved.items[0].candidate_id.startswith("relation:")


def test_build_reviewed_graph_excludes_relation_with_rejected_endpoint(
    tmp_path: Path,
) -> None:
    paths = _write_build_inputs(tmp_path)
    review = GraphReviewManifest.model_validate_json(paths["review"].read_text(encoding="utf-8"))
    decisions = tuple(
        decision.model_copy(
            update={
                "decision": DecisionStatus.REJECTED,
                "reason_code": "NOT_A_PROVISION",
                "reason": "The entity is not supported as a legal provision.",
            }
        )
        if decision.candidate_id == "entity:provision:article_1_3626"
        else decision
        for decision in review.decisions
    )
    paths["review"].write_text(
        review.model_copy(update={"decisions": decisions}).model_dump_json(by_alias=True),
        encoding="utf-8",
    )

    result = build_reviewed_graph(
        clean_tree_path=paths["tree"],
        entity_candidates_path=paths["entities"],
        relation_candidates_path=paths["relations"],
        review_manifest_path=paths["review"],
        graph_output_path=paths["graph"],
        mapping_output_path=paths["mapping"],
        unresolved_output_path=paths["unresolved"],
        build_manifest_output_path=paths["manifest"],
        repository_root=tmp_path,
    )

    assert load_entity_graph(paths["graph"]).relations == ()
    assert result.unresolved.unresolved_count == 2
    unresolved_by_id = {item.candidate_id: item for item in result.unresolved.items}
    relation = unresolved_by_id["relation:mapped_to:article_1_3626:document_3626"]
    assert relation.reason_code == "ENDPOINT_NOT_APPROVED"


class _ApprovingProvider:
    model = "DeepSeek-V4-Flash"

    def complete_json(self, messages: Sequence[ChatMessage]) -> str:
        payload = json.loads(messages[-1].content)
        return json.dumps(
            {
                "decisions": [
                    {
                        "candidateKind": item["candidateKind"],
                        "candidateId": item["candidateId"],
                        "decision": "APPROVED",
                        "reasonCode": "SUPPORTED_BY_EVIDENCE",
                        "reason": (
                            "The candidate semantics are directly supported by the "
                            "supplied evidence."
                        ),
                        "confidence": 0.97,
                    }
                    for item in payload["items"]
                ]
            },
            ensure_ascii=False,
        )


class _RecordingApprovingProvider(_ApprovingProvider):
    def __init__(self) -> None:
        self.messages: Sequence[ChatMessage] = ()

    def complete_json(self, messages: Sequence[ChatMessage]) -> str:
        self.messages = messages
        return super().complete_json(messages)


def test_second_pass_review_batches_cover_all_candidates(tmp_path: Path) -> None:
    paths = _write_build_inputs(tmp_path)

    batches = prepare_graph_review_batches(
        clean_tree_path=paths["tree"],
        entity_candidates_path=paths["entities"],
        relation_candidates_path=paths["relations"],
        batch_size=2,
    )
    results = tuple(GraphReviewAssistant(_ApprovingProvider()).review(batch) for batch in batches)

    assert len(batches) == 3
    assert sum(len(batch.items) for batch in batches) == 5
    assert sum(len(result.decisions) for result in results) == 5


def test_graph_review_v2_uses_canonical_entities_and_reviews_relations_only(
    tmp_path: Path,
) -> None:
    paths = _write_build_inputs(tmp_path)
    canonical_path = _write_v2_review_inputs(tmp_path, paths)

    batches = prepare_graph_review_batches(
        clean_tree_path=paths["tree"],
        canonical_entity_set_path=canonical_path,
        relation_candidates_path=paths["relations"],
        batch_size=2,
    )

    assert sum(len(batch.items) for batch in batches) == 1
    assert all(
        item.candidate_kind is CandidateKind.RELATION for batch in batches for item in batch.items
    )
    assert all(batch.schema_version == "2.0" for batch in batches)


def test_graph_review_v2_prompt_enforces_regulates_policy(tmp_path: Path) -> None:
    paths = _write_build_inputs(tmp_path)
    batch = prepare_graph_review_batches(
        clean_tree_path=paths["tree"],
        entity_candidates_path=paths["entities"],
        relation_candidates_path=paths["relations"],
        batch_size=8,
    )[-1].model_copy(update={"schema_version": "2.0"})
    provider = _RecordingApprovingProvider()

    GraphReviewAssistant(provider, prompt_version=GRAPH_REVIEW_PROMPT_VERSION_V2).review(batch)

    assert "REGULATES" in provider.messages[0].content
    assert "quyền, nghĩa vụ" in provider.messages[0].content


def test_graph_review_v2_config_requires_canonical_and_redirect_sources() -> None:
    config = GraphReviewConfig.model_validate(
        {
            "schemaVersion": "2.0",
            "cleanTreePath": "data/processed/clean-tree.json",
            "sourceGraphPath": "data/processed/clean-graph.json",
            "canonicalEntitySetPath": ("data/graph_extraction/canonical-entities-v2.json"),
            "entityRedirectsPath": "data/graph_extraction/entity-redirects-v2.json",
            "relationCandidatesPath": ("data/graph_extraction/relation-candidates-v6.json"),
            "proposalReportPath": ("data/graph_extraction/graph-review-proposals-v4.json"),
            "finalReviewPath": "data/graph_extraction/graph-review-final-v4.json",
            "graphOutputPath": "data/processed/clean-graph-v2.json",
            "mappingOutputPath": "data/processed/entity-tree-mapping-v2.json",
            "unresolvedOutputPath": "data/reports/graph-unresolved-v2.json",
            "buildManifestOutputPath": ("data/processed/clean-graph-v2.manifest.json"),
            "precisionSamplePath": ("data/graph_extraction/regulates-precision-sample-v1.json"),
            "precisionJudgmentsPath": (
                "data/graph_extraction/regulates-precision-judgments-v1.json"
            ),
            "precisionReportPath": "data/reports/regulates-precision-v2.json",
            "promptVersion": GRAPH_REVIEW_PROMPT_VERSION_V2,
        }
    )

    assert config.entity_candidates_path is None
    assert config.source_graph_path == Path("data/processed/clean-graph.json")
    assert config.canonical_entity_set_path == Path(
        "data/graph_extraction/canonical-entities-v2.json"
    )
    assert config.entity_source_path == config.canonical_entity_set_path


def test_graph_review_v3_config_requires_hash_bound_repair_sources() -> None:
    config = GraphReviewConfig.model_validate(
        {
            "schemaVersion": "3.0",
            "cleanTreePath": "data/processed/clean-tree.json",
            "sourceGraphPath": "data/processed/clean-graph-v2.json",
            "sourceMappingPath": "data/processed/entity-tree-mapping-v2.json",
            "sourceUnresolvedPath": "data/reports/graph-unresolved-v2.json",
            "canonicalEntitySetPath": "data/graph_extraction/canonical-entities-v2.json",
            "relationCandidatesPath": "data/graph_extraction/relation-repair-candidates-v1.json",
            "repairExtractionReportPath": "data/graph_extraction/relation-repair-full-v4.json",
            "proposalReportPath": "data/graph_extraction/graph-repair-review-proposals-v1.json",
            "finalReviewPath": "data/graph_extraction/graph-repair-review-final-v1.json",
            "graphOutputPath": "data/processed/clean-graph-v3.json",
            "mappingOutputPath": "data/processed/entity-tree-mapping-v3.json",
            "unresolvedOutputPath": "data/reports/graph-unresolved-v3.json",
            "repairDispositionOutputPath": "data/reports/graph-repair-dispositions-v1.json",
            "buildManifestOutputPath": "data/processed/clean-graph-v3.manifest.json",
            "promptVersion": GRAPH_REVIEW_PROMPT_VERSION_V2,
        }
    )

    assert config.entity_redirects_path is None
    assert config.repair_disposition_output_path == Path(
        "data/reports/graph-repair-dispositions-v1.json"
    )


def test_graph_review_v4_config_requires_identity_source_manifest() -> None:
    config = GraphReviewConfig.model_validate(
        {
            "schemaVersion": "4.0",
            "cleanTreePath": "data/processed/clean-tree.json",
            "sourceGraphPath": "data/graph_extraction/entity-identity-source-v4.json",
            "identitySourceManifestPath": (
                "data/graph_extraction/entity-identity-source-v4.manifest.json"
            ),
            "canonicalEntitySetPath": ("data/graph_extraction/canonical-entities-v4.json"),
            "entityRedirectsPath": "data/graph_extraction/entity-redirects-v4.json",
            "relationCandidatesPath": ("data/graph_extraction/relation-candidates-v4.json"),
            "proposalReportPath": ("data/graph_extraction/graph-review-proposals-v4-full.json"),
            "finalReviewPath": ("data/graph_extraction/graph-review-final-v4-full.json"),
            "graphOutputPath": "data/processed/clean-graph-v4.json",
            "mappingOutputPath": "data/processed/entity-tree-mapping-v4.json",
            "unresolvedOutputPath": "data/reports/graph-unresolved-v4.json",
            "buildManifestOutputPath": ("data/processed/clean-graph-v4.manifest.json"),
            "precisionSamplePath": ("data/graph_extraction/regulates-precision-sample-v4.json"),
            "precisionJudgmentsPath": (
                "data/graph_extraction/regulates-precision-judgments-v4.json"
            ),
            "precisionReportPath": "data/reports/regulates-precision-v4.json",
            "promptVersion": GRAPH_REVIEW_PROMPT_VERSION_V2,
        }
    )

    assert config.identity_source_manifest_path == Path(
        "data/graph_extraction/entity-identity-source-v4.manifest.json"
    )
    assert config.source_graph_path == Path("data/graph_extraction/entity-identity-source-v4.json")


def test_graph_review_v2_report_hashes_canonical_source_and_prompt(
    tmp_path: Path,
) -> None:
    paths = _write_build_inputs(tmp_path)
    canonical_path = _write_v2_review_inputs(tmp_path, paths)
    report_path = tmp_path / "data/graph_extraction/graph-review-proposals-v4.json"
    batches = prepare_graph_review_batches(
        clean_tree_path=paths["tree"],
        canonical_entity_set_path=canonical_path,
        relation_candidates_path=paths["relations"],
        batch_size=2,
    )

    report = run_graph_review(
        batches=batches,
        clean_tree_path=paths["tree"],
        canonical_entity_set_path=canonical_path,
        relation_candidates_path=paths["relations"],
        output_path=report_path,
        assistant=GraphReviewAssistant(
            _ApprovingProvider(), prompt_version=GRAPH_REVIEW_PROMPT_VERSION_V2
        ),
        model_name="DeepSeek-V4-Flash",
        prompt_version=GRAPH_REVIEW_PROMPT_VERSION_V2,
    )

    assert report.schema_version == "2.0"
    assert report.entity_candidates_sha256 is None
    assert report.canonical_entity_set_sha256 == _sha256(canonical_path)
    assert report.prompt_version == GRAPH_REVIEW_PROMPT_VERSION_V2
    assert all(result.prompt_version == GRAPH_REVIEW_PROMPT_VERSION_V2 for result in report.results)


def test_finalize_graph_review_v2_covers_relations_without_rereviewing_entities(
    tmp_path: Path,
) -> None:
    paths = _write_build_inputs(tmp_path)
    canonical_path = _write_v2_review_inputs(tmp_path, paths)
    proposal_path = tmp_path / "data/graph_extraction/graph-review-proposals-v4.json"
    final_path = tmp_path / "data/graph_extraction/graph-review-final-v4.json"
    batches = prepare_graph_review_batches(
        clean_tree_path=paths["tree"],
        canonical_entity_set_path=canonical_path,
        relation_candidates_path=paths["relations"],
        batch_size=2,
    )
    run_graph_review(
        batches=batches,
        clean_tree_path=paths["tree"],
        canonical_entity_set_path=canonical_path,
        relation_candidates_path=paths["relations"],
        output_path=proposal_path,
        assistant=GraphReviewAssistant(
            _ApprovingProvider(), prompt_version=GRAPH_REVIEW_PROMPT_VERSION_V2
        ),
        model_name="DeepSeek-V4-Flash",
        prompt_version=GRAPH_REVIEW_PROMPT_VERSION_V2,
    )

    final = finalize_graph_review(
        proposal_report_path=proposal_path,
        canonical_entity_set_path=canonical_path,
        relation_candidates_path=paths["relations"],
        output_path=final_path,
        reviewer="codex-human-review-proxy",
        confirmed=True,
    )

    assert final.schema_version == "2.0"
    assert final.entity_candidates_sha256 is None
    assert final.canonical_entity_set_sha256 == _sha256(canonical_path)
    assert all(decision.candidate_kind is CandidateKind.RELATION for decision in final.decisions)
    assert final.review_policy_version == "graph-review-v2"


def test_build_reviewed_graph_v2_assigns_retrieval_only_without_semantic_edges(
    tmp_path: Path,
) -> None:
    paths = _write_build_inputs(tmp_path)
    canonical_path = _write_v2_review_inputs(tmp_path, paths)
    proposal_path = tmp_path / "data/graph_extraction/graph-review-proposals-v4.json"
    final_path = tmp_path / "data/graph_extraction/graph-review-final-v4.json"
    batches = prepare_graph_review_batches(
        clean_tree_path=paths["tree"],
        canonical_entity_set_path=canonical_path,
        relation_candidates_path=paths["relations"],
        batch_size=2,
    )
    run_graph_review(
        batches=batches,
        clean_tree_path=paths["tree"],
        canonical_entity_set_path=canonical_path,
        relation_candidates_path=paths["relations"],
        output_path=proposal_path,
        assistant=GraphReviewAssistant(
            _ApprovingProvider(), prompt_version=GRAPH_REVIEW_PROMPT_VERSION_V2
        ),
        model_name="DeepSeek-V4-Flash",
        prompt_version=GRAPH_REVIEW_PROMPT_VERSION_V2,
    )
    finalize_graph_review(
        proposal_report_path=proposal_path,
        canonical_entity_set_path=canonical_path,
        relation_candidates_path=paths["relations"],
        output_path=final_path,
        reviewer="codex-human-review-proxy",
        confirmed=True,
    )
    precision_path = _write_passing_precision_report(
        tmp_path, relation_path=paths["relations"], review_path=final_path
    )
    graph_path = tmp_path / "data/processed/clean-graph-v2.json"
    mapping_path = tmp_path / "data/processed/entity-tree-mapping-v2.json"
    unresolved_path = tmp_path / "data/reports/graph-unresolved-v2.json"
    manifest_path = tmp_path / "data/processed/clean-graph-v2.manifest.json"

    result = build_reviewed_graph_v2(
        clean_tree_path=paths["tree"],
        source_graph_path=paths["source_graph"],
        canonical_entity_set_path=canonical_path,
        entity_redirects_path=paths["redirects"],
        relation_candidates_path=paths["relations"],
        review_manifest_path=final_path,
        precision_review_path=precision_path,
        graph_output_path=graph_path,
        mapping_output_path=mapping_path,
        unresolved_output_path=unresolved_path,
        build_manifest_output_path=manifest_path,
        repository_root=tmp_path,
    )

    assert result.graph.schema_version == "2.0"
    assert all(
        entity.participation_status is EntityParticipationStatus.RETRIEVAL_ONLY
        for entity in result.graph.entities
    )
    assert result.mapping.entity_mapping_count == len(result.graph.entities)
    assert result.mapping.relation_mapping_count == len(result.graph.relations)
    assert result.manifest.canonical_entity_set_sha256 == _sha256(canonical_path)
    assert result.manifest.entity_redirects_sha256 == _sha256(paths["redirects"])
    assert result.manifest.regulates_precision_review_sha256 == _sha256(precision_path)

    precision = RegulatesPrecisionReport.model_validate_json(
        precision_path.read_text(encoding="utf-8")
    )
    precision_path.write_text(
        precision.model_copy(update={"relation_candidates_sha256": "f" * 64}).model_dump_json(
            by_alias=True
        ),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="passing hash-bound"):
        build_reviewed_graph_v2(
            clean_tree_path=paths["tree"],
            source_graph_path=paths["source_graph"],
            canonical_entity_set_path=canonical_path,
            entity_redirects_path=paths["redirects"],
            relation_candidates_path=paths["relations"],
            review_manifest_path=final_path,
            precision_review_path=precision_path,
            graph_output_path=graph_path,
            mapping_output_path=mapping_path,
            unresolved_output_path=unresolved_path,
            build_manifest_output_path=manifest_path,
            repository_root=tmp_path,
        )


def test_build_reviewed_graph_v4_requires_closed_identity_source_provenance(
    tmp_path: Path,
) -> None:
    paths = _write_build_inputs(tmp_path)
    canonical_path = _write_v2_review_inputs(tmp_path, paths)
    identity_source_path = tmp_path / "data/graph_extraction/entity-identity-source-v4.json"
    identity_source = load_entity_graph(paths["source_graph"]).model_copy(
        update={"schema_version": "4.0"}
    )
    write_entity_graph(identity_source_path, identity_source)
    identity_source_hash = _sha256(identity_source_path)

    canonical = CanonicalEntitySet.model_validate_json(
        canonical_path.read_text(encoding="utf-8")
    ).model_copy(update={"source_graph_sha256": identity_source_hash})
    canonical_path.write_text(canonical.model_dump_json(by_alias=True), encoding="utf-8")
    redirects = EntityRedirectMap.model_validate_json(
        paths["redirects"].read_text(encoding="utf-8")
    ).model_copy(update={"source_graph_sha256": identity_source_hash})
    paths["redirects"].write_text(redirects.model_dump_json(by_alias=True), encoding="utf-8")
    relation_set = RelationCandidateSet.model_validate_json(
        paths["relations"].read_text(encoding="utf-8")
    ).model_copy(update={"canonical_entity_set_sha256": _sha256(canonical_path)})
    paths["relations"].write_text(
        relation_set.model_dump_json(by_alias=True, exclude_none=True),
        encoding="utf-8",
    )
    identity_manifest_path = (
        tmp_path / "data/graph_extraction/entity-identity-source-v4.manifest.json"
    )
    identity_manifest = EntityIdentitySourceManifestV4(
        clean_tree_sha256=identity_source.clean_tree_sha256,
        base_canonical_sha256="1" * 64,
        candidate_set_sha256="2" * 64,
        disposition_set_sha256="3" * 64,
        semantic_review_sha256="4" * 64,
        output_graph_sha256=identity_source_hash,
        base_entity_count=len(identity_source.entities),
        retained_base_entity_count=len(identity_source.entities),
        retired_base_entity_count=0,
        approved_candidate_count=0,
        rejected_candidate_count=0,
        exact_id_merge_count=0,
        output_entity_count=len(identity_source.entities),
        unresolved_disposition_count=0,
    )
    identity_manifest_path.write_text(
        identity_manifest.model_dump_json(by_alias=True), encoding="utf-8"
    )

    proposal_path = tmp_path / "data/graph_extraction/graph-review-proposals-v4.json"
    final_path = tmp_path / "data/graph_extraction/graph-review-final-v4.json"
    batches = prepare_graph_review_batches(
        clean_tree_path=paths["tree"],
        canonical_entity_set_path=canonical_path,
        relation_candidates_path=paths["relations"],
        batch_size=2,
    )
    run_graph_review(
        batches=batches,
        clean_tree_path=paths["tree"],
        canonical_entity_set_path=canonical_path,
        relation_candidates_path=paths["relations"],
        output_path=proposal_path,
        assistant=GraphReviewAssistant(
            _ApprovingProvider(), prompt_version=GRAPH_REVIEW_PROMPT_VERSION_V2
        ),
        model_name="DeepSeek-V4-Flash",
        prompt_version=GRAPH_REVIEW_PROMPT_VERSION_V2,
    )
    finalize_graph_review(
        proposal_report_path=proposal_path,
        canonical_entity_set_path=canonical_path,
        relation_candidates_path=paths["relations"],
        output_path=final_path,
        reviewer="codex-human-review-proxy",
        confirmed=True,
    )
    precision_path = _write_passing_precision_report(
        tmp_path, relation_path=paths["relations"], review_path=final_path
    )

    result = build_reviewed_graph_v4(
        clean_tree_path=paths["tree"],
        identity_source_graph_path=identity_source_path,
        identity_source_manifest_path=identity_manifest_path,
        canonical_entity_set_path=canonical_path,
        entity_redirects_path=paths["redirects"],
        relation_candidates_path=paths["relations"],
        review_manifest_path=final_path,
        precision_review_path=precision_path,
        graph_output_path=tmp_path / "data/processed/clean-graph-v4.json",
        mapping_output_path=(tmp_path / "data/processed/entity-tree-mapping-v4.json"),
        unresolved_output_path=tmp_path / "data/reports/graph-unresolved-v4.json",
        build_manifest_output_path=(tmp_path / "data/processed/clean-graph-v4.manifest.json"),
        repository_root=tmp_path,
    )

    assert result.graph.schema_version == "4.0"
    assert result.mapping.schema_version == "4.0"
    assert result.manifest.schema_version == "4.0"
    assert result.manifest.identity_source_manifest_sha256 == _sha256(identity_manifest_path)

    identity_manifest_path.write_text(
        identity_manifest.model_copy(update={"unresolved_disposition_count": 1}).model_dump_json(
            by_alias=True
        ),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="unresolved dispositions"):
        build_reviewed_graph_v4(
            clean_tree_path=paths["tree"],
            identity_source_graph_path=identity_source_path,
            identity_source_manifest_path=identity_manifest_path,
            canonical_entity_set_path=canonical_path,
            entity_redirects_path=paths["redirects"],
            relation_candidates_path=paths["relations"],
            review_manifest_path=final_path,
            precision_review_path=precision_path,
            graph_output_path=tmp_path / "data/processed/clean-graph-v4.json",
            mapping_output_path=(tmp_path / "data/processed/entity-tree-mapping-v4.json"),
            unresolved_output_path=(tmp_path / "data/reports/graph-unresolved-v4.json"),
            build_manifest_output_path=(tmp_path / "data/processed/clean-graph-v4.manifest.json"),
            repository_root=tmp_path,
        )


def test_build_reviewed_graph_v3_adds_only_reviewed_repair_relations(
    tmp_path: Path,
) -> None:
    paths = _write_build_inputs(tmp_path)
    canonical_path = _write_v2_review_inputs(tmp_path, paths)
    source_graph = load_entity_graph(paths["source_graph"])
    source_graph_path = tmp_path / "data/processed/clean-graph-v2.json"
    write_entity_graph(
        source_graph_path,
        source_graph.model_copy(
            update={
                "schema_version": "2.0",
                "entities": tuple(
                    entity.model_copy(
                        update={"participation_status": (EntityParticipationStatus.RETRIEVAL_ONLY)}
                    )
                    for entity in source_graph.entities
                ),
            }
        ),
    )
    source_mapping_path = tmp_path / "data/processed/entity-tree-mapping-v2.json"
    source_mapping = TreeMappingArtifact(
        schema_version="2.0",
        clean_tree_sha256=source_graph.clean_tree_sha256,
        entity_mapping_count=len(source_graph.entities),
        relation_mapping_count=0,
        entity_mappings=tuple(
            EntityTreeMapping(
                entity_id=entity.entity_id,
                supporting_node_ids=tuple(
                    sorted({evidence.node_id for evidence in entity.evidence})
                ),
            )
            for entity in sorted(source_graph.entities, key=lambda item: item.entity_id)
        ),
    )
    source_mapping_path.write_text(source_mapping.model_dump_json(by_alias=True), encoding="utf-8")
    source_unresolved_path = tmp_path / "data/reports/graph-unresolved-v2.json"
    source_unresolved_path.parent.mkdir(parents=True, exist_ok=True)
    source_unresolved_path.write_text(
        GraphUnresolvedReport(
            schema_version="2.0",
            clean_tree_sha256=source_graph.clean_tree_sha256,
            unresolved_count=0,
        ).model_dump_json(by_alias=True),
        encoding="utf-8",
    )

    relation_set = RelationCandidateSet.model_validate_json(
        paths["relations"].read_text(encoding="utf-8")
    )
    repair_relation = relation_set.candidates[0].relation
    target_ids = tuple(f"relation-repair:{index}" for index in range(6))
    repair_results = tuple(
        RelationExtractionResult(
            context_id=context_id,
            model_name="DeepSeek-V4-Flash",
            prompt_version=RELATION_EXTRACTION_PROMPT_VERSION_V3,
            relations=(repair_relation,) if index == 0 else (),
            dispositions=(
                RelationAuditDisposition(
                    entity_id=(
                        repair_relation.source_entity_id
                        if index == 0
                        else repair_relation.target_entity_id
                    ),
                    decision=(
                        RelationDispositionDecision.PROPOSED_RELATION
                        if index == 0
                        else RelationDispositionDecision.NO_VALID_RELATION
                    ),
                    reason=(
                        "The provision has one directly supported document mapping."
                        if index == 0
                        else "No valid relation is supported by the supplied local context."
                    ),
                ),
            ),
        )
        for index, context_id in enumerate(target_ids)
    )
    repair_report = RelationExtractionReport(
        schema_version="2.0",
        clean_tree_sha256=source_graph.clean_tree_sha256,
        canonical_entity_set_sha256=_sha256(canonical_path),
        config_sha256="a" * 64,
        batch_sha256="b" * 64,
        manifest_sha256="c" * 64,
        model_name="DeepSeek-V4-Flash",
        prompt_version=RELATION_EXTRACTION_PROMPT_VERSION_V3,
        run_kind=RelationRunKind.FULL,
        target_context_ids=target_ids,
        successful_context_count=len(target_ids),
        failed_context_count=0,
        completed=True,
        results=repair_results,
    )
    repair_report_path = tmp_path / "data/graph_extraction/relation-repair-full.json"
    repair_report_path.write_text(repair_report.model_dump_json(by_alias=True), encoding="utf-8")
    relation_set = relation_set.model_copy(
        update={"extraction_report_sha256": _sha256(repair_report_path)}
    )
    paths["relations"].write_text(
        relation_set.model_dump_json(by_alias=True, exclude_none=True), encoding="utf-8"
    )

    proposal_path = tmp_path / "data/graph_extraction/graph-repair-proposals.json"
    final_path = tmp_path / "data/graph_extraction/graph-repair-final.json"
    batches = prepare_graph_review_batches(
        clean_tree_path=paths["tree"],
        canonical_entity_set_path=canonical_path,
        relation_candidates_path=paths["relations"],
    )
    run_graph_review(
        batches=batches,
        clean_tree_path=paths["tree"],
        canonical_entity_set_path=canonical_path,
        relation_candidates_path=paths["relations"],
        output_path=proposal_path,
        assistant=GraphReviewAssistant(
            _ApprovingProvider(), prompt_version=GRAPH_REVIEW_PROMPT_VERSION_V2
        ),
        model_name="DeepSeek-V4-Flash",
        prompt_version=GRAPH_REVIEW_PROMPT_VERSION_V2,
    )
    finalize_graph_review(
        proposal_report_path=proposal_path,
        canonical_entity_set_path=canonical_path,
        relation_candidates_path=paths["relations"],
        output_path=final_path,
        reviewer="codex-human-review-proxy",
        confirmed=True,
    )
    graph_path = tmp_path / "data/processed/clean-graph-v3.json"
    mapping_path = tmp_path / "data/processed/entity-tree-mapping-v3.json"
    unresolved_path = tmp_path / "data/reports/graph-unresolved-v3.json"
    disposition_path = tmp_path / "data/reports/graph-repair-dispositions-v1.json"
    manifest_path = tmp_path / "data/processed/clean-graph-v3.manifest.json"

    result = build_reviewed_graph_v3(
        clean_tree_path=paths["tree"],
        source_graph_path=source_graph_path,
        source_mapping_path=source_mapping_path,
        source_unresolved_path=source_unresolved_path,
        canonical_entity_set_path=canonical_path,
        relation_candidates_path=paths["relations"],
        review_manifest_path=final_path,
        repair_extraction_report_path=repair_report_path,
        graph_output_path=graph_path,
        mapping_output_path=mapping_path,
        unresolved_output_path=unresolved_path,
        repair_disposition_output_path=disposition_path,
        build_manifest_output_path=manifest_path,
        repository_root=tmp_path,
    )

    assert result.graph.schema_version == "3.0"
    assert len(result.graph.relations) == 1
    assert result.graph.relations[0].review_status is ReviewStatus.APPROVED
    assert result.mapping.relation_mapping_count == 1
    assert result.repair_dispositions is not None
    assert result.repair_dispositions.disposition_count == 6
    assert result.repair_dispositions.proposed_relation_count == 1
    assert result.manifest.base_relation_count == 0
    assert result.manifest.added_relation_count == 1


def test_regulates_precision_sample_is_deterministic_and_stratified(
    tmp_path: Path,
) -> None:
    paths = _write_build_inputs(tmp_path)
    canonical_path = _write_v2_review_inputs(tmp_path, paths)
    relation_set = RelationCandidateSet.model_validate_json(
        paths["relations"].read_text(encoding="utf-8")
    )
    base = relation_set.candidates[0].relation
    candidates = tuple(
        ConsolidatedRelationCandidate(
            relation=base.model_copy(
                update={
                    "relation_id": f"relation:regulates:{index:02d}",
                    "relation_type": RelationType.REGULATES,
                    "confidence": confidence,
                    "evidence": (SupportingEvidence(node_id=node_id, quote=f"Evidence {index}"),),
                }
            ),
            source_context_ids=(f"context:{index:02d}",),
        )
        for index, (node_id, confidence) in enumerate(
            (
                ("node:vnu_qd_3079_2010", 0.75),
                ("node:vnu_qd_3079_2010", 0.85),
                ("node:vnu_qd_5115_2014", 0.95),
                ("node:vnu_qd_5115_2014", 0.75),
                ("node:vnu_qd_3626_2022:attached_regulation:article_1", 0.85),
                ("node:vnu_qd_3626_2022:attached_regulation:article_1", 0.95),
            )
        )
    )
    relation_set = relation_set.model_copy(
        update={
            "schema_version": "2.0",
            "entity_candidates_sha256": None,
            "canonical_entity_set_sha256": _sha256(canonical_path),
            "raw_candidate_count": len(candidates),
            "candidate_count": len(candidates),
            "candidates": tuple(sorted(candidates, key=lambda item: item.relation.relation_id)),
        }
    )
    paths["relations"].write_text(
        relation_set.model_dump_json(by_alias=True, exclude_none=True), encoding="utf-8"
    )
    review = GraphReviewManifest(
        schema_version="2.0",
        clean_tree_sha256=_sha256(paths["tree"]),
        canonical_entity_set_sha256=_sha256(canonical_path),
        relation_candidates_sha256=_sha256(paths["relations"]),
        assistant_report_sha256="a" * 64,
        assistant_model_names=("DeepSeek-V4-Flash",),
        assistant_prompt_version=GRAPH_REVIEW_PROMPT_VERSION_V2,
        review_policy_version="graph-review-v2",
        reviewer="codex-human-review-proxy",
        decisions=tuple(
            CandidateDecision(
                candidate_kind=CandidateKind.RELATION,
                candidate_id=item.relation.relation_id,
                decision=DecisionStatus.APPROVED,
                reason_code="DIRECT_NORMATIVE_EFFECT",
                reason="Evidence states a direct normative effect.",
            )
            for item in candidates
        ),
    )
    final_path = tmp_path / "data/graph_extraction/graph-review-final-v4.json"
    final_path.write_text(review.model_dump_json(by_alias=True), encoding="utf-8")
    first_path = tmp_path / "data/graph_extraction/regulates-sample-a.json"
    second_path = tmp_path / "data/graph_extraction/regulates-sample-b.json"

    first = prepare_regulates_precision_sample(
        clean_tree_path=paths["tree"],
        relation_candidates_path=paths["relations"],
        review_manifest_path=final_path,
        output_path=first_path,
        repository_root=tmp_path,
        requested_sample_size=6,
    )
    second = prepare_regulates_precision_sample(
        clean_tree_path=paths["tree"],
        relation_candidates_path=paths["relations"],
        review_manifest_path=final_path,
        output_path=second_path,
        repository_root=tmp_path,
        requested_sample_size=6,
    )

    assert first == second
    assert first_path.read_bytes() == second_path.read_bytes()
    assert first.sample_count == 6
    assert {item.document_id for item in first.items} == {
        "vnu_qd_3079_2010",
        "vnu_qd_3626_2022",
        "vnu_qd_5115_2014",
    }
    assert {item.confidence_band for item in first.items} == {"LOW", "MEDIUM", "HIGH"}


def test_regulates_precision_report_requires_exact_coverage_and_95_percent(
    tmp_path: Path,
) -> None:
    sample_path = tmp_path / "data/graph_extraction/regulates-precision-sample-v1.json"
    sample_path.parent.mkdir(parents=True)
    sample_payload = {
        "schemaVersion": "1.0",
        "cleanTreeSha256": "a" * 64,
        "relationCandidatesSha256": "b" * 64,
        "reviewManifestSha256": "c" * 64,
        "samplingVersion": "regulates-stratified-v1",
        "requestedSampleSize": 20,
        "approvedPopulationCount": 20,
        "sampleCount": 20,
        "strata": [
            {
                "documentId": "vnu_qd_3626_2022",
                "confidenceBand": "HIGH",
                "populationCount": 20,
                "sampleCount": 20,
            }
        ],
        "items": [
            {
                "candidateId": f"relation:regulates:{index:02d}",
                "documentId": "vnu_qd_3626_2022",
                "confidenceBand": "HIGH",
                "confidence": 0.95,
                "sourceEntityId": "entity:provision:1",
                "targetEntityId": "entity:concept:1",
                "evidence": [{"nodeId": "node:1", "quote": "direct rule"}],
            }
            for index in range(20)
        ],
    }
    _write_json(sample_path, sample_payload)
    judgments_path = tmp_path / "data/graph_extraction/regulates-precision-judgments-v1.json"
    judgments = RegulatesPrecisionJudgmentSet(
        sample_sha256=_sha256(sample_path),
        reviewer="codex-human-review-proxy",
        judgments=tuple(
            RegulatesPrecisionJudgment(
                candidate_id=f"relation:regulates:{index:02d}",
                is_correct=index != 0,
                reason_code=("DIRECT_NORMATIVE_EFFECT" if index else "NO_DIRECT_EFFECT"),
                reason=("Direct normative effect." if index else "Only co-occurrence."),
            )
            for index in range(20)
        ),
    )
    judgments_path.write_text(judgments.model_dump_json(by_alias=True), encoding="utf-8")
    report_path = tmp_path / "data/reports/regulates-precision-v2.json"

    report = finalize_regulates_precision_review(
        sample_path=sample_path,
        judgments_path=judgments_path,
        output_path=report_path,
        repository_root=tmp_path,
        confirmed=True,
    )

    assert report.precision == 0.95
    assert report.passed is True
    assert report.correct_count == 19
    assert report.incorrect_count == 1


class _MissingDecisionProvider:
    model = "DeepSeek-V4-Flash"

    def complete_json(self, messages: Sequence[ChatMessage]) -> str:
        payload = json.loads(messages[-1].content)
        item = payload["items"][0]
        return json.dumps(
            {
                "decisions": [
                    {
                        "candidateKind": item["candidateKind"],
                        "candidateId": item["candidateId"],
                        "decision": "APPROVED",
                        "reasonCode": "SUPPORTED_BY_EVIDENCE",
                        "reason": "Only one candidate was returned.",
                        "confidence": 0.9,
                    }
                ]
            }
        )


def test_second_pass_review_rejects_partial_model_output(tmp_path: Path) -> None:
    paths = _write_build_inputs(tmp_path)
    batch = prepare_graph_review_batches(
        clean_tree_path=paths["tree"],
        entity_candidates_path=paths["entities"],
        relation_candidates_path=paths["relations"],
        batch_size=8,
    )[0]

    try:
        GraphReviewAssistant(_MissingDecisionProvider()).review(batch)
    except GraphReviewResponseError as exc:
        assert "exact candidate coverage" in str(exc)
    else:
        raise AssertionError("partial LLM review output must fail closed")


def test_graph_review_checkpoints_and_final_manifest_are_hash_bound(
    tmp_path: Path,
) -> None:
    paths = _write_build_inputs(tmp_path)
    report_path = tmp_path / "data/graph_extraction/graph-review-proposals.json"
    final_path = tmp_path / "data/graph_extraction/graph-review-final.json"
    override_path = tmp_path / "data/graph_extraction/graph-review-overrides.json"
    batches = prepare_graph_review_batches(
        clean_tree_path=paths["tree"],
        entity_candidates_path=paths["entities"],
        relation_candidates_path=paths["relations"],
        batch_size=2,
    )
    assistant = GraphReviewAssistant(_ApprovingProvider())

    partial = run_graph_review(
        batches=batches,
        clean_tree_path=paths["tree"],
        entity_candidates_path=paths["entities"],
        relation_candidates_path=paths["relations"],
        output_path=report_path,
        assistant=assistant,
        model_name="DeepSeek-V4-Flash",
        limit=1,
    )
    complete = run_graph_review(
        batches=batches,
        clean_tree_path=paths["tree"],
        entity_candidates_path=paths["entities"],
        relation_candidates_path=paths["relations"],
        output_path=report_path,
        assistant=assistant,
        model_name="DeepSeek-V4-Flash",
        max_concurrency=2,
    )
    _write_json(
        override_path,
        {
            "schemaVersion": "1.0",
            "assistantReportSha256": _sha256(report_path),
            "reviewer": "codex-human-review-proxy",
            "overrides": [
                {
                    "candidateKind": "ENTITY",
                    "candidateId": "entity:provision:article_1_3626",
                    "decision": "REJECTED",
                    "reasonCode": "NOT_A_PROVISION",
                    "reason": "The reviewer found that this is not a provision.",
                }
            ],
        },
    )
    final = finalize_graph_review(
        proposal_report_path=report_path,
        entity_candidates_path=paths["entities"],
        relation_candidates_path=paths["relations"],
        output_path=final_path,
        reviewer="codex-human-review-proxy",
        confirmed=True,
        override_set_path=override_path,
    )

    assert not partial.completed
    assert partial.successful_batch_count == 1
    assert complete.completed
    assert complete.failed_batch_count == 0
    assert len(final.decisions) == 5
    assert final.assistant_report_sha256 == _sha256(report_path)
    assert final.review_overrides_sha256 == _sha256(override_path)
    overridden = next(
        decision
        for decision in final.decisions
        if decision.candidate_id == "entity:provision:article_1_3626"
    )
    assert overridden.decision is DecisionStatus.REJECTED
