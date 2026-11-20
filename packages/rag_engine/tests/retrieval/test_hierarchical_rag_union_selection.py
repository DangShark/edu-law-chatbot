"""A per-query candidate cap must not truncate the merged proof pool again."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import numpy as np
import pytest
from edu_law_rag.retrieval.hierarchical_rag.operators import PaperStyleRetriever, QueryRanking


def _operators(monkeypatch: pytest.MonkeyPatch) -> PaperStyleRetriever:
    records: dict[str, Any] = {}
    for node_id, kind, parent, text in (
        ("family-a", "CLAUSE", None, "First condition."),
        ("family-b", "CLAUSE", None, "Second condition."),
        ("family-c", "CLAUSE", None, "Third condition with its qualification."),
        ("qualification", "POINT", "family-c", "Required exception to the third condition."),
    ):
        records[node_id] = {
            "node_id": node_id,
            "document_id": "synthetic-document",
            "node_type": kind,
            "parent_node_id": parent,
            "source_text": text,
            "hierarchy_path": ["Synthetic source", node_id],
            "order": len(records),
            "provenance": {},
        }
    embeddings = SimpleNamespace(
        matrix=lambda collection, ids: np.ones((len(ids), 1)),
        manifest={"fixture": True},
    )
    operators = PaperStyleRetriever(
        records,
        set(records),
        {"entities": {}, "mapping": {}, "edges": []},
        embeddings,
    )

    def rank(query: str, entity_query: str, allowed: set[str], **kwargs: Any) -> QueryRanking:
        assert kwargs["output_limit"] == 2
        families = (
            ("family-a", "family-b")
            if query == "Combined conditions"
            else (
                "family-a",
                "family-c",
            )
        )
        assert set(families) <= allowed
        return QueryRanking(
            family_ids=families,
            dense_scores={item: 1.0 for item in families},
            graph_scores={item: 1.0 for item in families},
            skyline_layers={item: 0 for item in families},
            seed_entities=(),
            scope_entities=(),
        )

    monkeypatch.setattr(operators, "rank_families", rank)
    return operators


def _retrieve(operators: PaperStyleRetriever, budget: int) -> dict[str, Any]:
    return operators.retrieve(
        "Combined conditions",
        {"category": "MULTI_HOP", "subqueries": ["Additional qualification"], "entities": []},
        family_limit=2,
        context_bytes=budget,
    )


def test_all_merged_candidates_reach_selection_when_budget_allows(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    operators = _operators(monkeypatch)
    result = _retrieve(operators, 1000)

    assert len(result["graphTrace"]) == 2
    assert all(len(trace["familyIds"]) == 2 for trace in result["graphTrace"])
    assert set(result["rankedFamilyIds"]) == {"family-a", "family-b", "family-c"}
    assert set(result["selectionTrace"]["selectedFamilies"]) == {"family-a", "family-b", "family-c"}
    assert {item["nodeId"] for item in result["context"]} == set(operators.records)
    assert result["groupCompleteness"]["complete"] is True


def test_production_and_trace_replay_are_identical_and_do_not_rerank(monkeypatch):
    operators = _operators(monkeypatch)
    result = _retrieve(operators, 1000)
    monkeypatch.setattr(operators, "rank_families", lambda *a, **k: pytest.fail("reretrieval"))
    assert operators.select_from_trace(
        "Combined conditions",
        {"category": "MULTI_HOP", "subqueries": ["Additional qualification"], "entities": []},
        result["graphTrace"], family_limit=2, context_bytes=1000,
    ) == result
    with pytest.raises(ValueError, match="planner"):
        operators.select_from_trace("changed", {}, result["graphTrace"])


def test_broad_question_is_not_an_extra_facet(monkeypatch):
    operators = _operators(monkeypatch)
    result = operators.retrieve(
        "Combined conditions",
        {"subqueries": ["Additional qualification", "Other qualification"], "entities": []},
        family_limit=2,
    )
    assert result["selectionTrace"]["facetQueries"] == [
        "Additional qualification", "Other qualification"]


def test_union_selection_defers_whole_group_when_remaining_budget_is_insufficient(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    operators = _operators(monkeypatch)
    budget = sum(
        len(operators.records[node_id]["source_text"].encode("utf-8"))
        for node_id in ("family-a", "family-b", "family-c")
    )
    result = _retrieve(operators, budget)

    assert set(result["selectionTrace"]["selectedFamilies"]) == {"family-a", "family-b"}
    assert result["selectionTrace"]["deferredFamilies"] == ["family-c"]
    assert result["selectionTrace"]["partialFamilies"] == []
    assert {item["nodeId"] for item in result["context"]} == {"family-a", "family-b"}
    assert result["contextBytes"] <= budget
    assert result["groupCompleteness"]["complete"] is False
