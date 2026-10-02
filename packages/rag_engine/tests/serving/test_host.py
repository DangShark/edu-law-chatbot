import json
from dataclasses import dataclass

import pytest
from edu_law_rag.providers.remote import QWEN_MODEL, QWEN_REVISION
from edu_law_rag.serving.app import create_inference_app
from edu_law_rag.serving.contracts import CompletionRequest, GenerationOutput, HostFailure
from edu_law_rag.serving.qwen import final_json_content
from fastapi.testclient import TestClient


@dataclass
class FakeBackend:
    fail: str | None = None
    calls: int = 0

    def complete(self, request: CompletionRequest) -> GenerationOutput:
        self.calls += 1
        if self.fail:
            raise HostFailure(self.fail, 503)
        return GenerationOutput(content='{"ok":true}', prompt_tokens=32, completion_tokens=8)

    def capabilities(self) -> dict[str, object]:
        return {
            "status": "READY",
            "model": QWEN_MODEL,
            "revision": QWEN_REVISION,
            "context_tokens": 32768,
        }


def payload() -> dict[str, object]:
    return {
        "model": QWEN_MODEL,
        "model_revision": QWEN_REVISION,
        "messages": [{"role": "user", "content": 'Chỉ trả JSON {"ok":true}.'}],
        "temperature": 0,
        "max_tokens": 1024,
        "stream": False,
        "response_format": {"type": "json_object"},
        "chat_template_kwargs": {"enable_thinking": False},
    }


def test_auth_precedes_generation_and_health_does_not_leak_token() -> None:
    backend = FakeBackend()
    with TestClient(
        create_inference_app(backend, token="test-only-long-token-for-host-1234")
    ) as client:
        assert client.post("/v1/chat/completions", json=payload()).status_code == 401
        assert client.get("/health").status_code == 401
        result = client.get(
            "/health", headers={"Authorization": "Bearer test-only-long-token-for-host-1234"}
        )
        assert result.json()["revision"] == QWEN_REVISION
        assert "test-only" not in result.text
        assert result.headers["cache-control"] == "no-store"
        assert result.headers["x-content-type-options"] == "nosniff"
    assert backend.calls == 0


def test_host_returns_final_json_and_usage_without_thinking() -> None:
    backend = FakeBackend()
    with TestClient(
        create_inference_app(backend, token="test-only-long-token-for-host-1234")
    ) as client:
        result = client.post(
            "/v1/chat/completions",
            json=payload(),
            headers={
                "Authorization": "Bearer test-only-long-token-for-host-1234",
                "X-Request-ID": "abc-123",
            },
        )
    assert result.status_code == 200
    assert result.json()["choices"][0]["message"]["content"] == '{"ok":true}'
    assert result.json()["usage"]["total_tokens"] == 40
    assert result.json()["id"] == "abc-123"
    assert backend.calls == 1


@pytest.mark.parametrize(
    "changes",
    [
        {"model": "other"},
        {"model_revision": "0" * 40},
        {"tools": []},
        {"temperature": 0.7},
        {"max_tokens": 500000},
        {"chat_template_kwargs": {"enable_thinking": False, "remote_command": "evil"}},
    ],
)
def test_invalid_shape_is_rejected_without_echoing_input(changes: dict[str, object]) -> None:
    backend = FakeBackend()
    with TestClient(
        create_inference_app(backend, token="test-only-long-token-for-host-1234")
    ) as client:
        result = client.post(
            "/v1/chat/completions",
            json={**payload(), **changes},
            headers={"Authorization": "Bearer test-only-long-token-for-host-1234"},
        )
    assert result.status_code == 422
    assert "evil" not in result.text
    assert backend.calls == 0


def test_transport_body_limit_is_enforced_before_backend() -> None:
    backend = FakeBackend()
    with TestClient(
        create_inference_app(backend, token="test-only-long-token-for-host-1234")
    ) as client:
        result = client.post(
            "/v1/chat/completions",
            content=b" " * 2000001,
            headers={"Authorization": "Bearer test-only-long-token-for-host-1234"},
        )
    assert result.status_code == 413 and backend.calls == 0


@pytest.mark.parametrize("code", ["OOM", "CONTEXT_LIMIT", "BUSY", "DECODE_TIMEOUT"])
def test_inference_failure_is_service_error_not_legal_abstention(code: str) -> None:
    with TestClient(
        create_inference_app(FakeBackend(fail=code), token="test-only-long-token-for-host-1234")
    ) as client:
        result = client.post(
            "/v1/chat/completions",
            json=payload(),
            headers={"Authorization": "Bearer test-only-long-token-for-host-1234"},
        )
    assert result.status_code == 503
    assert result.json()["error"]["code"] == code


def test_thinking_parser_uses_template_boundary_and_requires_complete_final_json() -> None:
    assert json.loads(final_json_content('reason</think>\n{"ok":true}', thinking=True)) == {
        "ok": True
    }
    assert final_json_content('{"ok":true}', thinking=False) == '{"ok":true}'
    for text in ("thinking only", 'reason</think>{"ok":', "reason</think>[]"):
        with pytest.raises(HostFailure):
            final_json_content(text, thinking=True)
