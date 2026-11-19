"""ADR-0125 B4 in the workflow: every branch under ADR-0130 ("V1"), the Hierarchical branch
only under ADR-0131 ("HIERARCHICAL_V1", served from 17/11)."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest
from edu_law_rag.providers.chat import ProviderSettingsError
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.retrieval.bookrag.retriever import BookRAGRetriever, PreparedRetrieval
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod, RetrievalRequest
from edu_law_rag.retrieval.sources import CitationMetadata
from edu_law_rag.workflow.contracts import QuestionContext, Route
from edu_law_rag.workflow.engine import AdaptiveWorkflow
from edu_law_rag.workflow.evidence_selection import ReasoningMode
from edu_law_rag.workflow.grounded import GroundedAnswerProfile
from edu_law_rag.workflow.runtime import RESEARCH_PROFILE_ENVIRONMENT, build_workflow_runtime

DOC = "vnu_qd_3626_2022"
P = f"node:{DOC}:attached_regulation"


def unit(node_id: str, text: str) -> Evidence:
    return Evidence(node_id=node_id, document_id=DOC, text=text, hierarchy_path=("x",),
                    page_start=1, page_end=1, retrieval_methods=(RetrievalMethod.DENSE,),
                    score=1.0)


HYBRID = (unit(f"{P}:article_5:clause_2", "2. Quy định chính của Điều 5."),)
HIERARCHY = (unit(f"{P}:article_9:clause_1", "1. Ngoại lệ nằm ở Điều 9."),)
LEAD = f"{P}:article_5"


class Retriever:
    def __init__(self, pack: tuple[Evidence, ...]) -> None:
        self.pack = pack

    async def retrieve(self, request: RetrievalRequest) -> tuple[Evidence, ...]:
        return self.pack


class Sources:
    def _meta(self, node_id: str, text: str, covered: tuple[str, ...] = ()) -> CitationMetadata:
        return CitationMetadata(
            node_id=node_id, document_id=DOC, document_number="3626/2022",
            document_title="Quy chế", hierarchy_path=("Điều",), excerpt=text,
            canonical_path="data/main_data/canonical/3626.pdf", canonical_page_start=1,
            canonical_page_end=1, covered_node_ids=covered)

    def resolve(self, node_id: str) -> CitationMetadata:
        if node_id == LEAD:
            return self._meta(LEAD, "Điều 5. Phạm vi.\n2. Quy định chính của Điều 5.",
                              (LEAD, f"{P}:article_5:clause_2"))
        known = {item.node_id: item.text for item in (*HYBRID, *HIERARCHY)}
        return self._meta(node_id, known.get(node_id, "Văn bản."))

    def resolve_own(self, node_id: str) -> CitationMetadata:
        return self._meta(node_id, "Điều 5. Chỉ áp dụng cho chương trình chuẩn.")

    def resolve_group(self, root_node_id: str, node_ids: tuple[str, ...]) -> CitationMetadata:
        return self._meta(root_node_id, "Văn bản.", node_ids)

    def article_for(self, node_id: str) -> str | None:
        return LEAD if node_id.startswith(LEAD) else None


def draft(text: str) -> str:
    return json.dumps({"sections": [{"questionId": "Q1", "status": "ANSWERED", "claims": [
        {"text": text, "references": [{"evidenceId": "E1", "nodeId": HYBRID[0].node_id}]}],
        "missingInformation": None}]}, ensure_ascii=False)


SUPPORTED = ('{"claims":[{"supported":true}],"complete":true,"applicable":true,'
             '"granular":true}')
ROUTE = '{"route":"HYBRID_RAG","confidence":0.9,"reason":"DIRECT_PROVISION"}'
CLARIFY = '{"required":false,"missingSlots":[],"question":null}'


HIER_ROUTE = '{"route":"HIERARCHICAL_RAG","confidence":0.9,"reason":"MULTI_PROVISION"}'
HIERARCHICAL_ONLY = frozenset({Route.HIERARCHICAL_RAG})


def workflow(provider: FakeJsonChatProvider, packing: bool,
             routes: frozenset[Route] | None = None,
             hierarchy: tuple[Evidence, ...] = HIERARCHY) -> AdaptiveWorkflow:
    return AdaptiveWorkflow(
        provider=provider, retriever=Retriever(hierarchy), hybrid_retriever=Retriever(HYBRID),
        sources=Sources(), answer_profile=GroundedAnswerProfile.COMPACT_V2,
        answer_context_bytes=24000,
        structural_packing=Sources() if packing else None,
        structural_packing_routes=routes)


def answer_evidence(provider: FakeJsonChatProvider) -> list[str]:
    calls = [call for call in provider.calls if '"repairFeedback"' in call[1].content]
    return [item["nodeId"] for item in json.loads(calls[0][1].content)["evidence"]]


def run(flow: AdaptiveWorkflow) -> object:
    return asyncio.run(flow.run("Em có được không?", QuestionContext(document_id=DOC),
                                request_id="pk", reasoning_mode=ReasoningMode.DEEP))


def test_packing_appends_the_article_lead_after_the_ranked_units() -> None:
    provider = FakeJsonChatProvider(model="fake", responses=(
        CLARIFY, ROUTE, draft("Được."), SUPPORTED, SUPPORTED))
    result = run(workflow(provider, packing=True))
    assert result.response.type == "ANSWER"  # type: ignore[attr-defined]

    assert answer_evidence(provider) == [HYBRID[0].node_id, LEAD]
    trace = result.response.trace  # type: ignore[attr-defined]
    assert trace.structural_packing == {"added": [LEAD], "trimmed": []}


def test_packing_off_keeps_the_ranked_units_and_the_trace_shape() -> None:
    provider = FakeJsonChatProvider(model="fake", responses=(
        CLARIFY, ROUTE, draft("Được."), SUPPORTED, SUPPORTED))
    result = run(workflow(provider, packing=False))
    assert result.response.type == "ANSWER"  # type: ignore[attr-defined]

    assert answer_evidence(provider) == [HYBRID[0].node_id]
    trace = result.response.trace  # type: ignore[attr-defined]
    assert trace.structural_packing is None
    assert "structuralPacking" not in trace.model_dump(by_alias=True)


def test_hierarchical_only_packing_leaves_a_hybrid_answer_flat() -> None:
    provider = FakeJsonChatProvider(model="fake", responses=(
        CLARIFY, ROUTE, draft("Được."), SUPPORTED, SUPPORTED))
    result = run(workflow(provider, packing=True, routes=HIERARCHICAL_ONLY))
    assert result.response.type == "ANSWER"  # type: ignore[attr-defined]

    assert answer_evidence(provider) == [HYBRID[0].node_id]
    assert result.response.trace.structural_packing is None  # type: ignore[attr-defined]


def test_hierarchical_only_packing_still_packs_the_hierarchical_branch() -> None:
    provider = FakeJsonChatProvider(model="fake", responses=(
        CLARIFY, HIER_ROUTE, draft("Được."), SUPPORTED, SUPPORTED))
    result = run(workflow(provider, packing=True, routes=HIERARCHICAL_ONLY, hierarchy=HYBRID))
    assert result.response.type == "ANSWER"  # type: ignore[attr-defined]
    assert result.response.route is Route.HIERARCHICAL_RAG  # type: ignore[attr-defined]

    assert answer_evidence(provider) == [HYBRID[0].node_id, LEAD]
    trace = result.response.trace  # type: ignore[attr-defined]
    assert trace.structural_packing == {"added": [LEAD], "trimmed": []}


def test_the_flag_is_validated_and_served_as_adr_0131_sets_it(tmp_path: Path) -> None:
    with pytest.raises(ProviderSettingsError, match="Invalid ADAPTIVE_STRUCTURAL_PACKING"):
        build_workflow_runtime(tmp_path, {"ADAPTIVE_STRUCTURAL_PACKING": "ON"})
    assert RESEARCH_PROFILE_ENVIRONMENT["ADAPTIVE_STRUCTURAL_PACKING"] == "HIERARCHICAL_V1"


def test_the_validated_plan_reaches_the_trace_and_hybrid_keeps_its_shape() -> None:
    from edu_law_rag.workflow.contracts import WorkflowTrace
    from edu_law_rag.workflow.engine import _with_retrieval_plan

    plain = WorkflowTrace()
    assert _with_retrieval_plan(plain, {}) is plain
    assert "retrievalPlan" not in plain.model_dump(by_alias=True)
    planned = _with_retrieval_plan(plain, {"validatedPlan": {
        "category": "MULTI_HOP", "intent": "APPLY", "subqueries": ["q"], "entities": [],
        "text_seeds": ["f1"], "articles": ["ignored"]}})
    assert planned.retrieval_plan == {"category": "MULTI_HOP", "intent": "APPLY",
                                      "subqueries": ["q"], "entities": [], "text_seeds": ["f1"]}


# F46.3 (18/11): with ADAPTIVE_STRUCTURAL_PACKING_GRAPH=KEEP_V1 B4 never trims a walked unit.

WALKED = f"{P}:article_17:clause_2"
TAIL = tuple(unit(f"{P}:article_3{i}", f"Đơn vị {i}. " + "x" * 300) for i in range(6))
WALKED_PACK = (HYBRID[0], *TAIL, unit(WALKED, "2. Năm đào tạo. " + "y" * 300))


class PreparedRetriever(BookRAGRetriever):
    """The Hierarchical pack with the walk's origins, as BookRAGRetriever reports them."""

    def __init__(self) -> None:  # no operators: the pack and diagnostics are fixed
        self.relations = None

    async def retrieve_prepared(self, request: RetrievalRequest) -> PreparedRetrieval:
        return PreparedRetrieval(
            evidence=WALKED_PACK, candidate_ids=tuple(e.node_id for e in WALKED_PACK),
            context_bytes=0, plan_category="MULTI_HOP",
            diagnostics={"bookIndexRelations": {WALKED: "GRAPH_V3:REQUIRES:1"}})


