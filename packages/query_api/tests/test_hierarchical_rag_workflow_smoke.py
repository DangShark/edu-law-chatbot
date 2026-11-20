"""Check the browser's full-stack fake fixture against the current single-retriever workflow."""

from e2e_fake_api import app
from fastapi.testclient import TestClient


def test_current_workflow_fixture_returns_grounded_answer_and_canonical_source() -> None:
    with TestClient(app) as client:
        response = client.post(
            "/api/v1/answers",
            json={
                "question": "Điều kiện X là gì?",
                "context": {"documentId": "vnu_qd_3626_2022"},
            },
        )
        assert response.status_code == 200
        value = response.json()
        assert value["type"] == "ANSWER"
        assert value["route"] == "HIERARCHICAL_RAG"
        assert value["trace"]["routeDecision"]["retrievalStrategy"] == "HIERARCHICAL_ONLY"
        assert value["trace"]["finalVerification"] == "PASS"
        citation = value["citations"][0]
        source = client.get(f"/api/v1/sources/{citation['documentId']}/nodes/{citation['nodeId']}")
        assert source.status_code == 200
        assert source.json()["canonicalPageStart"] == citation["canonicalPage"] == 5
