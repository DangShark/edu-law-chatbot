from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from edu_law_eval import t145_adaptive_dev as t145
from edu_law_rag.providers.chat import ChatMessage
from edu_law_rag.providers.output_schema import output_schema


class Client:
    model = "fake"

    def __init__(self) -> None:
        self.calls = 0

    def complete_json(self, messages: Any) -> str:
        self.calls += 1
        return f'{{"n": {self.calls}}}'


def test_memo_replays_identical_requests_but_not_a_different_schema() -> None:
    client = Client()
    memo = t145.MemoClient(client)
    messages = (ChatMessage(role="user", content="q"),)
    with output_schema({"type": "object"}):
        assert memo.complete_json(messages) == memo.complete_json(messages) == '{"n": 1}'
    with output_schema({"type": "array"}):
        assert memo.complete_json(messages) == '{"n": 2}'
    assert client.calls == 2 and memo.hits == 1


def record(case: str, kind: str, route: str, r: float, f: float = 1.0) -> dict[str, Any]:
    return {"caseId": case, "caseType": kind, "initialRoute": route, "status": "READY",
            "score": {"recallAt5": r, "mrrAt5": r, "finalContextRecall": f}}


def test_retrieval_summary_compares_with_hybrid_on_the_same_cases() -> None:
    hybrid = {c: {"recallAt5": .9, "mrrAt5": .9, "finalContextRecall": 1.0} for c in "ab"}
    records = [record("a", "DIRECT", "HYBRID_RAG", 1.0),
               record("b", "SYNTHESIS_COMPARISON", "HIERARCHICAL_RAG", 1.0, .995)]
    summary = t145.retrieval_summary(records, hybrid)
    assert summary["bookragShare"] == .5 and summary["noLossVsHybrid"]
    assert summary["routesByType"] == {"DIRECT:HYBRID_RAG": 1,
                                       "SYNTHESIS_COMPARISON:HIERARCHICAL_RAG": 1}
    records[1] = record("b", "SYNTHESIS_COMPARISON", "HIERARCHICAL_RAG", .5)
    assert not t145.retrieval_summary(records, hybrid)["noLossVsHybrid"]


def test_freeze_detects_input_drift(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    root = tmp_path
    (root / "tmp").mkdir()
    source = root / "input.txt"
    source.write_text("a", encoding="utf-8")
    monkeypatch.setattr(t145, "FROZEN", (Path("input.txt"),))
    output = root / "tmp" / "run"
    t145.freeze(root, output)
    t145.check_freeze(root, output)
    source.write_text("b", encoding="utf-8")
    with pytest.raises(ValueError, match="changed"):
        t145.check_freeze(root, output)
