from pathlib import Path

import pytest
import yaml
from edu_law_rag.graph.entities.batch import (
    ClosedEntityBatchManifest,
    prepare_closed_entity_extraction_batch,
)
from edu_law_rag.graph.entities.extraction import (
    ClosedEntityExtractionContext,
    ClosedEntityExtractionResponseError,
    ClosedEntityExtractionResult,
    EntityDispositionDecision,
    EntityTargetDisposition,
)
from edu_law_rag.graph.entities.runner import (
    ClosedEntityFailureCode,
    ClosedEntityRunStatus,
    retry_closed_entity_extraction_failures,
    run_closed_entity_extraction_full,
    run_closed_entity_extraction_smoke,
)
from edu_law_rag.providers.chat import ProviderRequestError

REPO_ROOT = next(
    parent for parent in Path(__file__).resolve().parents if (parent / "pyproject.toml").is_file()
)


class FakeExtractor:
    def __init__(self, failures: dict[str, Exception] | None = None) -> None:
        self.failures = failures or {}
        self.calls: list[str] = []

    def extract(self, context: ClosedEntityExtractionContext) -> ClosedEntityExtractionResult:
        self.calls.append(context.context_id)
        failure = self.failures.get(context.context_id)
        if failure is not None:
            raise failure
        return ClosedEntityExtractionResult(
            context_id=context.context_id,
            extraction_pass=context.extraction_pass,
            model_name="DeepSeek-V4-Flash",
            prompt_version="entity-extraction-v4-closed-coverage-deepseek-json",
            dispositions=tuple(
                EntityTargetDisposition(
                    target_node_id=node_id,
                    decision=EntityDispositionDecision.NO_ENTITY_REQUIRED,
                    reason="Target này không cần entity cho pass kiểm thử hiện tại.",
                )
                for node_id in context.target_node_ids
            ),
        )


