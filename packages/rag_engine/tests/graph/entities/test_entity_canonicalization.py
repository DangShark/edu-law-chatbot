from __future__ import annotations

import hashlib
from pathlib import Path

import pytest
from edu_law_eval.legacy_retrieval.hierarchical.retriever import EntityAliasResolver
from edu_law_rag.graph.entities.canonicalization import (
    EntityRejection,
    EntityResolutionOverrideSet,
    finalize_entity_resolution_review,
    publish_canonical_entity_set,
    write_canonical_target_overrides,
)
from edu_law_rag.graph.entities.resolution import (
    ENTITY_RESOLUTION_PROMPT_VERSION,
    EntityIdentityCase,
    EntityIdentityCaseKind,
    EntityIdentityManifest,
    EntityMergeProposal,
    EntityResolutionDecision,
    EntityResolutionResult,
    IdentityCaseEntity,
    IdentitySupportingNode,
)
from edu_law_rag.graph.entities.resolution_runner import EntityResolutionRunReport
from edu_law_rag.graph.models import (
    EntityGraph,
    EntityType,
    GraphEntity,
    ReviewStatus,
    SupportingEvidence,
    write_entity_graph,
)

SHA = "0" * 64
NODE_ID = "node:vnu_qd_3626_2022:attached_regulation:article_1"


def _entity(entity_id: str, name: str, alias: str) -> GraphEntity:
    return GraphEntity(
        entity_id=entity_id,
        entity_type=EntityType.LEGAL_CONCEPT,
        canonical_name=name,
        aliases=(alias,),
        evidence=(SupportingEvidence(node_id=NODE_ID, quote=f"Quy định về {name}."),),
        confidence=0.9,
        review_status=ReviewStatus.APPROVED,
        model_name="fixture-model",
        prompt_version="fixture-prompt",
    )


def _case_entity(entity: GraphEntity) -> IdentityCaseEntity:
    return IdentityCaseEntity(
        entity_id=entity.entity_id,
        entity_type=entity.entity_type,
        canonical_name=entity.canonical_name,
        aliases=entity.aliases,
        evidence=entity.evidence,
        supporting_nodes=(
            IdentitySupportingNode(
                node_id=NODE_ID,
                document_id="vnu_qd_3626_2022",
                node_type="ARTICLE",
                hierarchy_path=("Điều 1",),
                normalized_text=f"Quy định về {entity.canonical_name}.",
            ),
        ),
        extraction_confidence=entity.confidence,
        extraction_model=entity.model_name,
        extraction_prompt_version=entity.prompt_version,
    )


def _write_review_sources(tmp_path: Path) -> tuple[Path, Path, Path, EntityIdentityCase]:
    first = _entity("entity:concept:average", "Điểm trung bình chung", "GPA")
    second = _entity("entity:concept:average-copy", "Điểm trung bình chung các học phần", "gpa")
    graph_path = tmp_path / "source-graph.json"
    write_entity_graph(
        graph_path,
        EntityGraph(clean_tree_sha256=SHA, entities=(first, second)),
    )
    case = EntityIdentityCase(
        case_id="identity-case:gpa",
        case_kind=EntityIdentityCaseKind.PHRASE_COLLISION,
        normalized_phrase="gpa",
        entities=tuple(
            sorted(
                (_case_entity(first), _case_entity(second)),
                key=lambda entity: entity.entity_id,
            )
        ),
    )
    manifest = EntityIdentityManifest(
        clean_tree_sha256=SHA,
        source_graph_sha256=hashlib.sha256(graph_path.read_bytes()).hexdigest(),
        phrase_collision_count=1,
        exact_canonical_duplicate_count=0,
        near_duplicate_count=0,
        case_count=1,
        cases=(case,),
    )
    manifest_path = tmp_path / "cases.json"
    manifest_path.write_text(
        manifest.model_dump_json(indent=2, by_alias=True) + "\n", encoding="utf-8"
    )
    decision = EntityResolutionDecision(
        case_id=case.case_id,
        merge_groups=(
            EntityMergeProposal(
                canonical_entity_id=first.entity_id,
                merged_entity_ids=(second.entity_id,),
            ),
        ),
        reason_code="SAME_LEGAL_MEANING",
        reason="Hai entity biểu diễn cùng một khái niệm trong fixture.",
        confidence=0.99,
        evidence=(first.evidence[0], second.evidence[0]),
    )
    result = EntityResolutionResult(
        batch_id="batch:1",
        model_name="DeepSeek-V4-Flash",
        decisions=(decision,),
    )
    report = EntityResolutionRunReport(
        clean_tree_sha256=SHA,
        source_graph_sha256=manifest.source_graph_sha256,
        case_manifest_sha256=hashlib.sha256(manifest_path.read_bytes()).hexdigest(),
        batch_sha256="1" * 64,
        model_name="DeepSeek-V4-Flash",
        prompt_version=ENTITY_RESOLUTION_PROMPT_VERSION,
        target_batch_ids=(result.batch_id,),
        successful_batch_count=1,
        failed_batch_count=0,
        completed=True,
        results=(result,),
    )
    report_path = tmp_path / "proposals.json"
    report_path.write_text(report.model_dump_json(indent=2, by_alias=True) + "\n", encoding="utf-8")
    return graph_path, manifest_path, report_path, case


