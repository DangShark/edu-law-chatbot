from pathlib import Path

import edu_law_rag.workflow.runtime as runtime_module
import pytest
from edu_law_eval.legacy_workflow.index_validation import validate_standard_index
from edu_law_rag.providers.chat import ProviderSettingsError
from edu_law_rag.workflow.runtime import build_workflow_runtime


def test_runtime_requires_deepseek_before_loading_artifacts(tmp_path: Path) -> None:
    with pytest.raises(ProviderSettingsError, match="DEEPSEEK_API_KEY"):
        build_workflow_runtime(
            tmp_path,
            {"FPT_LLM_API_KEY": "stale-fpt-key", "DEEPSEEK_MODEL": "deepseek-flash"},
        )


def test_runtime_uses_deepseek_settings_before_loading_artifacts(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError, match="bookrag-v1.yaml"):
        build_workflow_runtime(
            tmp_path,
            {
                "DEEPSEEK_API_KEY": "test-only",
                "DEEPSEEK_API_BASE_URL": "https://api.deepseek.com",
                "DEEPSEEK_MODEL": "deepseek-flash",
            },
        )


def test_runtime_uses_quality_output_budget_for_deepseek_api(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    captured: list[dict[str, object]] = []

    def fake_settings(
        cls: type[object],
        values: object,
        *,
        max_tokens: int,
        timeout_seconds: float = 180.0,
        thinking: str = "disabled",
        reasoning_effort: str | None = None,
    ) -> object:
        del cls, values, timeout_seconds
        captured.append(
            {
                "max_tokens": max_tokens,
                "thinking": thinking,
                "reasoning_effort": reasoning_effort,
            }
        )
        return object()

    monkeypatch.setattr(
        runtime_module.DeepSeekChatSettings,
        "from_mapping",
        classmethod(fake_settings),
    )

    with pytest.raises(FileNotFoundError, match="bookrag-v1.yaml"):
        build_workflow_runtime(tmp_path, {})

    assert captured == [
        {
            "max_tokens": 8192,
            "thinking": "disabled",
            "reasoning_effort": None,
        },
        {
            "max_tokens": 65_536,
            "thinking": "enabled",
            "reasoning_effort": "high",
        },
    ]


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
