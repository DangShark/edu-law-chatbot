"""Post-retrieval clarification must justify missing facts from supplied evidence.

All questions and source excerpts here are synthetic contract fixtures, not
benchmark cases or assertions about any real regulation.
"""

from __future__ import annotations

import asyncio
import json
from typing import Any

import pytest
from edu_law_rag.providers.chat import ProviderResponseCode, ProviderResponseError
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod, RetrievalRequest
from edu_law_rag.workflow.clarification import ClarificationAgent, ClarificationDecision
from edu_law_rag.workflow.contracts import ContextSlot, QuestionContext, Route
from edu_law_rag.workflow.engine import AdaptiveWorkflow
from edu_law_rag.workflow.question_scope import DOCUMENTS


def _evidence() -> tuple[Evidence, ...]:
    return (
        Evidence(
            node_id="synthetic-clause",
            document_id="synthetic-document",
            text=(
                "Synthetic condition: the applicable admission route depends on the program. "
                "A student may receive a conditional explanation for each program."
            ),
            hierarchy_path=("Synthetic document", "Synthetic clause"),
            page_start=1,
            page_end=1,
            retrieval_methods=(RetrievalMethod.TREE,),
            score=1.0,
        ),
    )


def _pending(context: QuestionContext | None = None) -> ClarificationDecision:
    return ClarificationDecision(
        required=True,
        missing_slots=(ContextSlot.PROGRAM,),
        question="Bạn học chương trình nào?",
        normalized_context=context or QuestionContext(),
    )


def _payload(*, required: bool, conditional: bool) -> dict[str, Any]:
    return {
        "required": required,
        "missingSlots": ["PROGRAM"] if required else [],
        "question": "Bạn học chương trình nào?" if required else None,
        "answerableConditionally": conditional,
        "requirements": (
            [
                {
                    "slot": "PROGRAM",
                    "evidenceId": "E1",
                    "nodeId": "synthetic-clause",
                    "quote": "the applicable admission route depends on the program",
                    "reason": "The requested individual route depends on this unsupplied fact.",
                }
            ]
            if required
            else []
        ),
    }


def _resolve(
    payload: dict[str, Any],
    question: str = "Hãy xác định lộ trình tuyển sinh phù hợp riêng với tôi.",
    context: QuestionContext | None = None,
) -> tuple[ClarificationDecision, FakeJsonChatProvider]:
    context = context or QuestionContext()
    # Invalid output is repeated through the bounded correction attempt;
    # successful first attempts still consume exactly one response.
    provider = FakeJsonChatProvider(model="fake", responses=(json.dumps(payload),) * 2)
    decision = asyncio.run(
        ClarificationAgent(provider).resolve(question, context, _evidence(), _pending(context))
    )
    return decision, provider


@pytest.mark.parametrize(
    "question",
    [
        "Mỗi loại chương trình có lộ trình tuyển sinh ra sao?",
        "Tôi muốn xem các trường hợp tuyển sinh thay vì chọn ngay một lộ trình.",
        "Chưa xác định chương trình, bạn có thể giải thích riêng từng khả năng không?",
    ],
)
def test_conditional_explanation_releases_pending_clarification(question: str) -> None:
    decision, provider = _resolve(_payload(required=False, conditional=True), question)

    assert decision.required is False
    assert decision.missing_slots == ()
    assert decision.question is None
    assert len(provider.calls) == 1
    supplied_prompt = provider.calls[0][-1].content
    assert _evidence()[0].text in supplied_prompt
    assert "synthetic-clause" in supplied_prompt


def test_known_program_is_preserved_without_reasking() -> None:
    context = QuestionContext(program="Synthetic evening program")
    decision, provider = _resolve(_payload(required=False, conditional=False), context=context)

    assert decision.required is False
    assert decision.normalized_context.program == context.program
    assert context.program in provider.calls[0][-1].content


def test_source_grounded_individual_eligibility_keeps_essential_clarification() -> None:
    decision, _ = _resolve(_payload(required=True, conditional=False))

    assert decision.required is True
    assert decision.missing_slots == (ContextSlot.PROGRAM,)
    assert decision.question == "Bạn học chương trình nào?"


@pytest.mark.parametrize("defect", ["evidence", "node", "quote", "slot", "unjustified"])
def test_missing_slot_requires_valid_evidence_reference_and_exact_quote(defect: str) -> None:
    payload = _payload(required=True, conditional=False)
    requirement = payload["requirements"][0]
    if defect == "evidence":
        requirement["evidenceId"] = "E9"
    elif defect == "node":
        requirement["nodeId"] = "unretrieved-node"
    elif defect == "quote":
        requirement["quote"] = "Invented condition that is absent from the retrieved source."
    elif defect == "slot":
        requirement["slot"] = "PERIOD"
    else:
        payload["requirements"] = []

    with pytest.raises(ProviderResponseError) as raised:
        _resolve(payload)
    assert raised.value.code is ProviderResponseCode.INVALID_JSON


