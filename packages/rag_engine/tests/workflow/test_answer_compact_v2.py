"""GroundedAnswerProfile.COMPACT_V2 (ADR-0098): compact sources, no semantic-only veto."""

from __future__ import annotations

import asyncio
import json

from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod, RetrievalRequest
from edu_law_rag.retrieval.sources import CitationMetadata
from edu_law_rag.workflow.contracts import QuestionContext, VerificationStatus
from edu_law_rag.workflow.engine import AdaptiveWorkflow
from edu_law_rag.workflow.grounded import GroundedAnswerProfile

CHILD = ("a) Có đơn đề nghị gửi thủ trưởng đơn vị đào tạo trong thời hạn quy định, kèm "
         "minh chứng hợp lệ về kết quả học tập và xác nhận của cố vấn học tập.")
PARENT = Evidence(
    node_id="node-p", document_id="vnu_qd_3626_2022",
    text="1. Sinh viên được xét khi đủ điều kiện X.\n" + CHILD,
    covered_node_ids=("node-p", "node-p:a"), hierarchy_path=("Điều 5", "Khoản 1"),
    page_start=5, page_end=5, retrieval_methods=(RetrievalMethod.DENSE,), score=1.0,
)
EXCERPTS = {"node-p": PARENT.text, "node-p:a": CHILD}
NO_CLARIFICATION = '{"required":false,"missingSlots":[],"question":null}'
HYBRID = '{"route":"HYBRID_RAG","confidence":0.9,"reason":"DIRECT_PROVISION"}'
DRAFT = json.dumps({"sections": [{"questionId": "Q1", "status": "ANSWERED", "claims": [
    {"text": "Sinh viên được xét khi đủ điều kiện X.",
     "references": [{"evidenceId": "E1", "nodeId": "node-p"}]}]}]})
UNSUPPORTED = '{"claims":[{"supported":false}],"complete":true,"applicable":true,"granular":true}'


class Retriever:
    async def retrieve(self, request: RetrievalRequest) -> tuple[Evidence, ...]:
        return (PARENT,)


class Sources:
    def resolve(self, node_id: str) -> CitationMetadata:
        return CitationMetadata(
            node_id=node_id, document_id=PARENT.document_id, document_number="3626/2022",
            document_title="Quy chế", hierarchy_path=("Điều 5",), excerpt=EXCERPTS[node_id],
            canonical_path="data/main_data/canonical/3626.pdf",
            canonical_page_start=5, canonical_page_end=5,
        )


def _run(profile: GroundedAnswerProfile) -> tuple[object, FakeJsonChatProvider]:
    responses = (NO_CLARIFICATION, HYBRID, DRAFT, UNSUPPORTED, DRAFT, UNSUPPORTED,
                 DRAFT, UNSUPPORTED)
    provider = FakeJsonChatProvider(model="fake", responses=responses)
    workflow = AdaptiveWorkflow(provider=provider, retriever=Retriever(),
                                hybrid_retriever=Retriever(), sources=Sources(),
                                answer_profile=profile)
    response = asyncio.run(workflow.answer(
        "Khi nào sinh viên được xét?", QuestionContext(document_id="vnu_qd_3626_2022"),
        request_id="v2"))
    return response, provider


def test_legacy_abstains_after_semantic_veto() -> None:
    response, _ = _run(GroundedAnswerProfile.LEGACY)
    assert response.type == "ABSTENTION"  # type: ignore[attr-defined]


def test_compact_v2_keeps_deterministically_valid_draft_with_fail_status() -> None:
    response, provider = _run(GroundedAnswerProfile.COMPACT_V2)
    assert response.type == "ANSWER"  # type: ignore[attr-defined]
    trace = response.trace  # type: ignore[attr-defined]
    assert trace.first_verification is VerificationStatus.FAIL
    assert trace.final_verification is VerificationStatus.FAIL
    assert trace.repair_attempted is True
    assert len(provider.calls) == 8


def test_compact_v2_sends_child_anchor_instead_of_repeated_excerpt() -> None:
    _, legacy = _run(GroundedAnswerProfile.LEGACY)
    _, compact = _run(GroundedAnswerProfile.COMPACT_V2)
    legacy_payload = json.loads(legacy.calls[2][1].content)
    compact_payload = json.loads(compact.calls[2][1].content)
    legacy_child = legacy_payload["evidence"][0]["citableSources"][0]
    compact_child = compact_payload["evidence"][0]["citableSources"][0]
    assert legacy_child["excerpt"] == CHILD
    assert "excerpt" not in compact_child and compact_child["startsWith"] == CHILD[:120]
    assert "startsWith" in compact.calls[2][0].content
    assert len(compact.calls[2][1].content) < len(legacy.calls[2][1].content)
