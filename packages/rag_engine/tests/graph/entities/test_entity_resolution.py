import hashlib
import json
from pathlib import Path

import pytest
from edu_law_rag.graph.entities.resolution import (
    ENTITY_RESOLUTION_PROMPT_VERSION,
    EntityIdentityCaseKind,
    EntityResolutionAssistant,
    EntityResolutionBatch,
    EntityResolutionDecision,
    EntityResolutionResponseError,
    EntityResolutionResult,
    build_entity_identity_manifest,
    prepare_entity_resolution_batches,
)
from edu_law_rag.graph.entities.resolution_runner import run_entity_resolution
from edu_law_rag.graph.models import (
    EntityGraph,
    EntityType,
    GraphEntity,
    ReviewStatus,
    SupportingEvidence,
)
from edu_law_rag.providers.chat import ChatMessage


class FakeJsonProvider:
    model = "DeepSeek-V4-Flash"

    def __init__(self, content: str) -> None:
        self.content = content
        self.messages: tuple[ChatMessage, ...] = ()

    def complete_json(self, messages: tuple[ChatMessage, ...]) -> str:
        self.messages = messages
        return self.content


class SequenceJsonProvider:
    model = "DeepSeek-V4-Flash"

    def __init__(self, contents: tuple[str, ...]) -> None:
        self.contents = list(contents)
        self.calls = 0

    def complete_json(self, messages: tuple[ChatMessage, ...]) -> str:
        self.calls += 1
        return self.contents.pop(0)


def _entity(
    entity_id: str,
    canonical_name: str,
    *,
    aliases: tuple[str, ...] = (),
) -> GraphEntity:
    return GraphEntity(
        entity_id=entity_id,
        entity_type=EntityType.LEGAL_CONCEPT,
        canonical_name=canonical_name,
        aliases=aliases,
        evidence=(
            SupportingEvidence(
                node_id="node:vnu_qd_3626_2022:article_1",
                quote="N\u1ed9i dung quy \u0111\u1ecbnh GPA.",
            ),
        ),
        confidence=1,
        review_status=ReviewStatus.APPROVED,
        model_name="fixture-model",
        prompt_version="fixture-v1",
    )


def _write_sources(tmp_path: Path) -> tuple[Path, Path]:
    tree_path = tmp_path / "output/archives/legacy-processed/clean-tree.json"
    graph_path = tmp_path / "output/archives/legacy-processed/clean-graph.json"
    tree_path.parent.mkdir(parents=True)
    tree_payload = {
        "schemaVersion": "1.0",
        "status": "PUBLISHED_CLEAN",
        "documents": [
            {
                "documentId": "vnu_qd_3626_2022",
                "nodes": [
                    {
                        "nodeId": "node:vnu_qd_3626_2022:article_1",
                        "nodeType": "ARTICLE",
                        "documentId": "vnu_qd_3626_2022",
                        "hierarchyPath": [
                            "Quy\u1ebft \u0111\u1ecbnh 3626",
                            "\u0110i\u1ec1u 1",
                        ],
                        "normalizedText": "N\u1ed9i dung quy \u0111\u1ecbnh GPA.",
                    }
                ],
            }
        ],
    }
    tree_path.write_text(json.dumps(tree_payload, ensure_ascii=False), encoding="utf-8")
    graph = EntityGraph(
        clean_tree_sha256=hashlib.sha256(tree_path.read_bytes()).hexdigest(),
        entities=(
            _entity(
                "entity:concept:gpa",
                "\u0110i\u1ec3m trung b\u00ecnh chung",
                aliases=("GPA",),
            ),
            _entity(
                "entity:concept:gpa-cumulative",
                "\u0110i\u1ec3m trung b\u00ecnh chung t\u00edch l\u0169y",
                aliases=("gpa",),
            ),
            _entity(
                "entity:concept:gpa-copy",
                "\u0110i\u1ec3m trung b\u00ecnh chung",
            ),
        ),
    )
    graph_path.write_text(graph.model_dump_json(by_alias=True), encoding="utf-8")
    return tree_path, graph_path


