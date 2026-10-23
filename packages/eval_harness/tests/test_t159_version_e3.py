import json
from pathlib import Path

import pytest
from edu_law_eval import t159_version_e3 as e3

Q2014, Q2022 = "vnu_qd_5115_2014", "vnu_qd_3626_2022"


def _case(case_id: str, question: str, case_type: str = "SCENARIO_CALCULATION",
          years: list[int] | None = None) -> dict:
    return {"caseId": case_id, "question": question, "caseType": case_type,
            "applicability": {"requestedRegulationYears": years or [], "cohortYear": None},
            "evidence": [{"documentId": Q2014}]}


def _row(case_id: str, strict: bool, route: str = "HYBRID_RAG", *, case_type: str = "DIRECT",
         documents: tuple[str, ...] = (Q2014,)) -> dict:
    score = 1 if strict else 0
    return {"caseId": case_id, "caseType": case_type, "method": e3.BASE,
            "behaviorMatched": True,
            "workflowResponse": {"route": route, "trace": {"initialRoute": route,
                                                           "finalVerification": "PASS"}},
            "finalContext": [{"nodeId": f"node:{d}:a{i}"} for i, d in enumerate(documents)],
            "judgeScore": {"citationScore": score, "reasoningScore": score,
                           "conclusionScore": score}}


def test_selectors_follow_the_retrieval_request() -> None:
    named = _case("a", "Theo quy chế 2014, học phí thế nào?")
    cohort = _case("b", "Khóa QH2015 học cải thiện thế nào?")
    unresolved = _case("c", "Điểm nào được cải thiện?")
    behavior = _case("d", "Khóa QH2015 học cải thiện thế nào?", case_type="CLARIFICATION")
    row = _row("x", True)
    assert [e3.narrowed_scope(c, row) for c in (named, cohort, unresolved, behavior)] == [
        True, True, False, False]
    assert [e3.inferred_scope(c, row) for c in (named, cohort, unresolved)] == [
        False, True, False]
    compare = _case("e", "So sánh quy chế 2014 và 2022.")
    assert e3.bookrag_multi_document(compare, _row("e", True, "HIERARCHICAL_RAG"))
    assert not e3.bookrag_multi_document(compare, _row("e", True, "HYBRID_RAG"))
    assert not e3.bookrag_multi_document(named, _row("a", True, "HIERARCHICAL_RAG"))


def test_baseline_rows_drop_revised_t151_row_and_keep_dev_only(tmp_path: Path,
                                                               monkeypatch: pytest.MonkeyPatch
                                                               ) -> None:
    old, new = tmp_path / "t151.jsonl", tmp_path / "t157.jsonl"
    old.write_text("\n".join(json.dumps(r) for r in (
        {**_row("pilot-057", False), "tag": "old"}, _row("dev-1", True), _row("held-1", True))),
        "utf-8")
    new.write_text(json.dumps({**_row("pilot-057", True), "tag": "new"}), "utf-8")
    (tmp_path / "split.json").write_text(json.dumps({"devCaseIds": ["pilot-057", "dev-1"]}),
                                         "utf-8")
    monkeypatch.setattr(e3, "BASE_ROWS", (old, new))
    monkeypatch.setattr(e3, "SPLIT", Path("split.json"))
    rows = e3.baseline_rows(tmp_path)
    assert sorted(rows) == ["dev-1", "pilot-057"] and rows["pilot-057"]["tag"] == "new"


def test_compare_arm_counts_wins_leakage_and_gate() -> None:
    cases = {i: _case(i, "So sánh quy chế 2014 và 2022.", "SYNTHESIS_COMPARISON", [2014])
             for i in ("t1", "t2", "t3", "d1")}
    cases["d1"]["caseType"] = "DIRECT"
    base = {"t1": _row("t1", False, case_type="SYNTHESIS_COMPARISON"),
            "t2": _row("t2", False, case_type="SYNTHESIS_COMPARISON", documents=(Q2022,)),
            "t3": _row("t3", True, case_type="SYNTHESIS_COMPARISON"),
            "d1": _row("d1", True)}
    arm = {"t1": _row("t1", True, case_type="SYNTHESIS_COMPARISON"),
           "t2": _row("t2", True, case_type="SYNTHESIS_COMPARISON")}
    result = e3.compare_arm(cases, base, arm, stress={}, gated=True)
    assert result["winsLosses"] == [2, 0]
    assert result["leakage"]["base"]["vlrAt5"] == 0.5 and result["leakage"]["arm"]["vlrAt5"] == 0
    gate = result["gate"]
    assert gate["targetCases"] == 3 and gate["targetWinsLosses"] == [2, 0]
    assert gate["checks"]["targetGain"] and gate["checks"]["leakageNotHigher"]
    assert gate["pass"]
    worse = e3.compare_arm(cases, base, {"t3": _row("t3", False, case_type="SYNTHESIS_COMPARISON")},
                           stress={}, gated=True)
    assert not worse["gate"]["pass"] and worse["winsLosses"] == [0, 1]
    assert "gate" not in e3.compare_arm(cases, base, arm, stress={}, gated=False)


def test_arm_caps_stay_inside_the_approved_envelope() -> None:
    assert sum(a.qwen_cap for a in e3.ARMS.values()) <= 2000
    assert sum(a.judge_cap for a in e3.ARMS.values()) <= 600
