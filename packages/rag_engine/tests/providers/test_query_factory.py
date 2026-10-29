import pytest
from edu_law_rag.providers.chat import ProviderSettingsError
from edu_law_rag.providers.query_factory import build_query_providers, runtime_deep_thinking
from edu_law_rag.providers.remote import QWEN_MODEL


def test_all_query_roles_use_qwen_without_vendor_credentials() -> None:
    with build_query_providers(
        {
            "WORKFLOW_LLM_PROVIDER": "QWEN_REMOTE",
            "REMOTE_LLM_BASE_URL": "https://remote.example/v1",
            "REMOTE_LLM_TOKEN": "test-only",
        }
    ) as providers:
        clients = (providers.decision, providers.fast, providers.deep, providers.planner)
        assert {client.model for client in clients} == {QWEN_MODEL}
        assert all(client.settings.enable_thinking is False for client in clients)
        assert [client.settings.max_tokens for client in clients] == [1024, 8192, 16384, 1024]
        assert providers.rerank.settings.max_tokens == 2048
        assert not providers.rerank.settings.enable_thinking
        assert providers.rerank is not providers.fast
        assert providers.support.settings.max_tokens == 4096
        assert not providers.support.settings.enable_thinking
        assert providers.support is not providers.planner


@pytest.mark.parametrize("provider", ["DEEPSEEK", "FPT", "unknown"])
def test_query_provider_does_not_allow_commercial_fallback(provider: str) -> None:
    with pytest.raises(ProviderSettingsError, match="QWEN_REMOTE"):
        build_query_providers({"WORKFLOW_LLM_PROVIDER": provider})


def test_deep_thinking_is_explicit_opt_in_not_a_deepseek_effort_setting() -> None:
    with build_query_providers(
        {
            "WORKFLOW_LLM_PROVIDER": "QWEN_REMOTE",
            "REMOTE_LLM_BASE_URL": "https://remote.example/v1",
            "REMOTE_LLM_TOKEN": "test-only",
            "REMOTE_LLM_DEEP_THINKING": "1",
        }
    ) as providers:
        assert providers.deep.settings.enable_thinking is True
        assert not providers.decision.settings.enable_thinking


def test_invalid_budget_fails_before_any_remote_connection() -> None:
    with pytest.raises(ProviderSettingsError):
        build_query_providers(
            {
                "WORKFLOW_LLM_PROVIDER": "QWEN_REMOTE",
                "REMOTE_LLM_BASE_URL": "https://remote.example/v1",
                "REMOTE_LLM_TOKEN": "test-only",
                "REMOTE_LLM_FAST_MAX_TOKENS": "NaN",
            }
        )


def test_vendor_key_cannot_replace_missing_remote_host(monkeypatch: pytest.MonkeyPatch) -> None:
    def unexpected_client(*args: object, **kwargs: object) -> None:
        pytest.fail("Missing remote configuration must fail before creating an HTTP client")

    monkeypatch.setattr("httpx.Client", unexpected_client)
    with pytest.raises(ProviderSettingsError, match="REMOTE_LLM_BASE_URL"):
        build_query_providers(
            {"WORKFLOW_LLM_PROVIDER": "QWEN_REMOTE", "DEEPSEEK_API_KEY": "not-a-secret-test-key"}
        )


def test_default_query_provider_is_empiriolabs_with_deep_thinking() -> None:
    # T165 (user 27/10): Modal/Colab is dropped, so an unset provider means EmpirioLabs.
    with pytest.raises(ProviderSettingsError, match="EMPIRIOLABS_API_KEY"):
        build_query_providers({})
    assert runtime_deep_thinking({}) is True
