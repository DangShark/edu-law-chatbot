"""F29 plan A: the counterfactual router test is deterministic and its gates are as declared."""

from __future__ import annotations

from typing import Any

from edu_law_eval.router_counterfactual import (
    G1_MIN_GAIN,
    G1_MIN_HIERARCHICAL,
    G2_MIN_FOUND,
    G3_MAX_HYBRID_SHIFT,
    counterfactual_cases,
    gates,
    heading_position,
    with_heading,
)
from edu_law_eval.router_reach import ReachCase
from edu_law_rag.workflow.router_evidence import ROUTER_MORE_ARTICLES, RouterHeading


def _case(case_id: str, route: str = "HYBRID_RAG", golds: int = 1) -> ReachCase:
    return ReachCase(case_id, "Hỏi?", tuple(f"node:d:a:article_{n}" for n in range(golds)),
                     route, "L1_LOOKUP")


def test_the_declared_gates_are_the_ones_the_user_approved() -> None:
    assert (G1_MIN_HIERARCHICAL, G1_MIN_GAIN, G2_MIN_FOUND, G3_MAX_HYBRID_SHIFT) == (
        0.70, 0.20, 0.60, 0.05)


def test_only_hybrid_one_gold_article_seen_cases_are_drawn_deterministically() -> None:
    cases = [_case("a"), _case("b", "HIERARCHICAL_RAG"), _case("c", golds=2), _case("d"),
             _case("e")]
    reach = {"a": {"hidden": False}, "b": {"hidden": False}, "c": {"hidden": False},
             "d": {"hidden": True}, "e": {"hidden": False}}
    picked = counterfactual_cases(cases, reach, size=5)
    assert [case.case_id for case in picked] == ["a", "e"]
    assert counterfactual_cases(cases, reach, size=1) == counterfactual_cases(cases, reach, size=1)


def _heading(index: int) -> RouterHeading:
    return RouterHeading(id=f"B{index}", document_id="d", location=f"Điều {index}",
                         heading=f"Điều {index}.", node_key=f"k{index}")


def test_the_gold_heading_is_inserted_renumbered_and_the_list_keeps_its_limit() -> None:
    more = tuple(_heading(n) for n in range(1, ROUTER_MORE_ARTICLES + 1))
    gold = RouterHeading(id="B0", document_id="d", location="Điều 99", heading="Gold",
                         node_key="gold")
    placed = with_heading(more, gold, 3)
    assert len(placed) == ROUTER_MORE_ARTICLES
    assert placed[3].node_key == "gold" and placed[3].id == "B4"
    assert [item.id for item in placed] == [f"B{n}" for n in range(1, ROUTER_MORE_ARTICLES + 1)]
    assert with_heading((), gold, 7)[0].id == "B1"
    assert heading_position("bench-001") == heading_position("bench-001")
    assert all(0 <= heading_position(f"c{n}") < ROUTER_MORE_ARTICLES for n in range(50))


def _row(arm_routes: dict[str, str], expected: str = "HYBRID_RAG",
         fallback: dict[str, Any] | None = None) -> dict[str, Any]:
    row: dict[str, Any] = {"expectedRoute": expected}
    for arm, route in arm_routes.items():
        row[arm] = {"route": route, "fallbackCause": (fallback or {}).get(arm)}
    return row


def test_gates_compute_as_declared() -> None:
    hier, hyb = "HIERARCHICAL_RAG", "HYBRID_RAG"
    cf = ([_row({"v10_1": hyb, "v10_2_heading": hier, "v10_2_absent": hier})] * 8
          + [_row({"v10_1": hier, "v10_2_heading": hier, "v10_2_absent": hyb})] * 2)
    g2 = [{"found": True}] * 2 + [{"found": False}]
    v23 = ([_row({"v10_1": hyb, "v10_2": hyb})] * 19
           + [_row({"v10_1": "GENERAL_LLM", "v10_2": "GENERAL_LLM"}, "GENERAL_LLM")])
    result = gates(cf, g2, v23)
    assert result["G1"]["v10_2_heading"]["pass"] and result["G1"]["v10_2_absent"]["pass"]
    assert result["G1"]["v10_2_absent"]["hierarchical"] == 0.8
    assert result["G2"] == {"found": 2, "of": 3, "pass": True}
    assert result["G3"]["pass"] and result["pass"]
    leaked = v23[:-1] + [_row({"v10_1": "GENERAL_LLM", "v10_2": hyb}, "GENERAL_LLM")]
    assert not gates(cf, g2, leaked)["G3"]["pass"]
    shifted = [_row({"v10_1": hyb, "v10_2": hier})] * 2 + v23[2:]
    assert not gates(cf, g2, shifted)["G3"]["pass"]  # 10 points
    small_gain = [_row({"v10_1": hier, "v10_2_heading": hier, "v10_2_absent": hier})] * 10
    assert not gates(small_gain, g2, v23)["G1"]["v10_2_heading"]["pass"]
