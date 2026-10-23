from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from edu_law_eval import t153_g4 as g4

ROOT = Path(__file__).resolve().parents[3]


def record(case: str, method: str, recall: float, route: str = "HIERARCHICAL_RAG",
           top: tuple[str, ...] = ("a",), fcr: float = 1.0) -> dict[str, Any]:
    return {"caseId": case, "method": method, "initialRoute": route, "evidenceIds": list(top),
            "score": {"recallAt5": recall, "mrrAt5": recall, "finalContextRecall": fcr}}


def row(case: str, ok: bool, fail: bool = False) -> dict[str, Any]:
    score = 1 if ok else 0
    return {"caseId": case, "judgeScore": {"citationScore": 1, "reasoningScore": score,
                                           "conclusionScore": score},
            "verificationAudit": {"finalResult": {"status": "FAIL"} if fail else None}}


def test_heldout_stress_cases_are_the_thirty_frozen_heldout_cases() -> None:
    cases, categories = g4.heldout_stress_cases(ROOT)
    assert len(cases) == 30 and set(categories) == {c["caseId"] for c in cases}
    assert set(categories.values()) == {"STRUCTURE", "CHANGE", "REFERENCE", "AGGREGATE",
                                        "MULTIHOP"}


def test_retrieval_gate_needs_gain_fcr_and_no_group_loss() -> None:
    cats = {"x": "STRUCTURE", "y": "CHANGE"}
    passed = g4.gate_retrieval([record("x", g4.BASE, 0.3), record("y", g4.BASE, 1.0),
                                record("x", g4.CAND, 1.0), record("y", g4.CAND, 1.0)], cats)
    assert passed["pass"] is True
    lower = g4.gate_retrieval([record("x", g4.BASE, 0.3), record("y", g4.BASE, 1.0),
                               record("x", g4.CAND, 1.0), record("y", g4.CAND, 0.5)], cats)
    assert lower["checks"]["noGroupLower"] is False and lower["pass"] is False
    fcr = g4.gate_retrieval([record("x", g4.BASE, 0.3), record("x", g4.CAND, 1.0, fcr=0.9)],
                            {"x": "STRUCTURE"})
    assert fcr["checks"]["fcrTolerance"] is False


def test_only_cases_with_different_route_or_top5_are_answered() -> None:
    records = [record("same", g4.BASE, 1), record("same", g4.CAND, 1),
               record("route", g4.BASE, 1, route="HYBRID_RAG"), record("route", g4.CAND, 1),
               record("top", g4.BASE, 1, top=("a", "b")), record("top", g4.CAND, 1, top=("b",))]
    assert g4.differing_cases(records) == ["route", "top"]


def test_answer_gate_counts_ties_and_verifier_failures() -> None:
    base = [row("a", True), row("b", False), row("c", True)]
    good = [row("a", True), row("b", True), row("c", True)]
    assert g4.gate_answers(base, good)["pass"] is True
    worse = [row("a", False), row("b", False), row("c", True, fail=True)]
    result = g4.gate_answers(base, worse)
    assert result["checks"]["strictNotLower"] is False and result["winsLosses"] == [0, 1]


def test_freeze_runs_once(tmp_path: Path, monkeypatch: Any) -> None:
    monkeypatch.setattr(g4, "heldout_stress_cases", lambda root: ([], {}))
    (tmp_path / "f.txt").write_text("a", encoding="utf-8")
    monkeypatch.setattr(g4, "FROZEN", (Path("f.txt"),))
    g4.freeze(tmp_path, tmp_path / "tmp" / "g4")
    with pytest.raises(ValueError, match="once"):
        g4.freeze(tmp_path, tmp_path / "tmp" / "g4")
    (tmp_path / "f.txt").write_text("b", encoding="utf-8")
    with pytest.raises(ValueError, match="changed"):
        g4.check_freeze(tmp_path, tmp_path / "tmp" / "g4")
