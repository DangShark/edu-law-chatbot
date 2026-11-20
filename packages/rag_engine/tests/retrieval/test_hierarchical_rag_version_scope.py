"""ADR-0111 VER-002 / E3: subquery version scope and the NO_DOC_FILTER ablation in
HierarchicalRAG."""

from __future__ import annotations

from typing import Any

import pytest
from bookindex_fixture import NEW, OLD, build_base, build_index, build_linker
from edu_law_rag.retrieval.hierarchical_rag.bookindex_operators import BookIndexOperators
from edu_law_rag.retrieval.hierarchical_rag.operators import PaperStyleRetriever, QueryRanking
from edu_law_rag.workflow.version_plan import bind_subquery

QUESTION = "So sánh điều kiện tốt nghiệp giữa quy chế 2014 và 2022."
PLAN = {"category": "MULTI_HOP", "entities": [], "sections": [],
        "subqueries": ["Điều kiện tốt nghiệp theo quy chế 2014",
                       "Điều kiện tốt nghiệp theo quy chế 2022"]}


def _recording(base: PaperStyleRetriever, monkeypatch: pytest.MonkeyPatch
               ) -> dict[str, set[str]]:
    seen: dict[str, set[str]] = {}

    def rank(query: str, entity_query: str, allowed: set[str], **_: Any) -> QueryRanking:
        seen[query] = {base.family_index.families[f].document_id for f in allowed}
        families = tuple(sorted(allowed))[:4]
        return QueryRanking(family_ids=families, dense_scores={f: 1.0 for f in families},
                            graph_scores={f: 0.0 for f in families},
                            skyline_layers={f: 0 for f in families},
                            seed_entities=(), scope_entities=())

    monkeypatch.setattr(base, "rank_families", rank)
    return seen


def _retrieve(base: PaperStyleRetriever, question: str = QUESTION,
              documents: tuple[str, ...] = (OLD, NEW)) -> dict[str, Any]:
    return base.retrieve(question, PLAN, family_limit=4, context_bytes=10_000,
                         document_ids=documents)


def test_question_scope_is_the_default(monkeypatch: pytest.MonkeyPatch) -> None:
    base = build_base(build_index().tree)
    seen = _recording(base, monkeypatch)
    _retrieve(base)
    assert all(documents == {OLD, NEW} for documents in seen.values())


def test_subquery_scope_masks_each_subquery_to_its_regulation(
        monkeypatch: pytest.MonkeyPatch) -> None:
    base = build_base(build_index().tree)
    base.subquery_scope = bind_subquery
    seen = _recording(base, monkeypatch)
    result = _retrieve(base)
    assert seen[QUESTION] == {OLD, NEW}
    assert seen["Điều kiện tốt nghiệp theo quy chế 2014"] == {OLD}
    assert seen["Điều kiện tốt nghiệp theo quy chế 2022"] == {NEW}
    assert {family.split(":")[1] for family in result["rankedFamilyIds"]} == {OLD, NEW}


def test_subquery_scope_never_widens_a_single_regulation_question(
        monkeypatch: pytest.MonkeyPatch) -> None:
    base = build_base(build_index().tree)
    base.subquery_scope = bind_subquery
    seen = _recording(base, monkeypatch)
    _retrieve(base, "Theo quy chế 2014, điều kiện tốt nghiệp là gì?", (OLD,))
    assert all(documents == {OLD} for documents in seen.values())


def test_no_doc_filter_ignores_caller_and_named_regulations(
        monkeypatch: pytest.MonkeyPatch) -> None:
    base = build_base(build_index().tree)
    base.document_filter = False
    seen = _recording(base, monkeypatch)
    result = _retrieve(base, "Theo quy chế 2022, điều kiện tốt nghiệp là gì?", (NEW,))
    assert all(documents == {OLD, NEW} for documents in seen.values())
    assert result["queryProfile"]["explicitDocumentFilter"] is False


def test_bookindex_operators_share_the_subquery_scope(monkeypatch: pytest.MonkeyPatch) -> None:
    index = build_index()
    base = build_base(index.tree)
    base.subquery_scope = bind_subquery
    ops = BookIndexOperators(base, index, build_linker(index))
    seen: dict[str, set[str]] = {}
    original = ops.rank_query

    def record(query: str, concepts: Any, sections: Any, allowed: set[str],
               **kwargs: Any) -> dict[str, Any]:
        seen[query] = {base.family_index.families[f].document_id for f in allowed}
        return original(query, concepts, sections, allowed, **kwargs)

    monkeypatch.setattr(ops, "rank_query", record)
    ops.retrieve(QUESTION, PLAN, context_bytes=10_000, document_ids=(OLD, NEW))
    assert seen["Điều kiện tốt nghiệp theo quy chế 2014"] == {OLD}
    assert seen["Điều kiện tốt nghiệp theo quy chế 2022"] == {NEW}