def test_final_review_and_publisher_flatten_redirect_and_merge_evidence(
    tmp_path: Path,
) -> None:
    graph_path, manifest_path, report_path, _ = _write_review_sources(tmp_path)
    review_path = tmp_path / "final-review.json"

    review = finalize_entity_resolution_review(
        source_graph_path=graph_path,
        case_manifest_path=manifest_path,
        proposal_report_path=report_path,
        output_path=review_path,
        reviewer="fixture-reviewer",
        confirmed=True,
    )
    canonical_path = tmp_path / "canonical-entities.json"
    redirect_path = tmp_path / "redirects.json"
    canonical, redirects = publish_canonical_entity_set(
        source_graph_path=graph_path,
        case_manifest_path=manifest_path,
        final_review_path=review_path,
        canonical_output_path=canonical_path,
        redirect_output_path=redirect_path,
    )
    canonical_bytes = canonical_path.read_bytes()
    redirect_bytes = redirect_path.read_bytes()
    publish_canonical_entity_set(
        source_graph_path=graph_path,
        case_manifest_path=manifest_path,
        final_review_path=review_path,
        canonical_output_path=canonical_path,
        redirect_output_path=redirect_path,
    )

    assert review.reviewer == "fixture-reviewer"
    assert len(canonical.entities) == 1
    assert len(canonical.entities[0].evidence) == 2
    assert redirects.redirects[0].source_entity_id == "entity:concept:average-copy"
    assert redirects.redirects[0].target_entity_id == "entity:concept:average"
    assert canonical_path.read_bytes() == canonical_bytes
    assert redirect_path.read_bytes() == redirect_bytes


def test_final_review_rejects_redirect_that_targets_rejected_entity(
    tmp_path: Path,
) -> None:
    graph_path, manifest_path, report_path, case = _write_review_sources(tmp_path)
    rejection = EntityRejection(
        entity_id="entity:concept:average",
        reason_code="MISCLASSIFIED_ENTITY",
        reason="Fixture rejects the proposed canonical target.",
        evidence=(case.entities[0].evidence[0],),
    )
    overrides = EntityResolutionOverrideSet(
        assistant_report_sha256=hashlib.sha256(report_path.read_bytes()).hexdigest(),
        reviewer="fixture-reviewer",
        rejected_entities=(rejection,),
    )
    override_path = tmp_path / "overrides.json"
    override_path.write_text(
        overrides.model_dump_json(indent=2, by_alias=True) + "\n", encoding="utf-8"
    )

    with pytest.raises(ValueError, match="rejected entity cannot participate in merge"):
        finalize_entity_resolution_review(
            source_graph_path=graph_path,
            case_manifest_path=manifest_path,
            proposal_report_path=report_path,
            output_path=tmp_path / "review.json",
            reviewer="fixture-reviewer",
            confirmed=True,
            override_set_path=override_path,
        )


