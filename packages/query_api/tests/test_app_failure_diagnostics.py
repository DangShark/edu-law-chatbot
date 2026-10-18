"""Real workflow failures cross HTTP/SSE with safe metadata, never private drafts."""

import json
from types import SimpleNamespace

import pytest
from edu_law_api.app import create_app
from edu_law_rag.providers.chat import ProviderRequestError
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod
from edu_law_rag.workflow.engine import AdaptiveWorkflow
from fastapi.testclient import TestClient
from test_app_answers import FakeSources


@pytest.mark.parametrize("streaming", [False, True])
@pytest.mark.parametrize("repair", [False, True])
def test_workflow_failure_trace_survives_api_without_private_snapshot(streaming, repair, caplog):
    secret = "credential-not-for-api"

    class Retriever:
        async def retrieve(self, request):
            return (
                Evidence(
                    node_id="node-1",
                    document_id="vnu_qd_3626_2022",
                    text="Điều kiện X.",
                    hierarchy_path=("Điều 5",),
                    page_start=5,
                    page_end=5,
                    score=1,
                    retrieval_methods=(RetrievalMethod.DENSE,),
                ),
            )

    responses = ['{"route":"HYBRID_RAG","confidence":0.9,"reason":"DIRECT_PROVISION"}']
    if repair:
        responses.extend(
            [
                '{"sections":[{"questionId":"Q1","status":"ANSWERED","claims":['
                '{"text":"PRIVATE_UNVERIFIED_DRAFT","references":['
                '{"evidenceId":"E1","nodeId":"node-1"}]}]}]}',
                '{"claims":[{"supported":false}],"complete":true,"applicable":true,"granular":true}',
            ]
        )
    responses.append(ProviderRequestError(secret, status_code=503))
    sources = FakeSources()
    workflow = AdaptiveWorkflow(
        provider=FakeJsonChatProvider(model="fake", responses=responses),
        retriever=Retriever(),
        hybrid_retriever=Retriever(),
        sources=sources,
    )
    runtime = SimpleNamespace(workflow=workflow, sources=sources, close=lambda: None)
    payload = {
        "question": "Theo quy chế 2022, điều kiện đăng ký học là gì?",
        "context": {"documentId": "vnu_qd_3626_2022"},
    }
    with TestClient(create_app(runtime_factory=lambda: runtime)) as client:
        if streaming:
            with client.stream("POST", "/api/v1/answer-streams", json=payload) as response:
                lines = list(response.iter_lines())
                assert "event: error" in lines and "event: done" in lines
                done = lines.index("event: done")
                result = json.loads(lines[done + 1].removeprefix("data: "))
                body = "\n".join(lines)
        else:
            response = client.post("/api/v1/answers", json=payload)
            assert response.status_code == 503
            result, body = response.json(), response.text
    assert result["type"] == "ERROR" and result["code"] == "PROVIDER_REQUEST_ERROR", result
    assert result["trace"]["failures"][-1]["stage"] == (
        "repair_generation" if repair else "generation"
    )
    assert result["trace"]["repairAttempted"] is repair
    assert result["trace"]["outputAttempts"][-1]["errorCode"] == "PROVIDER_REQUEST_ERROR"
    assert secret not in body and secret not in caplog.text
    assert "PRIVATE_UNVERIFIED_DRAFT" not in body and "contextSnapshots" not in body
