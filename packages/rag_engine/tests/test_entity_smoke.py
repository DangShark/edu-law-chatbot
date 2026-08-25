from pathlib import Path

import pytest
import yaml
from edu_law_rag.entity_batch import prepare_entity_extraction_batch
from edu_law_rag.entity_extraction import (
    EntityExtractionContext,
    EntityExtractionResponseError,
    EntityExtractionResult,
)
from edu_law_rag.entity_smoke import (
    EntitySmokeFailureCode,
    EntitySmokeRunStatus,
    retry_entity_extraction_failures,
    run_entity_extraction_full,
    run_entity_extraction_smoke,
)
from edu_law_rag.llm_provider import ProviderRequestError

REPO_ROOT = Path(__file__).resolve().parents[3]
SMOKE_CONTEXT_IDS = (
    "context:vnu_qd_3079_2010",
    "context:vnu_qd_5115_2014",
    "context:vnu_qd_3626_2022",
    "context:vnu_qd_3079_2010:attached_regulation:article_23",
    "context:vnu_qd_3626_2022:attached_regulation:article_23",
)


class FakeExtractor:
    def __init__(self, failures: dict[str, Exception] | None = None) -> None:
        self.failures = failures or {}
        self.calls: list[str] = []

    def extract(self, context: EntityExtractionContext) -> EntityExtractionResult:
        context_id = context.context_id
        self.calls.append(context_id)
        failure = self.failures.get(context_id)
        if failure is not None:
            raise failure
        return EntityExtractionResult(
            context_id=context_id,
            model_name="DeepSeek-V4-Flash",
            prompt_version="entity-extraction-v3-deepseek-json",
            entities=(),
        )


