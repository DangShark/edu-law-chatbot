import hashlib
import json
from pathlib import Path

import yaml
from edu_law_rag.graph.relations.batch import prepare_relation_extraction_batch
from edu_law_rag.graph.relations.extraction import (
    RelationExtractionContext,
    RelationExtractionResponseError,
    RelationExtractionResult,
)
from edu_law_rag.graph.relations.runner import (
    _full_report_path,
    retry_relation_extraction_failures,
    run_relation_extraction_full,
    run_relation_extraction_smoke,
    run_selective_relation_extraction,
)
from edu_law_rag.providers.chat import ProviderRequestError


def test_full_report_path_supports_targeted_repair_artifacts() -> None:
    smoke = Path("data/graph_extraction/relation-repair-smoke-v4.json")

    assert _full_report_path(smoke) == Path("data/graph_extraction/relation-repair-full-v4.json")


REPO_ROOT = next(
    parent for parent in Path(__file__).resolve().parents if (parent / "pyproject.toml").is_file()
)
SMOKE_CONTEXT_IDS = (
    "relation-context:vnu_qd_3079_2010:attached_regulation:article_9:part_01",
    "relation-context:vnu_qd_5115_2014:decision_body",
    "relation-context:vnu_qd_3626_2022:decision_body",
    "relation-context:vnu_qd_5115_2014:attached_regulation:article_5:part_03",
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
            prompt_version="relation-extraction-v6-canonical-regulates-deepseek-json",
            relations=(),
        )


