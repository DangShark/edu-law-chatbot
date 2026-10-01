from collections.abc import Iterator

import pytest
from edu_law_api.app import create_app
from edu_law_rag.retrieval.sources import CitationMetadata
from edu_law_rag.workflow.contracts import (
    AbstentionResponse,
    AnswerResponse,
    Citation,
    ClarificationResponse,
    ContextSlot,
    ErrorResponse,
    GeneralAnswerResponse,
    Route,
    WorkflowResponse,
)
from fastapi.testclient import TestClient


class FakeWorkflow:
    def __init__(self, response: WorkflowResponse) -> None:
        self.response = response

    async def answer(self, question: str, context: object, *, request_id: str) -> WorkflowResponse:
        return self.response


class FakeSources:
    def resolve(self, node_id: str) -> CitationMetadata:
        if node_id != "node-1":
            raise KeyError(node_id)
        return CitationMetadata(
            node_id="node-1",
            document_id="vnu_qd_3626_2022",
            document_number="3626/2022",
            document_title="Quy chế",
            hierarchy_path=("Điều 5",),
            excerpt="Điều kiện X.",
            canonical_path="data/main_data/canonical/3626.pdf",
            canonical_page_start=5,
            canonical_page_end=5,
        )


class FakeRuntime:
    def __init__(self, response: WorkflowResponse) -> None:
        self.workflow = FakeWorkflow(response)
        self.sources = FakeSources()

    def close(self) -> None:
        pass


def _client(response: WorkflowResponse) -> Iterator[TestClient]:
    with TestClient(create_app(runtime_factory=lambda: FakeRuntime(response))) as client:
        yield client


@pytest.mark.parametrize(
    "response",
    [
        AnswerResponse(
            request_id="test",
            route=Route.STANDARD_RAG,
            answer="Điều kiện X.",
            citations=(
                Citation(
                    evidence_id="E1",
                    node_id="node-1",
                    document_id="vnu_qd_3626_2022",
                    document_number="3626/2022",
                    hierarchy_path=("Điều 5",),
                    canonical_page=5,
                ),
            ),
        ),
        ClarificationResponse(
            request_id="test", question="Bạn học khóa nào?", missing_slots=(ContextSlot.COHORT,)
        ),
        GeneralAnswerResponse(request_id="test", answer="Hà Nội là thủ đô."),
        AbstentionResponse(
            request_id="test", route=Route.HIERARCHICAL_RAG, reason="Thiếu bằng chứng."
        ),
        ErrorResponse(request_id="test", code="PROVIDER_TIMEOUT", message="Tạm lỗi."),
    ],
)
def test_answers_endpoint_returns_each_typed_response(response: WorkflowResponse) -> None:
    for client in _client(response):
        result = client.post("/api/v1/answers", json={"question": "Điều kiện?"})
        assert result.json()["type"] == response.type
        assert "requestId" in result.json()


def test_source_endpoint_rejects_document_mismatch_and_unknown_node() -> None:
    response = GeneralAnswerResponse(request_id="test", answer="Chung")
    for client in _client(response):
        found = client.get("/api/v1/sources/vnu_qd_3626_2022/nodes/node-1")
        wrong_doc = client.get("/api/v1/sources/vnu_qd_3079_2010/nodes/node-1")
        unknown = client.get("/api/v1/sources/vnu_qd_3626_2022/nodes/unknown")
        traversal = client.get("/api/v1/sources/vnu_qd_3626_2022/nodes/%2e%2e%2f.env")
        assert found.status_code == 200
        assert found.json()["canonicalPageStart"] == 5
        assert "canonicalPath" not in found.json()
        assert wrong_doc.status_code == unknown.status_code == traversal.status_code == 404


def test_answers_rejects_oversize_question_with_stable_error_envelope() -> None:
    response = GeneralAnswerResponse(request_id="test", answer="Chung")
    for client in _client(response):
        result = client.post("/api/v1/answers", json={"question": "x" * 4001})
        assert result.status_code == 422
        assert result.json()["error"]["code"] == "VALIDATION_ERROR"


def test_answers_rejects_document_outside_locked_corpus() -> None:
    response = GeneralAnswerResponse(request_id="test", answer="Chung")
    for client in _client(response):
        result = client.post(
            "/api/v1/answers",
            json={"question": "Test?", "context": {"documentId": "../../private"}},
        )
        assert result.status_code == 422
        assert result.json()["error"]["code"] == "VALIDATION_ERROR"


def test_unexpected_workflow_error_does_not_leak_internal_details() -> None:
    class BrokenWorkflow:
        async def answer(
            self, question: str, context: object, *, request_id: str
        ) -> WorkflowResponse:
            raise RuntimeError("secret-internal-path")

    runtime = FakeRuntime(GeneralAnswerResponse(request_id="test", answer="Chung"))
    runtime.workflow = BrokenWorkflow()
    with TestClient(create_app(runtime_factory=lambda: runtime)) as client:
        result = client.post("/api/v1/answers", json={"question": "Test?"})
    assert result.status_code == 500
    assert result.json()["type"] == "ERROR"
    assert result.json()["code"] == "INTERNAL_ERROR"
    assert "secret-internal-path" not in result.text
