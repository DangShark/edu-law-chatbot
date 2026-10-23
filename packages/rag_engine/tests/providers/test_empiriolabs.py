import json
from collections.abc import Iterator
from contextlib import contextmanager

import httpx
import pytest
from edu_law_rag.providers.chat import (
    ChatMessage,
    DeepSeekChatSettings,
    ProviderRateLimitError,
    ProviderRequestError,
    ProviderResponseCode,
    ProviderResponseError,
    ProviderSettingsError,
    ProviderTimeoutError,
)
from edu_law_rag.providers.empiriolabs import EmpirioLabsChatClient, EmpirioLabsChatSettings
from edu_law_rag.providers.output_schema import output_schema
from edu_law_rag.providers.query_factory import build_query_providers
from edu_law_rag.providers.telemetry import capture_workflow_telemetry

KEY = "test-only-not-a-real-key"
MODEL = "qwen3-5-4b"
ENV = {"WORKFLOW_LLM_PROVIDER": "EMPIRIOLABS", "EMPIRIOLABS_API_KEY": KEY}
MESSAGES = [ChatMessage(role="user", content='Trả JSON {"ok":true}.')]


def envelope(content: object = '{"ok":true}', finish: object = "stop") -> dict[str, object]:
    return {
        "model": MODEL,
        "choices": [{"message": {"content": content}, "finish_reason": finish}],
        "usage": {"prompt_tokens": 10, "completion_tokens": 4, "total_tokens": 14},
    }


@contextmanager
def response_client(payload: object, *, status: int = 200) -> Iterator[EmpirioLabsChatClient]:
    transport = httpx.MockTransport(lambda _: httpx.Response(status, json=payload))
    with EmpirioLabsChatClient(
        EmpirioLabsChatSettings.from_mapping(ENV), httpx.Client(transport=transport)
    ) as client:
        yield client


def test_wire_contract_schema_and_telemetry_are_request_local() -> None:
    calls: list[dict[str, object]] = []

    def handle(request: httpx.Request) -> httpx.Response:
        assert str(request.url) == "https://api.empiriolabs.ai/v1/chat/completions"
        assert request.method == "POST"
        assert request.headers["authorization"] == f"Bearer {KEY}"
        calls.append(json.loads(request.content))
        return httpx.Response(200, json=envelope())

    schema = {"type": "object", "properties": {"ok": {"type": "boolean"}}}
    with (
        EmpirioLabsChatClient(
            EmpirioLabsChatSettings.from_mapping(ENV),
            httpx.Client(transport=httpx.MockTransport(handle)),
        ) as client,
        capture_workflow_telemetry() as telemetry,
    ):
        with output_schema(schema):
            assert json.loads(client.complete_json(MESSAGES)) == {"ok": True}
        client.complete_json(MESSAGES)
    first, second = calls
    assert first["model"] == MODEL
    assert first["temperature"] == 0
    assert first["enable_thinking"] is False
    assert first["web_search_linkup"] is False
    assert first["stream"] is False
    assert "chat_template_kwargs" not in first and "model_revision" not in first
    assert first["response_format"] == {
        "type": "json_schema",
        "json_schema": {"name": "workflow_output", "schema": schema, "strict": True},
    }
    assert second["response_format"] == {"type": "json_object"}
    assert second["messages"] == [item.model_dump() for item in MESSAGES]
    assert len(telemetry.provider_calls) == 2
    assert telemetry.provider_calls[0].total_tokens == 14
    assert KEY not in repr(telemetry)


def test_text_completion_omits_response_format_and_keeps_envelope_checks() -> None:
    calls: list[dict[str, object]] = []

    def handle(request: httpx.Request) -> httpx.Response:
        calls.append(json.loads(request.content))
        return httpx.Response(200, json=envelope("Trả lời tự do, không phải JSON."))

    with (
        EmpirioLabsChatClient(
            EmpirioLabsChatSettings.from_mapping(ENV),
            httpx.Client(transport=httpx.MockTransport(handle)),
        ) as client,
        capture_workflow_telemetry() as telemetry,
        output_schema({"type": "object"}),
    ):
        assert client.complete_text(MESSAGES) == "Trả lời tự do, không phải JSON."
    (sent,) = calls
    assert "response_format" not in sent
    assert sent["temperature"] == 0 and sent["enable_thinking"] is False
    assert sent["messages"] == [item.model_dump() for item in MESSAGES]
    assert len(telemetry.provider_calls) == 1