def test_canonical_target_override_reorients_a_two_entity_merge(
    tmp_path: Path,
) -> None:
    _, manifest_path, report_path, case = _write_review_sources(tmp_path)
    target_id = "entity:concept:average-copy"
    output_path = tmp_path / "overrides.json"

    overrides = write_canonical_target_overrides(
        case_manifest_path=manifest_path,
        proposal_report_path=report_path,
        output_path=output_path,
        reviewer="fixture-reviewer",
        canonical_targets={case.case_id: target_id},
    )

    decision = overrides.decision_overrides[0]
    assert decision.merge_groups[0].canonical_entity_id == target_id
    assert decision.merge_groups[0].merged_entity_ids == ("entity:concept:average",)
    assert decision.keep_separate_entity_ids == ()
    assert decision.alias_suppressions == ()
    assert output_path.is_file()


def test_canonical_target_override_keeps_cross_type_collision_separate(
    tmp_path: Path,
) -> None:
    _, manifest_path, report_path, case = _write_review_sources(tmp_path)
    provision = _entity(
        "entity:provision:average",
        "Điều về điểm trung bình",
        "điều về điểm trung bình",
    ).model_copy(update={"entity_type": EntityType.PROVISION})
    expanded_case = case.model_copy(
        update={
            "entities": tuple(
                sorted(
                    (*case.entities, _case_entity(provision)),
                    key=lambda entity: entity.entity_id,
                )
            )
        }
    )
    manifest = EntityIdentityManifest.model_validate_json(
        manifest_path.read_text(encoding="utf-8")
    ).model_copy(update={"cases": (expanded_case,)})
    manifest_path.write_text(
        manifest.model_dump_json(indent=2, by_alias=True) + "\n", encoding="utf-8"
    )
    report = EntityResolutionRunReport.model_validate_json(
        report_path.read_text(encoding="utf-8")
    ).model_copy(
        update={"case_manifest_sha256": hashlib.sha256(manifest_path.read_bytes()).hexdigest()}
    )
    report_path.write_text(report.model_dump_json(indent=2, by_alias=True) + "\n", encoding="utf-8")

    overrides = write_canonical_target_overrides(
        case_manifest_path=manifest_path,
        proposal_report_path=report_path,
        output_path=tmp_path / "overrides.json",
        reviewer="fixture-reviewer",
        canonical_targets={case.case_id: "entity:concept:average"},
    )

    decision = overrides.decision_overrides[0]
    assert decision.merge_groups[0].merged_entity_ids == ("entity:concept:average-copy",)
    assert decision.keep_separate_entity_ids == ("entity:provision:average",)


def test_alias_resolver_does_not_tie_break_ambiguous_exact_alias() -> None:
    graph = EntityGraph(
        clean_tree_sha256=SHA,
        entities=(
            _entity("entity:concept:gpa", "Điểm trung bình", "GPA"),
            _entity("entity:concept:gpa-cumulative", "Điểm tích lũy", "gpa"),
        ),
    )

    matches = EntityAliasResolver(graph).resolve("GPA", limit=1)

    assert matches == ()


@pytest.mark.parametrize(
    "phrase",
    (
        "QH2014",
        "Quy chế đào tạo",
        "Điều 24",
        "học lực",
        "GPA",
        "chương trình đào tạo",
    ),
)
def test_alias_resolver_surfaces_regulatory_ambiguity_instead_of_ordering(
    phrase: str,
) -> None:
    graph = EntityGraph(
        clean_tree_sha256=SHA,
        entities=(
            _entity("entity:concept:first", "Khái niệm Alpha", phrase),
            _entity("entity:concept:second", "Khái niệm Beta", phrase.casefold()),
        ),
    )

    assert EntityAliasResolver(graph).resolve(phrase, limit=1) == ()