def _write_config(tmp_path: Path) -> Path:
    config_path = tmp_path / "entity-extraction.yaml"
    config_path.write_text(
        yaml.safe_dump(
            {
                "schemaVersion": "1.0",
                "cleanTreePath": "data/processed/clean-tree.json",
                "batchPath": str(tmp_path / "entity-contexts.jsonl"),
                "manifestPath": str(tmp_path / "entity-contexts.manifest.json"),
                "smokeReportPath": str(tmp_path / "entity-smoke-test.json"),
                "smokeContextIds": list(SMOKE_CONTEXT_IDS),
                "provider": "FPT_MARKETPLACE",
                "model": "DeepSeek-V4-Flash",
                "promptVersion": "entity-extraction-v3-deepseek-json",
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )
    prepare_entity_extraction_batch(
        config_path=config_path, repository_root=REPO_ROOT
    )
    return config_path


def test_smoke_run_persists_each_prefix_and_resumes_without_duplicate_calls(
    tmp_path: Path,
) -> None:
    config_path = _write_config(tmp_path)
    extractor = FakeExtractor()

    partial = run_entity_extraction_smoke(
        config_path=config_path,
        repository_root=REPO_ROOT,
        extractor=extractor,
        limit=2,
    )
    completed = run_entity_extraction_smoke(
        config_path=config_path,
        repository_root=REPO_ROOT,
        extractor=extractor,
    )

    assert partial.processed_context_count == 2
    assert not partial.completed
    assert completed.completed
    assert completed.successful_context_count == 5
    assert completed.failed_context_count == 0
    assert extractor.calls == list(SMOKE_CONTEXT_IDS)
    assert (tmp_path / "entity-smoke-test.json").is_file()


def test_smoke_run_records_invalid_model_output_and_continues(tmp_path: Path) -> None:
    config_path = _write_config(tmp_path)
    invalid_id = SMOKE_CONTEXT_IDS[1]
    extractor = FakeExtractor(
        {invalid_id: EntityExtractionResponseError("untrusted raw model output")}
    )

    report = run_entity_extraction_smoke(
        config_path=config_path,
        repository_root=REPO_ROOT,
        extractor=extractor,
    )

    assert report.completed
    assert report.successful_context_count == 4
    assert report.failed_context_count == 1
    assert report.run_status is EntitySmokeRunStatus.COMPLETED_WITH_FAILURES
    assert report.failures[0].context_id == invalid_id
    assert report.failures[0].error_code is EntitySmokeFailureCode.INVALID_MODEL_OUTPUT
    assert "untrusted raw model output" not in report.model_dump_json()


def test_smoke_run_stops_after_provider_request_failure(tmp_path: Path) -> None:
    config_path = _write_config(tmp_path)
    extractor = FakeExtractor(
        {SMOKE_CONTEXT_IDS[0]: ProviderRequestError("secret provider body")}
    )

    report = run_entity_extraction_smoke(
        config_path=config_path,
        repository_root=REPO_ROOT,
        extractor=extractor,
    )

    assert not report.completed
    assert report.processed_context_count == 1
    assert report.failures[0].error_code is EntitySmokeFailureCode.PROVIDER_REQUEST
    assert "secret provider body" not in report.model_dump_json()
    assert extractor.calls == [SMOKE_CONTEXT_IDS[0]]


def test_full_run_seeds_valid_smoke_and_resumes_without_calling_seed_contexts(
    tmp_path: Path,
) -> None:
    config_path = _write_config(tmp_path)
    smoke_extractor = FakeExtractor()
    smoke = run_entity_extraction_smoke(
        config_path=config_path,
        repository_root=REPO_ROOT,
        extractor=smoke_extractor,
    )
    full_extractor = FakeExtractor()

    first = run_entity_extraction_full(
        config_path=config_path,
        repository_root=REPO_ROOT,
        extractor=full_extractor,
        limit=2,
    )
    resumed = run_entity_extraction_full(
        config_path=config_path,
        repository_root=REPO_ROOT,
        extractor=full_extractor,
        limit=1,
    )

    assert smoke.completed
    assert len(first.target_context_ids) == 167
    assert first.seed_context_ids == SMOKE_CONTEXT_IDS
    assert first.processed_context_count == 7
    assert resumed.processed_context_count == 8
    assert len(full_extractor.calls) == 3
    assert not set(full_extractor.calls).intersection(SMOKE_CONTEXT_IDS)


def test_full_run_rejects_smoke_with_failure_before_calling_extractor(
    tmp_path: Path,
) -> None:
    config_path = _write_config(tmp_path)
    smoke_extractor = FakeExtractor(
        {SMOKE_CONTEXT_IDS[0]: EntityExtractionResponseError("bad output")}
    )
    smoke = run_entity_extraction_smoke(
        config_path=config_path,
        repository_root=REPO_ROOT,
        extractor=smoke_extractor,
    )
    full_extractor = FakeExtractor()

    with pytest.raises(ValueError, match="successful smoke"):
        run_entity_extraction_full(
            config_path=config_path,
            repository_root=REPO_ROOT,
            extractor=full_extractor,
        )

    assert smoke.failed_context_count == 1
    assert full_extractor.calls == []


def test_retry_full_failures_replaces_only_failed_context_with_valid_result(
    tmp_path: Path,
) -> None:
    config_path = _write_config(tmp_path)
    run_entity_extraction_smoke(
        config_path=config_path,
        repository_root=REPO_ROOT,
        extractor=FakeExtractor(),
    )
    failed_context_id = "context:vnu_qd_3079_2010:decision_body:article_1"
    failed = run_entity_extraction_full(
        config_path=config_path,
        repository_root=REPO_ROOT,
        extractor=FakeExtractor(
            {failed_context_id: EntityExtractionResponseError("bad output")}
        ),
        limit=1,
    )
    retry_extractor = FakeExtractor()

    repaired = retry_entity_extraction_failures(
        config_path=config_path,
        repository_root=REPO_ROOT,
        extractor=retry_extractor,
    )

    assert failed.failed_context_count == 1
    assert repaired.failed_context_count == 0
    assert repaired.successful_context_count == 6
    assert repaired.processed_context_count == failed.processed_context_count
    assert retry_extractor.calls == [failed_context_id]
