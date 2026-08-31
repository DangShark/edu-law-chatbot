from pathlib import Path

import pytest
from edu_law_rag.entity_candidates import build_entity_candidate_set
from edu_law_rag.entity_extraction import EntityExtractionResult
from edu_law_rag.entity_smoke import (
    EntityExtractionRunKind,
    EntityExtractionSmokeReport,
)
from edu_law_rag.graph.models import (
    EntityType,
    GraphEntity,
    ReviewStatus,
    SupportingEvidence,
)

REPO_ROOT = Path(__file__).resolve().parents[3]


def _entity(
    *,
    entity_id: str,
    entity_type: EntityType = EntityType.LEGAL_CONCEPT,
    canonical_name: str = "Điểm trung bình chung",
    aliases: tuple[str, ...] = (),
    node_id: str,
    quote: str,
    confidence: float,
) -> GraphEntity:
    return GraphEntity(
        entity_id=entity_id,
        entity_type=entity_type,
        canonical_name=canonical_name,
        aliases=aliases,
        evidence=(SupportingEvidence(node_id=node_id, quote=quote),),
        confidence=confidence,
        review_status=ReviewStatus.UNREVIEWED,
        model_name="DeepSeek-V4-Flash",
        prompt_version="entity-extraction-v3-deepseek-json",
    )


def _write_full_report(
    path: Path,
    *,
    first_entity: GraphEntity,
    second_entity: GraphEntity,
    completed: bool = True,
) -> None:
    targets = tuple(f"context:{index}" for index in range(6))
    result_count = 6 if completed else 5
    results = tuple(
        EntityExtractionResult(
            context_id=context_id,
            model_name="DeepSeek-V4-Flash",
            prompt_version="entity-extraction-v3-deepseek-json",
            entities=((first_entity, second_entity)[index],) if index < 2 else (),
        )
        for index, context_id in enumerate(targets[:result_count])
    )
    report = EntityExtractionSmokeReport(
        clean_tree_sha256="a" * 64,
        config_sha256="b" * 64,
        batch_sha256="c" * 64,
        manifest_sha256="d" * 64,
        model_name="DeepSeek-V4-Flash",
        prompt_version="entity-extraction-v3-deepseek-json",
        run_kind=EntityExtractionRunKind.FULL,
        target_context_ids=targets,
        successful_context_count=result_count,
        failed_context_count=0,
        completed=completed,
        results=results,
    )
    path.write_text(report.model_dump_json(by_alias=True), encoding="utf-8")


def test_build_candidate_set_deduplicates_exact_ids_and_preserves_provenance(
    tmp_path: Path,
) -> None:
    entity_id = "entity:legal_concept:shared"
    report_path = tmp_path / "entity-full-test.json"
    output_path = tmp_path / "entity-candidates-test.json"
    _write_full_report(
        report_path,
        first_entity=_entity(
            entity_id=entity_id,
            aliases=("ĐTB chung",),
            node_id="node:a",
            quote="bằng chứng A",
            confidence=0.9,
        ),
        second_entity=_entity(
            entity_id=entity_id,
            aliases=("Điểm TBC",),
            node_id="node:b",
            quote="bằng chứng B",
            confidence=0.7,
        ),
    )

    candidates = build_entity_candidate_set(
        extraction_report_path=report_path,
        output_path=output_path,
        repository_root=REPO_ROOT,
    )

    assert candidates.source_context_count == 6
    assert candidates.raw_candidate_count == 2
    assert candidates.candidate_count == 1
    assert candidates.candidates[0].source_context_ids == ("context:0", "context:1")
    entity = candidates.candidates[0].entity
    assert entity.aliases == ("Điểm TBC", "ĐTB chung")
    assert entity.evidence == (
        SupportingEvidence(node_id="node:a", quote="bằng chứng A"),
        SupportingEvidence(node_id="node:b", quote="bằng chứng B"),
    )
    assert entity.confidence == 0.7
    assert entity.review_status is ReviewStatus.UNREVIEWED
    assert output_path.is_file()


def test_build_candidate_set_rejects_incomplete_full_report(tmp_path: Path) -> None:
    entity = _entity(
        entity_id="entity:legal_concept:one",
        node_id="node:a",
        quote="bằng chứng",
        confidence=0.8,
    )
    report_path = tmp_path / "entity-full-test.json"
    _write_full_report(
        report_path,
        first_entity=entity,
        second_entity=entity,
        completed=False,
    )

    with pytest.raises(ValueError, match="completed full extraction"):
        build_entity_candidate_set(
            extraction_report_path=report_path,
            output_path=tmp_path / "entity-candidates-test.json",
            repository_root=REPO_ROOT,
        )


def test_build_candidate_set_rejects_incompatible_exact_id_collision(
    tmp_path: Path,
) -> None:
    shared_id = "entity:collision"
    report_path = tmp_path / "entity-full-test.json"
    _write_full_report(
        report_path,
        first_entity=_entity(
            entity_id=shared_id,
            node_id="node:a",
            quote="bằng chứng A",
            confidence=0.8,
        ),
        second_entity=_entity(
            entity_id=shared_id,
            entity_type=EntityType.PROVISION,
            canonical_name="Điều 1",
            node_id="node:b",
            quote="bằng chứng B",
            confidence=0.8,
        ),
    )

    with pytest.raises(ValueError, match="incompatible entity ID collision"):
        build_entity_candidate_set(
            extraction_report_path=report_path,
            output_path=tmp_path / "entity-candidates-test.json",
            repository_root=REPO_ROOT,
        )


def test_build_candidate_set_rejects_output_outside_artifact_roots(
    tmp_path: Path,
) -> None:
    entity = _entity(
        entity_id="entity:legal_concept:one",
        node_id="node:a",
        quote="bằng chứng",
        confidence=0.8,
    )
    report_path = tmp_path / "entity-full-test.json"
    _write_full_report(
        report_path,
        first_entity=entity,
        second_entity=entity,
    )

    with pytest.raises(ValueError, match="approved artifact directory"):
        build_entity_candidate_set(
            extraction_report_path=report_path,
            output_path=REPO_ROOT / "data/processed/clean-tree.json",
            repository_root=REPO_ROOT,
        )
