"""T157E–F: planner v3 with Select_by_Section, and relation operators chosen by intent."""

from __future__ import annotations

import asyncio
import json

import pytest
from bookindex_fixture import NEW, OLD, build_base, build_index, build_linker, nid
from edu_law_rag.providers.chat import ProviderResponseError
from edu_law_rag.providers.output_schema import current_output_schema
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod, RetrievalRequest
from edu_law_rag.retrieval.hierarchical_rag import relations
from edu_law_rag.retrieval.hierarchical_rag.bookindex_operators import BookIndexOperators
from edu_law_rag.retrieval.hierarchical_rag.planner import BookIndexPlanner, PlanIntent
from edu_law_rag.retrieval.hierarchical_rag.retriever import HierarchicalRAGRetriever
from edu_law_rag.retrieval.hierarchical_rag.structure import StructureContext
from edu_law_rag.retrieval.sources import CitationMetadata


def plan_json(**overrides: object) -> str:
    return json.dumps({"category": "SINGLE_HOP", "intent": "LOOKUP",
                       "subqueries": ["điều kiện tốt nghiệp"],
                       "entities": ["điểm trung bình chung tích lũy"], **overrides},
                      ensure_ascii=False)


def planner(*responses: str | Exception) -> tuple[BookIndexPlanner, FakeJsonChatProvider]:
    index = build_index()
    provider = FakeJsonChatProvider(model="qwen", responses=responses)
    return BookIndexPlanner(provider, index, build_linker(index)), provider


def test_linked_lookup_needs_no_section_call() -> None:
    plan_maker, provider = planner(plan_json())
    plan = asyncio.run(plan_maker.plan("Điều kiện điểm trung bình chung tích lũy để tốt nghiệp?"))
    assert plan.intent is PlanIntent.LOOKUP and plan.sections == []
    assert len(provider.calls) == 1


def test_structure_intent_selects_sections_from_the_toc_of_asked_regulations() -> None:
    plan_maker, provider = planner(
        plan_json(category="GLOBAL_AGGREGATION", intent="STRUCTURE"),
        json.dumps({"sections": ["S3"]}))
    plan = asyncio.run(plan_maker.plan("Chương học tập gồm những điều nào?", (NEW,)))
    assert plan.sections == [nid(NEW, "chapter_ii")]
    toc = json.loads(provider.calls[1][1].content)["toc"]
    assert [row["id"] for row in toc] == ["S1", "S2", "S3", "S4", "S5"]
    assert {row["regulation"] for row in toc} == {"2022"}
    assert toc[2] == {"id": "S3", "regulation": "2022", "type": "Chương",
                      "title": "Chương II HỌC TẬP"}


def test_unlinked_question_falls_back_to_section_selection() -> None:
    plan_maker, provider = planner(plan_json(entities=[]), json.dumps({"sections": []}))
    plan = asyncio.run(plan_maker.plan("Quy định về nghỉ học tạm thời?"))
    assert plan.sections == [] and len(provider.calls) == 2
    # Without a document scope the table of contents covers every regulation.
    toc = json.loads(provider.calls[1][1].content)["toc"]
    assert {row["regulation"] for row in toc} == {"2014", "2022"}


def test_planner_schema_hides_sections_and_section_codes_are_enumerated() -> None:
    schemas: list[object] = []

    class Recording(FakeJsonChatProvider):
        async def complete_json(self, messages):  # type: ignore[no-untyped-def]
            schemas.append(current_output_schema())
            return await super().complete_json(messages)

    index = build_index()
    provider = Recording(model="q", responses=[
        plan_json(category="GLOBAL_AGGREGATION", intent="ENUMERATE"),
        json.dumps({"sections": ["S99"]})])
    with pytest.raises(ProviderResponseError):
        asyncio.run(BookIndexPlanner(provider, index, build_linker(index)).plan("x", (NEW,)))
    assert "sections" not in schemas[0]["properties"]  # type: ignore[index]
    assert schemas[1]["properties"]["sections"]["items"]["enum"] == [  # type: ignore[index]
        "S1", "S2", "S3", "S4", "S5"]


def test_invalid_plan_is_repaired_once_then_fails_as_a_domain_error() -> None:
    plan_maker, _ = planner("not json", plan_json())
    assert asyncio.run(plan_maker.plan("điểm trung bình chung tích lũy")).category == "SINGLE_HOP"
    failing, _ = planner("not json", "still not json")
    with pytest.raises(ProviderResponseError, match="BookIndex planner"):
        asyncio.run(failing.plan("x"))