def test_required_clarification_cannot_also_claim_conditional_answer_is_available() -> None:
    with pytest.raises(ProviderResponseError) as raised:
        _resolve(_payload(required=True, conditional=True))
    assert raised.value.code is ProviderResponseCode.INVALID_JSON


def test_source_grounding_does_not_allow_asking_a_known_slot() -> None:
    with pytest.raises(ProviderResponseError) as raised:
        _resolve(
            _payload(required=True, conditional=False),
            context=QuestionContext(program="Synthetic evening program"),
        )
    assert raised.value.code is ProviderResponseCode.INVALID_JSON


@pytest.mark.parametrize(
    "question",
    [
        "Tôi có đủ điều kiện chuyển ngành không? Đừng chỉ xét điều kiện năm học.",
        "Tôi có thể chuyển ngành không? Không chỉ xét điều kiện điểm trung bình.",
    ],
)
def test_negated_limited_condition_does_not_bypass_personal_slot_analysis(question):
    provider = FakeJsonChatProvider(
        model="fake",
        responses=(
            '{"required":true,"missingSlots":["PROGRAM"],"question":"Bạn học chương trình nào?"}',
        ),
    )
    pending = asyncio.run(ClarificationAgent(provider).evaluate(question, QuestionContext()))
    assert pending.required
    assert len(provider.calls) == 1


def test_post_retrieval_review_keeps_explicit_multi_document_scope():
    context = QuestionContext(cohort_code="QH2022", document_id=DOCUMENTS[2])
    decision, provider = _resolve(
        _payload(required=False, conditional=True),
        question="Em có bị cảnh báo học vụ không? Đối chiếu quy chế 2010, 2014 và 2022.",
        context=context,
    )
    assert not decision.required
    assert decision.normalized_context == context
    data = json.loads(provider.calls[0][-1].content)
    assert data["documentScope"] == list(DOCUMENTS)


@pytest.mark.parametrize(
    ("slot", "attribute", "value"),
    [
        ("SUBJECT", "subject", "Synthetic student"),
        ("PROGRAM", "program", "Synthetic program"),
        ("DOCUMENT", "document_id", DOCUMENTS[2]),
        ("COHORT", "cohort_code", "QH2022"),
        ("ADMISSION_YEAR", "admission_year", 2022),
        ("PERIOD", "period", "Synthetic second term"),
    ],
)
def test_grounding_cannot_request_any_context_slot_already_known(slot, attribute, value):
    payload = _payload(required=True, conditional=False)
    payload["missingSlots"] = [slot]
    payload["requirements"][0]["slot"] = slot
    with pytest.raises(ProviderResponseError) as raised:
        _resolve(payload, context=QuestionContext.model_validate({attribute: value}))
    assert raised.value.code is ProviderResponseCode.INVALID_JSON


@pytest.mark.parametrize("route", [Route.HYBRID_RAG, Route.HIERARCHICAL_RAG])
@pytest.mark.parametrize("has_evidence", [True, False])
def test_personal_question_retrieves_before_grounded_clarification(route, has_evidence):
    class Retriever:
        def __init__(self):
            self.calls: list[RetrievalRequest] = []

        async def retrieve(self, request: RetrievalRequest) -> tuple[Evidence, ...]:
            self.calls.append(request)
            return (
                tuple(item.model_copy(update={"document_id": DOCUMENTS[2]}) for item in _evidence())
                if has_evidence else ()
            )

    class Sources:
        def resolve(self, node_id):
            from edu_law_rag.retrieval.sources import CitationMetadata

            assert node_id == "synthetic-clause"
            return CitationMetadata(
                node_id=node_id, document_number="Synthetic", document_title="Synthetic",
                hierarchy_path=("Synthetic",),
                canonical_path="data/main_data/canonical/synthetic.pdf",
                excerpt=_evidence()[0].text, document_id=DOCUMENTS[2],
                canonical_page_start=1, canonical_page_end=1,
            )

    responses = (
        _pending().model_dump_json(by_alias=True),
        json.dumps({"route": route.value, "confidence": 0.99, "reason": "DIRECT_PROVISION"}),
    ) + ((json.dumps(_payload(required=True, conditional=False)),) if has_evidence else ())
    provider = FakeJsonChatProvider(model="fake", responses=responses)
    retriever = Retriever()
    workflow = AdaptiveWorkflow(
        provider=provider, retriever=retriever, hybrid_retriever=retriever, sources=Sources()
    )
    result = asyncio.run(
        workflow.retrieve(
            "Sinh viên B có đủ điều kiện đăng ký học không?",
            QuestionContext(document_id=DOCUMENTS[2]), request_id="synthetic-personal",
        )
    )
    assert retriever.calls
    assert len(provider.calls) == (3 if has_evidence else 2)
    assert result.status == ("CLARIFICATION" if has_evidence else "ABSTENTION")
    assert result.trace.clarification_required is has_evidence
    assert result.trace.initial_route is route
    assert "generation" not in result.trace.stage_timings_ms