@pytest.mark.parametrize(
    ("content", "finish", "code"),
    [
        ("Trả lời", "length", ProviderResponseCode.TRUNCATED),
        ("", "stop", ProviderResponseCode.EMPTY_CONTENT),
        (None, "stop", ProviderResponseCode.EMPTY_CONTENT),
    ],
)
def test_text_completion_rejects_truncated_or_empty_output(
    content: object, finish: object, code: ProviderResponseCode
) -> None:
    with (
        response_client(envelope(content, finish)) as client,
        pytest.raises(ProviderResponseError) as caught,
    ):
        client.complete_text(MESSAGES)
    assert caught.value.code == code


@pytest.mark.parametrize("status", [401, 403, 429, 500, 503, 302, 303])
def test_http_failures_are_sanitized_and_not_retried(status: int) -> None:
    calls = 0

    def handle(_: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(status, json={"error": {"message": KEY}})

    with EmpirioLabsChatClient(
        EmpirioLabsChatSettings.from_mapping(ENV),
        httpx.Client(transport=httpx.MockTransport(handle)),
    ) as client:
        expected = ProviderRateLimitError if status == 429 else ProviderRequestError
        with pytest.raises(expected) as caught:
            client.complete_json(MESSAGES)
    assert caught.value.status_code == status
    assert KEY not in str(caught.value)
    assert calls == 1


@pytest.mark.parametrize("failure", [httpx.ReadTimeout, httpx.ConnectError])
def test_transport_errors_are_typed_without_leaking_messages(
    failure: type[httpx.HTTPError],
) -> None:
    def handle(_: httpx.Request) -> httpx.Response:
        raise failure(KEY)

    with EmpirioLabsChatClient(
        EmpirioLabsChatSettings.from_mapping(ENV),
        httpx.Client(transport=httpx.MockTransport(handle)),
    ) as client:
        expected = ProviderTimeoutError if failure is httpx.ReadTimeout else ProviderRequestError
        with pytest.raises(expected) as caught:
            client.complete_json(MESSAGES)
    assert KEY not in str(caught.value)


@pytest.mark.parametrize(
    ("content", "finish", "code"),
    [
        ('{"ok":true}', "length", ProviderResponseCode.TRUNCATED),
        ('{"ok":true}', None, ProviderResponseCode.INCOMPLETE),
        ("", "stop", ProviderResponseCode.EMPTY_CONTENT),
        (None, "stop", ProviderResponseCode.EMPTY_CONTENT),
        ("[]", "stop", ProviderResponseCode.INVALID_JSON),
        ('{"ok":true}<|im_end|>', "stop", ProviderResponseCode.INVALID_JSON),
        ('```json\n{"ok":true}\n```', "stop", ProviderResponseCode.INVALID_JSON),
        ('{"ok":NaN}', "stop", ProviderResponseCode.INVALID_JSON),
        ('{"ok":true,"ok":false}', "stop", ProviderResponseCode.INVALID_JSON),
    ],
)
def test_incomplete_or_invalid_json_is_rejected(
    content: object, finish: object, code: ProviderResponseCode
) -> None:
    with (
        response_client(envelope(content, finish)) as client,
        pytest.raises(ProviderResponseError) as caught,
    ):
        client.complete_json(MESSAGES)
    assert caught.value.code == code


@pytest.mark.parametrize("payload", [{}, [], {"model": "another-model", "choices": []}])
def test_invalid_envelope_or_model_is_rejected(payload: object) -> None:
    with response_client(payload) as client, pytest.raises(ProviderResponseError):
        client.complete_json(MESSAGES)


def test_probe_checks_catalog_not_modal_readiness_or_inference() -> None:
    calls: list[str] = []

    def handle(request: httpx.Request) -> httpx.Response:
        calls.append(str(request.url))
        assert request.method == "GET"
        assert request.headers["authorization"] == f"Bearer {KEY}"
        return httpx.Response(200, json={"id": MODEL})

    with EmpirioLabsChatClient(
        EmpirioLabsChatSettings.from_mapping(ENV),
        httpx.Client(transport=httpx.MockTransport(handle)),
    ) as client:
        assert client.probe()
    assert calls == ["https://api.empiriolabs.ai/v1/models/qwen3-5-4b"]


def test_all_query_roles_use_empiriolabs_not_judge_or_remote_keys() -> None:
    with build_query_providers(
        {
            **ENV,
            "DEEPSEEK_API_KEY": "judge-test-only",
            "REMOTE_LLM_TOKEN": "old-host-test-only",
            "REMOTE_LLM_DEEP_THINKING": "1",
        }
    ) as clients:
        roles = (
            clients.decision,
            clients.fast,
            clients.deep,
            clients.planner,
            clients.rerank,
            clients.support,
        )
        assert all(isinstance(client, EmpirioLabsChatClient) for client in roles)
        assert {client.model for client in roles} == {MODEL}
        assert all(client.settings.token.get_secret_value() == KEY for client in roles)
        assert all(not client.settings.enable_thinking for client in roles)
        assert [client.settings.max_tokens for client in roles] == [
            1024,
            8192,
            16384,
            1024,
            2048,
            4096,
        ]
        assert KEY not in repr(clients.fast.settings)


def test_judge_configuration_remains_independent_and_temperature_zero() -> None:
    values = {
        **ENV,
        "DEEPSEEK_API_KEY": "judge-test-only",
        "DEEPSEEK_API_BASE_URL": "https://api.deepseek.com",
        "DEEPSEEK_MODEL": "deepseek-flash",
    }
    judge = DeepSeekChatSettings.from_mapping(values)
    with build_query_providers(values) as clients:
        assert judge.api_key.get_secret_value() == "judge-test-only"
        assert judge.temperature == 0
        assert judge.model == "deepseek-flash"
        assert clients.decision.settings.token.get_secret_value() == KEY


def test_budget_overrides_do_not_read_old_remote_budget() -> None:
    with build_query_providers(
        {**ENV, "EMPIRIOLABS_FAST_MAX_TOKENS": "4096", "REMOTE_LLM_FAST_MAX_TOKENS": "128"}
    ) as clients:
        assert clients.fast.settings.max_tokens == 4096


def test_model_alias_and_missing_usage_do_not_invent_token_counts() -> None:
    payload = envelope()
    payload["model"] = "qwen3.5-4b"
    del payload["usage"]
    with response_client(payload) as client, capture_workflow_telemetry() as telemetry:
        client.complete_json(MESSAGES)
    assert telemetry.provider_calls[0].total_tokens is None


def test_invalid_usage_counts_are_unknown_not_coerced() -> None:
    payload = envelope()
    payload["usage"] = {"prompt_tokens": True, "completion_tokens": -1, "total_tokens": "14"}
    with response_client(payload) as client, capture_workflow_telemetry() as telemetry:
        client.complete_json(MESSAGES)
    metric = telemetry.provider_calls[0]
    assert metric.prompt_tokens is metric.completion_tokens is metric.total_tokens is None


def test_request_and_response_sizes_are_bounded_without_resubmitting() -> None:
    calls = 0

    def handle(_: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(200, content=b"x" * 2_000_001)

    with EmpirioLabsChatClient(
        EmpirioLabsChatSettings.from_mapping(ENV),
        httpx.Client(transport=httpx.MockTransport(handle)),
    ) as client:
        with pytest.raises(ProviderRequestError, match="transport limit"):
            client.complete_json([ChatMessage(role="user", content="á" * 1_000_001)])
        assert calls == 0
        with pytest.raises(ProviderResponseError, match="transport limit"):
            client.complete_json(MESSAGES)
        assert calls == 1


@pytest.mark.parametrize("metadata", [{"id": "wrong"}, {}, {"status": "READY"}])
def test_wrong_or_missing_model_metadata_is_not_catalog_pass(metadata: object) -> None:
    with response_client(metadata) as client:
        assert client.probe() is False


@pytest.mark.parametrize(
    "override",
    [
        {"EMPIRIOLABS_API_KEY": ""},
        {"EMPIRIOLABS_API_KEY": "bad\nkey"},
        {"EMPIRIOLABS_BASE_URL": "https://other.example/v1"},
        {"EMPIRIOLABS_MODEL": "deepseek-flash"},
        {"EMPIRIOLABS_FAST_MAX_TOKENS": "32769"},
        {"EMPIRIOLABS_TIMEOUT_SECONDS": "nan"},
    ],
)
def test_bad_configuration_fails_before_clients_or_network(
    override: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    def unexpected(*args: object, **kwargs: object) -> None:
        pytest.fail("Configuration must be validated before any HTTP client")

    monkeypatch.setattr("httpx.Client", unexpected)
    with pytest.raises(ProviderSettingsError) as caught:
        build_query_providers({**ENV, **override})
    assert KEY not in str(caught.value)
