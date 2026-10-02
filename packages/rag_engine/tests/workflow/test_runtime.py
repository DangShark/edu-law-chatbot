from pathlib import Path

import pytest
from edu_law_eval.legacy_workflow.index_validation import validate_standard_index
from edu_law_rag.providers.chat import ProviderSettingsError
from edu_law_rag.workflow.runtime import build_workflow_runtime


def test_runtime_requires_remote_before_loading_artifacts(tmp_path: Path) -> None:
    with pytest.raises(ProviderSettingsError, match="REMOTE_LLM_BASE_URL"):
        build_workflow_runtime(
            tmp_path,
            {"FPT_LLM_API_KEY": "stale-fpt-key", "DEEPSEEK_MODEL": "deepseek-flash"},
        )


def test_runtime_uses_qwen_settings_without_vendor_keys(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError, match="bookrag-v1.yaml"):
        build_workflow_runtime(
            tmp_path,
            {
                "REMOTE_LLM_BASE_URL": "https://colab.example/v1",
                "REMOTE_LLM_TOKEN": "test-only",
            },
        )


def test_runtime_rejects_vendor_query_time_configuration(tmp_path: Path) -> None:
    with pytest.raises(ProviderSettingsError, match="QWEN_REMOTE"):
        build_workflow_runtime(tmp_path, {"WORKFLOW_LLM_PROVIDER": "DEEPSEEK"})


def test_standard_index_validation_fails_when_manifest_is_missing(tmp_path: Path) -> None:
    config = tmp_path / "configs/retrieval/standard-v1-3.yaml"
    config.parent.mkdir(parents=True)
    config.write_text(
        "collectionName: test\n"
        "cleanTreePath: data/processed/tree.json\n"
        "indexPath: data/indexes/test/qdrant\n"
        "manifestPath: data/indexes/test/manifest.json\n"
        "denseModelCachePath: data/model_cache/test-dense\n"
        "sparseModelCachePath: data/model_cache/test-sparse\n"
        "contentStrategy: ARTICLE_ONLY\n"
        "denseModel: dense\n"
        "denseModelRevision: 0123456789abcdef0123456789abcdef01234567\n"
        "denseDimension: 2\n"
        'denseQueryPrefix: "query:"\n'
        'densePassagePrefix: "passage:"\n'
        "sparseModel: sparse\n"
        "candidateLimit: 20\n"
        "topK: 5\n"
        "denseRrfWeight: 1\n"
        "lexicalRrfWeight: 10\n",
        encoding="utf-8",
    )
    with pytest.raises(FileNotFoundError, match="manifest"):
        validate_standard_index(tmp_path, config)
