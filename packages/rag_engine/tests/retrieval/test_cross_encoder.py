import asyncio

import httpx
import pytest
from edu_law_rag.reranking.contracts import MODEL, POLICY, REVISION, ScoreResponse
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod
from edu_law_rag.retrieval.cross_encoder import CrossEncoderClient, CrossEncoderReranker


def units():
    return tuple(
        Evidence(
            node_id=f"n{i}",
            document_id="d",
            text=f"exact text {i}",
            hierarchy_path=("d", f"n{i}"),
            page_start=1,
            page_end=1,
            score=3 - i,
            retrieval_methods=(RetrievalMethod.TREE,),
        )
        for i in range(3)
    )


def response(ids=("E001", "E002", "E003"), scores=(0, 3, 3)):
    return {
        "model": MODEL,
        "revision": REVISION,
        "policy": POLICY,
        "precision": "float32",
        "queryTokens": 3,
        "elapsedSeconds": 0.1,
        "inputTokens": 30,
        "scores": [
            {
                "id": k,
                "score": s,
                "passageTokens": 2,
                "windows": [{"start": 0, "end": 2, "score": s}],
            }
            for k, s in zip(ids, scores, strict=True)
        ],
    }


class Scorer:
    def __init__(self, value):
        self.value, self.requests = value, []

    async def score(self, request):
        self.requests.append(request)
        return ScoreResponse.model_validate(self.value)


def test_pairwise_rerank_is_stable_permutation_and_prompt_has_no_labels():
    original = units()
    scorer = Scorer(response())
    result = asyncio.run(CrossEncoderReranker(scorer).rerank("original question", original))
    assert [u.node_id for u in result.evidence] == ["n1", "n2", "n0"]
    assert {u.node_id: u.model_dump() for u in result.evidence} == {
        u.node_id: u.model_dump() for u in original
    }
    request = scorer.requests[0].model_dump()
    assert set(request) == {"query", "documents"}
    assert request["query"] == "original question"
    assert all(set(d) == {"id", "text"} for d in request["documents"])
    assert result.diagnostics["inputEvidenceIds"] == ["n0", "n1", "n2"]


@pytest.mark.parametrize("change", ["identity", "missing", "duplicate", "coverage", "aggregate"])
def test_bad_response_falls_back_without_partial_reorder(change):
    value = response()
    if change == "identity":
        value["revision"] = "wrong"
    if change == "missing":
        value["scores"].pop()
    if change == "duplicate":
        value["scores"][1]["id"] = "E001"
    if change == "coverage":
        value["scores"][0]["windows"][0]["start"] = 1
    if change == "aggregate":
        value["scores"][0]["score"] = 8
    result = asyncio.run(CrossEncoderReranker(Scorer(value)).rerank("question", units()))
    assert result.evidence == units()
    assert result.diagnostics["status"] == "FALLBACK"


def test_http_error_not_retried_and_credentials_not_in_error():
    calls = []

    def handler(request):
        calls.append(request)
        return httpx.Response(502, text="private unexpected server body")

    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
            client = CrossEncoderClient("https://example.test", "secret", client=http)
            return await CrossEncoderReranker(client).rerank("question", units())

    result = asyncio.run(run())
    assert len(calls) == 1
    assert result.diagnostics["status"] == "FALLBACK"
    assert "secret" not in str(result.diagnostics)
    assert "private" not in str(result.diagnostics)


def test_empty_and_duplicate_input_never_calls_scorer():
    scorer = Scorer(response())
    assert asyncio.run(CrossEncoderReranker(scorer).rerank("q", ())).evidence == ()
    with pytest.raises(ValueError, match="duplicate"):
        asyncio.run(CrossEncoderReranker(scorer).rerank("q", (units()[0], units()[0])))
    assert not scorer.requests


@pytest.mark.parametrize(
    "location,applied",
    [
        ("/rerank?__modal_result=opaque", True),
        ("https://evil.test/rerank?result=x", False),
        ("/different?result=x", False),
        ("/rerank", False),
    ],
)
def test_modal_result_lookup_is_get_only_and_never_forwards_auth_elsewhere(location, applied):
    calls = []

    def handler(request):
        calls.append(request)
        if len(calls) == 1:
            return httpx.Response(303, headers={"Location": location})
        return httpx.Response(200, json=response())

    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
            client = CrossEncoderClient("https://trusted.modal.run", "secret", client=http)
            return await CrossEncoderReranker(client).rerank("question", units())

    result = asyncio.run(run())
    assert result.diagnostics["status"] == ("APPLIED" if applied else "FALLBACK")
    assert [r.method for r in calls] == (["POST", "GET"] if applied else ["POST"])
    assert all(r.url.host == "trusted.modal.run" for r in calls)
    assert calls[0].content
    if applied:
        assert not calls[1].content


def test_sync_health_modal_lookup_preserves_request_without_resubmitting(monkeypatch):
    calls = []

    def handler(request):
        calls.append(request)
        if len(calls) == 1:
            return httpx.Response(303, headers={"Location": "/health?result=opaque"})
        return httpx.Response(200, json={"model": MODEL, "revision": REVISION, "policy": POLICY})

    client = CrossEncoderClient("https://trusted.modal.run", "secret")
    client._client.close()
    client._client = httpx.Client(transport=httpx.MockTransport(handler))
    try:
        assert client.health()["model"] == MODEL
        assert [r.method for r in calls] == ["GET", "GET"]
    finally:
        client.close()
