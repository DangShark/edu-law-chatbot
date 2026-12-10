from __future__ import annotations

import logging
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from typing import Protocol, cast
from uuid import uuid4

from edu_law_rag.retrieval.contracts import ContractModel
from edu_law_rag.retrieval.sources import CitationMetadata
from edu_law_rag.retrieval.standard.index import LOCKED_DOCUMENT_IDS
from edu_law_rag.workflow.contracts import (
    MAX_QUESTION_CHARACTERS,
    ErrorResponse,
    QuestionContext,
    WorkflowResponse,
)
from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.sse import EventSourceResponse, ServerSentEvent
from pydantic import Field, model_validator

_LOGGER = logging.getLogger(__name__)


class WorkflowHandle(Protocol):
    async def answer(
        self, question: str, context: QuestionContext, *, request_id: str
    ) -> WorkflowResponse: ...


class SourceHandle(Protocol):
    def resolve(self, node_id: str) -> CitationMetadata: ...


class RuntimeHandle(Protocol):
    @property
    def workflow(self) -> WorkflowHandle: ...

    @property
    def sources(self) -> SourceHandle: ...

    def close(self) -> None: ...


class HealthResponse(ContractModel):
    status: str = Field(pattern=r"^(READY|NOT_READY)$")
    dataset: str = Field(pattern=r"^(READY|NOT_READY)$")
    index: str = Field(pattern=r"^(READY|NOT_READY)$")
    provider: str = Field(pattern=r"^(CONFIGURED|NOT_READY)$")


class AnswerRequest(ContractModel):
    # F70: the workflow's own limit, so a request the API accepts never fails inside it.
    question: str = Field(min_length=1, max_length=MAX_QUESTION_CHARACTERS)
    context: QuestionContext = Field(default_factory=QuestionContext)

    @model_validator(mode="after")
    def validate_document(self) -> AnswerRequest:
        if (
            self.context.document_id is not None
            and self.context.document_id not in LOCKED_DOCUMENT_IDS
        ):
            raise ValueError("documentId must name a locked corpus document")
        return self


class SourceResponse(ContractModel):
    node_id: str
    document_id: str
    document_number: str
    document_title: str
    hierarchy_path: tuple[str, ...]
    excerpt: str
    canonical_page_start: int
    canonical_page_end: int
    covered_node_ids: tuple[str, ...] = ()


def _error_response(status_code: int, code: str, message: str) -> JSONResponse:
    return JSONResponse(
        status_code=status_code, content={"error": {"code": code, "message": message}}
    )


async def _safe_answer(runtime: RuntimeHandle, payload: AnswerRequest) -> WorkflowResponse:
    request_id = uuid4().hex
    try:
        return await runtime.workflow.answer(
            payload.question, payload.context, request_id=request_id
        )
    except Exception as exc:
        # Only the exception class reaches logs; provider text and filesystem paths stay private.
        _LOGGER.error(
            "workflow_failed request_id=%s exception_type=%s", request_id, type(exc).__name__
        )
        return ErrorResponse(
            request_id=request_id,
            code="INTERNAL_ERROR",
            message="Dịch vụ trả lời tạm thời không khả dụng.",
        )