def _write_config(
    tmp_path: Path, *, max_concurrency: int = 1
) -> tuple[Path, ClosedEntityBatchManifest]:
    config_path = tmp_path / "entity-extraction-v4.yaml"
    config_path.write_text(
        yaml.safe_dump(
            {
                "schemaVersion": "4.0",
                "cleanTreePath": "output/archives/legacy-processed/clean-tree.json",
                "canonicalEntitySetPath": ("data/graph_extraction/canonical-entities-v2.json"),
                "batchPath": str(tmp_path / "entity-contexts-v4.jsonl"),
                "manifestPath": str(tmp_path / "entity-contexts-v4.manifest.json"),
                "smokeReportPath": str(tmp_path / "entity-smoke-v4.json"),
                "smokeContextIds": [],
                "provider": "FPT_MARKETPLACE",
                "model": "DeepSeek-V4-Flash",
                "promptVersion": ("entity-extraction-v4-closed-coverage-deepseek-json"),
                "maxTargetsPerContext": 12,
                "maxContextCharacters": 50_000,
                "maxOutputTokens": 32_768,
                "timeoutSeconds": 600,
                "maxConcurrency": max_concurrency,
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )
    manifest = prepare_closed_entity_extraction_batch(
        config_path=config_path, repository_root=REPO_ROOT
    )
    return config_path, manifest


def test_v4_smoke_uses_recommended_six_and_resumes(tmp_path: Path) -> None:
    config_path, manifest = _write_config(tmp_path)
    extractor = FakeExtractor()

    partial = run_closed_entity_extraction_smoke(
        config_path=config_path,
        repository_root=REPO_ROOT,
        extractor=extractor,
        limit=2,
    )
    completed = run_closed_entity_extraction_smoke(
        config_path=config_path,
        repository_root=REPO_ROOT,
        extractor=extractor,
    )

    assert partial.processed_context_count == 2
    assert not partial.completed
    assert completed.completed
    assert completed.run_status is ClosedEntityRunStatus.COMPLETED
    assert completed.target_context_ids == manifest.recommended_smoke_context_ids
    assert extractor.calls == list(manifest.recommended_smoke_context_ids)


def test_v4_smoke_records_invalid_output_but_never_raw_error(tmp_path: Path) -> None:
    config_path, manifest = _write_config(tmp_path)
    failed_id = manifest.recommended_smoke_context_ids[1]

    report = run_closed_entity_extraction_smoke(
        config_path=config_path,
        repository_root=REPO_ROOT,
        extractor=FakeExtractor(
            {failed_id: ClosedEntityExtractionResponseError("raw model output")}
        ),
    )

    assert report.completed
    assert report.failed_context_count == 1
    assert report.failures[0].error_code is ClosedEntityFailureCode.INVALID_MODEL_OUTPUT
    assert "raw model output" not in report.model_dump_json()

    retry_extractor = FakeExtractor()
    repaired = retry_closed_entity_extraction_failures(
        config_path=config_path,
        repository_root=REPO_ROOT,
        extractor=retry_extractor,
    )

    assert repaired.run_kind.value == "SMOKE"
    assert repaired.failed_context_count == 0
    assert repaired.completed
    assert retry_extractor.calls == [failed_id]


def test_v4_full_seeds_successful_smoke_and_resumes(tmp_path: Path) -> None:
    config_path, manifest = _write_config(tmp_path)
    run_closed_entity_extraction_smoke(
        config_path=config_path,
        repository_root=REPO_ROOT,
        extractor=FakeExtractor(),
    )
    extractor = FakeExtractor()

    first = run_closed_entity_extraction_full(
        config_path=config_path,
        repository_root=REPO_ROOT,
        extractor=extractor,
        limit=2,
    )
    resumed = run_closed_entity_extraction_full(
        config_path=config_path,
        repository_root=REPO_ROOT,
        extractor=extractor,
        limit=1,
    )

    assert len(first.target_context_ids) == manifest.context_count
    assert manifest.context_count > 167
    assert first.seed_context_ids == manifest.recommended_smoke_context_ids
    assert first.processed_context_count == 8
    assert resumed.processed_context_count == 9
    assert len(extractor.calls) == 3
    assert not set(extractor.calls).intersection(first.seed_context_ids)


def test_v4_retry_replaces_failed_full_context(tmp_path: Path) -> None:
    config_path, manifest = _write_config(tmp_path)
    run_closed_entity_extraction_smoke(
        config_path=config_path,
        repository_root=REPO_ROOT,
        extractor=FakeExtractor(),
    )
    failed_id = next(
        context_id
        for context_id in (
            line.split('"contextId":"', 1)[1].split('"', 1)[0]
            for line in (tmp_path / "entity-contexts-v4.jsonl")
            .read_text(encoding="utf-8")
            .splitlines()
        )
        if context_id not in manifest.recommended_smoke_context_ids
    )
    failed = run_closed_entity_extraction_full(
        config_path=config_path,
        repository_root=REPO_ROOT,
        extractor=FakeExtractor({failed_id: ClosedEntityExtractionResponseError("bad output")}),
        limit=1,
    )
    retry_extractor = FakeExtractor()

    repaired = retry_closed_entity_extraction_failures(
        config_path=config_path,
        repository_root=REPO_ROOT,
        extractor=retry_extractor,
    )

    assert failed.failed_context_count == 1
    assert repaired.failed_context_count == 0
    assert repaired.processed_context_count == failed.processed_context_count
    assert retry_extractor.calls == [failed_id]


def test_v4_retry_can_process_multiple_failures_with_bounded_concurrency(
    tmp_path: Path,
) -> None:
    config_path, manifest = _write_config(tmp_path, max_concurrency=3)
    run_closed_entity_extraction_smoke(
        config_path=config_path,
        repository_root=REPO_ROOT,
        extractor=FakeExtractor(),
    )
    batch_ids = tuple(
        line.split('"contextId":"', 1)[1].split('"', 1)[0]
        for line in (tmp_path / "entity-contexts-v4.jsonl").read_text(encoding="utf-8").splitlines()
    )
    failed_ids = tuple(
        context_id
        for context_id in batch_ids
        if context_id not in manifest.recommended_smoke_context_ids
    )[:2]
    run_closed_entity_extraction_full(
        config_path=config_path,
        repository_root=REPO_ROOT,
        extractor=FakeExtractor(
            {
                context_id: ClosedEntityExtractionResponseError("bad output")
                for context_id in failed_ids
            }
        ),
        limit=2,
    )
    retry_extractor = FakeExtractor()

    repaired = retry_closed_entity_extraction_failures(
        config_path=config_path,
        repository_root=REPO_ROOT,
        extractor=retry_extractor,
    )

    assert repaired.failed_context_count == 0
    assert set(retry_extractor.calls) == set(failed_ids)


def test_v4_smoke_stops_after_provider_request_failure(tmp_path: Path) -> None:
    config_path, manifest = _write_config(tmp_path)
    first_id = manifest.recommended_smoke_context_ids[0]

    report = run_closed_entity_extraction_smoke(
        config_path=config_path,
        repository_root=REPO_ROOT,
        extractor=FakeExtractor({first_id: ProviderRequestError("secret body")}),
    )

    assert not report.completed
    assert report.processed_context_count == 1
    assert report.failures[0].error_code is ClosedEntityFailureCode.PROVIDER_REQUEST
    assert "secret body" not in report.model_dump_json()


def test_v4_full_rejects_failed_smoke(tmp_path: Path) -> None:
    config_path, manifest = _write_config(tmp_path)
    run_closed_entity_extraction_smoke(
        config_path=config_path,
        repository_root=REPO_ROOT,
        extractor=FakeExtractor(
            {
                manifest.recommended_smoke_context_ids[0]: (
                    ClosedEntityExtractionResponseError("bad output")
                )
            }
        ),
    )

    with pytest.raises(ValueError, match="successful smoke"):
        run_closed_entity_extraction_full(
            config_path=config_path,
            repository_root=REPO_ROOT,
            extractor=FakeExtractor(),
        )


def test_v4_concurrent_smoke_checkpoints_results_in_target_order(
    tmp_path: Path,
) -> None:
    config_path, manifest = _write_config(tmp_path, max_concurrency=3)

    report = run_closed_entity_extraction_smoke(
        config_path=config_path,
        repository_root=REPO_ROOT,
        extractor=FakeExtractor(),
    )

    assert report.completed
    assert tuple(result.context_id for result in report.results) == (
        manifest.recommended_smoke_context_ids
    )
