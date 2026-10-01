from pathlib import Path

import pytest
from edu_law_rag.graph.models import GraphRelation, RelationType, ReviewStatus, SupportingEvidence
from edu_law_rag.graph.relations.candidates import build_relation_candidate_set
from edu_law_rag.graph.relations.extraction import RelationExtractionResult
from edu_law_rag.graph.relations.runner import (
    RelationExtractionReport,
    RelationRunKind,
)

REPO_ROOT = next(
    parent for parent in Path(__file__).resolve().parents if (parent / "pyproject.toml").is_file()
)


def _relation(*, node_id: str, quote: str, confidence: float) -> GraphRelation:
    return GraphRelation(
        relation_id="relation:refers_to:source:target",
        relation_type=RelationType.REFERS_TO,
        source_entity_id="entity:provision:source",
        target_entity_id="entity:provision:target",
        evidence=(SupportingEvidence(node_id=node_id, quote=quote),),
        confidence=confidence,
        review_status=ReviewStatus.UNREVIEWED,
        model_name="DeepSeek-V4-Flash",
        prompt_version="relation-extraction-v5-deepseek-json",
    )


def _write_report(
    path: Path,
    *,
    first: GraphRelation,
    second: GraphRelation,
    completed: bool = True,
) -> None:
    targets = tuple(f"relation-context:{index}" for index in range(6))
    count = 6 if completed else 5
    results = tuple(
        RelationExtractionResult(
            context_id=context_id,
            model_name="DeepSeek-V4-Flash",
            prompt_version="relation-extraction-v5-deepseek-json",
            relations=((first, second)[index],) if index < 2 else (),
        )
        for index, context_id in enumerate(targets[:count])
    )
    report = RelationExtractionReport(
        clean_tree_sha256="a" * 64,
        entity_candidates_sha256="b" * 64,
        config_sha256="c" * 64,
        batch_sha256="d" * 64,
        manifest_sha256="e" * 64,
        model_name="DeepSeek-V4-Flash",
        prompt_version="relation-extraction-v5-deepseek-json",
        run_kind=RelationRunKind.FULL,
        target_context_ids=targets,
        successful_context_count=count,
        failed_context_count=0,
        completed=completed,
        results=results,
    )
    path.write_text(report.model_dump_json(by_alias=True), encoding="utf-8")


def test_build_relation_candidate_set_deduplicates_and_preserves_evidence(
    tmp_path: Path,
) -> None:
    report_path = tmp_path / "relation-full-test.json"
    output_path = tmp_path / "relation-candidates-test.json"
    _write_report(
        report_path,
        first=_relation(node_id="node:a", quote="Bằng chứng A", confidence=0.9),
        second=_relation(node_id="node:b", quote="Bằng chứng B", confidence=0.7),
    )

    candidate_set = build_relation_candidate_set(
        extraction_report_path=report_path,
        output_path=output_path,
        repository_root=REPO_ROOT,
    )

    assert candidate_set.source_context_count == 6
    assert candidate_set.raw_candidate_count == 2
    assert candidate_set.candidate_count == 1
    assert candidate_set.candidates[0].source_context_ids == (
        "relation-context:0",
        "relation-context:1",
    )
    relation = candidate_set.candidates[0].relation
    assert relation.evidence == (
        SupportingEvidence(node_id="node:a", quote="Bằng chứng A"),
        SupportingEvidence(node_id="node:b", quote="Bằng chứng B"),
    )
    assert relation.confidence == 0.7
    assert relation.review_status is ReviewStatus.UNREVIEWED
    assert output_path.is_file()


def test_build_relation_candidate_set_rejects_incomplete_report(tmp_path: Path) -> None:
    relation = _relation(node_id="node:a", quote="Bằng chứng", confidence=0.8)
    report_path = tmp_path / "relation-full-test.json"
    _write_report(
        report_path,
        first=relation,
        second=relation,
        completed=False,
    )

    with pytest.raises(ValueError, match="completed full extraction"):
        build_relation_candidate_set(
            extraction_report_path=report_path,
            output_path=tmp_path / "relation-candidates-test.json",
            repository_root=REPO_ROOT,
        )


def test_build_relation_candidate_set_rejects_incompatible_id_collision(
    tmp_path: Path,
) -> None:
    first = _relation(node_id="node:a", quote="Bằng chứng A", confidence=0.8)
    second = first.model_copy(
        update={
            "relation_type": RelationType.MAPPED_TO,
            "target_entity_id": "entity:document:target",
        }
    )
    report_path = tmp_path / "relation-full-test.json"
    _write_report(report_path, first=first, second=second)

    with pytest.raises(ValueError, match="incompatible relation ID collision"):
        build_relation_candidate_set(
            extraction_report_path=report_path,
            output_path=tmp_path / "relation-candidates-test.json",
            repository_root=REPO_ROOT,
        )


def test_build_relation_candidate_set_rejects_output_outside_artifact_roots(
    tmp_path: Path,
) -> None:
    relation = _relation(node_id="node:a", quote="Bằng chứng", confidence=0.8)
    report_path = tmp_path / "relation-full-test.json"
    _write_report(report_path, first=relation, second=relation)

    with pytest.raises(ValueError, match="approved artifact directory"):
        build_relation_candidate_set(
            extraction_report_path=report_path,
            output_path=REPO_ROOT / "output/archives/legacy-processed/clean-tree.json",
            repository_root=REPO_ROOT,
        )
