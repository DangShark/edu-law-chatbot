import json

import httpx
import pytest
from edu_law_rag.providers.chat import (
    ChatMessage,
    DeepSeekChatSettings,
    DeepSeekOpenAIChatClient,
    ProviderRateLimitError,
    ProviderRequestError,
    ProviderResponseCode,
    ProviderResponseError,
    ProviderSettingsError,
    ProviderTimeoutError,
)
from edu_law_rag.providers.telemetry import capture_workflow_telemetry, provider_stage


def _settings_values() -> dict[str, str]:
    return {
        "DEEPSEEK_API_KEY": "test-secret",
        "DEEPSEEK_API_BASE_URL": "https://api.deepseek.com",
        "DEEPSEEK_MODEL": "deepseek-flash",
    }


def test_chat_message_accepts_context_above_old_runtime_character_limit() -> None:
    message = ChatMessage(role="user", content="x" * 700_000)

    assert len(message.content) == 700_000


def test_deepseek_settings_fail_before_network_when_api_key_is_missing() -> None:
    values = _settings_values()
    values["DEEPSEEK_API_KEY"] = ""

    with pytest.raises(ProviderSettingsError, match="DEEPSEEK_API_KEY"):
        DeepSeekChatSettings.from_mapping(values)


@pytest.mark.parametrize(
    "base_url",
    [
        "http://api.deepseek.com",
        "https://example.com",
        "https://api.deepseek.com:8443",
        "https://user@api.deepseek.com",
        "https://api.deepseek.com/v1",
        "https://api.deepseek.com?redirect=1",
        "https://api.deepseek.com#fragment",
    ],
)
def test_deepseek_settings_reject_noncanonical_endpoint(base_url: str) -> None:
    values = _settings_values()
    values["DEEPSEEK_API_BASE_URL"] = base_url

    with pytest.raises(ProviderSettingsError, match="DEEPSEEK_API_BASE_URL"):
        DeepSeekChatSettings.from_mapping(values)


def test_deepseek_settings_reject_legacy_or_unapproved_model() -> None:
    for model in ("DeepSeek-V4.1-Flash", "deepseek-v4-flash", "another-model"):
        values = _settings_values()
        values["DEEPSEEK_MODEL"] = model
        with pytest.raises(ProviderSettingsError, match="deepseek-flash"):
            DeepSeekChatSettings.from_mapping(values)


def test_deepseek_settings_support_documented_output_cap() -> None:
    settings = DeepSeekChatSettings.from_mapping(
        _settings_values(), max_tokens=393_216, timeout_seconds=600
    )

    assert settings.max_tokens == 393_216
    assert settings.timeout_seconds == 600

    with pytest.raises(ProviderSettingsError, match="invalid"):
        DeepSeekChatSettings.from_mapping(_settings_values(), max_tokens=393_217)


def test_deepseek_client_uses_non_thinking_json_request_at_temperature_zero() -> None:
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

    client = DeepSeekOpenAIChatClient(
        DeepSeekChatSettings.from_mapping(_settings_values()),
        httpx.Client(transport=httpx.MockTransport(handler)),
    )

    content = client.complete_json(
        (
            ChatMessage(role="system", content="Chỉ trả về JSON hợp lệ."),
            ChatMessage(role="user", content="{}"),
        )
    )

    assert content == '{"entities":[]}'
    assert captured["url"] == "https://api.deepseek.com/chat/completions"
    assert captured["authorization"] == "Bearer test-secret"
    assert captured["payload"] == {
        "model": "deepseek-flash",
        "messages": [
            {"role": "system", "content": "Chỉ trả về JSON hợp lệ."},
            {"role": "user", "content": "{}"},
        ],
        "temperature": 0.0,
        "max_tokens": 8192,
        "thinking": {"type": "disabled"},
        "response_format": {"type": "json_object"},
        "stream": False,
    }
    client.close()