def _write_config(tmp_path: Path, *, max_concurrency: int = 1) -> Path:
    config_path = tmp_path / "relation-extraction.yaml"
    config_path.write_text(
        yaml.safe_dump(
            {
                "schemaVersion": "2.0",
                "cleanTreePath": "output/archives/legacy-processed/clean-tree.json",
                "canonicalEntitySetPath": ("data/graph_extraction/canonical-entities-v4.json"),
                "batchPath": str(tmp_path / "relation-contexts.jsonl"),
                "manifestPath": str(tmp_path / "relation-contexts.manifest.json"),
                "smokeReportPath": str(tmp_path / "relation-smoke-test.json"),
                "smokeContextIds": list(SMOKE_CONTEXT_IDS),
                "provider": "FPT_MARKETPLACE",
                "model": "DeepSeek-V4-Flash",
                "promptVersion": "relation-extraction-v6-canonical-regulates-deepseek-json",
                "maxContextCharacters": 450_000,
                "maxLocalEntitiesPerContext": 15,
                "maxConceptProvisionPairsPerContext": 24,
                "maxNodesPerContext": 8,
                "maxNodeProvisionProductPerContext": 32,
                "maxOutputTokens": 16_384,
                "timeoutSeconds": 600,
                "maxConcurrency": max_concurrency,
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )
    prepare_relation_extraction_batch(config_path=config_path, repository_root=REPO_ROOT)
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

    assert len(report.target_context_ids) == 405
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
        extractor=FakeExtractor({failed_context_id: RelationExtractionResponseError("bad output")}),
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


def test_retry_relation_failures_continues_after_context_gateway_timeout(
    tmp_path: Path,
) -> None:
    config_path = _write_config(tmp_path)
    first_context_id, second_context_id = SMOKE_CONTEXT_IDS[:2]
    run_relation_extraction_smoke(
        config_path=config_path,
        repository_root=REPO_ROOT,
        extractor=FakeExtractor(
            {
                first_context_id: RelationExtractionResponseError("bad output"),
                second_context_id: RelationExtractionResponseError("bad output"),
            }
        ),
        limit=2,
    )
    retry_extractor = FakeExtractor(
        {first_context_id: ProviderRequestError("gateway timeout", status_code=524)}
    )

    repaired = retry_relation_extraction_failures(
        config_path=config_path,
        repository_root=REPO_ROOT,
        extractor=retry_extractor,
    )

    assert retry_extractor.calls == [first_context_id, second_context_id]
    assert repaired.successful_context_count == 1
    assert repaired.failed_context_count == 1
    assert repaired.failures[0].context_id == first_context_id


def test_relation_report_records_safe_provider_http_status(tmp_path: Path) -> None:
    config_path = _write_config(tmp_path)
    failed_context_id = SMOKE_CONTEXT_IDS[0]

    report = run_relation_extraction_smoke(
        config_path=config_path,
        repository_root=REPO_ROOT,
        extractor=FakeExtractor(
            {failed_context_id: ProviderRequestError("sanitized", status_code=503)}
        ),
        limit=1,
    )

    assert report.failures[0].http_status == 503
    assert "sanitized" not in report.model_dump_json()


def test_relation_runner_checkpoints_concurrent_results_in_target_order(
    tmp_path: Path,
) -> None:
    config_path = _write_config(tmp_path, max_concurrency=3)

    report = run_relation_extraction_smoke(
        config_path=config_path,
        repository_root=REPO_ROOT,
        extractor=FakeExtractor(),
    )

    assert report.completed
    assert tuple(result.context_id for result in report.results) == SMOKE_CONTEXT_IDS


def test_selective_relation_runner_executes_two_contexts_without_fake_smoke(
    tmp_path: Path,
) -> None:
    clean_tree_path = REPO_ROOT / "output/archives/legacy-processed/clean-tree.json"
    graph_path = REPO_ROOT / "output/archives/legacy-processed/clean-graph-v4-final.json"
    cases_path = tmp_path / "selective-cases.json"
    config_path = tmp_path / "selective-config.yaml"
    cases_path.write_text(
        json.dumps(
            {
                "schemaVersion": "1.0",
                "cleanTreeSha256": hashlib.sha256(clean_tree_path.read_bytes()).hexdigest(),
                "sourceGraphSha256": hashlib.sha256(graph_path.read_bytes()).hexdigest(),
                "cases": [
                    {
                        "caseId": "cleanup:a",
                        "targetEntityId": "entity:legal_concept:b319bfd4c360be3dfc12cb13",
                        "endpointEntityId": "entity:provision:5885675d99cd2f5c880c105b",
                        "nodeIds": [
                            "node:vnu_qd_3079_2010:attached_regulation:article_7",
                            "node:vnu_qd_3079_2010:attached_regulation:article_14",
                        ],
                    },
                    {
                        "caseId": "cleanup:b",
                        "targetEntityId": "entity:legal_concept:e0333e67542280716473c845",
                        "endpointEntityId": "entity:provision:bbeb105122fe1927b305a065",
                        "nodeIds": [
                            "node:vnu_qd_3626_2022:attached_regulation:article_44:clause_1:point_c"
                        ],
                    },
                ],
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    report_path = tmp_path / "relation-selective-full.json"
    config_path.write_text(
        yaml.safe_dump(
            {
                "schemaVersion": "2.0",
                "cleanTreePath": "output/archives/legacy-processed/clean-tree.json",
                "canonicalEntitySetPath": "data/graph_extraction/canonical-entities-v4.json",
                "sourceGraphPath": "output/archives/legacy-processed/clean-graph-v4-final.json",
                "selectiveRepairCasesPath": str(cases_path),
                "repairTargetMode": "SELECTIVE_CASES",
                "batchPath": str(tmp_path / "selective-batch.jsonl"),
                "manifestPath": str(tmp_path / "selective-manifest.json"),
                "fullReportPath": str(report_path),
                "provider": "FPT_MARKETPLACE",
                "model": "DeepSeek-V4-Flash",
                "promptVersion": "relation-extraction-v10-coverage-deepseek-json",
                "maxContextCharacters": 450_000,
                "maxOutputTokens": 65_536,
                "timeoutSeconds": 600,
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )
    prepare_relation_extraction_batch(config_path=config_path, repository_root=REPO_ROOT)

    class SelectiveFakeExtractor:
        def __init__(self) -> None:
            self.calls: list[str] = []

        def extract(self, context: RelationExtractionContext) -> RelationExtractionResult:
            self.calls.append(context.context_id)
            return RelationExtractionResult(
                context_id=context.context_id,
                model_name="DeepSeek-V4-Flash",
                prompt_version="relation-extraction-v10-coverage-deepseek-json",
                relations=(),
                dispositions=(),
            )

    extractor = SelectiveFakeExtractor()
    report = run_selective_relation_extraction(
        config_path=config_path,
        repository_root=REPO_ROOT,
        extractor=extractor,
    )

    assert report.completed
    assert report.run_kind.value == "FULL"
    assert report.selective_repair is True
    assert len(report.target_context_ids) == 2
    assert extractor.calls == list(report.target_context_ids)
    assert report_path.is_file()
