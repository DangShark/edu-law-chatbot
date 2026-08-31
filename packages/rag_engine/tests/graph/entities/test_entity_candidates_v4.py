from pathlib import Path

import pytest
from edu_law_rag.graph.entities.candidates import (
    build_closed_entity_candidate_set,
    build_entity_review_inputs_v4,
    scope_v4_entity_identity,
)
from edu_law_rag.graph.entities.extraction import (
    ClosedEntityExtractionResult,
    EntityDispositionDecision,
    EntityExtractionPass,
    EntityTargetDisposition,
)
from edu_law_rag.graph.entities.runner import (
    ClosedEntityRunKind,
    ClosedEntityRunReport,
)
from edu_law_rag.graph.models import (
    EntityType,
    GraphEntity,
    ReviewStatus,
    SupportingEvidence,
)

REPO_ROOT = next(
    parent for parent in Path(__file__).resolve().parents if (parent / "pyproject.toml").is_file()
)


def _entity(node_id: str, quote: str) -> GraphEntity:
    return GraphEntity(
        entity_id="entity:legal_concept:shared",
        entity_type=EntityType.LEGAL_CONCEPT,
        canonical_name="Điểm trung bình chung",
        aliases=("ĐTB chung",),
        evidence=(SupportingEvidence(node_id=node_id, quote=quote),),
        confidence=0.8,
        review_status=ReviewStatus.UNREVIEWED,
        model_name="DeepSeek-V4-Flash",
        prompt_version="entity-extraction-v4-closed-coverage-deepseek-json",
    )


def _write_report(path: Path, *, completed: bool = True) -> None:
    context_ids = tuple(f"entity-v4:concept:doc:article:{index}" for index in range(7))
    result_count = 7 if completed else 6
    results = []
    for index, context_id in enumerate(context_ids[:result_count]):
        node_id = f"node:{index}"
        entity = _entity(node_id, f"bằng chứng {index}") if index < 2 else None
        results.append(
            ClosedEntityExtractionResult(
                context_id=context_id,
                extraction_pass=EntityExtractionPass.CONCEPT,
                model_name="DeepSeek-V4-Flash",
                prompt_version=("entity-extraction-v4-closed-coverage-deepseek-json"),
                entities=(entity,) if entity is not None else (),
                dispositions=(
                    EntityTargetDisposition(
                        target_node_id=node_id,
                        decision=(
                            EntityDispositionDecision.PROPOSED_ENTITY
                            if entity is not None
                            else EntityDispositionDecision.NO_ENTITY_REQUIRED
                        ),
                        entity_ids=(entity.entity_id,) if entity is not None else (),
                        reason="Quyết định fixture có bằng chứng và đủ độ dài.",
                    ),
                ),
            )
        )
    report = ClosedEntityRunReport(
        clean_tree_sha256="a" * 64,
        canonical_entity_set_sha256="b" * 64,
        config_sha256="c" * 64,
        batch_sha256="d" * 64,
        manifest_sha256="e" * 64,
        model_name="DeepSeek-V4-Flash",
        prompt_version="entity-extraction-v4-closed-coverage-deepseek-json",
        run_kind=ClosedEntityRunKind.FULL,
        target_context_ids=context_ids,
        successful_context_count=result_count,
        failed_context_count=0,
        completed=completed,
        results=tuple(results),
    )
    path.write_text(report.model_dump_json(by_alias=True), encoding="utf-8")


def test_v4_candidate_consolidation_preserves_closed_dispositions(
    tmp_path: Path,
) -> None:
    report_path = tmp_path / "entity-full-v4.json"
    candidate_path = tmp_path / "entity-candidates-v4.json"
    disposition_path = tmp_path / "entity-dispositions-v4.json"
    _write_report(report_path)

    candidates, dispositions = build_closed_entity_candidate_set(
        extraction_report_path=report_path,
        candidate_output_path=candidate_path,
        disposition_output_path=disposition_path,
        repository_root=REPO_ROOT,
    )

    assert candidates.raw_candidate_count == 2
    assert candidates.candidate_count == 1
    assert candidates.candidates[0].entity.review_status is ReviewStatus.UNREVIEWED
    assert len(candidates.candidates[0].entity.evidence) == 2
    assert dispositions.target_count == 7
    assert dispositions.disposition_count == 7
    assert dispositions.decision_counts == {
        "PROPOSED_ENTITY": 2,
        "COVERED_BY_EXISTING_ENTITY": 0,
        "NO_ENTITY_REQUIRED": 5,
        "ENTITY_REVIEW": 0,
    }
    assert candidate_path.is_file()
    assert disposition_path.is_file()

    review_entities, empty_relations = build_entity_review_inputs_v4(
        candidate_set_path=candidate_path,
        review_entity_output_path=tmp_path / "entity-candidates-v4-review.json",
        empty_relation_output_path=tmp_path / "relation-candidates-v4-empty.json",
        repository_root=REPO_ROOT,
    )
    assert review_entities.candidate_count == 1
    assert empty_relations.candidate_count == 0


