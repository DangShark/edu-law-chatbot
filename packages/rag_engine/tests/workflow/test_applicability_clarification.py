"""APPLICABILITY_V1 clarification (ADR-0098): proof blocks, absence of proof releases."""

from __future__ import annotations

import asyncio
import json

import pytest
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod, RetrievalRequest
from edu_law_rag.retrieval.sources import CitationMetadata
from edu_law_rag.workflow.clarification import ClarificationAgent, ClarificationProfile
from edu_law_rag.workflow.contracts import QuestionContext, Route
from edu_law_rag.workflow.engine import AdaptiveWorkflow
from edu_law_rag.workflow.question_scope import DOCUMENTS, analyze_question

RESOLVED_QUESTION = (
    "Theo Quy chế 2010, sinh viên chưa trả nợ kiểm tra bộ phận nhưng không thuộc diện "
    "buộc thôi học thì có được học tiếp không?"
)
OPEN_QUESTION = "Em đang có GPA 2,40 và muốn học chương trình thứ hai. Em có đủ điều kiện không?"
PROGRAM_RULE = (
    "Sinh viên chương trình đào tạo chất lượng cao được đăng ký chương trình thứ hai "
    "khi điểm trung bình chung đạt từ 2,50 trở lên."
)


def _evidence(document_id: str, index: int, text: str) -> Evidence:
    return Evidence(
        node_id=f"node:{document_id}:rule_{index}", document_id=document_id, text=text,
        hierarchy_path=("Synthetic",), page_start=1, page_end=1,
        retrieval_methods=(RetrievalMethod.TREE,), score=1.0,
    )


ALL_DOCS = tuple(_evidence(doc, i, PROGRAM_RULE) for i, doc in enumerate(DOCUMENTS, 1))
DOC_2010 = (_evidence(DOCUMENTS[0], 1, "Sinh viên vẫn được học tiếp ở các học kỳ kế tiếp."),)


class Retriever:
    def __init__(self, evidence: tuple[Evidence, ...]) -> None:
        self.evidence = evidence

    async def retrieve(self, request: RetrievalRequest) -> tuple[Evidence, ...]:
        return self.evidence


class Sources:
    def resolve(self, node_id: str) -> CitationMetadata:
        item = next(e for e in (*ALL_DOCS, *DOC_2010) if e.node_id == node_id)
        return CitationMetadata(
            node_id=node_id, document_id=item.document_id, document_number="X",
            document_title="X", hierarchy_path=item.hierarchy_path, excerpt=item.text,
            canonical_path="data/main_data/canonical/x.pdf",
            canonical_page_start=1, canonical_page_end=1,
        )


ROUTE = json.dumps({"route": "HYBRID_RAG", "confidence": 0.9, "reason": "DIRECT_PROVISION"})
PENDING = json.dumps(
    {"required": True, "missingSlots": ["PROGRAM"], "question": "Chương trình nào?"})
RELEASE_WITHOUT_PROOF = json.dumps({
    "required": False, "missingSlots": [], "question": None,
    "answerableConditionally": False, "requirements": [],
})


def _block(quote: str) -> str:
    return json.dumps({
        "required": True, "missingSlots": ["PROGRAM"], "question": "Bạn học chương trình nào?",
        "answerableConditionally": False,
        "requirements": [{"slot": "PROGRAM", "evidenceId": "E1",
                          "nodeId": ALL_DOCS[0].node_id, "quote": quote,
                          "reason": "Ngưỡng phụ thuộc loại chương trình."}],
    })


def _workflow(responses: tuple[str, ...], evidence: tuple[Evidence, ...],
              profile: ClarificationProfile) -> tuple[AdaptiveWorkflow, FakeJsonChatProvider]:
    provider = FakeJsonChatProvider(model="fake", responses=responses)
    workflow = AdaptiveWorkflow(
        provider=provider, retriever=Retriever(evidence), hybrid_retriever=Retriever(evidence),
        sources=Sources(), source_bound_clarification_release=True,
        clarification_profile=profile,
    )
    return workflow, provider


@pytest.mark.parametrize(
    ("question", "resolved"),
    [
        (RESOLVED_QUESTION, True),
        ("Em khóa QH-2015 có được đăng ký khóa luận không?", True),
        ("Em khóa 2012 bị điểm F thì phải làm gì?", True),
        ("So sánh Quy chế 2010, 2014 và 2022 về học kỳ phụ.", True),
        ("Em đang học ở VNU, GPA tích lũy 1,35 thì có bị cảnh báo học vụ không?", False),
    ],
)
def test_applicability_is_resolved_from_regulation_cohort_or_admission(
    question: str, resolved: bool,
) -> None:
    assert analyze_question(question, QuestionContext()).applicability_resolved is resolved