def test_identity_manifest_finds_exact_and_phrase_collisions(tmp_path: Path) -> None:
    tree_path, graph_path = _write_sources(tmp_path)

    manifest = build_entity_identity_manifest(
        clean_tree_path=tree_path,
        graph_path=graph_path,
        output_path=tmp_path / "data/graph_extraction/entity-identity-cases-v1.json",
        repository_root=tmp_path,
    )

    by_phrase = {case.normalized_phrase: case for case in manifest.cases}
    assert by_phrase["gpa"].case_kind is EntityIdentityCaseKind.PHRASE_COLLISION
    assert (
        by_phrase["\u0111i\u1ec3m trung b\u00ecnh chung"].case_kind
        is EntityIdentityCaseKind.EXACT_CANONICAL_DUPLICATE
    )
    assert manifest.phrase_collision_count == 2
    assert manifest.case_count == len(manifest.cases)


def test_identity_manifest_accepts_hash_bound_v4_staging_graph(
    tmp_path: Path,
) -> None:
    tree_path, published_graph_path = _write_sources(tmp_path)
    staged_graph_path = tmp_path / "data/graph_extraction/entity-identity-source-v4.json"
    staged_graph_path.parent.mkdir(parents=True, exist_ok=True)
    staged_graph_path.write_bytes(published_graph_path.read_bytes())

    manifest = build_entity_identity_manifest(
        clean_tree_path=tree_path,
        graph_path=staged_graph_path,
        output_path=tmp_path / "data/graph_extraction/entity-identity-cases-v4.json",
        repository_root=tmp_path,
    )

    assert (
        manifest.source_graph_sha256 == hashlib.sha256(staged_graph_path.read_bytes()).hexdigest()
    )


def test_resolution_assistant_requires_exact_case_and_entity_coverage(
    tmp_path: Path,
) -> None:
    tree_path, graph_path = _write_sources(tmp_path)
    manifest = build_entity_identity_manifest(
        clean_tree_path=tree_path,
        graph_path=graph_path,
        output_path=tmp_path / "data/graph_extraction/entity-identity-cases-v1.json",
        repository_root=tmp_path,
    )
    batch = prepare_entity_resolution_batches(manifest, batch_size=1)[0]
    provider = FakeJsonProvider(
        json.dumps(
            {
                "decisions": [
                    {
                        "caseId": "identity-case:unknown",
                        "mergeGroups": [],
                        "aliasSuppressions": [],
                        "keepSeparateEntityIds": [],
                        "reasonCode": "UNKNOWN_CASE",
                        "reason": "Unknown case fixture.",
                        "confidence": 0.1,
                        "evidence": [
                            {
                                "nodeId": "node:unknown",
                                "quote": "Unknown evidence.",
                            }
                        ],
                    }
                ]
            }
        )
    )

    with pytest.raises(EntityResolutionResponseError, match="exact case coverage"):
        EntityResolutionAssistant(provider).review(batch)


def test_resolution_assistant_accepts_grounded_keep_and_alias_suppression(
    tmp_path: Path,
) -> None:
    tree_path, graph_path = _write_sources(tmp_path)
    manifest = build_entity_identity_manifest(
        clean_tree_path=tree_path,
        graph_path=graph_path,
        output_path=tmp_path / "data/graph_extraction/entity-identity-cases-v1.json",
        repository_root=tmp_path,
    )
    batch = next(
        batch
        for batch in prepare_entity_resolution_batches(manifest, batch_size=1)
        if batch.cases[0].normalized_phrase == "gpa"
    )
    case = batch.cases[0]
    provider = FakeJsonProvider(
        json.dumps(
            {
                "decisions": [
                    {
                        "caseId": case.case_id,
                        "mergeGroups": [],
                        "aliasSuppressions": [
                            {
                                "entityId": "entity:concept:gpa-cumulative",
                                "alias": "gpa",
                            }
                        ],
                        "keepSeparateEntityIds": list(case.entity_ids),
                        "reasonCode": "DIFFERENT_LEGAL_MEANING",
                        "reason": "The legal meanings differ.",
                        "confidence": 0.98,
                        "evidence": [
                            {
                                "nodeId": case.entities[0].evidence[0].node_id,
                                "quote": case.entities[0].evidence[0].quote,
                            }
                        ],
                    }
                ]
            },
            ensure_ascii=False,
        )
    )

    result = EntityResolutionAssistant(provider).review(batch)

    assert result.prompt_version == ENTITY_RESOLUTION_PROMPT_VERSION
    assert result.decisions[0].case_id == case.case_id
    assert result.decisions[0].alias_suppressions[0].alias == "gpa"
    assert "d\u1eef li\u1ec7u kh\u00f4ng tin c\u1eady" in provider.messages[0].content


