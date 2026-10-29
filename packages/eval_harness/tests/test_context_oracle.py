"""T164-R context oracle: gold-only / gold-first presentations and the gold-complete cases."""

from __future__ import annotations

from edu_law_eval.context_oracle import (
    OracleContext,
    Presentation,
    gold_complete,
    present,
)
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod


def evidence(node: str, *covered: str) -> Evidence:
    return Evidence(node_id=node, document_id="doc", text=node, hierarchy_path=(node,),
                    page_start=1, page_end=1, score=1.0,
                    retrieval_methods=(RetrievalMethod.DENSE,), covered_node_ids=covered)


def test_gold_only_keeps_covering_units_and_gold_first_keeps_every_unit() -> None:
    units = (evidence("x"), evidence("A1.k1", "A1.k1.a"), evidence("y"), evidence("A2"))
    gold = {"A1.k1.a", "A2"}
    assert [e.node_id for e in present(units, gold, OracleContext.GOLD_ONLY)] == ["A1.k1", "A2"]
    assert [e.node_id for e in present(units, gold, OracleContext.GOLD_FIRST)] == [
        "A1.k1", "A2", "x", "y"]


def test_the_hook_records_whether_the_replay_is_the_deep_context() -> None:
    hook = Presentation({"A2"}, OracleContext.GOLD_FIRST, ["x", "A2"])
    assert [e.node_id for e in hook((evidence("x"), evidence("A2")))] == ["A2", "x"]
    assert hook.receipt() == {"policy": "GOLD_FIRST", "replayedUnits": 2,
                              "matchesDeepContext": True}
    hook((evidence("A2"),))
    assert hook.receipt()["matchesDeepContext"] is False


def test_only_gold_hierarchical_cases_complete_in_the_deep_context_are_kept() -> None:
    def case(case_id: str, route: str, *gold: str) -> dict[str, object]:
        return {"caseId": case_id, "reasoning": {"expectedRoute": route},
                "evidence": [{"nodeId": g} for g in gold]}

    rows = {c: {"finalContext": [{"nodeId": "A1.k1", "coveredNodeIds": ["A1.k1.a"],
                                  "text": "t"}]} for c in ("in", "partial", "hybrid")}
    cases = [case("in", "HIERARCHICAL_RAG", "A1.k1.a"),
             case("partial", "HIERARCHICAL_RAG", "A1.k1.a", "A2"),
             case("hybrid", "HYBRID_RAG", "A1.k1"), case("noRow", "HIERARCHICAL_RAG", "A1.k1")]
    assert [c["caseId"] for c in gold_complete(cases, rows)] == ["in"]