def create_app(*, runtime_factory: Callable[[], RuntimeHandle]) -> FastAPI:
    # FastAPI lifespan loads shared resources before serving requests.
    # Source: https://fastapi.tiangolo.com/advanced/events/#lifespan
    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.runtime = None
        app.state.ready = False
        try:
            app.state.runtime = runtime_factory()
            app.state.ready = True
        except (OSError, ValueError):
            app.state.ready = False
        try:
            yield
        finally:
            if app.state.runtime is not None:
                app.state.runtime.close()

    app = FastAPI(title="Edu-Law Query API", version="0.1.0", lifespan=lifespan)

    @app.exception_handler(RequestValidationError)
    async def validation_error(_request: object, _exc: RequestValidationError) -> JSONResponse:
        return _error_response(422, "VALIDATION_ERROR", "Dữ liệu yêu cầu không hợp lệ.")

    @app.exception_handler(HTTPException)
    async def http_error(_request: object, exc: HTTPException) -> JSONResponse:
        if exc.status_code == 503:
            return _error_response(503, "NOT_READY", "Dịch vụ chưa sẵn sàng.")
        return _error_response(exc.status_code, "NOT_FOUND", "Không tìm thấy nguồn yêu cầu.")

    @app.get("/api/v1/health", response_model=HealthResponse)
    def health() -> HealthResponse | JSONResponse:
        if app.state.ready:
            return HealthResponse(
                status="READY", dataset="READY", index="READY", provider="CONFIGURED"
            )
        response = HealthResponse(
            status="NOT_READY", dataset="NOT_READY", index="NOT_READY", provider="NOT_READY"
        )
        return JSONResponse(status_code=503, content=response.model_dump(by_alias=True))

    @app.post("/api/v1/answers", response_model=WorkflowResponse)
    async def answers(payload: AnswerRequest) -> WorkflowResponse | JSONResponse:
        if not app.state.ready:
            return _error_response(503, "NOT_READY", "Dịch vụ chưa sẵn sàng.")
        runtime = cast(RuntimeHandle, app.state.runtime)
        response = await _safe_answer(runtime, payload)
        if response.type == "ERROR":
            status = 500 if response.code == "INTERNAL_ERROR" else 503
            return JSONResponse(status_code=status, content=response.model_dump(by_alias=True))
        return response

    # FastAPI supports named SSE events from POST generators.
    # Source: https://fastapi.tiangolo.com/tutorial/server-sent-events/#sse-with-post
    @app.post("/api/v1/answer-streams", response_class=EventSourceResponse)
    async def answer_streams(
        payload: AnswerRequest, request: Request
    ) -> AsyncIterator[ServerSentEvent]:
        if not app.state.ready:
            raise HTTPException(status_code=503)
        yield ServerSentEvent(data={"status": "PROCESSING"}, event="status")
        runtime = cast(RuntimeHandle, app.state.runtime)
        response = await _safe_answer(runtime, payload)
        if await request.is_disconnected():
            return
        if response.trace.route_decision is not None:
            yield ServerSentEvent(
                data=response.trace.route_decision.model_dump(mode="json", by_alias=True),
                event="route",
            )
        if response.type == "CLARIFICATION":
            yield ServerSentEvent(
                data=response.model_dump(
                    mode="json", by_alias=True,
                    include={"question", "missing_slots", "missing_facts"},
                ),
                event="clarification",
            )
        elif response.type == "ANSWER":
            yield ServerSentEvent(
                data=[
                    citation.model_dump(mode="json", by_alias=True)
                    for citation in response.citations
                ],
                event="citations",
            )
            yield ServerSentEvent(data={"text": response.answer}, event="delta")
        elif response.type == "GENERAL_ANSWER":
            yield ServerSentEvent(data={"text": response.answer}, event="delta")
        elif response.type == "ERROR":
            yield ServerSentEvent(
                data={"code": response.code, "message": response.message}, event="error"
            )
        yield ServerSentEvent(data=response.model_dump(mode="json", by_alias=True), event="done")

    @app.get("/api/v1/sources/{document_id}/nodes/{node_id}", response_model=SourceResponse)
    def source(document_id: str, node_id: str) -> SourceResponse | JSONResponse:
        if not app.state.ready:
            return _error_response(503, "NOT_READY", "Dịch vụ chưa sẵn sàng.")
        if document_id not in LOCKED_DOCUMENT_IDS:
            raise HTTPException(status_code=404)
        try:
            runtime = cast(RuntimeHandle, app.state.runtime)
            metadata = runtime.sources.resolve(node_id)
        except KeyError as exc:
            raise HTTPException(status_code=404) from exc
        if metadata.document_id != document_id:
            raise HTTPException(status_code=404)
        return SourceResponse.model_validate(
            metadata.model_dump(include=set(SourceResponse.model_fields))
        )

    return app


__all__ = ["AnswerRequest", "HealthResponse", "RuntimeHandle", "SourceResponse", "create_app"]
