import pytest
from edu_law_api.app import create_app
from edu_law_rag.workflow.contracts import (
    ClarificationResponse,
    ContextSlot,
    ErrorResponse,
    GeneralAnswerResponse,
)
from fastapi import Request
from fastapi.testclient import TestClient
from test_app_answers import FakeRuntime


def _events(response: object) -> list[str]:
    with (
        TestClient(create_app(runtime_factory=lambda: FakeRuntime(response))) as client,
        client.stream("POST", "/api/v1/answer-streams", json={"question": "Test?"}) as stream,
    ):
        assert stream.status_code == 200
        assert stream.headers["content-type"].startswith("text/event-stream")
        return [line for line in stream.iter_lines() if line.startswith("event: ")]


def test_sse_general_answer_has_status_route_delta_and_done() -> None:
    names = _events(GeneralAnswerResponse(request_id="test", answer="Kiến thức chung"))
    assert names == ["event: status", "event: delta", "event: done"]


def test_sse_clarification_and_provider_error_are_terminal() -> None:
    clarification = _events(
        ClarificationResponse(
            request_id="test", question="Khóa nào?", missing_slots=(ContextSlot.COHORT,)
        )
    )
    error = _events(ErrorResponse(request_id="test", code="PROVIDER_TIMEOUT", message="Tạm lỗi"))
    assert clarification == ["event: status", "event: clarification", "event: done"]
    assert error == ["event: status", "event: error", "event: done"]


def test_sse_unexpected_error_is_terminal_and_sanitized() -> None:
    class BrokenWorkflow:
        async def answer(self, question: str, context: object, *, request_id: str) -> object:
            raise RuntimeError("secret-internal-path")

    runtime = FakeRuntime(GeneralAnswerResponse(request_id="test", answer="Chung"))
    runtime.workflow = BrokenWorkflow()
    with (
        TestClient(create_app(runtime_factory=lambda: runtime)) as client,
        client.stream("POST", "/api/v1/answer-streams", json={"question": "Test?"}) as stream,
    ):
        body = "\n".join(stream.iter_lines())
    assert "event: error" in body
    assert "event: done" in body
    assert "secret-internal-path" not in body


def test_sse_stops_after_client_disconnect(monkeypatch: pytest.MonkeyPatch) -> None:
    async def disconnected(self: Request) -> bool:
        return True

    monkeypatch.setattr(Request, "is_disconnected", disconnected)
    events = _events(GeneralAnswerResponse(request_id="test", answer="Chung"))
    assert events == ["event: status"]