class Sources:
    def __init__(self) -> None:
        self.tree = build_index().tree

    def resolve(self, node_id: str) -> CitationMetadata:
        node = self.tree.nodes[node_id]
        return CitationMetadata(node_id=node_id, document_id=node.document_id,
                                document_number="n", document_title="t", hierarchy_path=node.path,
                                excerpt=node.text, canonical_path="p", canonical_page_start=1,
                                canonical_page_end=1,
                                covered_node_ids=tuple(self.tree.subtree(node_id)))

    def article_for(self, node_id: str) -> str | None:
        current = self.tree.nodes.get(node_id)
        while current is not None and current.node_type != "ARTICLE":
            current = self.tree.nodes.get(current.parent_id or "")
        return current.node_id if current is not None else None


def ev(node_id: str) -> Evidence:
    doc = node_id.split(":")[1]
    return Evidence(node_id=node_id, covered_node_ids=(node_id,), document_id=doc, text="t",
                    hierarchy_path=(doc,), page_start=1, page_end=1,
                    retrieval_methods=(RetrievalMethod.DENSE,), score=1.0)


def context() -> StructureContext:
    index = build_index()
    return StructureContext(index.tree, Sources(), index.graph)


def test_relations_follow_references_and_align_versions_by_intent() -> None:
    hits = (ev(nid(NEW, "article_10", "clause_2")), ev(nid(NEW, "article_10", "clause_1")))
    reference = {nid(NEW, "article_11", "clause_1"): "REFERENCE"}
    version = {nid(OLD, "article_10", "clause_1"): "VERSION_ALIGN"}
    out, origins = relations.relate("So sánh điều kiện tốt nghiệp", {"intent": "COMPARE_VERSIONS"},
                                    hits, context())
    assert out[:2] == hits and origins == version
    # A multi-hop comparison also follows references.
    _, both = relations.relate("So sánh điều kiện tốt nghiệp",
                               {"intent": "COMPARE_VERSIONS", "category": "MULTI_HOP"},
                               hits, context())
    assert both == {**reference, **version}
    _, applied = relations.relate("Em có đủ điều kiện?", {"intent": "APPLY"}, hits, context(),
                                  (NEW,))
    assert applied == reference
    # A plain lookup adds nothing; a v1 plan without intent keeps the E0 behaviour.
    assert relations.relate("Điều kiện?", {"intent": "LOOKUP"}, hits, context(), (NEW,))[1] == {}
    _, legacy = relations.relate("Điều kiện?", {"category": "SINGLE_HOP"}, hits, context(),
                                 (OLD, NEW))
    assert legacy == {**reference, **version}


def test_relations_expand_a_selected_chapter_without_any_question_pattern() -> None:
    hits = (ev(nid(NEW, "article_10", "clause_1")),)
    plan = {"category": "GLOBAL_AGGREGATION", "intent": "STRUCTURE",
            "sections": [nid(NEW, "chapter_ii")]}
    out, origins = relations.relate("Phần về học tập có gì?", plan, hits, context(), (NEW,))
    assert [item.node_id for item in out[:2]] == [nid(NEW, "article_11"), nid(NEW, "article_12")]
    assert origins[nid(NEW, "article_11")] == "SECTION_EXPAND"


def test_retriever_runs_planner_v3_operators_and_relations_in_order() -> None:
    index = build_index()
    linker = build_linker(index)
    structure = StructureContext(index.tree, Sources(), index.graph)
    provider = FakeJsonChatProvider(model="deep", responses=(plan_json(
        category="MULTI_HOP", intent="COMPARE_VERSIONS",
        subqueries=["điều kiện tốt nghiệp quy chế 2014", "điều kiện tốt nghiệp quy chế 2022"]),))
    base = build_base(index.tree)
    retriever = HierarchicalRAGRetriever(
        base, BookIndexPlanner(provider, index, linker), 10_000,
        relations=lambda q, plan, evidence, docs: relations.relate(q, plan, evidence, structure,
                                                                     docs),
        bookindex=BookIndexOperators(base, index, linker))
    prepared = asyncio.run(retriever.retrieve_prepared(RetrievalRequest(
        question="Điểm trung bình chung tích lũy để tốt nghiệp đổi thế nào từ 2014 sang 2022?",
        document_ids=(OLD, NEW))))
    assert prepared.plan_category == "MULTI_HOP"
    assert prepared.diagnostics["validatedPlan"]["intent"] == "COMPARE_VERSIONS"
    assert prepared.diagnostics["config"]["strategy"] == "bookindex_v3"
    assert {e.document_id for e in prepared.evidence} == {OLD, NEW}
    assert "bookIndexRelations" in prepared.diagnostics
    assert len(provider.calls) == 1  # a linked comparison needs no section selection


# T163D: schema key order and the deterministic fallback of planner v3.