def test_resolution_assistant_repairs_invalid_schema_once(tmp_path: Path) -> None:
    tree_path, graph_path = _write_sources(tmp_path)
    manifest = build_entity_identity_manifest(
        clean_tree_path=tree_path,
        graph_path=graph_path,
        output_path=tmp_path / "data/graph_extraction/entity-identity-cases-v1.json",
        repository_root=tmp_path,
    )
    batch = prepare_entity_resolution_batches(manifest, batch_size=1)[0]
    case = batch.cases[0]
    valid_response = json.dumps(
        {
            "decisions": [
                {
                    "caseId": case.case_id,
                    "mergeGroups": [],
                    "aliasSuppressions": [],
                    "keepSeparateEntityIds": list(case.entity_ids),
                    "reasonCode": "KEEP_DISTINCT_BY_EVIDENCE",
                    "reason": "The evidence does not prove legal equivalence.",
                    "confidence": 0.9,
                    "evidence": [
                        {
                            "nodeId": case.entities[0].evidence[0].node_id,
                            "quote": case.entities[0].evidence[0].quote,
                        }
                    ],
                }
            ]
        }
    )
    provider = SequenceJsonProvider(('{"decisions":[]}', valid_response))

    result = EntityResolutionAssistant(provider).review(batch)

    assert provider.calls == 2
    assert result.decisions[0].case_id == case.case_id


class FakeResolutionReviewer:
    def __init__(self) -> None:
        self.calls: list[str] = []

    def review(self, batch: EntityResolutionBatch) -> EntityResolutionResult:
        self.calls.append(batch.batch_id)
        decisions = tuple(
            EntityResolutionDecision(
                case_id=case.case_id,
                keep_separate_entity_ids=case.entity_ids,
                reason_code="KEEP_DISTINCT_BY_DEFAULT",
                reason="Fixture keeps every entity separate.",
                confidence=0.9,
                evidence=(case.entities[0].evidence[0],),
            )
            for case in batch.cases
        )
        return EntityResolutionResult(
            batch_id=batch.batch_id,
            model_name="DeepSeek-V4-Flash",
            decisions=decisions,
        )


def test_entity_resolution_runner_checkpoints_and_resumes(tmp_path: Path) -> None:
    tree_path, graph_path = _write_sources(tmp_path)
    manifest_path = tmp_path / "data/graph_extraction/entity-identity-cases-v1.json"
    manifest = build_entity_identity_manifest(
        clean_tree_path=tree_path,
        graph_path=graph_path,
        output_path=manifest_path,
        repository_root=tmp_path,
    )
    batches = prepare_entity_resolution_batches(manifest, batch_size=1)
    report_path = tmp_path / "data/graph_extraction/entity-resolution-proposals-v1.json"
    first_reviewer = FakeResolutionReviewer()

    first = run_entity_resolution(
        manifest=manifest,
        manifest_path=manifest_path,
        batches=batches,
        output_path=report_path,
        reviewer=first_reviewer,
        model_name="DeepSeek-V4-Flash",
        repository_root=tmp_path,
        limit=1,
    )

    assert first.completed is False
    assert first.successful_batch_count == 1
    second_reviewer = FakeResolutionReviewer()
    second = run_entity_resolution(
        manifest=manifest,
        manifest_path=manifest_path,
        batches=batches,
        output_path=report_path,
        reviewer=second_reviewer,
        model_name="DeepSeek-V4-Flash",
        repository_root=tmp_path,
    )

    assert second.completed is True
    assert second.failed_batch_count == 0
    assert second.successful_batch_count == len(batches)
    assert second_reviewer.calls == [batch.batch_id for batch in batches[1:]]


