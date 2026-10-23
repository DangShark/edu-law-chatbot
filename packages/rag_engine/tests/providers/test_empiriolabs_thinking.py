"""Approved decoding diagnostic remains explicit, bounded and DEEP-only."""

import json

import httpx
import pytest
from edu_law_rag.providers.chat import (
    ChatMessage,
    ProviderResponseError,
    ProviderSettingsError,
)
from edu_law_rag.providers.empiriolabs import EmpirioLabsChatClient, EmpirioLabsChatSettings
from edu_law_rag.providers.output_schema import output_schema
from edu_law_rag.providers.query_factory import build_query_providers
from edu_law_rag.providers.telemetry import capture_workflow_telemetry
from pydantic import ValidationError

ENV = {"WORKFLOW_LLM_PROVIDER": "EMPIRIOLABS", "EMPIRIOLABS_API_KEY": "test-only-key"}
MESSAGES = (ChatMessage(role="user", content="Trả JSON theo schema."),)
SCHEMA = {"type": "object", "properties": {"supported": {"type": "boolean"}}}


def settings(**kwargs):
    return EmpirioLabsChatSettings.from_mapping(ENV, max_tokens=16384, **kwargs)


def test_explicit_factory_enables_only_deep_and_preserves_defaults():
    with build_query_providers(ENV, development_deep_thinking=True) as clients:
        assert clients.deep.settings.enable_thinking is True
        assert clients.deep.settings.thinking_budget == 1024
        for role in ("decision", "fast", "planner", "rerank", "support"):
            client = getattr(clients, role)
            assert client.settings.enable_thinking is False
            assert client.settings.thinking_budget is None
        assert clients.deep.settings.max_tokens == 16384
        assert {getattr(clients, role).model for role in
                ("decision", "fast", "deep", "planner", "rerank", "support")} == {"qwen3-5-4b"}
    with build_query_providers(ENV) as clients:
        assert clients.deep.settings.enable_thinking is False
        assert clients.deep.settings.thinking_budget is None


def test_environment_does_not_silently_enable_experiment():
    with build_query_providers({**ENV, "EMPIRIOLABS_DEEP_THINKING": "1"}) as clients:
        assert clients.deep.settings.enable_thinking is False
        assert clients.deep.settings.thinking_budget is None


@pytest.mark.parametrize("flag", [1, "1", None])
def test_factory_rejects_non_boolean_opt_in_before_client_creation(flag, monkeypatch):
    monkeypatch.setattr("httpx.Client", lambda *a, **k: pytest.fail("unexpected client"))
    with pytest.raises(ProviderSettingsError):
        build_query_providers(ENV, development_deep_thinking=flag)


def test_factory_rejects_other_provider_instead_of_ignoring_opt_in(monkeypatch):
    monkeypatch.setattr("httpx.Client", lambda *a, **k: pytest.fail("unexpected client"))
    with pytest.raises(ProviderSettingsError):
        build_query_providers({"WORKFLOW_LLM_PROVIDER": "QWEN_REMOTE"},
                              development_deep_thinking=True)


@pytest.mark.parametrize("override", [
    {"enable_thinking": True},
    {"enable_thinking": False, "thinking_budget": 1024},
    {"enable_thinking": True, "thinking_budget": 1023},
    {"enable_thinking": True, "thinking_budget": 1025},
    {"enable_thinking": True, "thinking_budget": True},
    {"enable_thinking": True, "thinking_budget": "1024"},
    {"enable_thinking": "true", "thinking_budget": 1024},
    {"enable_thinking": True, "thinking_budget": 1024, "max_tokens": 1024},
])
def test_settings_rejects_unapproved_or_contradictory_budget(override):
    with pytest.raises(ValidationError):
        EmpirioLabsChatSettings.model_validate({"token": "test-only-key", **override})