def keep_graph_run(keep: bool) -> tuple[list[str], dict[str, object]]:
    provider = FakeJsonChatProvider(model="fake", responses=(
        CLARIFY, HIER_ROUTE, draft("Được."), SUPPORTED, SUPPORTED))
    budget = sum(len(e.text.encode()) for e in WALKED_PACK) + 20
    flow = AdaptiveWorkflow(
        provider=provider, retriever=PreparedRetriever(), hybrid_retriever=Retriever(HYBRID),
        sources=Sources(), answer_profile=GroundedAnswerProfile.COMPACT_V2,
        answer_context_bytes=budget, structural_packing=Sources(),
        structural_packing_routes=HIERARCHICAL_ONLY, structural_packing_keeps_graph=keep)
    result = run(flow)
    assert result.response.route is Route.HIERARCHICAL_RAG  # type: ignore[attr-defined]
    return answer_evidence(provider), result.response.trace.structural_packing  # type: ignore[attr-defined]


def test_keep_graph_protects_the_walked_unit_from_the_b4_trim() -> None:
    plain, plain_trace = keep_graph_run(keep=False)
    assert WALKED not in plain and plain_trace["trimmed"][0] == WALKED  # type: ignore[index]

    kept, kept_trace = keep_graph_run(keep=True)
    assert WALKED in kept and LEAD in kept
    assert WALKED not in kept_trace["trimmed"]  # type: ignore[operator]
    assert kept_trace["trimmed"][0] == TAIL[-1].node_id  # type: ignore[index]


