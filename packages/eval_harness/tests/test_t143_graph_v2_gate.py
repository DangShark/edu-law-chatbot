from __future__ import annotations

from typing import Any

from edu_law_eval.t143_graph_v2_gate import COMPARISON, gate, routes_to_hierarchy


def test_route_proxy_uses_question_features_only() -> None:
    assert routes_to_hierarchy("Điều kiện tốt nghiệp thay đổi thế nào giữa 2010, 2014 và 2022?")
    assert routes_to_hierarchy("So sánh cách tính điểm theo quy chế 2014 và 2022.")
    assert not routes_to_hierarchy("Theo quy chế 2022, học kỳ phụ kéo dài bao lâu?")
    assert not routes_to_hierarchy("Em bị cảnh báo học vụ khi nào?")


def metrics(r: float, m: float, f: float) -> dict[str, float]:
    return {"recallAt5": r, "mrrAt5": m, "finalContextRecall": f}


def summary(v2_all: float, sim_cmp: float) -> dict[str, Any]:
    block = {"BOOKRAG_T128": metrics(.9, .8, 1), "BOOKRAG_V2": metrics(v2_all, .8, 1),
             "HYBRID_T141": metrics(.94, .93, 1), "ADAPTIVE_SIM_V2": metrics(.95, .93, 1)}
    compared = {**block, "BOOKRAG_V2": metrics(.85, .8, 1),
                "BOOKRAG_T128": metrics(.80, .8, 1), "ADAPTIVE_SIM_V2": metrics(sim_cmp, .85, 1),
                "HYBRID_T141": metrics(.85, .85, 1)}
    return {"ALL": block, COMPARISON: compared}


def test_gate_passes_only_without_loss_and_with_comparison_gain() -> None:
    assert gate(summary(0.91, 0.90))["decision"] == "PASS"
    failed = gate(summary(0.89, 0.90))
    assert failed["decision"] == "FAIL" and not failed["G2"]["noLossAll"]
    no_gain = gate(summary(0.91, 0.85))
    assert no_gain["decision"] == "FAIL" and not no_gain["G3"]["comparisonGain"]