def test_thinking_wire_uses_same_schema_and_only_returns_final_json():
    requests = []

    def handle(request):
        requests.append(json.loads(request.content))
        return httpx.Response(200, json={
            "model": "qwen3-5-4b", "choices": [{
                "message": {"content": '{"supported":false}',
                            "reasoning_content": "private-untrusted-reasoning"},
                "finish_reason": "stop",
            }], "usage": {"prompt_tokens": 100, "completion_tokens": 270,
                          "total_tokens": 370,
                          "completion_tokens_details": {"reasoning_tokens": 256}},
        })

    with (
        EmpirioLabsChatClient(settings(enable_thinking=True, thinking_budget=1024),
                             httpx.Client(transport=httpx.MockTransport(handle))) as client,
        capture_workflow_telemetry() as telemetry,
        output_schema(SCHEMA),
    ):
        assert client.complete_json(MESSAGES) == '{"supported":false}'
    payload = requests[0]
    assert payload["enable_thinking"] is True and payload["thinking_budget"] == 1024
    assert "reasoning_effort" not in payload
    assert payload["temperature"] == 0 and payload["web_search_linkup"] is False
    assert payload["max_tokens"] == 16384 and payload["stream"] is False
    assert payload["messages"] == [m.model_dump() for m in MESSAGES]
    assert payload["response_format"]["json_schema"]["schema"] == SCHEMA
    metric = telemetry.provider_calls[0]
    assert metric.reasoning_tokens == 256 and metric.total_tokens == 370
    assert "private-untrusted-reasoning" not in repr(telemetry)


def test_default_wire_does_not_send_thinking_budget():
    requests = []

    def handle(request):
        requests.append(json.loads(request.content))
        return httpx.Response(200, json={
            "model": "qwen3-5-4b", "choices": [{
                "message": {"content": '{"supported":false}'}, "finish_reason": "stop",
            }],
        })

    with EmpirioLabsChatClient(settings(),
        httpx.Client(transport=httpx.MockTransport(handle))) as client:
        assert client.complete_json(MESSAGES) == '{"supported":false}'
    assert requests[0]["enable_thinking"] is False
    assert "thinking_budget" not in requests[0]


@pytest.mark.parametrize(("content", "finish"), [(None, "stop"), ("", "stop"),
    ('{"supported":true}', "length"), ('<think>x</think>{"supported":true}', "stop")])
def test_reasoning_cannot_rescue_empty_truncated_or_mixed_final_json(content, finish):
    calls = []

    def handle(request):
        calls.append(request)
        return httpx.Response(200, json={
            "model": "qwen3-5-4b", "choices": [{"message": {
                "content": content, "reasoning_content": '{"supported":true}'},
                "finish_reason": finish}],
        })

    with (
        EmpirioLabsChatClient(settings(enable_thinking=True, thinking_budget=1024),
            httpx.Client(transport=httpx.MockTransport(handle))) as client,
        pytest.raises(ProviderResponseError),
    ):
        client.complete_json(MESSAGES)
    assert len(calls) == 1


def test_mapping_errors_are_sanitized():
    with pytest.raises(ProviderSettingsError) as caught:
        settings(enable_thinking=True, thinking_budget=2048)
    assert ENV["EMPIRIOLABS_API_KEY"] not in str(caught.value)


def test_runtime_default_thinks_on_deep_for_empiriolabs_only():
    from edu_law_rag.providers.query_factory import runtime_deep_thinking

    assert runtime_deep_thinking(ENV) is True
    assert runtime_deep_thinking({**ENV, "EMPIRIOLABS_DEEP_THINKING": "0"}) is False
    assert runtime_deep_thinking({"WORKFLOW_LLM_PROVIDER": "QWEN_REMOTE"}) is False
    with pytest.raises(ProviderSettingsError, match="EMPIRIOLABS_DEEP_THINKING"):
        runtime_deep_thinking({**ENV, "EMPIRIOLABS_DEEP_THINKING": "yes"})
    thinking = runtime_deep_thinking(ENV)
    with build_query_providers(ENV, development_deep_thinking=thinking) as clients:
        assert clients.deep.settings.enable_thinking is True
        assert clients.fast.settings.enable_thinking is False
