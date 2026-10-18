import asyncio
import json

import httpx
import pytest
from edu_law_rag.serving.contracts import CompletionRequest, HostFailure
from edu_law_rag.serving.settings import MODEL
from edu_law_rag.serving.vllm_backend import VllmBackend


def test_schema_reaches_engine_with_exact_array_cardinality():
    schema = {
        'type': 'object', 'properties': {
            'claims': {'type': 'array', 'minItems': 3, 'maxItems': 3,
                       'items': {'type': 'boolean'}},
        },
    }

    async def handle(request):
        body = json.loads(request.content)
        assert body['response_format'] == {
            'type': 'json_schema',
            'json_schema': {'name': 'workflow', 'schema': schema, 'strict': True},
        }
        return httpx.Response(200, json={'model': MODEL})

    async def run():
        body = CompletionRequest(
            messages=[{'role': 'user', 'content': 'JSON'}], max_tokens=128,
            response_format={'type': 'json_schema', 'json_schema': {
                'name': 'workflow', 'schema': schema, 'strict': True,
            }},
        )
        async with httpx.AsyncClient(
            base_url='http://127.0.0.1:8001', transport=httpx.MockTransport(handle),
        ) as client:
            await VllmBackend(client).complete(body, 'schema-test')
    asyncio.run(run())


def test_tokenization_and_generation_use_same_messages_and_template() -> None:
    seen: list[dict[str, object]] = []

    async def handle(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        seen.append(body)
        if request.url.path == "/tokenize":
            assert body["add_generation_prompt"] is True
            return httpx.Response(200, json={"count": 123, "tokens": [1, 2, 3]})
        assert "model_revision" not in body
        assert body["stop_token_ids"] == [248044, 248046]
        assert body["ignore_eos"] is False
        assert request.headers["X-Request-ID"] == "unit-1"
        return httpx.Response(200, json={"model": MODEL})

    async def run() -> None:
        async with httpx.AsyncClient(
            base_url="http://127.0.0.1:8001", transport=httpx.MockTransport(handle)
        ) as client:
            backend = VllmBackend(client)
            body = CompletionRequest(
                messages=[{"role": "user", "content": "Vietnamese evidence"}], max_tokens=1024
            )
            assert await backend.token_count(body) == 123
            assert await backend.complete(body, "unit-1") == {"model": MODEL}

    asyncio.run(run())
    assert seen[0]["messages"] == seen[1]["messages"]
    assert seen[0]["chat_template_kwargs"] == seen[1]["chat_template_kwargs"]


@pytest.mark.parametrize("status", [400, 401, 422, 500, 503])
def test_engine_errors_are_sanitized_service_failures(status: int) -> None:
    async def handle(request: httpx.Request) -> httpx.Response:
        return httpx.Response(status, text="private prompt, key, GPU error")

    async def run() -> None:
        async with httpx.AsyncClient(
            base_url="http://127.0.0.1:8001", transport=httpx.MockTransport(handle)
        ) as client:
            body = CompletionRequest(
                messages=[{"role": "user", "content": "question"}], max_tokens=128
            )
            with pytest.raises(HostFailure) as caught:
                await VllmBackend(client).complete(body, "case")
            assert caught.value.status == 503
            assert str(caught.value) == "ENGINE_UNAVAILABLE"

    asyncio.run(run())


def test_full_native_tokenize_envelope_is_bounded_separately() -> None:
    async def handle(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"count": 262144, "tokens": [248000] * 262144})

    async def run() -> None:
        async with httpx.AsyncClient(
            base_url="http://127.0.0.1:8001", transport=httpx.MockTransport(handle)
        ) as client:
            body = CompletionRequest(
                messages=[{"role": "user", "content": "question"}], max_tokens=128
            )
            assert await VllmBackend(client).token_count(body) == 262144

    asyncio.run(run())