def test_deepseek_client_supports_high_effort_thinking_json_request() -> None:
    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["payload"] = json.loads(request.content)
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {"role": "assistant", "content": '{"ok":true}'},
                        "finish_reason": "stop",
                    }
                ]
            },
        )

    settings = DeepSeekChatSettings.from_mapping(
        _settings_values(),
        max_tokens=65_536,
        thinking="enabled",
        reasoning_effort="high",
    )
    client = DeepSeekOpenAIChatClient(
        settings,
        httpx.Client(transport=httpx.MockTransport(handler)),
    )

    assert client.complete_json((ChatMessage(role="user", content="Trả JSON."),)) == '{"ok":true}'
    payload = captured["payload"]
    assert isinstance(payload, dict)
    assert payload["temperature"] == 0.0
    assert payload["max_tokens"] == 65_536
    assert payload["thinking"] == {"type": "enabled"}
    assert payload["reasoning_effort"] == "high"
    assert payload["response_format"] == {"type": "json_object"}
    client.close()


def test_deepseek_client_captures_usage_without_prompt_or_response_content() -> None:
    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {"role": "assistant", "content": '{"ok":true}'},
                        "finish_reason": "stop",
                    }
                ],
                "usage": {
                    "prompt_tokens": 120,
                    "completion_tokens": 30,
                    "total_tokens": 150,
                    "completion_tokens_details": {"reasoning_tokens": 18},
                },
            },
        )

    client = DeepSeekOpenAIChatClient(
        DeepSeekChatSettings.from_mapping(_settings_values()),
        httpx.Client(transport=httpx.MockTransport(handler)),
    )

    with capture_workflow_telemetry() as telemetry, provider_stage("generation"):
        assert (
            client.complete_json((ChatMessage(role="user", content="Trả JSON."),))
            == '{"ok":true}'
        )

    assert len(telemetry.provider_calls) == 1
    call = telemetry.provider_calls[0]
    assert call.stage == "generation"
    assert call.model == "deepseek-flash"
    assert call.prompt_tokens == 120
    assert call.completion_tokens == 30
    assert call.reasoning_tokens == 18
    assert call.total_tokens == 150
    assert not hasattr(call, "messages")
    assert not hasattr(call, "content")
    client.close()


def test_deepseek_client_exposes_typed_rate_limit_without_provider_body() -> None:
    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(429, json={"message": "quota detail must remain hidden"})

    client = DeepSeekOpenAIChatClient(
        DeepSeekChatSettings.from_mapping(_settings_values()),
        httpx.Client(transport=httpx.MockTransport(handler)),
    )

    with pytest.raises(ProviderRateLimitError, match="HTTP 429") as raised:
        client.complete_json((ChatMessage(role="user", content="{}"),))
    assert "quota detail" not in str(raised.value)
    client.close()


def test_deepseek_client_exposes_safe_http_status_without_provider_body() -> None:
    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(503, json={"message": "internal provider detail"})

    client = DeepSeekOpenAIChatClient(
        DeepSeekChatSettings.from_mapping(_settings_values()),
        httpx.Client(transport=httpx.MockTransport(handler)),
    )

    with pytest.raises(ProviderRequestError) as raised:
        client.complete_json((ChatMessage(role="user", content="{}"),))
    assert raised.value.status_code == 503
    assert "internal provider detail" not in str(raised.value)
    client.close()


def test_deepseek_client_exposes_typed_timeout_without_request_data() -> None:
    def handler(_: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("request URL or credential must remain hidden")

    client = DeepSeekOpenAIChatClient(
        DeepSeekChatSettings.from_mapping(_settings_values()),
        httpx.Client(transport=httpx.MockTransport(handler)),
    )
    with pytest.raises(ProviderTimeoutError) as raised:
        client.complete_json((ChatMessage(role="user", content="{}"),))
    assert "credential" not in str(raised.value)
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
        (
            {
                "choices": [
                    {
                        "message": {"content": "{}"},
                        "finish_reason": "insufficient_system_resource",
                    }
                ]
            },
            ProviderResponseCode.INCOMPLETE,
        ),
        (
            {"choices": [{"message": {"content": "{}"}, "finish_reason": "aborted"}]},
            ProviderResponseCode.INCOMPLETE,
        ),
    ],
)
def test_deepseek_client_rejects_invalid_or_incomplete_response(
    response: dict[str, object],
    expected_code: ProviderResponseCode,
) -> None:
    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=response)

    client = DeepSeekOpenAIChatClient(
        DeepSeekChatSettings.from_mapping(_settings_values()),
        httpx.Client(transport=httpx.MockTransport(handler)),
    )

    with pytest.raises(ProviderResponseError) as raised:
        client.complete_json((ChatMessage(role="user", content="{}"),))
    assert raised.value.code is expected_code
    client.close()
