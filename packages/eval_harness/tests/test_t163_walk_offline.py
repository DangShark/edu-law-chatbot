"""T163C5 offline walk diagnostic: gold coverage scoring (no runtime, no LLM)."""

from __future__ import annotations

from edu_law_eval.t163_walk_offline import ORACLE_PLAN, score_case, summarize
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod


def ev(node: str, covered: tuple[str, ...] = ()) -> Evidence:
    return Evidence(node_id=node, covered_node_ids=covered or (node,), document_id="d",
                    text="ab", hierarchy_path=("d",), page_start=1, page_end=1,
                    retrieval_methods=(RetrievalMethod.DENSE,), score=1.0)


ROW = {
    "evidence": [{"evidenceId": "ev-1", "nodeId": "a"}, {"evidenceId": "ev-2", "nodeId": "b:1"},
                 {"evidenceId": "ev-3", "nodeId": "c"}],
    "reasoning": {"path": [{"from": "ev-1", "to": "ev-2", "relation": "LEADS_TO"},
                           {"from": "ev-2", "to": "ev-3", "relation": "SAME_PARENT"},
                           {"from": "ev-1", "to": "ev-3", "relation": "REQUIRES"}]},
}


def test_gold_nodes_count_through_covered_nodes_and_same_parent_steps_are_skipped() -> None:
    scored = score_case(ROW, (ev("a"), ev("b", ("b", "b:1")), ev("x")), {"x": "GRAPH_V3:x:1"})
    assert scored["goldFound"] == 2 and scored["goldNodes"] == 3 and not scored["allFound"]
    assert scored["steps"] == 2 and scored["stepsJoined"] == 1
    assert scored["added"] == 1 and scored["addedGold"] == 0 and scored["bytes"] == 6


def test_added_gold_units_and_summary_ratios() -> None:
    full = score_case(ROW, (ev("a"), ev("b:1"), ev("c")), {"c": "GRAPH_V3:REQUIRES:1"})
    assert full["allFound"] and full["addedGold"] == 1
    summary = summarize([full, score_case(ROW, (ev("a"),), {})])
    assert summary["goldRecall"] == round(4 / 6, 4)
    assert summary["allFoundRate"] == 0.5 and summary["stepRecall"] == 0.5


def test_every_routed_reasoning_type_has_an_oracle_plan() -> None:
    assert set(ORACLE_PLAN) == {"L1_LOOKUP", "L2_LIGHT_REASONING", "R1_CROSS_DOCUMENT",
                                "R2_REFERENCE_EXCEPTION", "R3_MULTI_HOP_CHAIN",
                                "R4_CALCULATION", "R5_STRUCTURE_AGGREGATE"}