def test_schema_keys_follow_the_order_the_prompt_shows() -> None:
    import re

    from edu_law_rag.retrieval.hierarchical_rag.planner import (
        BOOKINDEX_KEYS,
        BOOKINDEX_PROMPT,
        bookindex_schema,
    )

    template = BOOKINDEX_PROMPT[BOOKINDEX_PROMPT.index("{"):BOOKINDEX_PROMPT.index("}") + 1]
    shown = tuple(re.findall(r'"(\w+)":', template))
    schema = bookindex_schema()
    assert shown == BOOKINDEX_KEYS == tuple(schema["properties"]) == tuple(schema["required"])
    assert "fallback" not in schema["properties"] and "sections" not in schema["properties"]


def truncated() -> ProviderResponseError:
    from edu_law_rag.providers.chat import ProviderResponseCode

    return ProviderResponseError("cut", code=ProviderResponseCode.TRUNCATED)


@pytest.mark.parametrize(("kind", "category", "intent"), [
    ("R4_CALCULATION", "MULTI_HOP", PlanIntent.APPLY),
    ("R1_CROSS_DOCUMENT", "MULTI_HOP", PlanIntent.COMPARE_VERSIONS),
    ("R5_STRUCTURE_AGGREGATE", "GLOBAL_AGGREGATION", PlanIntent.ENUMERATE),
    (None, "SINGLE_HOP", PlanIntent.LOOKUP),
])
def test_a_truncated_plan_falls_back_to_the_router_type_without_a_call(
    kind: str | None, category: str, intent: PlanIntent,
) -> None:
    plan_maker, provider = planner(truncated())
    plan = asyncio.run(plan_maker.plan("  Câu hỏi   gốc? ", (NEW,), kind))
    assert (plan.category, plan.intent, plan.fallback) == (category, intent, "TRUNCATED")
    assert plan.subqueries == ["Câu hỏi gốc?"] and plan.entities == [] and plan.sections == []
    assert len(provider.calls) == 1  # no repair, no section selection


def test_a_failed_section_call_keeps_the_plan_and_other_errors_still_raise() -> None:
    from edu_law_rag.providers.chat import ProviderRequestError

    plan_maker, _ = planner(plan_json(category="GLOBAL_AGGREGATION", intent="STRUCTURE"),
                            truncated())
    plan = asyncio.run(plan_maker.plan("Chương học tập gồm những điều nào?", (NEW,)))
    assert plan.intent is PlanIntent.STRUCTURE and plan.sections == []
    assert plan.fallback == "SECTIONS_TRUNCATED"
    drift, _ = planner(ProviderResponseError("envelope"))
    with pytest.raises(ProviderResponseError):
        asyncio.run(drift.plan("x"))
    transport, _ = planner(ProviderRequestError("down"))
    with pytest.raises(ProviderRequestError):
        asyncio.run(transport.plan("x"))


def test_the_retriever_hands_the_router_type_to_the_fallback() -> None:
    index = build_index()
    linker = build_linker(index)
    base = build_base(index.tree)
    provider = FakeJsonChatProvider(model="deep", responses=(truncated(),))
    retriever = HierarchicalRAGRetriever(base, BookIndexPlanner(provider, index, linker), 10_000,
                                 bookindex=BookIndexOperators(base, index, linker))
    request = RetrievalRequest(question="Điểm trung bình chung tích lũy để tốt nghiệp?",
                               document_ids=(NEW,), reasoning_type="R2_REFERENCE_EXCEPTION")
    prepared = asyncio.run(retriever.retrieve_prepared(request))
    plan = prepared.diagnostics["validatedPlan"]
    assert (plan["intent"], plan["fallback"]) == ("FOLLOW_REFERENCE", "TRUNCATED")
    assert "reasoningType" not in request.model_dump(by_alias=True)


def test_router_typed_structure_questions_always_select_sections() -> None:
    # T163F P5 (ADR-0115): a lookup-like plan still chooses sections when router V7 says R5.
    index = build_index()
    provider = FakeJsonChatProvider(model="q", responses=(
        plan_json(), json.dumps({"sections": ["S3"]})))
    sectioned = BookIndexPlanner(provider, index, build_linker(index),
                                 section_types=frozenset({"R5_STRUCTURE_AGGREGATE"}))
    plan = asyncio.run(sectioned.plan("Điều kiện điểm trung bình chung tích lũy để tốt nghiệp?",
                                    (NEW,), "R5_STRUCTURE_AGGREGATE"))
    assert plan.sections == [nid(NEW, "chapter_ii")] and len(provider.calls) == 2
    plain, calls = planner_for_lookup()
    asyncio.run(plain.plan("Điều kiện điểm trung bình chung tích lũy để tốt nghiệp?", (NEW,),
                           "R5_STRUCTURE_AGGREGATE"))
    assert len(calls.calls) == 1  # without section_types the planner keeps its own rule


def planner_for_lookup() -> tuple[BookIndexPlanner, FakeJsonChatProvider]:
    return planner(plan_json())