def test_v4_candidate_consolidation_rejects_incomplete_run(tmp_path: Path) -> None:
    report_path = tmp_path / "entity-full-v4.json"
    _write_report(report_path, completed=False)

    with pytest.raises(ValueError, match="completed full extraction"):
        build_closed_entity_candidate_set(
            extraction_report_path=report_path,
            candidate_output_path=tmp_path / "entity-candidates-v4.json",
            disposition_output_path=tmp_path / "entity-dispositions-v4.json",
            repository_root=REPO_ROOT,
        )


def test_v4_provision_identity_is_scoped_by_evidence_node() -> None:
    first = _entity("node:a", "bằng chứng a").model_copy(
        update={"entity_type": EntityType.PROVISION, "canonical_name": "Quy định chung"}
    )
    second = first.model_copy(
        update={"evidence": (SupportingEvidence(node_id="node:b", quote="bằng chứng b"),)}
    )

    assert scope_v4_entity_identity(first).entity_id != scope_v4_entity_identity(second).entity_id


def test_v4_dispositions_map_same_named_provisions_by_target_node(
    tmp_path: Path,
) -> None:
    report_path = tmp_path / "entity-full-v4.json"
    first = _entity("node:a", "bằng chứng a").model_copy(
        update={
            "entity_type": EntityType.PROVISION,
            "canonical_name": "Quy định chung",
        }
    )
    second = first.model_copy(
        update={"evidence": (SupportingEvidence(node_id="node:b", quote="bằng chứng b"),)}
    )
    result = ClosedEntityExtractionResult(
        context_id="entity-v4:provision:doc:article:1",
        extraction_pass=EntityExtractionPass.PROVISION,
        model_name="DeepSeek-V4-Flash",
        prompt_version="entity-extraction-v4-closed-coverage-deepseek-json",
        entities=(first, second),
        dispositions=(
            EntityTargetDisposition(
                target_node_id="node:a",
                decision=EntityDispositionDecision.PROPOSED_ENTITY,
                entity_ids=(first.entity_id,),
                reason="Node a đề xuất một provision có bằng chứng riêng.",
            ),
            EntityTargetDisposition(
                target_node_id="node:b",
                decision=EntityDispositionDecision.PROPOSED_ENTITY,
                entity_ids=(second.entity_id,),
                reason="Node b đề xuất một provision có bằng chứng riêng.",
            ),
        ),
    )
    filler_results = tuple(
        ClosedEntityExtractionResult(
            context_id=f"entity-v4:provision:doc:article:{index}",
            extraction_pass=EntityExtractionPass.PROVISION,
            model_name="DeepSeek-V4-Flash",
            prompt_version="entity-extraction-v4-closed-coverage-deepseek-json",
            dispositions=(
                EntityTargetDisposition(
                    target_node_id=f"node:filler:{index}",
                    decision=EntityDispositionDecision.NO_ENTITY_REQUIRED,
                    reason="Node fixture này không cần provision riêng biệt.",
                ),
            ),
        )
        for index in range(2, 8)
    )
    all_results = (result, *filler_results)
    report = ClosedEntityRunReport(
        clean_tree_sha256="a" * 64,
        canonical_entity_set_sha256="b" * 64,
        config_sha256="c" * 64,
        batch_sha256="d" * 64,
        manifest_sha256="e" * 64,
        model_name="DeepSeek-V4-Flash",
        prompt_version="entity-extraction-v4-closed-coverage-deepseek-json",
        run_kind=ClosedEntityRunKind.FULL,
        target_context_ids=tuple(item.context_id for item in all_results),
        successful_context_count=len(all_results),
        failed_context_count=0,
        completed=True,
        results=all_results,
    )
    report_path.write_text(report.model_dump_json(by_alias=True), encoding="utf-8")

    _, dispositions = build_closed_entity_candidate_set(
        extraction_report_path=report_path,
        candidate_output_path=tmp_path / "entity-candidates-v4.json",
        disposition_output_path=tmp_path / "entity-dispositions-v4.json",
        repository_root=REPO_ROOT,
    )

    by_target = {item.target_node_id: item.entity_ids for item in dispositions.dispositions}
    assert by_target["node:a"] == (scope_v4_entity_identity(first).entity_id,)
    assert by_target["node:b"] == (scope_v4_entity_identity(second).entity_id,)
