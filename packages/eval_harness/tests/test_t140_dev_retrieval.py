import pytest
from edu_law_eval.t140_dev_retrieval import METHODS, paired, saved_comparisons, summarize


def _row(case_id: str, status: str, recall: float | None) -> dict[str, object]:
    score = None if recall is None else {
        "recallAt5": recall, "mrrAt5": recall, "finalContextRecall": recall}
    return {"caseId": case_id, "status": status, "score": score}


def test_summary_keeps_errors_and_missing_rows_in_the_denominator() -> None:
    stats = summarize([_row("a", "READY", 1.0), _row("b", "ERROR", None)], ["a", "b", "c"])
    assert stats["recallAt5"] == pytest.approx(1 / 3)
    assert stats["notRun"] == 1
    assert stats["statusCounts"] == {"READY": 1, "ERROR": 1}


def test_paired_delta_counts_wins_losses_and_ties() -> None:
    a = {"x": _row("x", "READY", 1.0), "y": _row("y", "READY", 0.0), "z": _row("z", "READY", 1)}
    b = {"x": _row("x", "READY", 0.0), "y": _row("y", "READY", 1.0), "z": _row("z", "READY", 1)}
    result = paired(a, b, ["x", "y", "z"], "recallAt5")
    assert (result["wins"], result["losses"], result["ties"]) == (1, 1, 1)
    assert result["delta"] == pytest.approx(0.0)


def test_methods_pin_profiles_explicitly() -> None:
    assert METHODS["ADAPTIVE_T140"]["router_profile"].value == "V2"
    assert METHODS["ADAPTIVE_T140_ROUTER_LEGACY"]["router_profile"].value == "LEGACY"
    assert METHODS["HIERARCHICAL_RAG_ONLY"]["hierarchical_rag_only"] is True


def test_saved_comparisons_keep_only_thesis_baselines() -> None:
    methods = ("B1_DENSE", "B2_HYBRID", "B3_GRAPH", "ADAPTIVE")
    saved = [{"method": m, "caseId": "x"} for m in methods]
    assert set(saved_comparisons(saved)) == {"B2_HYBRID", "B3_GRAPH", "ADAPTIVE_T138"}
