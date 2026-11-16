"""ADR-0125 B4 in the workflow (served by ADR-0130): structural packing on every branch."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest
from edu_law_rag.providers.chat import ProviderSettingsError
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod, RetrievalRequest
from edu_law_rag.retrieval.sources import CitationMetadata
from edu_law_rag.workflow.contracts import QuestionContext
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


def workflow(provider: FakeJsonChatProvider, packing: bool) -> AdaptiveWorkflow:
    return AdaptiveWorkflow(
        provider=provider, retriever=Retriever(HIERARCHY), hybrid_retriever=Retriever(HYBRID),
        sources=Sources(), answer_profile=GroundedAnswerProfile.COMPACT_V2,
        answer_context_bytes=24000,
        structural_packing=Sources() if packing else None)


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


def test_the_flag_is_validated_and_served_as_adr_0130_sets_it(tmp_path: Path) -> None:
    with pytest.raises(ProviderSettingsError, match="Invalid ADAPTIVE_STRUCTURAL_PACKING"):
        build_workflow_runtime(tmp_path, {"ADAPTIVE_STRUCTURAL_PACKING": "ON"})
    assert RESEARCH_PROFILE_ENVIRONMENT["ADAPTIVE_STRUCTURAL_PACKING"] == "V1"
