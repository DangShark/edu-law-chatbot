import asyncio

import pytest
from edu_law_eval.classifier_smoke import run_classifier_smoke
from edu_law_rag.reranking.contracts import MODEL, POLICY, REVISION, ScoreResponse


class Client:
    def __init__(self, *, drift=0, tail=True, relevant=True):
        self.calls = 0
        self.drift, self.tail, self.relevant = drift, tail, relevant

    def health(self):
        return {"model": MODEL, "revision": REVISION, "policy": POLICY}

    async def score(self, request):
        self.calls += 1
        scores = []
        for item in request.documents:
            long = item.id == "long"
            value = (1 if self.relevant else -1) if item.id == "match" else 0
            value += self.drift * self.calls
            windows = [{"start": 0, "end": 2048 if long else 5, "score": value}]
            if long and self.tail:
                windows.append({"start": 1792, "end": 3000, "score": value})
            scores.append(
                {
                    "id": item.id,
                    "score": value,
                    "passageTokens": 3000 if long else 5,
                    "windows": windows,
                }
            )
        return ScoreResponse.model_validate(
            {
                "model": MODEL,
                "revision": REVISION,
                "policy": POLICY,
                "precision": "float32",
                "queryTokens": 5,
                "scores": scores,
                "elapsedSeconds": 0.1,
                "inputTokens": 50,
            }
        )


@pytest.mark.parametrize(
    "options,expected",
    [
        ({}, "PASS"),
        ({"tail": False}, "FAIL"),
        ({"drift": 0.1}, "FAIL"),
        ({"relevant": False}, "FAIL"),
    ],
)
def test_smoke_requires_relevance_repeatability_and_complete_tail(tmp_path, options, expected):
    client = Client(**options)
    report = asyncio.run(run_classifier_smoke(client, tmp_path / "smoke.json"))
    assert report["status"] == expected
    assert client.calls == report["physicalRequests"] == 4
    assert "NOT_LEGAL_ACCURACY" in report["limitations"]
