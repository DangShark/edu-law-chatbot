"""ADR-0102 HierarchicalRAG-branch answer augmentation: evidence map, Plan-and-Solve, few-shot."""

from __future__ import annotations

import asyncio
import json
from typing import Any

from edu_law_rag.providers.output_schema import current_output_schema
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod
from edu_law_rag.workflow.answer_augmentation import (
    AnswerAugmentation,
    HierarchicalRAGAnswerProfile,
    build_evidence_map,
)
from edu_law_rag.workflow.contracts import QuestionContext
from edu_law_rag.workflow.grounded import GroundedGenerator
from test_grounded import FakeSources, evidence

OLD, NEW = "vnu_qd_3079_2010", "vnu_qd_3626_2022"


def item(node: str, document: str, covered: tuple[str, ...] = ()) -> Evidence:
    return Evidence(node_id=node, covered_node_ids=(node, *covered), document_id=document,
                    text=f"Nội dung {node}.", hierarchy_path=(node,), page_start=1, page_end=1,
                    retrieval_methods=(RetrievalMethod.DENSE,), score=1.0)


def graph() -> tuple[dict[str, Any], dict[str, Any]]:
    records = {node: {"hierarchy_path": ["3079", "Quy chế", "Điều 9", f"Khoản {node[-1]}"]}
               for node in ("old-a", "old-b", "new-a", "far")}
    entities = {
        "p-old-a": {"type": "PROVISION"}, "p-old-b": {"type": "PROVISION"},
        "p-new-a": {"type": "PROVISION"}, "p-far": {"type": "PROVISION"},
        "scope": {"type": "APPLICABILITY_SCOPE", "label": "sinh viên chất lượng cao"},
        "concept": {"type": "LEGAL_CONCEPT", "label": "học kỳ phụ"},
        "c-other": {"type": "LEGAL_CONCEPT", "label": "không liên quan"},
    }
    mapping = {"p-old-a": {"old-a"}, "p-old-b": {"old-b"}, "p-new-a": {"new-a"},
               "p-far": {"far"}, "scope": {"old-a"}, "concept": {"new-a"},
               "c-other": {"far"}}
    edges = [
        ("p-old-a", "p-new-a", "CORRESPONDS_TO", {"old-a", "new-a"}),
        ("p-old-b", "p-old-a", "EXCEPTION_TO", {"old-b"}),
        ("p-old-a", "p-far", "REFERS_TO", {"old-a"}),
        ("p-old-a", "scope", "APPLIES_TO", {"old-a"}),
        ("concept", "p-new-a", "DEFINED_IN", {"new-a"}),
        ("c-other", "p-far", "DEFINED_IN", {"far"}),
    ]
    return records, {"entities": entities, "mapping": mapping, "edges": edges}


def test_profiles_map_to_the_ablation_arms() -> None:
    assert not AnswerAugmentation.for_profile(HierarchicalRAGAnswerProfile.LEGACY).enabled
    assert AnswerAugmentation.for_profile("GRAPH_CONTEXT_V1") == AnswerAugmentation(
        graph_context=True)
    assert AnswerAugmentation.for_profile("FULL_V1") == AnswerAugmentation(True, True, True)


def test_evidence_map_only_states_source_bound_relations_by_evidence_label() -> None:
    records, bundle = graph()
    presented = (item("old-a", OLD), item("old-b", OLD), item("new-a", NEW))
    result = build_evidence_map(presented, records, bundle)
    assert result["versionAlignment"] == [{"2010": ["E1"], "2022": ["E3"]}]
    assert result["relations"] == [
        "E1 dẫn chiếu tới Điều 9 / Khoản r (không có trong evidence)",
        "E1 áp dụng cho: sinh viên chất lượng cao",
        "E2 là ngoại lệ/trường hợp riêng của E1",
        "Thuật ngữ \"học kỳ phụ\" được định nghĩa tại E3",
    ]
    assert "không liên quan" not in json.dumps(result, ensure_ascii=False)


