import asyncio
import json

import pytest
from edu_law_eval import saved_contexts
from edu_law_eval.saved_cross_encoder import run_saved_cross_encoder
from edu_law_rag.reranking.contracts import MODEL, POLICY, REVISION, ScoreResponse
from test_saved_evidence_reranking import Sources
from test_saved_evidence_reranking import saved as saved


class Scorer:
    def __init__(self):
        self.calls = []

    async def score(self, request):
        self.calls.append(request)
        return ScoreResponse.model_validate(
            {
                "model": MODEL,
                "revision": REVISION,
                "policy": POLICY,
                "precision": "float32",
                "queryTokens": 3,
                "elapsedSeconds": 0.1,
                "inputTokens": 30,
                "scores": [
                    {
                        "id": d.id,
                        "score": i,
                        "passageTokens": 3,
                        "windows": [{"start": 0, "end": 3, "score": i}],
                    }
                    for i, d in enumerate(request.documents)
                ],
            }
        )


def run(fixture, scorer, monkeypatch):
    monkeypatch.setattr(saved_contexts, "bookrag_sources", lambda _: Sources())
    return asyncio.run(
        run_saved_cross_encoder(
            repository_root=fixture.root,
            candidate_path=fixture.candidate,
            source_dir=fixture.source,
            output_dir=fixture.output,
            scorer=scorer,
        )
    )


def test_saved_dedupes_all_three_methods_and_resume_has_no_network(saved, monkeypatch):
    scorer = Scorer()
    report = run(saved, scorer, monkeypatch)
    assert len(scorer.calls) == 1
    assert report["status"] == "COMPLETE"
    assert report["variants"]["VIETNAMESE_RERANKER"]["ADAPTIVE"]["recallAt5"] == 1
    assert report["freshGate"]["passed"]
    assert len((saved.output / "cases.jsonl").read_text().splitlines()) == 6
    second = Scorer()
    assert run(saved, second, monkeypatch)["variants"] == report["variants"]
    assert not second.calls


def test_canonical_tamper_and_code_input_change_refuse_calls(saved, monkeypatch):
    run(saved, Scorer(), monkeypatch)
    saved.candidate.write_text(saved.candidate.read_text() + " ")
    scorer = Scorer()
    with pytest.raises(ValueError, match="Checkpoint|Frozen"):
        run(saved, scorer, monkeypatch)
    assert not scorer.calls


def test_unfinished_receipt_is_not_repeated(saved, monkeypatch):
    run(saved, Scorer(), monkeypatch)
    path = saved.output / "provider-receipts.jsonl"
    first = json.loads(path.read_text().splitlines()[0])
    path.write_text(json.dumps(first) + "\n")
    scorer = Scorer()
    with pytest.raises(ValueError, match="Unfinished"):
        run(saved, scorer, monkeypatch)
    assert not scorer.calls


def test_saved_score_tamper_rejected_before_model(saved, monkeypatch):
    lines = [json.loads(x) for x in (saved.source / "cases.jsonl").read_text().splitlines()]
    lines[0]["score"]["recallAt5"] = 1
    (saved.source / "cases.jsonl").write_text("".join(json.dumps(x) + "\n" for x in lines))
    scorer = Scorer()
    with pytest.raises(ValueError, match="canonical"):
        run(saved, scorer, monkeypatch)
    assert not scorer.calls
