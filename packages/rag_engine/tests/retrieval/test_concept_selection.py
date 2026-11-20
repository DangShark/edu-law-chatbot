"""T163F A: Qwen chooses the concepts of a text-free Hierarchical plan (ADR-0115), 0 LLM."""

from __future__ import annotations

import asyncio
import json
from typing import Any

from bookindex_fixture import NEW, build_base, build_linker
from edu_law_rag.providers.output_schema import current_output_schema
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.retrieval.contracts import RetrievalRequest
from edu_law_rag.retrieval.hierarchical_rag import graph_anchors as ga
from edu_law_rag.retrieval.hierarchical_rag.concept_selection import (
    ConceptSelector,
    SelectionStatus,
)
from edu_law_rag.retrieval.hierarchical_rag.planner import BookIndexPlanner
from edu_law_rag.retrieval.hierarchical_rag.retriever import HierarchicalRAGRetriever
from test_graph_anchors import concept_index

PLAN = {"category": "SINGLE_HOP", "intent": "LOOKUP", "subqueries": ["thi lại môn trượt"],
        "entities": [], "sections": []}


def selector(*responses: str) -> tuple[ConceptSelector, FakeJsonChatProvider, list[Any]]:
    schemas: list[Any] = []

    class Recording(FakeJsonChatProvider):
        async def complete_json(self, messages):  # type: ignore[no-untyped-def]
            schemas.append(current_output_schema())
            return await super().complete_json(messages)

    provider = Recording(model="qwen", responses=responses)
    return ConceptSelector(provider, concept_index({"thi lại môn trượt": 0})), provider, schemas


def test_candidates_are_exact_dense_and_anchorable_concepts_only() -> None:
    chooser, _, _ = selector()
    # Exact matches keep their order in the question, then dense neighbours of each phrase.
    assert chooser.candidates("Điểm F có phải học lại?", PLAN) == ["grade_f", "retake"]


def test_the_choice_maps_offered_codes_back_in_order() -> None:
    chooser, provider, schemas = selector(json.dumps({"concepts": ["K2", "K1"]}))
    chosen, status = asyncio.run(chooser.select("q", PLAN, ["retake", "grade_f"]))
    assert (chosen, status) == (["grade_f", "retake"], SelectionStatus.CHOSEN)
    assert schemas[0]["properties"]["concepts"]["items"]["enum"] == ["K1", "K2"]
    offered = json.loads(provider.calls[0][1].content)["concepts"]
    assert [c["name"] for c in offered] == ["học lại", "điểm F"]


def test_invalid_output_falls_back_to_the_deterministic_link() -> None:
    chooser, _, _ = selector("not json", json.dumps({"concepts": ["K9"]}))
    assert asyncio.run(chooser.select("q", PLAN, ["retake"])) == ([], SelectionStatus.FALLBACK)
    empty, provider, _ = selector()
    assert asyncio.run(empty.select("q", PLAN, [])) == ([], SelectionStatus.CHOSEN)
    assert not provider.calls


def test_the_retriever_chooses_after_planning_and_the_choice_drives_the_anchors() -> None:
    concepts = concept_index({"thi lại môn trượt": 0})
    index = concepts.index
    base = build_base(index.tree)
    plan = json.dumps({"category": "SINGLE_HOP", "intent": "LOOKUP",
                       "subqueries": ["thi lại môn trượt"], "entities": []}, ensure_ascii=False)
    # No exact concept in the question, so planner v3 also runs Select_by_Section.
    deep = FakeJsonChatProvider(model="deep", responses=(plan, json.dumps({"sections": []})))
    choose = FakeJsonChatProvider(model="qwen", responses=(json.dumps({"concepts": ["K1"]}),))
    retriever = HierarchicalRAGRetriever(
        base, BookIndexPlanner(deep, index, build_linker(index)), 10_000,
        bookindex=ga.GraphAnchorOperators(base, index, concepts.linker, concepts),
        concept_selector=ConceptSelector(choose, concepts))
    prepared = asyncio.run(retriever.retrieve_prepared(RetrievalRequest(
        question="Môn bị trượt thì có phải thi lại môn không?", document_ids=(NEW,))))
    plan_used = prepared.diagnostics["validatedPlan"]
    assert plan_used["concept_selection"] == "CHOSEN" and plan_used["concepts"] == ["retake"]
    anchor = prepared.diagnostics["bookIndex"]["anchor"]
    assert anchor["conceptSelection"] == "CHOSEN" and anchor["specificConcepts"] == ["retake"]
    assert len(choose.calls) == 1