def test_the_f46_flags_are_validated_and_served_as_adr_0132_sets_them(tmp_path: Path) -> None:
    assert RESEARCH_PROFILE_ENVIRONMENT["ADAPTIVE_STRUCTURAL_PACKING_GRAPH"] == "KEEP_V1"
    assert RESEARCH_PROFILE_ENVIRONMENT["ADAPTIVE_GRAPH_CHAIN_DIRECTION"] == "BOTH_V1"
    for key in ("ADAPTIVE_STRUCTURAL_PACKING_GRAPH", "ADAPTIVE_GRAPH_CHAIN_DIRECTION"):
        with pytest.raises(ProviderSettingsError, match=f"Invalid {key}"):
            build_workflow_runtime(tmp_path, {key: "ON"})
    with pytest.raises(ProviderSettingsError, match="needs ADAPTIVE_STRUCTURAL_PACKING"):
        build_workflow_runtime(tmp_path, {"ADAPTIVE_STRUCTURAL_PACKING_GRAPH": "KEEP_V1"})
    with pytest.raises(ProviderSettingsError, match="needs GRAPH_NATIVE_V1"):
        build_workflow_runtime(tmp_path, {"ADAPTIVE_GRAPH_CHAIN_DIRECTION": "BOTH_V1"})


def test_the_hierarchical_pack_reaches_the_trace_and_hybrid_keeps_its_shape() -> None:
    """F49.2a: the trace lists the pack before the budget cut, with the walk's origin."""
    provider = FakeJsonChatProvider(model="fake", responses=(
        CLARIFY, HIER_ROUTE, draft("Được."), SUPPORTED, SUPPORTED))
    budget = sum(len(e.text.encode()) for e in WALKED_PACK) + 20
    flow = AdaptiveWorkflow(
        provider=provider, retriever=PreparedRetriever(), hybrid_retriever=Retriever(HYBRID),
        sources=Sources(), answer_profile=GroundedAnswerProfile.COMPACT_V2,
        answer_context_bytes=budget, structural_packing=Sources(),
        structural_packing_routes=HIERARCHICAL_ONLY, structural_packing_keeps_graph=True)
    trace = run(flow).response.trace  # type: ignore[attr-defined]

    units = trace.hierarchical_pack["units"]
    assert [u["nodeId"] for u in units if u["origin"] != "B4"] == [e.node_id for e in WALKED_PACK]
    walked = next(u for u in units if u["nodeId"] == WALKED)
    assert walked["origin"] == "GRAPH_V3:REQUIRES:1" and walked["kept"]
    assert [u["nodeId"] for u in units if u["origin"] == "B4"] == [LEAD]
    assert next(u for u in units if u["nodeId"] == TAIL[-1].node_id)["kept"] is False

    provider = FakeJsonChatProvider(model="fake", responses=(
        CLARIFY, ROUTE, draft("Được."), SUPPORTED, SUPPORTED))
    hybrid = run(workflow(provider, packing=True)).response.trace  # type: ignore[attr-defined]
    assert hybrid.hierarchical_pack is None
    assert "hierarchicalPack" not in hybrid.model_dump(by_alias=True)


def test_the_retrieval_boundary_returns_the_pre_cut_hierarchical_pack() -> None:
    """F49.2a: packing variants replay on the pack the branch built, before the budget cut."""
    budget = sum(len(e.text.encode()) for e in WALKED_PACK) // 2
    flow = AdaptiveWorkflow(
        provider=FakeJsonChatProvider(model="fake", responses=()), retriever=PreparedRetriever(),
        hybrid_retriever=Retriever(HYBRID), sources=Sources(),
        answer_profile=GroundedAnswerProfile.COMPACT_V2, answer_context_bytes=budget)
    hier = asyncio.run(flow.retrieve("Em có được không?", QuestionContext(document_id=DOC),
                                     request_id="pk", bookrag_only=True))
    pack = hier.diagnostics["hierarchicalPackEvidence"]
    assert [Evidence.model_validate(e).node_id for e in pack] == [e.node_id for e in WALKED_PACK]
    assert len(hier.evidence) < len(pack)  # the answer context is the cut pack

    hybrid = asyncio.run(flow.retrieve("Em có được không?", QuestionContext(document_id=DOC),
                                       request_id="pk", hybrid_only=True))
    assert "hierarchicalPackEvidence" not in hybrid.diagnostics
