"""T164-R rank diagnosis: node stages, anchor misses and context reorders (0 LLM)."""

from __future__ import annotations

from edu_law_eval import t164_rank_diagnosis as rd

A1, A2, A3 = "node:d:r:article_1", "node:d:r:article_2", "node:d:r:article_3"


def unit(node: str, *covered: str, added: str | None = None, size: int = 100) -> dict:
    return {"node": node, "covered": list(covered), "bytes": size, "added": added}


def test_article_of_cuts_the_tree_id_at_the_article() -> None:
    assert rd.article_of(f"{A1}:clause_2:point_a") == A1
    assert rd.article_of("node:d:r:chapter_2") == "node:d:r:chapter_2"


def head(*nodes: str) -> list[dict]:
    return [unit(n) for n in nodes]


def test_each_gold_node_lands_in_one_stage() -> None:
    gold = {f"{A1}:clause_1", f"{A2}:clause_1", f"{A3}:clause_1", "node:x", "lost"}
    units = [*head(f"{A1}:clause_1", f"{A1}:clause_2", f"{A1}:clause_3", f"{A1}:clause_4",
                   f"{A1}:clause_5"),
             unit(f"{A2}:clause_1", added="GRAPH_V3:REFERS_TO:1"), unit(f"{A3}:clause_1")]
    case = {"units": units, "missed": {"lost": "LINK_MISS", "node:x": "CUT"}}
    assert rd.node_stages(case, gold) == {
        f"{A1}:clause_1": "TOP5", f"{A2}:clause_1": "LATE_WALKED",
        f"{A3}:clause_1": "LATE_SIBLINGS", "node:x": "CUT", "lost": "LINK_MISS"}
    wrong = {"units": [*head("a", "b", "c", "d", "e"), unit(f"{A3}:clause_1")]}
    assert rd.node_stages(wrong, {f"{A3}:clause_1"}) == {f"{A3}:clause_1": "LATE_WRONG_ANCHOR"}


def test_an_anchor_miss_tells_whether_the_gold_article_was_chosen() -> None:
    case = {"caseId": "c", "type": "R3", "units": [*head("a", "b", "c", "d", "e"),
                                                    unit(f"{A2}:clause_1")],
            "articles": [A2]}
    miss = rd.anchor_miss(case, {f"{A2}:clause_1"})
    assert miss is not None and miss["goldArticleChosen"] is True
    assert rd.anchor_miss({"units": head(f"{A2}:clause_1")}, {f"{A2}:clause_1"}) is None


def test_reorders_are_permutations_and_the_oracle_is_the_ceiling() -> None:
    gold = {f"{A2}:clause_1"}
    units = [*head(f"{A1}:clause_1", f"{A1}:clause_2", f"{A1}:clause_3"),
             unit(f"{A2}:clause_1", added="GRAPH_V3:REFERS_TO:1"), unit(f"{A1}:clause_4")]
    for name, reorder in rd.REORDERS.items():
        assert sorted(map(str, reorder(units, gold))) == sorted(map(str, units)), name
    assert rd.oracle(units, gold)[0]["node"] == f"{A2}:clause_1"
    assert [u["node"] for u in rd.round_robin(units, gold)][:2] == [f"{A1}:clause_1",
                                                                    f"{A2}:clause_1"]
    assert rd.walked_early(units, gold)[1]["node"] == f"{A2}:clause_1"
    assert [u["node"] for u in rd.capped(units, gold)][2] == f"{A2}:clause_1"


def test_diagnose_scores_every_reorder_with_the_adr_0117_cutoffs() -> None:
    gold = {f"{A2}:clause_1"}
    units = [*head(*(f"{A1}:clause_{i}" for i in range(1, 6))),
             unit(f"{A2}:clause_1", added="GRAPH_V3:REFERS_TO:1")]
    receipt = {"cases": [{"caseId": "c", "type": "R2", "side": "dev", "units": units},
                         {"caseId": "m", "replayMissing": True}]}
    result = rd.diagnose(receipt, {"c": gold})
    assert result["cases"] == 1 and result["nodeStages"] == {"LATE_WALKED": 1}
    assert result["reorders"]["AS_IS"]["ALL"]["top-5"]["recall"] == 0.0
    assert result["reorders"]["ORACLE"]["ALL"]["top-5"]["recall"] == 1.0
    assert result["reorders"]["AS_IS"]["ALL"]["36KB"] == result["reorders"]["ORACLE"]["ALL"]["36KB"]


def test_gold_units_at_the_top_are_credited_to_the_component_that_brought_them() -> None:
    gold = {"g1", "g2", "g3", "g4"}
    units = [{**unit("g1"), "origin": "ENTITY_SELECT"},
             {**unit("g2"), "origin": "SECTION_SELECT"},
             unit("g3", added="GRAPH_V3:CORRESPONDS_TO:1"),
             {**unit("x"), "origin": "ENTITY_SELECT"},
             unit("g4"), unit("g9", added="SECTION_EXPAND")]
    assert rd.gold_components(units, gold) == {"LINK": 1, "TREE": 1, "GRAPH": 1, "OTHER": 1}
    assert rd.component(units[5]) == "TREE"
