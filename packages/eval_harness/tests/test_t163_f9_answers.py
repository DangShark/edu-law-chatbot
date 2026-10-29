"""T163F F9 answer harness: freeze, context metrics and paired report (no runtime, 0 LLM)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from edu_law_eval import t163_f9_answers as f9
from edu_law_eval.t163_native_offline import gold_hierarchical

ROOT = Path(__file__).resolve().parents[3]


def row(case: dict, *, found: bool, strict: float) -> dict:
    node = case["evidence"][0]["nodeId"] if found else "node:other"
    score = {"citationScore": strict, "reasoningScore": strict, "conclusionScore": strict,
             "verdict": "PASS" if strict else "FAIL"}
    return {"caseId": case["caseId"], "expectedBehavior": "GROUNDED_ANSWER",
            "behaviorMatched": True, "judgeScore": score, "qwenCalls": 3,
            "finalContext": [{"nodeId": node, "coveredNodeIds": [], "text": "x" * 10}]}


def test_both_arms_are_forced_and_hier_replays_hybrid_routing() -> None:
    assert f9.ARMS["HYBRID_F"][0].value == "HYBRID_RAG"
    assert f9.ARMS["HIER_F"][0].value == "HIERARCHICAL_RAG"
    assert f9.ARMS["HIER_F"][2] == ("HYBRID_F",)
    assert f9.NATIVE_V14["ADAPTIVE_GRAPH_NATIVE_PACK"] == "ANCHORED_V1"
    assert f9.NATIVE_V14["ADAPTIVE_PLAN_SOLVE_GATE"] == "OFF"


def test_freeze_is_written_once_and_blocks_drift(tmp_path: Path) -> None:
    f9.check_freeze(ROOT, tmp_path)
    f9.check_freeze(ROOT, tmp_path)  # same inputs: a resume passes
    frozen = json.loads((tmp_path / "freeze.json").read_text("utf-8"))
    frozen["hashes"][f9.FROZEN[0]] = "0" * 64
    (tmp_path / "freeze.json").write_text(json.dumps(frozen), "utf-8")
    with pytest.raises(SystemExit, match="changed"):
        f9.check_freeze(ROOT, tmp_path)


def test_report_pairs_the_arms_on_common_cases(tmp_path: Path,
                                               monkeypatch: pytest.MonkeyPatch) -> None:
    cases = gold_hierarchical(ROOT, "all", dataset=f9.DATASET, split_path=f9.SPLIT)[:2]
    monkeypatch.setattr(f9, "_strict", lambda r: r["judgeScore"]["conclusionScore"])
    for name, rows in (("HYBRID_F", [row(cases[0], found=True, strict=1.0),
                                     row(cases[1], found=False, strict=0.0)]),
                       ("HIER_F", [row(cases[0], found=True, strict=1.0),
                                   row(cases[1], found=True, strict=1.0)])):
        (tmp_path / name).mkdir()
        (tmp_path / name / "rows.jsonl").write_text(
            "".join(json.dumps(r) + "\n" for r in rows), "utf-8")
    summary = f9.report(ROOT, tmp_path)
    assert summary["cases"] == 2
    assert summary["paired"]["ALL"] == {"hierWins": 1, "hybridWins": 0, "ties": 1}
    assert summary["arms"]["HIER_F"]["ALL"]["context"]["bytes"] == 10
    assert summary["arms"]["HYBRID_F"]["ALL"]["context"]["recall"] < 1.0


def test_v2_1_rescore_reuses_unchanged_cases_and_rejudges_corrected_gold() -> None:
    base = {"question": "Q", "referenceAnswer": "A", "requiredClaims": [], "evidence": []}
    old = {"same": {**base, "caseId": "same"}, "gold": {**base, "caseId": "gold"},
           "asked": {**base, "caseId": "asked"}}
    new = [{**base, "caseId": "same", "reasoning": {"type": "R3_MULTI_HOP_CHAIN"}},
           {**base, "caseId": "gold", "referenceAnswer": "A sửa"},
           {**base, "caseId": "asked", "question": "Q sửa"}, {**base, "caseId": "fresh"}]
    assert f9.rescore_plan(old, new) == {"same": "REUSE", "gold": "REJUDGE",
                                        "asked": "REGENERATE", "fresh": "REGENERATE"}


def test_deep_reuse_reads_the_answer_mode_from_the_trace() -> None:
    deep = {"workflowResponse": {"trace": {"evidenceSelection": {"reasoningMode": "DEEP"}}}}
    fast = {"workflowResponse": {"trace": {"evidenceSelection": {"reasoningMode": "FAST"}}}}
    assert f9.answered_deep(deep) and not f9.answered_deep(fast)
    assert not f9.answered_deep({"workflowResponse": None})
