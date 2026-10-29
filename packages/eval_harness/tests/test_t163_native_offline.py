"""T163F native retrieval harness: scoring, summaries and failure stages (no runtime)."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest
from edu_law_eval import t163_native_offline as native


def test_score_and_summary_count_gold_nodes_and_complete_cases() -> None:
    rows = [{"native": native.score({"a", "b"}, {"a", "b", "x"})},
            {"native": native.score({"c", "d"}, {"c"})}, {"replayMissing": True}]
    assert rows[0]["native"] == {"goldFound": 2, "gold": 2, "allFound": True}
    assert native.summarize(rows, "native") == {"cases": 2, "recall": 0.75, "allFound": 0.5}


def test_a_missed_node_is_put_in_its_first_failing_stage() -> None:
    index = SimpleNamespace(ancestor=lambda node, kind: node.split(".")[0])
    concepts = {"A1": {"c1"}, "A2": {"c2"}}
    family_of = {"A1.k1": "A1.k1", "A1.k2": "A1.k2", "A2.k1": "A2.k1"}

    def stage(node: str, linked: set[str], ranked: set[str],
              sections: frozenset[str] = frozenset()) -> str:
        return native.stage(node, {"A1.k1"}, linked, set(sections), ranked, concepts, index,
                            family_of)

    assert stage("A1.k1", set(), set()) == "FOUND"
    assert stage("A2.k1", {"c1"}, set()) == "LINK_MISS"
    # A selected section reaches the node, so the miss is in the pool, not the link.
    assert stage("A2.k1", {"c1"}, set(), frozenset({"A2.k1"})) == "NOT_IN_POOL"
    assert stage("A1.k2", {"c1"}, set()) == "NOT_IN_POOL"
    assert stage("A1.k2", {"c1"}, {"A1.k2"}) == "CUT"


def test_the_gate_is_the_approved_one() -> None:
    assert native.GATE == {"recall": 0.95, "allFound": 0.90}
    assert native.ENVIRONMENT["ADAPTIVE_BOOKRAG_PROFILE"] == "GRAPH_NATIVE_V1"


def test_sides_select_gold_hierarchical_cases_of_each_split() -> None:
    root = Path(__file__).resolve().parents[3]
    dev, held = (native.gold_hierarchical(root, s) for s in ("dev", "heldout"))
    every = native.gold_hierarchical(root, "all")
    assert {c["caseId"] for c in every} == {c["caseId"] for c in dev} | {c["caseId"] for c in held}
    assert not {c["caseId"] for c in dev} & {c["caseId"] for c in held}
    assert all(c["reasoning"]["expectedRoute"] == "HIERARCHICAL_RAG" and c["evidence"]
               for c in every)
    with pytest.raises(ValueError, match="side"):
        native.run(root, root / "tmp" / "never.json", side="test")


def test_budget_quality_scores_the_prefix_that_fits_each_budget() -> None:
    units = [({"a"}, 5), ({"x"}, 5), ({"b", "b:1"}, 10)]
    quality = native.budget_quality({"a", "b"}, units, budgets=(20, 10))
    assert quality["20"] == pytest.approx({"P": 2 / 3, "R": 1.0, "F1": 0.8, "allFound": 1.0})
    assert quality["10"] == {"P": 0.5, "R": 0.5, "F1": 0.5, "allFound": 0.0}
    rows = [{"quality": quality}, {"quality": native.budget_quality({"a"}, units, (20, 10))},
            {"replayMissing": True}]
    assert native.mean_quality(rows)["10"]["R"] == 0.75


def test_only_profile_flags_may_be_tuned(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="may be tuned"):
        native.run(Path("."), tmp_path / "r.json", tuning={"ADAPTIVE_ROUTER_PROFILE": "V1"})


def test_a_curated_data_candidate_may_replace_the_rule_graph_and_graph_v3_releases() -> None:
    assert {"ADAPTIVE_RULE_GRAPH_BUNDLE", "ADAPTIVE_GRAPH_V3_RELEASE"} <= native.TUNABLE
    assert "ADAPTIVE_BOOKRAG_PROFILE" not in native.TUNABLE


def test_the_gold_hybrid_population_measures_the_cost_of_a_misroute() -> None:
    from pathlib import Path

    from edu_law_eval.t163_native_offline import gold_hierarchical

    root = Path(__file__).resolve().parents[3]
    hybrid = gold_hierarchical(root, "all", population="HYBRID_RAG")
    assert len(hybrid) == 108
    assert {c["reasoning"]["type"] for c in hybrid} == {"L1_LOOKUP", "L2_LIGHT_REASONING"}


def test_adr_0117_report_groups_cover_all_side_type_and_type_within_side() -> None:
    row = {"side": "dev", "type": "R3_MULTI_HOP_CHAIN"}
    assert native.report_groups(row) == ("ALL", "dev", "R3_MULTI_HOP_CHAIN",
                                         "dev/R3_MULTI_HOP_CHAIN")


def test_a_stored_router_row_is_used_only_while_its_question_is_unchanged() -> None:
    row = {"question": "Câu cũ?", "workflowResponse": {}}
    assert native.stored_router_row(row, "Câu cũ?") is row
    assert native.stored_router_row(row, "Câu đã sửa ở v2.3?") is None  # live router instead
    assert native.stored_router_row(None, "Câu cũ?") is None
