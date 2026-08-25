from pathlib import Path

import yaml
from edu_law_rag.llm_provider import ProviderRequestError
from edu_law_rag.relation_batch import prepare_relation_extraction_batch
from edu_law_rag.relation_extraction import (
    RelationExtractionContext,
    RelationExtractionResponseError,
    RelationExtractionResult,
)
from edu_law_rag.relation_runner import (
    retry_relation_extraction_failures,
    run_relation_extraction_full,
    run_relation_extraction_smoke,
)

REPO_ROOT = Path(__file__).resolve().parents[3]
SMOKE_CONTEXT_IDS = (
    "relation-context:vnu_qd_3079_2010:attached_regulation:article_9",
    "relation-context:vnu_qd_5115_2014:decision_body",
    "relation-context:vnu_qd_3626_2022:decision_body",
    "relation-context:vnu_qd_5115_2014:attached_regulation:article_5",
    "relation-context:vnu_qd_3626_2022:attached_regulation:article_51",
)


class FakeExtractor:
    def __init__(self, failures: dict[str, Exception] | None = None) -> None:
        self.failures = failures or {}
        self.calls: list[str] = []

    def extract(self, context: RelationExtractionContext) -> RelationExtractionResult:
        self.calls.append(context.context_id)
        failure = self.failures.get(context.context_id)
        if failure is not None:
            raise failure
        return RelationExtractionResult(
            context_id=context.context_id,
            model_name="DeepSeek-V4-Flash",
            prompt_version="relation-extraction-v5-deepseek-json",
            relations=(),
        )


def _write_config(tmp_path: Path) -> Path:
    config_path = tmp_path / "relation-extraction.yaml"
    config_path.write_text(
        yaml.safe_dump(
            {
                "schemaVersion": "1.0",
                "cleanTreePath": "data/processed/clean-tree.json",
                "entityCandidatesPath": (
                    "data/graph_extraction/entity-candidates-v3.json"
                ),
                "batchPath": str(tmp_path / "relation-contexts.jsonl"),
                "manifestPath": str(tmp_path / "relation-contexts.manifest.json"),
                "smokeReportPath": str(tmp_path / "relation-smoke-test.json"),
                "smokeContextIds": list(SMOKE_CONTEXT_IDS),
                "provider": "FPT_MARKETPLACE",
                "model": "DeepSeek-V4-Flash",
                "promptVersion": "relation-extraction-v5-deepseek-json",
                "maxContextCharacters": 450_000,
                "maxOutputTokens": 16_384,
                "timeoutSeconds": 600,
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )
    prepare_relation_extraction_batch(
        config_path=config_path, repository_root=REPO_ROOT
    )
    return config_path


def test_relation_smoke_resumes_without_duplicate_calls(tmp_path: Path) -> None:
    config_path = _write_config(tmp_path)
    extractor = FakeExtractor()

    partial = run_relation_extraction_smoke(
        config_path=config_path,
        repository_root=REPO_ROOT,
        extractor=extractor,
        limit=2,
    )
    complete = run_relation_extraction_smoke(
        config_path=config_path,
        repository_root=REPO_ROOT,
        extractor=extractor,
    )

    assert partial.processed_context_count == 2
    assert not partial.completed
    assert complete.completed
    assert complete.failed_context_count == 0
    assert extractor.calls == list(SMOKE_CONTEXT_IDS)


def test_relation_full_run_seeds_smoke_and_only_calls_remaining_contexts(
    tmp_path: Path,
) -> None:
    config_path = _write_config(tmp_path)
    run_relation_extraction_smoke(
        config_path=config_path,
        repository_root=REPO_ROOT,
        extractor=FakeExtractor(),
    )
    extractor = FakeExtractor()

    report = run_relation_extraction_full(
        config_path=config_path,
        repository_root=REPO_ROOT,
        extractor=extractor,
        limit=2,
    )

    assert len(report.target_context_ids) == 167
    assert report.seed_context_ids == SMOKE_CONTEXT_IDS
    assert report.processed_context_count == 7
    assert len(extractor.calls) == 2
    assert not set(extractor.calls).intersection(SMOKE_CONTEXT_IDS)


def test_retry_relation_failures_repairs_partial_smoke_before_resume(
    tmp_path: Path,
) -> None:
    config_path = _write_config(tmp_path)
    failed_context_id = SMOKE_CONTEXT_IDS[1]
    failed = run_relation_extraction_smoke(
        config_path=config_path,
        repository_root=REPO_ROOT,
        extractor=FakeExtractor(
            {failed_context_id: RelationExtractionResponseError("bad output")}
        ),
        limit=2,
    )
    retry_extractor = FakeExtractor()

    repaired = retry_relation_extraction_failures(
        config_path=config_path,
        repository_root=REPO_ROOT,
        extractor=retry_extractor,
    )

    assert failed.failed_context_count == 1
    assert failed.failures[0].validation_code == "INVALID_JSON_OR_SCHEMA"
    assert repaired.run_kind.value == "SMOKE"
    assert repaired.failed_context_count == 0
    assert repaired.processed_context_count == 2
    assert retry_extractor.calls == [failed_context_id]


def test_relation_report_records_safe_provider_http_status(tmp_path: Path) -> None:
    config_path = _write_config(tmp_path)
    failed_context_id = SMOKE_CONTEXT_IDS[0]

    report = run_relation_extraction_smoke(
        config_path=config_path,
        repository_root=REPO_ROOT,
        extractor=FakeExtractor(
            {
                failed_context_id: ProviderRequestError(
                    "sanitized", status_code=503
                )
            }
        ),
        limit=1,
    )

    assert report.failures[0].http_status == 503
    assert "sanitized" not in report.model_dump_json()
