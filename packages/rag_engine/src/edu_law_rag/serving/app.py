from __future__ import annotations

import re
import secrets
import threading
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from edu_law_rag.providers.remote import MAX_RESPONSE_BYTES, QWEN_MODEL
from edu_law_rag.serving.contracts import CompletionRequest, HostFailure, InferenceBackend


def error(code: str, status: int) -> JSONResponse:
    return JSONResponse(status_code=status, content={"error": {"code": code}})


class HostBoundary:
    """Authenticate before buffering; cap the actual streamed body, not just its header."""

    def __init__(self, app: ASGIApp, *, token: str) -> None:
        self.app = app
        self.authorization = f"Bearer {token}".encode()

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def private_send(event: Message) -> None:
            if event["type"] == "http.response.start":
                event["headers"] = list(event.get("headers", [])) + [
                    (b"cache-control", b"no-store"),
                    (b"x-content-type-options", b"nosniff"),
                ]
            await send(event)

        headers = dict(scope["headers"])
        if not secrets.compare_digest(headers.get(b"authorization", b""), self.authorization):
            await error("UNAUTHORIZED", 401)(scope, receive, private_send)
            return
        body = bytearray()
        while True:
            event = await receive()
            if event["type"] == "http.disconnect":
                return
            body.extend(event.get("body", b""))
            if len(body) > MAX_RESPONSE_BYTES:
                await error("BODY_LIMIT", 413)(scope, receive, private_send)
                return
            if not event.get("more_body", False):
                break

        async def buffered_receive() -> dict[str, object]:
            return {"type": "http.request", "body": bytes(body), "more_body": False}

        await self.app(scope, buffered_receive, private_send)


def create_inference_app(backend: InferenceBackend, *, token: str) -> FastAPI:
    if len(token) < 32 or any(char.isspace() for char in token):
        raise ValueError("Host token must contain at least 32 non-whitespace characters")
    app = FastAPI(title="Edu-Law Qwen Inference", docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(HostBoundary, token=token)
    slots = threading.BoundedSemaphore(3)  # One active worker plus at most two waiting requests.

    @app.exception_handler(RequestValidationError)
    async def invalid(_request: Request, _exc: RequestValidationError) -> JSONResponse:
        return error("INVALID_REQUEST", 422)

    @app.get("/health")
    def health() -> dict[str, object]:
        return backend.capabilities()

    @app.post("/v1/chat/completions")
    async def complete(payload: CompletionRequest, request: Request) -> JSONResponse:
        if not slots.acquire(blocking=False):
            return error("BUSY", 429)
        request_id = request.headers.get("X-Request-ID", "")
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", request_id):
            request_id = uuid4().hex
        try:
            result = await run_in_threadpool(backend.complete, payload)
        except HostFailure as exc:
            return error(exc.code, exc.status)
        finally:
            slots.release()
        return JSONResponse(
            content={
                "id": request_id,
                "model": QWEN_MODEL,
                "object": "chat.completion",
                "choices": [
                    {
                        "index": 0,
                        "message": {"role": "assistant", "content": result.content},
                        "finish_reason": result.finish_reason,
                    }
                ],
                "usage": {
                    "prompt_tokens": result.prompt_tokens,
                    "completion_tokens": result.completion_tokens,
                    "total_tokens": result.prompt_tokens + result.completion_tokens,
                },
            }
        )

    return app
