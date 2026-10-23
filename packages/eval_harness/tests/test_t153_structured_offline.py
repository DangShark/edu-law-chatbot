from __future__ import annotations

from typing import Any

from edu_law_eval import t153_structured_offline as t153


def metrics(base: dict[str, float], cand: dict[str, float]) -> dict[str, Any]:
    def group(recall: float) -> dict[str, float]:
        return {"recallAt5": recall, "finalContextRecall": 1.0}

    return {t153.BASE: {g: group(r) for g, r in base.items()},
            t153.STRUCTURED: {g: group(r) for g, r in cand.items()}}


def test_g1_requires_gain_structure_recall_and_no_group_loss() -> None:
    ok = t153.gate_g1(metrics({"ALL": 0.70, "STRUCTURE": 0.33, "CHANGE": 0.8},
                              {"ALL": 0.85, "STRUCTURE": 1.0, "CHANGE": 0.8}))
    assert ok["pass"] is True
    lower = t153.gate_g1(metrics({"ALL": 0.70, "STRUCTURE": 0.33, "CHANGE": 0.8},
                                 {"ALL": 0.85, "STRUCTURE": 1.0, "CHANGE": 0.7}))
    assert lower["checks"]["noGroupLower"] is False and lower["pass"] is False
    small = t153.gate_g1(metrics({"ALL": 0.70, "STRUCTURE": 0.33},
                                 {"ALL": 0.75, "STRUCTURE": 0.67}))
    assert small["checks"]["gain"] is False


def test_g2_uses_the_adr_0101_tolerances() -> None:
    base = {"recallAt5": 0.95, "mrrAt5": 0.93, "finalContextRecall": 0.995}
    assert t153.gate_g2(base, {"recallAt5": 0.946, "mrrAt5": 0.93,
                               "finalContextRecall": 0.990})["pass"] is True
    assert t153.gate_g2(base, {"recallAt5": 0.93, "mrrAt5": 0.93,
                               "finalContextRecall": 0.995})["checks"]["recallAt5"] is False


def test_pilot_parity_counts_replay_mismatches() -> None:
    live = [{"caseId": "a", "method": "BOOKRAG", "evidenceIds": ["x"]},
            {"caseId": "b", "method": "BOOKRAG", "evidenceIds": ["y"]}]
    rows = [{"caseId": "a", "method": t153.BASE, "evidenceIds": ["x"]},
            {"caseId": "b", "method": t153.BASE, "evidenceIds": ["z"]},
            {"caseId": "b", "method": t153.STRUCTURED, "evidenceIds": ["q"]}]
    assert t153.pilot_parity(rows, live) == 1
