"""F38.2: the Hybrid branch's first families seed the GRAPH_NATIVE_V1 plan (ADR-0127)."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any

import pytest
from bookindex_fixture import NEW, OLD, build_base, build_index, build_linker, nid
from edu_law_rag.providers.chat import ProviderSettingsError
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.retrieval.contracts import RetrievalRequest
from edu_law_rag.retrieval.hierarchical_rag import graph_anchors as ga
from edu_law_rag.retrieval.hierarchical_rag import graph_walk as gw
from edu_law_rag.retrieval.hierarchical_rag.bookindex_operators import BookIndexOperators
from edu_law_rag.retrieval.hierarchical_rag.planner import BookIndexPlanner
from edu_law_rag.retrieval.hierarchical_rag.retriever import HierarchicalRAGRetriever
from edu_law_rag.workflow.runtime import RESEARCH_PROFILE_ENVIRONMENT, build_workflow_runtime
from test_bookindex_planning import plan_json
from test_graph_anchors import operators
from test_hierarchical_rag_structure import Sources, build_tree, ev

PLAN = {"category": "SINGLE_HOP", "intent": "LOOKUP", "subqueries": ["học lại"],
        "entities": [], "sections": []}


def test_text_seeds_rank_right_after_the_first_concept_families() -> None:
    ops, base = operators()
    allowed = set(base.family_index.families)
    ops.anchored = True
    ops.link_concepts("học lại", ())
    plain = ops.rank_query("học lại", ["retake"], [], allowed, limit=8)["familyIds"]
    head = plain[:ga.SEEDS_AT]
    seed = next(f for f in reversed(sorted(allowed)) if f not in plain[:ga.SEEDS_AT + 1])
    ops._text_seeds = [seed, "unknown-family"]
    ranked = ops.rank_query("học lại", ["retake"], [], allowed, limit=8)["familyIds"]

    assert ranked[:len(head)] == head  # the concept head keeps its order
    assert ranked[len(head)] == seed and "unknown-family" not in ranked


def test_retrieve_reads_the_seeds_of_the_plan_reports_and_forgets_them() -> None:
    ops, base = operators()
    ops.anchored = True
    seed = nid(NEW, "article_12")
    family = next(f for f in base.family_index.families if f.startswith(seed))
    result = ops.retrieve("Thời tiết hôm nay?", {**PLAN, "text_seeds": [family, "x"]},
                          document_ids=(NEW,))
    assert result["bookIndex"]["anchor"]["textSeeds"] == [family]
    assert family in result["rankedFamilyIds"]
    assert ops._text_seeds == []
    plain = ops.retrieve("Thời tiết hôm nay?", PLAN, document_ids=(NEW,))
    assert "textSeeds" not in plain["bookIndex"]["anchor"]


def test_the_walk_also_starts_from_the_seeded_units() -> None:
    tree = build_tree()
    late = nid(OLD, "article_43", "clause_1")
    evidence = (*(ev(nid(NEW, f"article_4{n}")) for n in (1, 2, 3, 4, 5)), ev(late))
    start = gw.anchor_units({"text_seeds": [late]}, evidence, tree)
    assert start[0].node_id == late
    assert [e.node_id for e in gw.anchor_units({}, evidence, tree)] == [
        e.node_id for e in evidence[:gw.WINDOW]]
    assert Sources  # the structure fixture module is shared with the walk tests


def test_the_retriever_seeds_a_bookindex_plan_from_the_search_text() -> None:
    index = build_index()
    linker = build_linker(index)
    base = build_base(index.tree)
    calls: list[tuple[str, tuple[str, ...]]] = []
    family = next(iter(base.family_index.families))

    def seeder(query: str, documents: tuple[str, ...]) -> list[str]:
        calls.append((query, documents))
        return [family]

    provider = FakeJsonChatProvider(model="deep", responses=(plan_json(
        category="SINGLE_HOP", intent="LOOKUP", subqueries=["học lại học phần"]),))
    retriever = HierarchicalRAGRetriever(base, BookIndexPlanner(provider, index, linker), 10_000,
                                 bookindex=BookIndexOperators(base, index, linker),
                                 text_seeder=seeder)
    prepared = asyncio.run(retriever.retrieve_prepared(RetrievalRequest(
        question="Em khóa 2023, học lại học phần thế nào?",
        search_text="học lại học phần thế nào?", document_ids=(NEW,))))

    assert calls == [("học lại học phần thế nào?", (NEW,))]
    assert prepared.diagnostics["validatedPlan"]["text_seeds"] == [family]


def test_without_a_seeder_the_plan_has_no_seeds() -> None:
    index = build_index()
    linker = build_linker(index)
    base = build_base(index.tree)
    provider = FakeJsonChatProvider(model="deep", responses=(plan_json(
        category="SINGLE_HOP", intent="LOOKUP", subqueries=["học lại học phần"]),))
    retriever = HierarchicalRAGRetriever(base, BookIndexPlanner(provider, index, linker), 10_000,
                                 bookindex=BookIndexOperators(base, index, linker))
    prepared: Any = asyncio.run(retriever.retrieve_prepared(RetrievalRequest(
        question="Học lại học phần thế nào?", document_ids=(NEW,))))
    assert prepared.diagnostics["validatedPlan"]["text_seeds"] == []


def test_the_flag_is_validated_and_served_as_adr_0130_sets_it(tmp_path: Path) -> None:
    with pytest.raises(ProviderSettingsError, match="Invalid ADAPTIVE_HIER_TEXT_SEEDS"):
        build_workflow_runtime(tmp_path, {"ADAPTIVE_HIER_TEXT_SEEDS": "ON"})
    assert RESEARCH_PROFILE_ENVIRONMENT["ADAPTIVE_HIER_TEXT_SEEDS"] == "HYBRID_SEEDS_V1"  # ADR-0130
