"""F21.7: the protocol of the 90% attempt: one cap, one prompt per step, a once-only held-out."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from edu_law_eval import t164_route_90 as ninety

HIER, HYB = ninety.HIERARCHICAL, ninety.HYBRID


def first_tier(gold: str) -> dict[str, Any]:
    return {"expectedRoute": gold}


V2 = {"a": first_tier(HIER), "b": first_tier(HYB), "c": first_tier(HIER), "d": first_tier(HYB)}
SIGNALS = {"v7": {"a": False, "b": True, "c": True, "d": False},
           "calculation": {"a": False, "b": False, "c": False, "d": False},
           "newNumber": {"a": False, "b": False, "c": False, "d": False}}
LOOKUP = {"relation": "INDEPENDENT", "reasoningType": "L1_LOOKUP"}
CHAIN = {"relation": "DEPENDENT", "reasoningType": "R3_MULTI_HOP_CHAIN"}


def test_the_declared_limits() -> None:
    assert (ninety.QWEN_CAP, ninety.TARGET) == (401, 221)
    assert ninety.ARMS == ("adjudication-fast", "adjudication-deep")


def test_evaluate_separates_the_sides_and_lists_both_error_kinds() -> None:
    view = ninety.evaluate({"a": False, "b": True, "c": True, "d": False}, V2, {"a", "b"})
    assert view["all"]["correct"] == 2
    assert view["dev"] == {"correct": 0, "cases": 2, "rate": 0.0}
    assert view["heldout"]["correct"] == 2
    assert (view["wrongMoves"], view["missed"]) == (["b"], ["a"])


def test_the_new_number_rule_only_adds_to_v7() -> None:
    signals = {**SIGNALS, "newNumber": {"a": True, "b": False, "c": False, "d": False}}
    assert ninety.step1(signals) == {"a": True, "b": True, "c": True, "d": False}


def test_an_unanswered_dependency_question_stays_on_the_earlier_decision() -> None:
    decided = ninety.with_dependency(SIGNALS, {"a": {"relation": None}, "d": CHAIN})
    assert decided == {"a": False, "b": True, "c": True, "d": True}


def test_the_two_way_check_can_undo_v7_unless_v7_is_kept() -> None:
    decisions = {"a": CHAIN, "b": LOOKUP, "c": LOOKUP, "d": LOOKUP}
    alone = ninety.adjudicated(SIGNALS, decisions, with_v7=False)
    assert alone == {"a": True, "b": False, "c": False, "d": False}
    kept = ninety.adjudicated(SIGNALS, decisions, with_v7=True)
    assert kept == {"a": True, "b": True, "c": True, "d": False}


def test_code_signals_still_fire_and_a_failed_case_keeps_v7() -> None:
    signals = {**SIGNALS, "calculation": {"a": False, "b": False, "c": False, "d": True}}
    failed = {"relation": None, "reasoningType": None}
    decided = ninety.adjudicated(signals, {"b": failed, "a": failed, "d": LOOKUP}, with_v7=False)
    assert decided == {"b": True, "a": False, "d": True}


def test_choose_prefers_accuracy_then_fewer_wrong_moves_then_the_cheaper_arm() -> None:
    dev = {"a", "b", "c", "d"}
    good = {"a": CHAIN, "b": LOOKUP, "c": CHAIN, "d": LOOKUP}
    worse = {"a": LOOKUP, "b": LOOKUP, "c": LOOKUP, "d": LOOKUP}
    picked = ninety.choose(SIGNALS, {"adjudication-fast": worse, "adjudication-deep": good},
                           V2, dev)
    assert picked["chosen"]["arm"] == "adjudication-deep"
    assert picked["chosen"]["withV7"] is False
    assert picked["chosen"]["correct"] == 4
    assert len(picked["candidates"]) == 4
    tied = ninety.choose(SIGNALS, {"adjudication-fast": good, "adjudication-deep": good}, V2, dev)
    assert tied["chosen"]["arm"] == "adjudication-fast"


def test_held_out_runs_only_on_the_chosen_arm(tmp_path: Path) -> None:
    ninety.check_heldout(tmp_path, "adjudication-fast", "adjudication-deep", "dev")
    ninety.check_heldout(tmp_path, "adjudication-deep", "adjudication-deep", "heldout")
    with pytest.raises(SystemExit, match="chosen on dev"):
        ninety.check_heldout(tmp_path, "adjudication-fast", "adjudication-deep", "heldout")


def test_the_cap_counts_every_step(tmp_path: Path) -> None:
    for name, starts in (("dependency-deep", 2), ("adjudication-fast", 3)):
        journal = tmp_path / name / "budget-0" / "attempts.jsonl"
        journal.parent.mkdir(parents=True)
        journal.write_text("\n".join(['{"event": "START"}'] * starts + ['{"event": "FINISH"}']),
                           "utf-8")
    assert ninety.spent(tmp_path) == 5


def test_a_changed_prompt_cannot_resume(tmp_path: Path) -> None:
    ninety._check_freeze(tmp_path / "arm", "abc")
    ninety._check_freeze(tmp_path / "arm", "abc")
    with pytest.raises(SystemExit, match="one prompt"):
        ninety._check_freeze(tmp_path / "arm", "def")
    assert json.loads((tmp_path / "arm" / "freeze.json").read_text("utf-8"))["target"] == 221