def test_entity_resolution_runner_seeds_complete_rebatched_cases(tmp_path: Path) -> None:
    tree_path, graph_path = _write_sources(tmp_path)
    manifest_path = tmp_path / "data/graph_extraction/entity-identity-cases-v1.json"
    manifest = build_entity_identity_manifest(
        clean_tree_path=tree_path,
        graph_path=graph_path,
        output_path=manifest_path,
        repository_root=tmp_path,
    )
    original_batches = prepare_entity_resolution_batches(manifest, batch_size=1)
    seed_path = tmp_path / "data/graph_extraction/entity-resolution-seed.json"
    seed_reviewer = FakeResolutionReviewer()
    seed_report = run_entity_resolution(
        manifest=manifest,
        manifest_path=manifest_path,
        batches=original_batches,
        output_path=seed_path,
        reviewer=seed_reviewer,
        model_name="DeepSeek-V4-Flash",
        repository_root=tmp_path,
    )
    assert seed_report.completed is True

    rebatched = prepare_entity_resolution_batches(manifest, batch_size=2)
    reviewer = FakeResolutionReviewer()
    report = run_entity_resolution(
        manifest=manifest,
        manifest_path=manifest_path,
        batches=rebatched,
        output_path=tmp_path / "data/graph_extraction/entity-resolution-v2.json",
        reviewer=reviewer,
        model_name="DeepSeek-V4-Flash",
        repository_root=tmp_path,
        seed_report_path=seed_path,
    )

    assert report.completed is True
    assert report.successful_batch_count == len(rebatched)
    assert reviewer.calls == []


def test_entity_resolution_runner_reuses_only_identical_cross_source_cases(
    tmp_path: Path,
) -> None:
    tree_path, graph_path = _write_sources(tmp_path)
    prior_manifest_path = tmp_path / "data/graph_extraction/entity-identity-cases-prior.json"
    prior_manifest = build_entity_identity_manifest(
        clean_tree_path=tree_path,
        graph_path=graph_path,
        output_path=prior_manifest_path,
        repository_root=tmp_path,
    )
    seed_path = tmp_path / "data/graph_extraction/entity-resolution-prior.json"
    run_entity_resolution(
        manifest=prior_manifest,
        manifest_path=prior_manifest_path,
        batches=prepare_entity_resolution_batches(prior_manifest, batch_size=1),
        output_path=seed_path,
        reviewer=FakeResolutionReviewer(),
        model_name="DeepSeek-V4-Flash",
        repository_root=tmp_path,
    )
    current_manifest = prior_manifest.model_copy(update={"source_graph_sha256": "f" * 64})
    current_manifest_path = tmp_path / "data/graph_extraction/entity-identity-cases-current.json"
    current_manifest_path.write_text(
        current_manifest.model_dump_json(indent=2, by_alias=True) + "\n",
        encoding="utf-8",
    )
    reviewer = FakeResolutionReviewer()

    report = run_entity_resolution(
        manifest=current_manifest,
        manifest_path=current_manifest_path,
        batches=prepare_entity_resolution_batches(current_manifest, batch_size=1),
        output_path=tmp_path / "data/graph_extraction/entity-resolution-current.json",
        reviewer=reviewer,
        model_name="DeepSeek-V4-Flash",
        repository_root=tmp_path,
        seed_report_path=seed_path,
        prior_manifest_path=prior_manifest_path,
    )

    assert report.completed is True
    assert reviewer.calls == []
