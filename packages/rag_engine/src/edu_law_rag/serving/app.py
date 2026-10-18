"""Authenticated, bounded remote-v1 gateway around an internal GPU backend."""

import asyncio
import hashlib
import hmac
import json
import re
from collections import OrderedDict
from time import monotonic
from typing import Any
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from pydantic import ValidationError

from .contracts import Backend, CompletionRequest, HostFailure
from .settings import MAX_BYTES, MODEL, NATIVE_CONTEXT, REVISION, HostSettings


def _reject_constant(value: str) -> None:
    raise ValueError("Non-finite JSON constant")


def validate_result(result: dict[str, Any]) -> dict[str, Any]:
    """Do not recover malformed JSON, strip special-token text, or accept truncation."""
    try:
        if result["model"] != MODEL or len(result["choices"]) != 1:
            raise ValueError("Wrong model or choices")
        choice = result["choices"][0]
        content = choice["message"]["content"]
        if choice["finish_reason"] != "stop" or not isinstance(content, str):
            raise ValueError("Incomplete generation")
        if not isinstance(json.loads(content, parse_constant=_reject_constant), dict):
            raise ValueError("Not a JSON object")
        envelope: dict[str, Any] = {
            "model": MODEL,
            "choices": [
                {"message": {"role": "assistant", "content": content}, "finish_reason": "stop"}
            ],
        }
        usage = result.get("usage")
        if isinstance(usage, dict):
            envelope["usage"] = {
                k: v
                for k, v in usage.items()
                if k in ("prompt_tokens", "completion_tokens", "total_tokens")
                and type(v) is int
                and v >= 0
            }
        if len(json.dumps(envelope, ensure_ascii=False).encode("utf-8")) > MAX_BYTES:
            raise HostFailure(502, "RESPONSE_TOO_LARGE")
        return envelope
    except (KeyError, IndexError, TypeError, ValueError):
        raise HostFailure(502, "INVALID_FINAL_JSON") from None


async def _complete_connected(
    request: Request, backend: Backend, body: CompletionRequest, request_id: str
) -> dict[str, Any]:
    async def disconnected() -> None:
        # Body is already fully consumed. Await ASGI disconnect directly so cancellation
        # cannot be swallowed by is_disconnected()'s internal AnyIO CancelScope.
        while True:
            message = await request.receive()
            if message["type"] == "http.disconnect":
                return

    generation = asyncio.create_task(backend.complete(body, request_id))
    watcher = asyncio.create_task(disconnected())
    try:
        done, _ = await asyncio.wait((generation, watcher), return_when=asyncio.FIRST_COMPLETED)
        if watcher in done:
            raise HostFailure(499, "CLIENT_DISCONNECTED")
        return await generation
    finally:
        generation.cancel()
        watcher.cancel()
        await asyncio.gather(generation, watcher, return_exceptions=True)


def create_app(
    settings: HostSettings,
    backend: Backend,
    *,
    lifespan: Any = None,
) -> FastAPI:
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)
    lock = asyncio.Lock()
    # Single replica/container only: bounded completed-result cache, not global exactly-once.
    completed: OrderedDict[str, tuple[str, float, dict[str, Any]]] = OrderedDict()

    def authenticate(request: Request) -> None:
        supplied = request.headers.get("Authorization", "").encode("utf-8")
        expected = ("Bearer " + settings.token.get_secret_value()).encode("utf-8")
        if not hmac.compare_digest(supplied, expected):
            raise HostFailure(401, "UNAUTHORIZED")

    @app.get("/health")
    async def health(request: Request) -> JSONResponse:
        try:
            authenticate(request)
            async with asyncio.timeout(4):
                ready = await backend.is_ready()
            return JSONResponse(
                {
                    "status": "READY" if ready else "UNAVAILABLE",
                    "model": MODEL,
                    "revision": REVISION,
                    "native_context_tokens": NATIVE_CONTEXT,
                    "quantization": settings.quantization,
                    "kv_cache_dtype": "bfloat16",
                    "deadline_seconds": settings.deadline_seconds,
                    "gpu_verification": "PENDING_LIVE",
                },
                status_code=200 if ready else 503,
            )
        except TimeoutError:
            return JSONResponse({"error": {"code": "ENGINE_UNAVAILABLE"}}, status_code=503)
        except HostFailure as exc:
            return JSONResponse({"error": {"code": exc.code}}, status_code=exc.status)

    @app.post("/v1/chat/completions")
    async def complete(request: Request) -> JSONResponse:
        try:
            authenticate(request)  # Before body consumption, parsing, readiness or generation.
            async with asyncio.timeout(settings.deadline_seconds):
                raw = bytearray()
                async for chunk in request.stream():
                    raw.extend(chunk)
                    if len(raw) > MAX_BYTES:
                        raise HostFailure(413, "REQUEST_TOO_LARGE")
                body = CompletionRequest.model_validate_json(raw)
                request_id = request.headers.get("X-Request-ID", uuid4().hex)
                if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", request_id):
                    raise HostFailure(422, "INVALID_REQUEST_ID")
                digest = hashlib.sha256(body.model_dump_json().encode()).hexdigest()
                now = monotonic()
                for key in list(completed):
                    if now - completed[key][1] > settings.dedup_ttl_seconds:
                        del completed[key]
                if request_id in completed:
                    prior_digest, _, prior_result = completed[request_id]
                    if digest != prior_digest:
                        raise HostFailure(409, "REQUEST_ID_CONFLICT")
                    return JSONResponse(prior_result)
                if lock.locked():
                    raise HostFailure(429, "BUSY")
                async with lock:
                    if not await backend.is_ready():
                        raise HostFailure(503, "ENGINE_UNAVAILABLE")
                    count = await backend.token_count(body)
                    if type(count) is not int or count < 1:
                        raise HostFailure(502, "INVALID_TOKEN_COUNT")
                    if count + body.max_tokens > NATIVE_CONTEXT:
                        raise HostFailure(422, "CONTEXT_LIMIT")
                    result = validate_result(
                        await _complete_connected(request, backend, body, request_id)
                    )
                    completed[request_id] = (digest, monotonic(), result)
                    while len(completed) > settings.dedup_capacity:
                        completed.popitem(last=False)
                    return JSONResponse(result)
        except TimeoutError:
            return JSONResponse({"error": {"code": "DEADLINE_EXCEEDED"}}, status_code=504)
        except ValidationError:
            return JSONResponse({"error": {"code": "INVALID_REQUEST"}}, status_code=422)
        except HostFailure as exc:
            return JSONResponse({"error": {"code": exc.code}}, status_code=exc.status)

    return app
