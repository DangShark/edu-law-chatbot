import json

import httpx
import pytest
from edu_law_rag.providers.chat import (
    ChatMessage,
    FptChatSettings,
    FptOpenAIChatClient,
    ProviderRateLimitError,
    ProviderRequestError,
    ProviderResponseCode,
    ProviderResponseError,
    ProviderSettingsError,
)


def _settings_values() -> dict[str, str]:
    return {
        "FPT_LLM_API_KEY": "test-secret",
        "FPT_LLM_BASE_URL": "https://mkp-api.fptcloud.com/v1",
        "FPT_LLM_MODEL": "DeepSeek-V4-Flash",
    }


def test_fpt_settings_fail_before_network_when_api_key_is_missing() -> None:
    values = _settings_values()
    values["FPT_LLM_API_KEY"] = ""

    with pytest.raises(ProviderSettingsError, match="FPT_LLM_API_KEY"):
        FptChatSettings.from_mapping(values)


def test_fpt_settings_reject_non_https_or_unexpected_host() -> None:
    values = _settings_values()
    values["FPT_LLM_BASE_URL"] = "http://localhost:8000/v1"

    with pytest.raises(ProviderSettingsError, match="mkp-api.fptcloud.com"):
        FptChatSettings.from_mapping(values)


def test_fpt_settings_reject_model_outside_graph_extraction_decision() -> None:
    values = _settings_values()
    values["FPT_LLM_MODEL"] = "another-model"

    with pytest.raises(ProviderSettingsError, match="DeepSeek-V4-Flash"):
        FptChatSettings.from_mapping(values)


def test_fpt_settings_support_task_specific_relation_budget() -> None:
    settings = FptChatSettings.from_mapping(
        _settings_values(), max_tokens=100_000, timeout_seconds=600
    )

    assert settings.max_tokens == 100_000
    assert settings.timeout_seconds == 600


def test_fpt_settings_reject_output_budget_above_provider_cap() -> None:
    with pytest.raises(ProviderSettingsError, match="invalid"):
        FptChatSettings.from_mapping(_settings_values(), max_tokens=200_001)


def test_fpt_client_uses_non_streaming_bounded_request() -> None:
    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        captured["authorization"] = request.headers["Authorization"]
        captured["payload"] = json.loads(request.content)
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {"role": "assistant", "content": '{"entities":[]}'},
                        "finish_reason": "stop",
                    }
                ]
            },
        )

    client = FptOpenAIChatClient(
        FptChatSettings.from_mapping(_settings_values()),
        httpx.Client(transport=httpx.MockTransport(handler)),
    )

    content = client.complete_json(
        (
            ChatMessage(role="system", content="Return JSON."),
            ChatMessage(role="user", content="{}"),
        )
    )

    assert content == '{"entities":[]}'
    assert captured["url"] == "https://mkp-api.fptcloud.com/v1/chat/completions"
    assert captured["authorization"] == "Bearer test-secret"
    assert captured["payload"] == {
        "model": "DeepSeek-V4-Flash",
        "messages": [
            {"role": "system", "content": "Return JSON."},
            {"role": "user", "content": "{}"},
        ],
        "temperature": 0.0,
        "max_tokens": 8192,
        "top_p": 1.0,
        "presence_penalty": 0.0,
        "frequency_penalty": 0.0,
        "stream": False,
    }
    client.close()


def test_fpt_client_exposes_typed_rate_limit_without_provider_body() -> None:
    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(429, json={"message": "quota detail must remain hidden"})

    client = FptOpenAIChatClient(
        FptChatSettings.from_mapping(_settings_values()),
        httpx.Client(transport=httpx.MockTransport(handler)),
    )

    with pytest.raises(ProviderRateLimitError, match="HTTP 429") as raised:
        client.complete_json((ChatMessage(role="user", content="{}"),))
    assert "quota detail" not in str(raised.value)
    client.close()


def test_fpt_client_exposes_safe_http_status_without_provider_body() -> None:
    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(503, json={"message": "internal provider detail"})

    client = FptOpenAIChatClient(
        FptChatSettings.from_mapping(_settings_values()),
        httpx.Client(transport=httpx.MockTransport(handler)),
    )

    with pytest.raises(ProviderRequestError) as raised:
        client.complete_json((ChatMessage(role="user", content="{}"),))
    assert raised.value.status_code == 503
    assert "internal provider detail" not in str(raised.value)
    client.close()


@pytest.mark.parametrize(
    ("response", "expected_code"),
    [
        ({"choices": []}, ProviderResponseCode.INVALID_ENVELOPE),
        (
            {"choices": [{"message": {"content": ""}, "finish_reason": "stop"}]},
            ProviderResponseCode.EMPTY_CONTENT,
        ),
        (
            {"choices": [{"message": {"content": "{}"}, "finish_reason": "length"}]},
            ProviderResponseCode.TRUNCATED,
        ),
    ],
)
def test_fpt_client_rejects_invalid_or_truncated_response(
    response: dict[str, object],
    expected_code: ProviderResponseCode,
) -> None:
    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=response)

    client = FptOpenAIChatClient(
        FptChatSettings.from_mapping(_settings_values()),
        httpx.Client(transport=httpx.MockTransport(handler)),
    )

    with pytest.raises(ProviderResponseError) as raised:
        client.complete_json((ChatMessage(role="user", content="{}"),))
    assert raised.value.code is expected_code
    client.close()
