import json

from edu_law_eval.t142_baselines import GRAPH_GRID, select_graph


def _key(k: int, d: float) -> str:
    return json.dumps({"retrieval_mode": "LOCAL_SEARCH_V2", "local_top_entities": k,
                       "local_hop_decay": d}, sort_keys=True)


def test_graph_grid_stays_inside_local_search_and_is_small() -> None:
    assert len(GRAPH_GRID) == 12
    assert {o["retrieval_mode"] for o in GRAPH_GRID} == {"LOCAL_SEARCH_V2"}


def test_selection_prefers_objective_then_fewer_entities_then_smaller_decay() -> None:
    summaries = {_key(40, 0.5): {"objective": 0.8}, _key(20, 0.5): {"objective": 0.8},
                 _key(20, 0.25): {"objective": 0.8}, _key(80, 0.0): {"objective": 0.7}}
    assert json.loads(select_graph(summaries)) == {
        "retrieval_mode": "LOCAL_SEARCH_V2", "local_top_entities": 20, "local_hop_decay": 0.25}
