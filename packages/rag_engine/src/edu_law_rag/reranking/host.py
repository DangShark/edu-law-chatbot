"""Authenticated bounded HTTP adapter; GPU scorer runs one request at a time."""

from __future__ import annotations

import asyncio
import hmac
from collections.abc import Awaitable, Callable
from typing import Protocol

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from pydantic import ValidationError
from starlette.responses import Response

from edu_law_rag.reranking.contracts import (
    MAX_BODY_BYTES,
    MODEL,
    POLICY,
    REVISION,
    RerankServiceError,
    ScoreRequest,
    ScoreResponse,
    validate_scores,
)


class ScoringBackend(Protocol):
    def score(self, request: ScoreRequest) -> ScoreResponse: ...


def create_reranker_app(backend: ScoringBackend, token: str) -> FastAPI:
    if not token:
        raise ValueError("Reranker auth token required")
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    lock = asyncio.Lock()

    @app.middleware("http")
    async def authenticate(
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        if not hmac.compare_digest(
            request.headers.get("authorization", "").encode(), ("Bearer " + token).encode()
        ):
            return JSONResponse({"error": "UNAUTHORIZED"}, status_code=401)
        return await call_next(request)

    @app.get("/health")
    def health() -> dict[str, str]:
        return {
            "status": "READY",
            "model": MODEL,
            "revision": REVISION,
            "policy": POLICY,
            "precision": "float32",
        }

    @app.post("/rerank")
    async def rerank(request: Request) -> JSONResponse:
        raw = bytearray()
        async for chunk in request.stream():
            raw.extend(chunk)
            if len(raw) > MAX_BODY_BYTES:
                return JSONResponse({"error": "BODY_TOO_LARGE"}, status_code=413)
        try:
            body = ScoreRequest.model_validate_json(bytes(raw))
        except ValidationError:
            return JSONResponse({"error": "INVALID_RERANK_REQUEST"}, status_code=422)
        async with lock:
            try:
                inference = asyncio.create_task(asyncio.to_thread(backend.score, body))
                try:
                    response = await asyncio.shield(inference)
                except asyncio.CancelledError:
                    # GPU thread cannot be cancelled; keep its lock until it finishes.
                    await inference
                    raise
                validate_scores(body, response)
            except RerankServiceError as error:
                return JSONResponse({"error": str(error)}, status_code=422)
        return JSONResponse(response.model_dump(mode="json", by_alias=True))

    return app