def test_evidence_map_is_empty_without_relations_in_context() -> None:
    records, bundle = graph()
    assert build_evidence_map((item("lone", NEW),), records, bundle) == {}


def answer(plan: bool) -> str:
    body: dict[str, Any] = {"sections": [{"questionId": "Q1", "status": "ANSWERED", "claims": [
        {"text": "Điều kiện được quy định tại đây.",
         "references": [{"evidenceId": "E1", "nodeId": "child"}]}],
        "missingInformation": None}]}
    return json.dumps({"plan": ["Quy chế 2022", "Áp dụng E1"], **body} if plan else body)


def run(augmentation: AnswerAugmentation, *, plan: bool, evidence_map: dict[str, Any]) -> tuple[
        Any, list[Any], FakeJsonChatProvider]:
    schemas: list[Any] = []

    class Capture(FakeJsonChatProvider):
        async def complete_json(self, messages: Any) -> str:
            schemas.append(current_output_schema())
            return await super().complete_json(messages)

    provider = Capture(model="fake", responses=(answer(plan),))
    draft = asyncio.run(GroundedGenerator(provider, FakeSources(), compact_sources=True).generate(
        "Điều kiện là gì?", QuestionContext(), (evidence(),),
        augmentation=augmentation, evidence_map=evidence_map))
    return draft, schemas, provider


def test_graph_context_adds_the_map_and_instructions_only_when_enabled() -> None:
    evidence_map = {"relations": ["E1 áp dụng cho: sinh viên"]}
    _, _, provider = run(AnswerAugmentation(graph_context=True), plan=False,
                         evidence_map=evidence_map)
    system, user = provider.calls[0][0].content, provider.calls[0][1].content
    assert "BẢN ĐỒ CĂN CỨ" in system and "evidenceMap" in user
    _, _, legacy = run(AnswerAugmentation(), plan=False, evidence_map=evidence_map)
    assert "evidenceMap" not in legacy.calls[0][1].content
    assert "BẢN ĐỒ CĂN CỨ" not in legacy.calls[0][0].content


def test_plan_solve_schema_puts_plan_first_and_the_answer_contract_is_unchanged() -> None:
    draft, schemas, provider = run(AnswerAugmentation(plan_solve=True), plan=True,
                                   evidence_map={})
    assert list(schemas[0]["properties"])[0] == "plan"
    assert schemas[0]["required"][0] == "plan"
    assert "LẬP KẾ HOẠCH RỒI GIẢI" in provider.calls[0][0].content
    assert draft.claims[0].text == "Điều kiện được quy định tại đây."


def test_few_shot_adds_self_written_examples() -> None:
    _, _, provider = run(AnswerAugmentation(few_shot=True), plan=False, evidence_map={})
    assert "VÍ DỤ MINH HỌA (tự soạn" in provider.calls[0][0].content


def test_engine_augments_only_hierarchical_rag_routed_answers() -> None:
    from edu_law_rag.workflow.contracts import Route
    from edu_law_rag.workflow.engine import AdaptiveWorkflow

    class NoRetrieval:
        async def retrieve(self, request: Any) -> tuple[Evidence, ...]:
            return ()

    def workflow(profile: str) -> AdaptiveWorkflow:
        return AdaptiveWorkflow(provider=FakeJsonChatProvider(model="fake", responses=()),
                                retriever=NoRetrieval(), sources=FakeSources(),
                                hierarchical_rag_answer_profile=profile)

    presented = (evidence(),)
    full = workflow("FULL_V1")
    assert full._augmentation_options(Route.HYBRID_RAG, presented) == {}
    options = full._augmentation_options(Route.HIERARCHICAL_RAG, presented)
    assert options["augmentation"] == AnswerAugmentation(True, True, True)
    assert "evidence_map" not in options  # only a HierarchicalRAG retriever owns the graph
    assert workflow("LEGACY")._augmentation_options(Route.HIERARCHICAL_RAG, presented) == {}
