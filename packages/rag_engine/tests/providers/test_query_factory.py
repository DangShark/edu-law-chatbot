import pytest
from edu_law_rag.providers.chat import ProviderSettingsError
from edu_law_rag.providers.query_factory import build_query_providers
from edu_law_rag.providers.remote import QWEN_MODEL


def test_all_query_roles_use_qwen_without_vendor_credentials() -> None:
    with build_query_providers(
        {"REMOTE_LLM_BASE_URL": "https://colab.example/v1", "REMOTE_LLM_TOKEN": "test-only"}
    ) as providers:
        clients = (providers.decision, providers.fast, providers.deep, providers.planner)
        assert {client.model for client in clients} == {QWEN_MODEL}
        assert all(client.settings.enable_thinking is False for client in clients)
        assert [client.settings.max_tokens for client in clients] == [1024, 8192, 16384, 1024]


@pytest.mark.parametrize("provider", ["DEEPSEEK", "FPT", "unknown"])
def test_query_provider_does_not_allow_commercial_fallback(provider: str) -> None:
    with pytest.raises(ProviderSettingsError, match="QWEN_REMOTE"):
        build_query_providers({"WORKFLOW_LLM_PROVIDER": provider})


def test_deep_thinking_is_explicit_opt_in_not_a_deepseek_effort_setting() -> None:
    with build_query_providers(
        {
            "REMOTE_LLM_BASE_URL": "https://colab.example/v1",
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
                "REMOTE_LLM_BASE_URL": "https://colab.example/v1",
                "REMOTE_LLM_TOKEN": "test-only",
                "REMOTE_LLM_FAST_MAX_TOKENS": "NaN",
            }
        )
