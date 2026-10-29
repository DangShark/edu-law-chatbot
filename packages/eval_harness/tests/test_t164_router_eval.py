"""T164 Q3: router evaluation summary (0 LLM)."""

from __future__ import annotations

from edu_law_eval.t164_router_eval import summarize


def row(gold_type: str, gold: str | None, route: str, kind: str | None = None) -> dict[str, object]:
    return {"goldType": gold_type, "goldRoute": gold, "route": route, "type": kind or gold_type,
            "fallback": None, "side": "dev"}


def test_branch_accuracy_and_both_misroute_rates() -> None:
    rows = [row("R2_REFERENCE_EXCEPTION", "HIERARCHICAL_RAG", "HYBRID_RAG", "L1_LOOKUP"),
            row("R4_CALCULATION", "HIERARCHICAL_RAG", "HIERARCHICAL_RAG"),
            row("L1_LOOKUP", "HYBRID_RAG", "HIERARCHICAL_RAG", "R2_REFERENCE_EXCEPTION"),
            row("L2_LIGHT_REASONING", "HYBRID_RAG", "HYBRID_RAG"),
            row("CLARIFICATION", None, "HYBRID_RAG")]
    summary = summarize(rows)
    assert summary["cases"] == 4 and summary["branchAccuracy"] == 0.5
    assert summary["typeAccuracy"] == 0.5
    assert summary["hierarchicalToHybrid"] == 0.5 and summary["hybridToHierarchical"] == 0.5
    assert summary["noGoldRoute"] == {"CLARIFICATION->HYBRID_RAG": 1}
    assert summary["confusion"]["R2_REFERENCE_EXCEPTION"] == {"HYBRID_RAG": 1}


def test_a_deep_role_run_refuses_decision_journals(tmp_path) -> None:  # type: ignore[no-untyped-def]
    import pytest
    from edu_law_eval.t164_router_eval import run

    with pytest.raises(ValueError, match="must not replay"):
        run(tmp_path, tmp_path / "out.json", "V7", live_cap=0, environment={},
            replay=[tmp_path / "attempts.jsonl"], role="deep")
