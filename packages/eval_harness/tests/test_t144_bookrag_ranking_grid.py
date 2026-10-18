from __future__ import annotations

from typing import Any

from edu_law_eval.t143_graph_v2_gate import COMPARISON
from edu_law_eval.t144_bookrag_ranking_grid import grid, name, select


def m(r: float, mrr: float, f: float) -> dict[str, float]:
    return {"recallAt5": r, "mrrAt5": mrr, "finalContextRecall": f}


def block(all_: dict[str, float], compared: dict[str, float]) -> dict[str, Any]:
    return {"ALL": all_, COMPARISON: compared}


def test_grid_is_fixed_and_named_by_its_weights() -> None:
    settings = grid()
    assert len(settings) == 24
    assert name(settings[0]) == "PRIOR_b0_s1_l0"
    assert len({name(s) for s in settings}) == 24


def test_select_requires_no_loss_then_maximizes_comparison_and_prefers_simple() -> None:
    summaries = {
        "BOOKRAG_LEGACY": block(m(.92, .83, .99), m(.79, .78, .98)),
        "HYBRID_T141": block(m(.93, .93, .99), m(.82, .84, .99)),
        "PRIOR_b0_s1_l0": block(m(.93, .88, .99), m(.85, .80, .99)),
        "SIM_PRIOR_b0_s1_l0": block(m(.94, .93, .99), m(.85, .80, .99)),
        "PRIOR_b0.25_s1_l0": block(m(.93, .88, .99), m(.85, .80, .99)),
        "SIM_PRIOR_b0.25_s1_l0": block(m(.94, .93, .99), m(.85, .80, .99)),
        "PRIOR_b0_s0_l1": block(m(.95, .94, .98), m(.90, .88, .97)),  # FCR loss: infeasible
        "SIM_PRIOR_b0_s0_l1": block(m(.95, .94, .98), m(.90, .88, .97)),
    }
    assert select(summaries) == "PRIOR_b0_s1_l0"  # tie on objective → no graph weight
    summaries["PRIOR_b0_s0.5_l1"] = block(m(.93, .9, .99), m(.88, .86, .99))
    summaries["SIM_PRIOR_b0_s0.5_l1"] = block(m(.94, .93, .99), m(.88, .86, .99))
    assert select(summaries) == "PRIOR_b0_s0.5_l1"


def test_pool_grid_and_fcr_tolerance_follow_the_user_decision() -> None:
    from edu_law_eval.t144_bookrag_ranking_grid import D2_FCR_TOLERANCE, _no_graph, pool_grid

    assert [name(s) for s in pool_grid()][:2] == ["PRIOR_b0_s0.25_l0_pool",
                                                  "PRIOR_b0_s0.25_l0.5_pool"]
    assert len(pool_grid()) == 8 and D2_FCR_TOLERANCE == 0.006
    assert _no_graph("PRIOR_b0.25_s0_l0.5_pool") == "PRIOR_b0_s0_l0"
    summaries = {
        "BOOKRAG_LEGACY": block(m(.92, .83, .997), m(.79, .78, .98)),
        "HYBRID_T141": block(m(.937, .935, .999), m(.82, .84, .99)),
        "PRIOR_b0_s0_l0": block(m(.95, .94, .993), m(.88, .85, .97)),
        "SIM_PRIOR_b0_s0_l0": block(m(.95, .94, .993), m(.88, .85, .97)),
    }
    assert select(summaries) is None  # the original gate rejects any FCR loss
    assert select(summaries, D2_FCR_TOLERANCE) == "PRIOR_b0_s0_l0"
    summaries["SIM_PRIOR_b0_s0_l0"]["ALL"]["finalContextRecall"] = .992  # 0.007 below Hybrid
    assert select(summaries, D2_FCR_TOLERANCE) is None
