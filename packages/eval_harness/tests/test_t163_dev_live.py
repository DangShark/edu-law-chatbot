"""T163D harness: arm selection, budget split, Adaptive/Oracle composition (no network)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from edu_law_eval import t163_dev_live as live
from edu_law_eval.contracts import Behavior
from edu_law_eval.development_quality_check import _EXPECTED_RESPONSE_TYPE, _expected_behavior


def case(case_id: str, kind: str, route: str | None) -> dict[str, Any]:
    return {"caseId": case_id, "reasoning": {"type": kind, "expectedRoute": route}}


def row(case_id: str, method: str, router: str | None, strict: int,
        context: bool = True) -> dict[str, Any]:
    score = {k: strict for k in ("citationScore", "reasoningScore", "conclusionScore")}
    return {"caseId": case_id, "method": method, "expectedBehavior": "GROUNDED_ANSWER",
            "behaviorMatched": True, "actualResponseType": "ANSWER", "judgeScore": score,
            "finalContext": [{"nodeId": "n"}] if context else [], "qwenCalls": 5,
            "workflowResponse": {"trace": {"routeDecision": {"reasoningType": router}}}}


def write(output: Path, arm: str, rows: list[dict[str, Any]]) -> None:
    (output / arm).mkdir(parents=True, exist_ok=True)
    (output / arm / "shard-0-of-1.jsonl").write_text(
        "".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")


CASES = [case("c1", "L1_LOOKUP", "HYBRID_RAG"), case("c2", "R4_CALCULATION", "HIERARCHICAL_RAG"),
         case("c3", "R3_MULTI_HOP_CHAIN", "HIERARCHICAL_RAG"),
         case("c4", "CLARIFICATION", None)]


def fixture(tmp_path: Path) -> Path:
    write(tmp_path, "HYBRID_A", [
        row("c1", "HYBRID_A", "L1_LOOKUP", 1), row("c2", "HYBRID_A", "R4_CALCULATION", 0),
        row("c3", "HYBRID_A", "L2_LIGHT_REASONING", 0, context=False),
        row("c4", "HYBRID_A", None, 1)])
    write(tmp_path, "HIER_A", [row(c, "HIER_A", None, 0) for c in ("c1", "c2", "c3", "c4")])
    write(tmp_path, "HIER_A2", [row(c, "HIER_A2", None, s) for c, s in
                                (("c1", 0), ("c2", 1), ("c3", 1), ("c4", 0))])
    write(tmp_path, "HIER_B", [row("c2", "HIER_B", "R4_CALCULATION", 0)])
    # Regression (T163D dev): the judge ledger beside a sink is not a row file.
    ledger = tmp_path / "HYBRID_A" / "shard-0-of-1.judge.jsonl"
    ledger.write_text(json.dumps({"call": 1}) + "\n", encoding="utf-8")
    return tmp_path


def test_adaptive_follows_the_router_and_oracle_follows_the_gold_route(tmp_path: Path) -> None:
    arms = live.compose(fixture(tmp_path), CASES)
    adaptive = {k: v["method"] for k, v in arms["ADAPTIVE_A"].items()}
    # c3: the router chose Hybrid but the Hybrid run kept no evidence -> escalation row.
    assert adaptive == {"c1": "HYBRID_A", "c2": "HIER_A2", "c3": "HIER_A2", "c4": "HYBRID_A"}
    oracle = {k: v["method"] for k, v in arms["ORACLE_ROUTER_A"].items()}
    assert oracle == {"c1": "HYBRID_A", "c2": "HIER_A2", "c3": "HIER_A2", "c4": "HYBRID_A"}
    # Policy B reuses the A row wherever the gate changed nothing.
    assert arms["HIERARCHICAL_ONLY_B"]["c2"]["method"] == "HIER_B"
    assert arms["HIERARCHICAL_ONLY_B"]["c3"]["method"] == "HIER_A2"
    # The pre-fix Hierarchical run is reported, never used by a policy.
    assert {r["method"] for r in arms["HIERARCHICAL_ONLY_PRE_FIX"].values()} == {"HIER_A"}
    assert arms["HYBRID_ONLY_B"]["c2"]["method"] == "HYBRID_A"


def test_gated_arms_run_router_typed_r_cases_after_their_sources(tmp_path: Path) -> None:
    output = fixture(tmp_path)
    assert [c["caseId"] for c in live.arm_cases(output, "HYBRID_B", CASES)] == ["c2"]
    assert len(live.arm_cases(output, "HIER_A", CASES)) == 4
    (output / "HIER_A2" / "shard-0-of-1.jsonl").unlink()
    with pytest.raises(ValueError, match="replays HIER_A2"):
        live.arm_cases(output, "HIER_B", CASES)
    with pytest.raises(ValueError, match="replays HYBRID_A"):
        live.arm_cases(tmp_path / "empty", "HIER_A", CASES)


def test_caps_split_exactly_and_stay_inside_the_approved_envelope() -> None:
    for arm in live.ARMS.values():
        for total in arm.caps:
            assert sum(live._shard_cap(total, (i, 3)) for i in range(3)) == total
    planned = [live.SPENT.get(name, arm.caps) for name, arm in live.ARMS.items()]
    planned.append(live.SPENT["VOID_HIER_A2"])
    assert all(live.SPENT[name][i] <= live.ARMS[name].caps[i] for name in live.SPENT
               if name in live.ARMS for i in (0, 1))
    assert sum(q for q, _ in planned) <= live.SIDE_CAPS["dev"][0]
    assert sum(j for _, j in planned) <= live.SIDE_CAPS["dev"][1]
    assert {name for name, arm in live.ARMS.items() if arm.freeze != "freeze.json"} == {
        "HIER_A2", "HIER_B"}
    assert sum(q for q, _ in live.SIDE_CAPS.values()) == 6000
    assert sum(j for _, j in live.SIDE_CAPS.values()) == 1500


def test_arms_differ_only_in_branch_and_plan_solve_gate() -> None:
    base = live.ARMS["HYBRID_A"].environment
    for arm in live.ARMS.values():
        changed = {k for k in {*base, *arm.environment} if base.get(k) != arm.environment.get(k)}
        assert changed <= {"ADAPTIVE_PLAN_SOLVE_GATE"}
    assert base["ADAPTIVE_ROUTER_PROFILE"] == "V7"


def test_out_of_scope_expects_the_general_answer() -> None:
    assert _expected_behavior({"caseType": "OUT_OF_SCOPE"}) is Behavior.GENERAL_ANSWER
    assert _EXPECTED_RESPONSE_TYPE[Behavior.GENERAL_ANSWER] == "GENERAL_ANSWER"


def test_report_scores_by_reasoning_type(tmp_path: Path, monkeypatch: Any) -> None:
    output = fixture(tmp_path)
    monkeypatch.setattr(live, "side_cases", lambda root, side: CASES)
    summary = live.report(tmp_path, output, "dev")
    assert summary["arms"]["ADAPTIVE_A"]["ALL"]["strict"] == 1.0
    assert summary["arms"]["HIERARCHICAL_ONLY_A"]["ALL"]["strict"] == 0.5
    assert summary["arms"]["HYBRID_ONLY_A"]["R4_CALCULATION"]["strict"] == 0.0
    assert summary["router"]["routeAccuracy"] == round(2 / 3, 4)
    assert summary["router"]["confusion"]["CLARIFICATION->FALLBACK"] == 1


def test_replay_identity_keeps_schema_key_order() -> None:
    # Regression (T163D): with sorted keys the fixed planner schema replayed pre-fix plans.
    from edu_law_eval.t153_g3_offline import request_key

    messages = [{"role": "system", "content": "s"}, {"role": "user", "content": "q"}]
    before = {"properties": {"category": {}, "subqueries": {}, "intent": {}}}
    after = {"properties": {"category": {}, "intent": {}, "subqueries": {}}}
    assert request_key(messages, before) == request_key(messages, after)  # legacy identity
    assert request_key(messages, before, ordered=True) != request_key(messages, after,
                                                                      ordered=True)
    assert request_key(messages, after, ordered=True) == request_key(messages, after,
                                                                     ordered=True)
