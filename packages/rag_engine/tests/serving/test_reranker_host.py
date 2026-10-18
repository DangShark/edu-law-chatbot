from edu_law_rag.reranking.contracts import MODEL, POLICY, REVISION, ScoreResponse
from edu_law_rag.reranking.host import create_reranker_app
from fastapi.testclient import TestClient


class Backend:
    def __init__(self):
        self.calls = []

    def score(self, request):
        self.calls.append(request)
        return ScoreResponse.model_validate(
            {
                "model": MODEL,
                "revision": REVISION,
                "policy": POLICY,
                "precision": "float32",
                "queryTokens": 1,
                "elapsedSeconds": 0.1,
                "inputTokens": 10,
                "scores": [
                    {
                        "id": d.id,
                        "score": 2,
                        "passageTokens": 1,
                        "windows": [{"start": 0, "end": 1, "score": 2}],
                    }
                    for d in request.documents
                ],
            }
        )


def test_auth_precedes_gpu_inference_and_body_parsing():
    backend = Backend()
    with TestClient(create_reranker_app(backend, "token")) as client:
        assert client.post("/rerank", content="bad").status_code == 401
        assert (
            client.post(
                "/rerank",
                json={"query": "q", "documents": [{"id": "x", "text": "text"}]},
                headers={"Authorization": "Bearer token"},
            ).status_code
            == 200
        )
    assert len(backend.calls) == 1


def test_schema_failures_do_not_reach_backend():
    backend = Backend()
    with TestClient(create_reranker_app(backend, "token")) as client:
        for body in (
            {"query": "q", "documents": [], "gold": "no"},
            {"query": "q", "documents": []},
        ):
            assert (
                client.post(
                    "/rerank", json=body, headers={"Authorization": "Bearer token"}
                ).status_code
                == 422
            )
    assert backend.calls == []
