"""F21.4: the dependency pilot: who is asked, how it is scored, and its hard limits."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from edu_law_eval import t164_route_dependency as pilot

HIER, HYB = pilot.HIERARCHICAL, pilot.HYBRID


def cite(article: int, document: str = "d") -> dict[str, Any]:
    return {"evidenceId": "E1", "nodeId": f"node:{document}:reg:article_{article}",
            "documentId": document, "documentNumber": "n", "hierarchyPath": ["p"],
            "canonicalPage": 1}


def answer_row(*articles: int, text: str = "Đáp.") -> dict[str, Any]:
    return {"actualResponseType": "ANSWER", "workflowResponse": {
        "type": "ANSWER", "requestId": "r", "answerMode": "GROUNDED", "route": HYB, "answer": text,
        "citations": [cite(a) for a in articles]}}


def first_tier(gold: str | None, branch: str, kind: str = "L1_LOOKUP") -> dict[str, Any]:
    return {"expectedRoute": gold, "reasoningTypeGold": kind, "actualResponseType": "ANSWER",
            "workflowResponse": {"route": branch, "trace": {"initialRoute": branch}}}


V2 = {"a": first_tier(HIER, HYB), "b": first_tier(HYB, HYB), "c": first_tier(HIER, HIER),
      "d": first_tier(HYB, HYB), "e": first_tier(HIER, HYB), "f": first_tier(None, HYB)}
HYBRID = {"a": answer_row(1, 2), "b": answer_row(1, 2), "c": answer_row(1, 2), "d": answer_row(1),
          "e": answer_row(1, text="12 + 3 = 15."), "f": answer_row(1, 2)}


def test_only_cases_v7_sent_to_hybrid_with_two_articles_are_asked() -> None:
    assert pilot.candidates(V2, HYBRID) == ["a", "b"]


def test_score_compares_the_policies_on_the_same_cases() -> None:
    decisions = {"a": {"relation": "DEPENDENT"}, "b": {"relation": "INDEPENDENT"}}
    summary = pilot.score(V2, HYBRID, decisions, {"a", "b", "c"})
    policies = summary["policies"]
    assert policies["v7"]["all"]["correct"] == 3  # b, c, d; a and e were sent to Hybrid wrongly
    assert policies["articleCount"]["wrongMoves"] == ["b"]
    assert policies["dependency"]["all"] == {"correct": 5, "cases": 5, "rate": 1.0}
    assert policies["dependency"]["wrongMoves"] == []
    assert policies["dependencyNoCalculation"]["all"]["correct"] == 4  # e stays on Hybrid
    assert summary["asked"]["goldHybridDropped"] == ["b"]
    assert policies["dependency"]["dev"]["cases"] == 3
    assert policies["dependency"]["heldout"]["cases"] == 2


def test_an_unanswered_question_stays_on_hybrid_and_is_listed() -> None:
    decisions = {"a": {"relation": None}, "b": {"relation": "INDEPENDENT"}}
    summary = pilot.score(V2, HYBRID, decisions, set())
    assert summary["asked"]["unanswered"] == ["a"]
    assert "a" not in summary["policies"]["dependency"]["wrongMoves"]
    assert summary["policies"]["dependency"]["all"]["correct"] == 4


def test_the_gate_needs_all_three_conditions() -> None:
    decisions = {"a": {"relation": "DEPENDENT"}, "b": {"relation": "INDEPENDENT"}}
    assert pilot.score(V2, HYBRID, decisions, {"a", "b"})["gate"]["passed"] is True
    worse = {"a": {"relation": "INDEPENDENT"}, "b": {"relation": "DEPENDENT"}}
    assert pilot.score(V2, HYBRID, worse, {"a", "b"})["gate"]["passed"] is False


def test_the_declared_gate_is_the_one_in_the_task() -> None:
    assert pilot.GATE == {"all": 0.845, "heldout": 0.828, "wrongMovesBelow": 6}


def test_a_changed_prompt_cannot_resume_and_the_cap_is_checked_before_any_call(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(pilot, "_inputs", lambda root: (V2, HYBRID, set()))
    (tmp_path / pilot.OUTPUT).mkdir(parents=True)
    freeze = tmp_path / pilot.OUTPUT / "freeze.json"
    freeze.write_text(json.dumps({"promptSha256": "other"}), "utf-8")
    with pytest.raises(SystemExit, match="one prompt"):
        pilot.run(tmp_path, {}, qwen_cap=33)
    freeze.unlink()
    with pytest.raises(SystemExit, match="nothing was sent"):
        pilot.run(tmp_path, {}, qwen_cap=1)
    assert not list((tmp_path / pilot.OUTPUT).glob("budget-*"))