def test_resolved_applicability_skips_the_clarification_llm() -> None:
    not_required = json.dumps({"required": False, "missingSlots": [], "question": None})
    legacy, legacy_provider = _workflow(
        (not_required, ROUTE), DOC_2010, ClarificationProfile.LEGACY)
    legacy_result = asyncio.run(
        legacy.retrieve(RESOLVED_QUESTION, QuestionContext(), request_id="legacy"))
    assert legacy_result.status == "READY"
    assert len(legacy_provider.calls) == 2  # Legacy pre-gate always asks the model.

    workflow, provider = _workflow((ROUTE,), DOC_2010, ClarificationProfile.APPLICABILITY_V1)
    result = asyncio.run(workflow.retrieve(RESOLVED_QUESTION, QuestionContext(), request_id="v1"))
    assert result.status == "READY"
    assert result.evidence == DOC_2010
    assert len(provider.calls) == 1
    assert "clarification_grounding" not in result.trace.stage_timings_ms


def test_legacy_rejects_unproven_release_but_v1_accepts_it() -> None:
    """Reproduces T138 pilot-037: a correct required=false without release proof."""
    legacy, _ = _workflow((PENDING, ROUTE, RELEASE_WITHOUT_PROOF, RELEASE_WITHOUT_PROOF),
                          ALL_DOCS, ClarificationProfile.LEGACY)
    failed = asyncio.run(legacy.retrieve(OPEN_QUESTION, QuestionContext(), request_id="l"))
    assert failed.status == "ERROR"

    workflow, _ = _workflow((PENDING, ROUTE, RELEASE_WITHOUT_PROOF), ALL_DOCS,
                            ClarificationProfile.APPLICABILITY_V1)
    result = asyncio.run(workflow.retrieve(OPEN_QUESTION, QuestionContext(), request_id="v1"))
    assert result.status == "READY"
    assert result.diagnostics["clarification"]["profile"] == "APPLICABILITY_V1"
    assert result.diagnostics["clarification"]["failOpen"] is False


def test_v1_output_failure_fails_open_and_keeps_evidence() -> None:
    workflow, provider = _workflow((PENDING, ROUTE, "not json", "{}"), ALL_DOCS,
                                   ClarificationProfile.APPLICABILITY_V1)
    result = asyncio.run(workflow.retrieve(OPEN_QUESTION, QuestionContext(), request_id="f"))
    assert result.status == "READY"
    assert result.evidence == ALL_DOCS
    assert result.diagnostics["clarification"]["failOpen"] is True
    assert len(provider.calls) == 4


def test_v1_blocks_only_with_a_literal_program_quote() -> None:
    quote = "chương trình đào tạo chất lượng cao được đăng ký chương trình thứ hai"
    workflow, _ = _workflow((PENDING, ROUTE, _block(quote)), ALL_DOCS,
                            ClarificationProfile.APPLICABILITY_V1)
    result = asyncio.run(workflow.retrieve(OPEN_QUESTION, QuestionContext(), request_id="b"))
    assert result.status == "CLARIFICATION"
    assert [slot.value for slot in result.trace.missing_slots] == ["PROGRAM"]


@pytest.mark.parametrize(
    "quote",
    [
        "khi điểm trung bình chung đạt từ 2,50 trở lên",  # Literal, but no programme type.
        "sinh viên phải nêu ngành học",  # Not present in the evidence.
    ],
)
def test_v1_unproven_block_is_rejected_then_fails_open(quote: str) -> None:
    workflow, _ = _workflow((PENDING, ROUTE, _block(quote), _block(quote)), ALL_DOCS,
                            ClarificationProfile.APPLICABILITY_V1)
    result = asyncio.run(workflow.retrieve(OPEN_QUESTION, QuestionContext(), request_id="r"))
    assert result.status == "READY"
    assert result.diagnostics["clarification"]["failOpen"] is True


def test_v1_rejects_alternative_reference_resolvers() -> None:
    provider = FakeJsonChatProvider(model="fake", responses=())
    with pytest.raises(ValueError, match="APPLICABILITY_V1"):
        ClarificationAgent(provider, source_bound_release=True, sources=Sources(),
                           source_reference_clarification=True,
                           profile=ClarificationProfile.APPLICABILITY_V1)


def test_route_is_unaffected_by_profile() -> None:
    workflow, _ = _workflow((ROUTE,), DOC_2010, ClarificationProfile.APPLICABILITY_V1)
    result = asyncio.run(workflow.retrieve(RESOLVED_QUESTION, QuestionContext(), request_id="x"))
    assert result.trace.initial_route is Route.HYBRID_RAG


def test_with_clarification_responses_off_a_proven_block_answers_conditionally() -> None:
    """T164-F (user 08/11): the served system never asks back — the same proven block that
    returns CLARIFICATION continues to an answer, with the missing slots in the trace."""
    quote = "chương trình đào tạo chất lượng cao được đăng ký chương trình thứ hai"
    provider = FakeJsonChatProvider(model="fake", responses=(PENDING, ROUTE, _block(quote)))
    workflow = AdaptiveWorkflow(
        provider=provider, retriever=Retriever(ALL_DOCS), hybrid_retriever=Retriever(ALL_DOCS),
        sources=Sources(), source_bound_clarification_release=True,
        clarification_profile=ClarificationProfile.APPLICABILITY_V1,
        clarification_response=False,
    )
    result = asyncio.run(workflow.retrieve(OPEN_QUESTION, QuestionContext(), request_id="off"))
    assert result.status == "READY"
    assert [slot.value for slot in result.trace.missing_slots] == ["PROGRAM"]
    assert result.trace.clarification_required is False
