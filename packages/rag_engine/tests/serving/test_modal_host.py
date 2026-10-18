import asyncio
import json
from collections.abc import Iterator
from typing import Any

import httpx
import pytest
from edu_law_rag.providers.chat import ChatMessage
from edu_law_rag.providers.remote import (
    QWEN_MODEL,
    QWEN_REVISION,
    RemoteChatClient,
    RemoteChatSettings,
)
from edu_law_rag.serving.app import create_app
from edu_law_rag.serving.contracts import CompletionRequest, HostFailure
from edu_law_rag.serving.settings import HostSettings, build_vllm_command
from fastapi.testclient import TestClient
from pydantic import SecretStr, ValidationError


class FakeBackend:
    def __init__(self) -> None:
        self.count = 100
        self.calls = 0
        self.ready = True
        self.delay = 0.0
        self.cancelled = False
        self.result: dict[str, Any] = {
            "model": QWEN_MODEL,
            "choices": [{"message": {"content": '{"ok":true}'}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 100, "completion_tokens": 5, "total_tokens": 105},
        }

    async def is_ready(self) -> bool:
        return self.ready

    async def token_count(self, request: CompletionRequest) -> int:
        return self.count

    async def complete(self, request: CompletionRequest, request_id: str) -> dict[str, Any]:
        self.calls += 1
        try:
            await asyncio.sleep(self.delay)
            return self.result
        except asyncio.CancelledError:
            self.cancelled = True
            raise


def payload() -> dict[str, Any]:
    return {
        "model": QWEN_MODEL,
        "model_revision": QWEN_REVISION,
        "messages": [{"role": "user", "content": 'Trả JSON {"ok":true}'}],
        "temperature": 0,
        "max_tokens": 1024,
        "chat_template_kwargs": {"enable_thinking": False},
        "response_format": {"type": "json_object"},
        "stream": False,
    }


@pytest.fixture
def backend() -> FakeBackend:
    return FakeBackend()


@pytest.fixture
def client(backend: FakeBackend) -> Iterator[TestClient]:
    app = create_app(HostSettings(token=SecretStr("test-only")), backend)
    with TestClient(app) as test_client:
        test_client.headers.update({"Authorization": "Bearer test-only", "X-Request-ID": "case-1"})
        yield test_client


def test_host_works_with_existing_remote_client(client: TestClient, backend: FakeBackend) -> None:
    settings = RemoteChatSettings(
        base_url="http://localhost/v1", token=SecretStr("test-only"), allow_loopback=True
    )
    # TestClient implements the sync HTTP transport used by the real remote client.
    with RemoteChatClient(settings, client) as remote:
        assert remote.probe()
        assert (
            remote.complete_json([ChatMessage(role="user", content="JSON please")]) == '{"ok":true}'
        )
    assert backend.calls == 1


def test_auth_and_readiness_do_not_generate(client: TestClient, backend: FakeBackend) -> None:
    assert client.get("/health", headers={"Authorization": "Bearer wrong"}).status_code == 401
    assert (
        client.post(
            "/v1/chat/completions", headers={"Authorization": ""}, content=b"bad"
        ).status_code
        == 401
    )
    backend.ready = False
    assert client.get("/health").status_code == 503
    assert client.post("/v1/chat/completions", json=payload()).status_code == 503
    assert backend.calls == 0


@pytest.mark.parametrize("count,status", [(261120, 200), (261121, 422)])
def test_total_native_budget_includes_full_output_reserve(
    client: TestClient, backend: FakeBackend, count: int, status: int
) -> None:
    backend.count = count
    response = client.post("/v1/chat/completions", json=payload())
    assert response.status_code == status
    assert backend.calls == (1 if status == 200 else 0)
    if status == 422:
        assert response.json()["error"]["code"] == "CONTEXT_LIMIT"


@pytest.mark.parametrize("reserve", [8192, 16384])
def test_generator_verifier_and_next_turn_have_independent_budgets(
    client: TestClient,
    backend: FakeBackend,
    reserve: int,
) -> None:
    # Fake template-token counts prove the guard, not actual GPU capacity.
    draft = '{"claims":[{"text":"draft to verify"}]}'
    for index, (stage, extra_tokens, status) in enumerate(
        [
            ("generator selected evidence", 0, 200),
            (f"verifier selected evidence {draft}", 1, 422),
            ("next turn independent evidence", 0, 200),
        ]
    ):
        backend.count = 262144 - reserve + extra_tokens
        body = {
            **payload(),
            "max_tokens": reserve,
            "messages": [{"role": "user", "content": stage}],
        }
        response = client.post(
            "/v1/chat/completions",
            json=body,
            headers={"X-Request-ID": f"stage-{index}"},
        )
        assert response.status_code == status
        if status == 422:
            assert response.json()["error"]["code"] == "CONTEXT_LIMIT"
    assert backend.calls == 2


@pytest.mark.parametrize(
    "field,value",
    [
        ("model", "other"),
        ("model_revision", "other"),
        ("stream", True),
        ("temperature", 0.5),
        ("max_tokens", 0),
        ("max_tokens", True),
        ("chat_template_kwargs", {"enable_thinking": True}),
        ("unknown", "private text"),
    ],
)
def test_invalid_input_fails_before_generation(
    client: TestClient, backend: FakeBackend, field: str, value: object
) -> None:
    body = payload()
    body[field] = value
    response = client.post("/v1/chat/completions", json=body)
    assert response.status_code == 422
    assert "private text" not in response.text
    assert backend.calls == 0


@pytest.mark.parametrize("content", ["[]", "{}<|im_end|>", "", "{broken}", '{"n":NaN}'])
def test_final_json_is_not_repaired_or_trailing_tokens_stripped(
    client: TestClient, backend: FakeBackend, content: str
) -> None:
    backend.result["choices"][0]["message"]["content"] = content
    response = client.post("/v1/chat/completions", json=payload())
    assert response.status_code == 502
    assert response.json()["error"]["code"] == "INVALID_FINAL_JSON"


def test_special_token_text_inside_json_string_is_preserved(
    client: TestClient, backend: FakeBackend
) -> None:
    content = '{"literal":"<|im_end|>"}'
    backend.result["choices"][0]["message"]["content"] = content
    response = client.post("/v1/chat/completions", json=payload())
    assert response.status_code == 200
    assert response.json()["choices"][0]["message"]["content"] == content


@pytest.mark.parametrize("finish", ["length", None, "error"])
def test_truncation_is_rejected(
    client: TestClient, backend: FakeBackend, finish: str | None
) -> None:
    backend.result["choices"][0]["finish_reason"] = finish
    assert client.post("/v1/chat/completions", json=payload()).status_code == 502


def test_dedup_and_conflicting_request_id(client: TestClient, backend: FakeBackend) -> None:
    assert client.post("/v1/chat/completions", json=payload()).status_code == 200
    assert client.post("/v1/chat/completions", json=payload()).status_code == 200
    changed = payload()
    changed["max_tokens"] = 2048
    assert client.post("/v1/chat/completions", json=changed).status_code == 409
    assert backend.calls == 1


def test_deadline_cancels_generation_and_allows_recovery(backend: FakeBackend) -> None:
    backend.delay = 1
    app = create_app(HostSettings(token=SecretStr("test-only"), deadline_seconds=0.02), backend)
    with TestClient(app, headers={"Authorization": "Bearer test-only"}) as client:
        response = client.post("/v1/chat/completions", json=payload())
        assert response.status_code == 504
        assert backend.cancelled
        backend.delay = 0
        assert client.post("/v1/chat/completions", json=payload()).status_code == 200


def test_transport_limit(client: TestClient, backend: FakeBackend) -> None:
    response = client.post("/v1/chat/completions", content=b"x" * 2_000_001)
    assert response.status_code == 413
    assert backend.calls == 0


def test_empty_secret_and_precision_fallback_are_forbidden() -> None:
    with pytest.raises(ValidationError):
        HostSettings(token=SecretStr(" "))
    with pytest.raises(ValidationError):
        HostSettings(token=SecretStr("test-only"), quantization="bf16")
    settings = HostSettings(token=SecretStr("test-only"))
    command = build_vllm_command(settings)
    assert command[command.index("--revision") + 1] == QWEN_REVISION
    assert command[command.index("--max-model-len") + 1] == "262144"
    assert command[command.index("--quantization") + 1] == "fp8_per_tensor"
    assert command[command.index("--host") + 1] == "127.0.0.1"
    assert "test-only" not in repr(settings) or "SecretStr('**********')" in repr(settings)


def test_structured_decoder_disallows_whitespace_loops() -> None:
    command = build_vllm_command(HostSettings(token=SecretStr("test-only")))
    config = json.loads(command[command.index("--structured-outputs-config") + 1])
    assert config == {"backend": "xgrammar", "disable_any_whitespace": True}


def test_live_native_context_has_bounded_execution_deadline() -> None:
    settings = HostSettings(token=SecretStr("test-only"))
    assert settings.deadline_seconds == 300
    assert HostSettings(token=SecretStr("test-only"), deadline_seconds=300).deadline_seconds == 300
    with pytest.raises(ValidationError):
        HostSettings(token=SecretStr("test-only"), deadline_seconds=300.01)


def test_backend_failure_never_exposes_provider_payload(
    client: TestClient, backend: FakeBackend
) -> None:
    async def fail(request: CompletionRequest, request_id: str) -> dict[str, Any]:
        raise HostFailure(503, "ENGINE_UNAVAILABLE")

    backend.complete = fail  # type-compatible instance replacement
    response = client.post("/v1/chat/completions", json=payload())
    assert response.status_code == 503
    assert response.json() == {"error": {"code": "ENGINE_UNAVAILABLE"}}


def test_busy_request_does_not_queue_or_generate_again() -> None:
    async def run() -> None:
        started = asyncio.Event()
        release = asyncio.Event()
        backend = FakeBackend()

        async def blocked(body: CompletionRequest, request_id: str) -> dict[str, Any]:
            backend.calls += 1
            started.set()
            await release.wait()
            return backend.result

        backend.complete = blocked
        app = create_app(HostSettings(token=SecretStr("test-only")), backend)
        async with httpx.AsyncClient(
            base_url="http://localhost",
            transport=httpx.ASGITransport(app=app),
            headers={"Authorization": "Bearer test-only"},
        ) as client:
            first = asyncio.create_task(client.post("/v1/chat/completions", json=payload()))
            await started.wait()
            try:
                second = await client.post("/v1/chat/completions", json=payload())
                assert second.status_code == 429
                assert backend.calls == 1
            finally:
                release.set()
            assert (await first).status_code == 200

    asyncio.run(run())


def test_disconnect_cancels_generation() -> None:
    from edu_law_rag.serving.app import _complete_connected
    from starlette.requests import Request

    async def run() -> None:
        backend = FakeBackend()
        backend.delay = 10
        started = asyncio.Event()

        async def receive() -> dict[str, object]:
            await started.wait()
            return {"type": "http.disconnect"}

        request = Request({"type": "http"}, receive=receive)
        task = asyncio.create_task(
            _complete_connected(
                request, backend, CompletionRequest.model_validate(payload()), "unit"
            )
        )
        await asyncio.sleep(0)
        await asyncio.sleep(0)
        started.set()
        with pytest.raises(HostFailure) as caught:
            await task
        assert caught.value.code == "CLIENT_DISCONNECTED"
        assert backend.cancelled

    asyncio.run(run())


def test_dedup_expires_and_is_bounded(
    backend: FakeBackend, monkeypatch: pytest.MonkeyPatch
) -> None:
    import edu_law_rag.serving.app as host_app

    now = [100.0]
    monkeypatch.setattr(host_app, "monotonic", lambda: now[0])
    app = create_app(
        HostSettings(token=SecretStr("test-only"), dedup_capacity=1, dedup_ttl_seconds=10), backend
    )
    with TestClient(app, headers={"Authorization": "Bearer test-only"}) as client:
        for request_id in ("a", "b", "a"):
            assert (
                client.post(
                    "/v1/chat/completions", json=payload(), headers={"X-Request-ID": request_id}
                ).status_code
                == 200
            )
        assert backend.calls == 3
        now[0] = 111
        assert (
            client.post(
                "/v1/chat/completions", json=payload(), headers={"X-Request-ID": "a"}
            ).status_code
            == 200
        )
        assert backend.calls == 4
