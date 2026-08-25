import hashlib
import json
from collections.abc import Sequence
from pathlib import Path

from edu_law_rag.entity_candidates import (
    ConsolidatedEntityCandidate,
    EntityCandidateSet,
)
from edu_law_rag.graph import (
    EntityType,
    GraphEntity,
    GraphRelation,
    RelationType,
    ReviewStatus,
    SupportingEvidence,
    load_entity_graph,
)
from edu_law_rag.graph_build import (
    CandidateDecision,
    CandidateKind,
    DecisionStatus,
    GraphReviewManifest,
    build_reviewed_graph,
    validate_review_coverage,
)
from edu_law_rag.graph_review import (
    GraphReviewAssistant,
    GraphReviewResponseError,
    finalize_graph_review,
    prepare_graph_review_batches,
    run_graph_review,
)
from edu_law_rag.llm_provider import ChatMessage
from edu_law_rag.relation_candidates import (
    ConsolidatedRelationCandidate,
    RelationCandidateSet,
)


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
                    SupportingEvidence(
                        node_id=f"node:{document_id}", quote=document_number
                    ),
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
            decision=(
                DecisionStatus.REJECTED if reject_relation else DecisionStatus.APPROVED
            ),
            reason_code=(
                "UNSUPPORTED_SEMANTICS" if reject_relation else "SUPPORTED_BY_EVIDENCE"
            ),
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
        _sha256(paths[name])
        for name in ("graph", "mapping", "unresolved", "manifest")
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
    assert tuple(
        _sha256(paths[name])
        for name in ("graph", "mapping", "unresolved", "manifest")
    ) == first_hashes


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
    review = GraphReviewManifest.model_validate_json(
        paths["review"].read_text(encoding="utf-8")
    )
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
        review.model_copy(update={"decisions": decisions}).model_dump_json(
            by_alias=True
        ),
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
    relation = unresolved_by_id[
        "relation:mapped_to:article_1_3626:document_3626"
    ]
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
