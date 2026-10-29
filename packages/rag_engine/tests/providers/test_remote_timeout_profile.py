import pytest
from edu_law_rag.providers.chat import ProviderSettingsError
from edu_law_rag.providers.query_factory import build_query_providers


@pytest.mark.parametrize("override,expected", [(None, 240), ("480", 480)])
def test_query_timeout_allows_host_decode_plus_queue_and_explicit_override(override, expected):
    environment = {
        "WORKFLOW_LLM_PROVIDER": "QWEN_REMOTE",
        "REMOTE_LLM_BASE_URL": "https://remote.example/v1",
        "REMOTE_LLM_TOKEN": "test-only",
    }
    if override is not None:
        environment["REMOTE_LLM_TIMEOUT_SECONDS"] = override
    with build_query_providers(environment) as providers:
        assert all(
            client.settings.timeout_seconds == expected
            for client in (providers.decision, providers.fast, providers.deep, providers.planner)
        )


@pytest.mark.parametrize("override", ["NaN", "bad", "0", "601"])
def test_invalid_timeout_is_rejected_before_creating_clients(override, monkeypatch):
    from edu_law_rag.providers import query_factory

    def forbidden(*_):
        pytest.fail("Invalid timeout must fail before creating clients")

    monkeypatch.setattr(query_factory, "RemoteChatClient", forbidden)
    with pytest.raises(ProviderSettingsError):
        build_query_providers(
            {
                "WORKFLOW_LLM_PROVIDER": "QWEN_REMOTE",
                "REMOTE_LLM_BASE_URL": "https://remote.example/v1",
                "REMOTE_LLM_TOKEN": "test-only",
                "REMOTE_LLM_TIMEOUT_SECONDS": override,
            }
        )
