import json

import httpx
import pytest
from edu_law_rag.providers.chat import (
    ChatMessage,
    ProviderRequestError,
    ProviderResponseCode,
    ProviderResponseError,
    ProviderSettingsError,
    ProviderTimeoutError,
)
from edu_law_rag.providers.remote import QWEN_MODEL, RemoteChatClient, RemoteChatSettings


def values() -> dict[str, str]:
    return {"REMOTE_LLM_BASE_URL": "https://remote.example/v1", "REMOTE_LLM_TOKEN": "test-only"}


@pytest.mark.parametrize(
    "code,expected",
    [
        ("INVALID_FINAL_JSON", "INVALID_FINAL_JSON"),
        ("private-secret-user-text", None),
    ],
)
def test_remote_failure_preserves_only_allowlisted_gateway_code(code, expected):
    transport = httpx.MockTransport(
        lambda request: httpx.Response(
            502, json={"error": {"code": code, "message": "private-secret-text"}}
        )
    )
    settings = RemoteChatSettings.from_mapping(values())
    with (
        RemoteChatClient(settings, httpx.Client(transport=transport)) as client,
        pytest.raises(ProviderRequestError) as error,
    ):
        client.complete_json([ChatMessage(role="user", content="question")])
    assert getattr(error.value, "host_code", None) == expected
    assert "private-secret" not in str(error.value)


@pytest.mark.parametrize("missing", ["REMOTE_LLM_BASE_URL", "REMOTE_LLM_TOKEN"])
def test_missing_remote_config_does_not_use_vendor_key(missing: str) -> None:
    environment = values()
    del environment[missing]
    environment["DEEPSEEK_API_KEY"] = "vendor-test-only"
    with pytest.raises(ProviderSettingsError, match=missing):
        RemoteChatSettings.from_mapping(environment)


@pytest.mark.parametrize(
    "url",
    [
        "http://remote.example/v1",
        "https://user:secret@remote.example/v1",
        "https://remote.example/v1?token=secret",
        "https://remote.example/v1#secret",
        "https://api.deepseek.com/v1",
        "https://mkp-api.fptcloud.com/v1",
    ],
)
def test_unsafe_remote_url_is_rejected_without_echoing_secret(url: str) -> None:
    with pytest.raises(ProviderSettingsError) as error:
        RemoteChatSettings.from_mapping({**values(), "REMOTE_LLM_BASE_URL": url})
    assert "secret" not in str(error.value)


def test_loopback_http_requires_explicit_development_flag() -> None:
    environment = {**values(), "REMOTE_LLM_BASE_URL": "http://127.0.0.1:8010/v1"}
    with pytest.raises(ProviderSettingsError):
        RemoteChatSettings.from_mapping(environment)
    settings = RemoteChatSettings.from_mapping({**environment, "REMOTE_LLM_ALLOW_LOOPBACK": "1"})
    assert settings.endpoint == "http://127.0.0.1:8010/v1/chat/completions"


def response(content: str = '{"ok":true}', finish: str = "stop") -> dict[str, object]:
    return {
        "model": QWEN_MODEL,
        "choices": [{"message": {"content": content}, "finish_reason": finish}],
    }


def test_qwen_request_uses_non_thinking_greedy_json_and_no_deepseek_knobs() -> None:
    seen: list[httpx.Request] = []

    def handle(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json=response())

    settings = RemoteChatSettings.from_mapping(values())
    with RemoteChatClient(settings, httpx.Client(transport=httpx.MockTransport(handle))) as client:
        assert json.loads(client.complete_json([ChatMessage(role="user", content="kiểm tra")]))
    payload = json.loads(seen[0].content)
    assert payload["model"] == QWEN_MODEL
    assert payload["temperature"] == 0
    assert payload["chat_template_kwargs"] == {"enable_thinking": False}
    assert payload["response_format"] == {"type": "json_object"}
    assert "reasoning_effort" not in payload and "thinking" not in payload
    assert seen[0].headers["Authorization"] == "Bearer test-only"
    assert seen[0].headers["X-Request-ID"]


