"""ADR-0117 scorer: node-or-covering-ancestor matching, cutoffs and macro averaging."""

from __future__ import annotations

import pytest
from edu_law_eval import retrieval_recall as rr


def unit(*covered: str, size: int = 100) -> rr.ContextUnit:
    return rr.ContextUnit(frozenset(covered), size)


def test_the_cutoffs_are_the_ones_the_user_chose() -> None:
    assert [c.name for c in rr.CUTOFFS] == ["top-5", "top-10", "6KB", "12KB", "36KB"]
    assert rr.CUTOFFS[-1].units is None and rr.CUTOFFS[-1].max_bytes is None


def test_an_ancestor_counts_only_through_the_nodes_its_text_holds() -> None:
    clause = rr.context_unit("A1.k1", ["A1.k1.a", "A1.k1.b"], "x")
    heading = rr.context_unit("A1", [], "Điều 1")  # compacted Article: covers only itself
    scores = rr.case_recall({"A1.k1.a", "A1.k2"}, [clause, heading])
    assert scores["36KB"] == {"recall": 0.5, "allFound": False}
    # A child alone never stands for its parent.
    assert rr.case_recall({"A1.k1"}, [unit("A1.k1.a")])["36KB"]["recall"] == 0.0


def test_unit_and_byte_cutoffs_take_a_prefix_and_never_half_a_unit() -> None:
    units = [unit("x", size=4000), unit("a", size=1500), unit("b", size=1000), unit("c")]
    assert rr.prefix(units, rr.Cutoff("6KB", max_bytes=6000)) == units[:2]
    assert rr.prefix(units, rr.Cutoff("top-2", units=2)) == units[:2]
    scores = rr.case_recall({"a", "b"}, units)
    assert scores["6KB"] == {"recall": 0.5, "allFound": False}
    assert scores["top-5"] == scores["12KB"] == {"recall": 1.0, "allFound": True}


def test_saved_units_read_the_final_context_rows() -> None:
    saved = rr.saved_unit({"nodeId": "A1", "coveredNodeIds": ["A1", "A1.k1"], "text": "ab"})
    assert saved == rr.ContextUnit(frozenset({"A1", "A1.k1"}), 2)


def test_macro_weighs_every_case_once_and_groups_skip_unscored_rows() -> None:
    small = rr.case_recall({"a"}, [unit("a")])
    large = rr.case_recall({"a", "b", "c", "d"}, [unit("a")])
    assert rr.macro([small, large])["36KB"] == {"cases": 2, "recall": 0.625, "allFound": 0.5}
    rows = [{"type": "R1", "recallAt": small}, {"type": "R2", "recallAt": large},
            {"type": "R2", "replayMissing": True}]
    groups = rr.grouped_macro(rows, lambda r: ("ALL", r["type"]))
    assert groups["ALL"]["36KB"]["cases"] == 2
    assert groups["R2"]["top-5"] == {"cases": 1, "recall": 0.25, "allFound": 0.0}
    with pytest.raises(ValueError, match="gold"):
        rr.case_recall(set(), [unit("a")])