@pytest.mark.parametrize(
    "content,finish,code",
    [
        ('{"ok":true}', "length", ProviderResponseCode.TRUNCATED),
        ('{"ok":true}', "tool_calls", ProviderResponseCode.INCOMPLETE),
        ("", "stop", ProviderResponseCode.EMPTY_CONTENT),
        ('<think>reason</think>{"ok":true}', "stop", ProviderResponseCode.INVALID_JSON),
        ("[]", "stop", ProviderResponseCode.INVALID_JSON),
    ],
)
def test_incomplete_or_non_json_output_fails_closed(
    content: str,
    finish: str,
    code: ProviderResponseCode,
) -> None:
    transport = httpx.MockTransport(
        lambda request: httpx.Response(200, json=response(content, finish))
    )
    with (
        RemoteChatClient(
            RemoteChatSettings.from_mapping(values()), httpx.Client(transport=transport)
        ) as client,
        pytest.raises(ProviderResponseError) as error,
    ):
        client.complete_json([ChatMessage(role="user", content="test")])
    assert error.value.code == code


@pytest.mark.parametrize("status", [301, 401, 413, 422, 429, 503])
def test_remote_failure_is_sanitized_not_retried_or_redirected(status: int) -> None:
    seen: list[str] = []

    def handle(request: httpx.Request) -> httpx.Response:
        seen.append(str(request.url))
        return httpx.Response(
            status,
            headers={"Location": "https://evil.example"},
            json={"error": {"message": "secret user question"}},
        )

    with (
        RemoteChatClient(
            RemoteChatSettings.from_mapping(values()),
            httpx.Client(transport=httpx.MockTransport(handle), follow_redirects=True),
        ) as client,
        pytest.raises(ProviderRequestError) as error,
    ):
        client.complete_json([ChatMessage(role="user", content="test")])
    assert len(seen) == 1
    assert error.value.status_code == status
    assert "secret" not in str(error.value)


def test_timeout_is_typed_without_retry() -> None:
    def handle(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("secret endpoint", request=request)

    with (
        RemoteChatClient(
            RemoteChatSettings.from_mapping(values()),
            httpx.Client(transport=httpx.MockTransport(handle)),
        ) as client,
        pytest.raises(ProviderTimeoutError, match="Remote"),
    ):
        client.complete_json([ChatMessage(role="user", content="test")])


def test_host_context_rejection_is_typed_and_propagates_to_workflow_without_payload():
    from edu_law_rag.workflow.engine import AdaptiveWorkflow

    seen = []

    def handle(request):
        seen.append(request)
        return httpx.Response(
            422,
            json={
                "error": {
                    "code": "CONTEXT_LIMIT",
                    "message": "secret prompt and token",
                }
            },
        )

    with (
        RemoteChatClient(
            RemoteChatSettings.from_mapping(values()),
            httpx.Client(transport=httpx.MockTransport(handle)),
        ) as client,
        pytest.raises(ProviderRequestError) as error,
    ):
        client.complete_json([ChatMessage(role="user", content="test")])
    assert type(error.value).__name__ == "ProviderContextLimitError"
    assert error.value.status_code == 422 and "secret" not in str(error.value)
    assert len(seen) == 1
    assert AdaptiveWorkflow._provider_error_code(error.value) == "PROVIDER_CONTEXT_LIMIT"


@pytest.mark.parametrize(
    "body",
    [
        b'{"error":{"code":"CONTEXT_LIMIT"},"padding":"' + b"x" * 5000 + b'"}',
        b"not JSON secret",
        b"[]",
        b'{"error":null}',
        b'{"error":{"code":"CONTEXT_LIMIT secret"}}',
    ],
)
def test_context_error_parser_rejects_large_malformed_or_unrecognized_envelopes(body):
    with (
        RemoteChatClient(
            RemoteChatSettings.from_mapping(values()),
            httpx.Client(
                transport=httpx.MockTransport(lambda request: httpx.Response(422, content=body))
            ),
        ) as client,
        pytest.raises(ProviderRequestError) as error,
    ):
        client.complete_json([ChatMessage(role="user", content="test")])
    assert type(error.value) is ProviderRequestError
    assert "secret" not in str(error.value) and "padding" not in str(error.value)
