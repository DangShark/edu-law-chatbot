"""A bare ready flag must not erase unresolved personal applicability.

These synthetic rules are not gold cases or claims about the actual corpus.
They isolate transport/contract behavior; fake verdicts are not semantic accuracy.
"""

from __future__ import annotations

import asyncio
import json
from typing import Any

import pytest
from edu_law_rag.providers.chat import ProviderResponseCode, ProviderResponseError
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod, RetrievalRequest
from edu_law_rag.retrieval.sources import CitationMetadata
from edu_law_rag.workflow.clarification import ClarificationAgent, ClarificationDecision
from edu_law_rag.workflow.contracts import ContextSlot, QuestionContext, Route, VerificationStatus
from edu_law_rag.workflow.engine import AdaptiveWorkflow
from edu_law_rag.workflow.grounded import GroundedGenerator
from edu_law_rag.workflow.question_scope import DOCUMENTS
from edu_law_rag.workflow.verification import CitationVerifier


def _evidence(slot: ContextSlot) -> tuple[Evidence, ...]:
    rules = {
        ContextSlot.PERIOD: (
            "Synthetic rule: a GPA below 1.40 triggers warning in the first study year; "
            "a GPA below 2.10 triggers warning in the second study year."
        ),
        ContextSlot.COHORT: (
            "Synthetic rule: transfer is permitted for cohort Delta, "
            "but transfer is prohibited for cohort Lambda."
        ),
    }
    return (Evidence(
        node_id="synthetic-applicability-clause",
        document_id="synthetic-source",
        text=rules[slot],
        hierarchy_path=("Synthetic regulation", "Applicability"),
        page_start=1, page_end=1,
        retrieval_methods=(RetrievalMethod.TREE,), score=1.0,
    ),)


def _pending(slot: ContextSlot, context: QuestionContext) -> ClarificationDecision:
    return ClarificationDecision(
        required=True, missing_slots=(slot,),
        question="Bạn đang học năm thứ mấy?" if slot is ContextSlot.PERIOD
        else "Bạn thuộc khóa tuyển sinh nào?",
        normalized_context=context,
    )


def _ready(*, conditional: bool = False) -> dict[str, Any]:
    return {
        "required": False, "missingSlots": [], "question": None,
        "answerableConditionally": conditional, "requirements": [], "release": None,
    }


def _required(slot: ContextSlot, context: QuestionContext) -> dict[str, Any]:
    pending = _pending(slot, context)
    return {
        **pending.model_dump(mode="json", by_alias=True),
        "answerableConditionally": False,
        "release": None,
        "requirements": [{
            "slot": slot.value, "evidenceId": "E1",
            "nodeId": _evidence(slot)[0].node_id,
            "quote": _evidence(slot)[0].text,
            "reason": "Different values of the unresolved fact change this personal result.",
        }],
    }


@pytest.mark.parametrize(
    ("slot", "question"),
    [
        (ContextSlot.PERIOD, "Em có GPA 1,80. Em có bị cảnh báo học vụ không?"),
        (ContextSlot.COHORT, "Sinh viên B có được chuyển ngành không?"),
        (ContextSlot.PERIOD, "Hãy xác định lộ trình tuyển sinh phù hợp riêng với tôi."),
        (ContextSlot.PERIOD,
         "Em có GPA 1,80. Đừng liệt kê từng trường hợp; hãy kết luận em có bị cảnh báo không?"),
    ],
)
@pytest.mark.parametrize("conditional", [False, True])
def test_bare_ready_is_corrected_before_missing_personal_fact_can_be_erased(
    slot, question, conditional,
):
    context = QuestionContext(document_id="synthetic-source")
    provider = FakeJsonChatProvider(model="fake", responses=(
        json.dumps(_ready(conditional=conditional)), json.dumps(_required(slot, context)),
    ))
    decision = asyncio.run(ClarificationAgent(provider, source_bound_release=True).resolve(
        question, context, _evidence(slot), _pending(slot, context),
    ))

    assert decision.required is True
    assert decision.missing_slots == (slot,)
    assert decision.normalized_context == context
    assert len(provider.calls) == 2


@pytest.mark.parametrize(
    "question",
    [
        "Ngưỡng cảnh báo học vụ theo từng năm học là bao nhiêu?",
        "Điểm nào được học cải thiện theo các quy chế?",
        "Những học phần nào không tính vào điểm trung bình?",
    ],
)
def test_undated_regulatory_lookup_remains_unblocked_and_keeps_full_scope(question):
    provider = FakeJsonChatProvider(model="fake", responses=())
    decision = asyncio.run(ClarificationAgent(provider).evaluate(question, QuestionContext()))

    assert decision.required is False
    assert decision.normalized_context.document_id is None
    assert provider.calls == ()
    from edu_law_rag.workflow.question_scope import analyze_question

    assert analyze_question(question, decision.normalized_context).document_ids == DOCUMENTS


def test_personal_paraphrase_is_analyzed_even_when_legacy_eligibility_regex_misses():
    provider = FakeJsonChatProvider(model="fake", responses=(
        _pending(ContextSlot.COHORT, QuestionContext()).model_dump_json(by_alias=True),
    ))
    decision = asyncio.run(ClarificationAgent(provider, source_bound_release=True).evaluate(
        "Tôi chuyển ngành được chứ?", QuestionContext(),
    ))

    assert decision.required is True
    assert decision.missing_slots == (ContextSlot.COHORT,)
    assert len(provider.calls) == 1


@pytest.mark.parametrize(
    "question",
    [
        "Tôi muốn biết điểm nào được học cải thiện theo các quy chế.",
        "Em muốn tra cứu ngưỡng cảnh báo học vụ theo từng năm học.",
    ],
)
def test_first_person_word_alone_does_not_force_a_missing_fact_or_choose_one_regulation(question):
    provider = FakeJsonChatProvider(model="fake", responses=(
        '{"required":false,"missingSlots":[],"question":null}',
    ))
    decision = asyncio.run(ClarificationAgent(provider, source_bound_release=True).evaluate(
        question, QuestionContext(),
    ))

    assert decision.required is False
    assert decision.normalized_context.document_id is None
    assert len(provider.calls) == 1


@pytest.mark.parametrize("slot", [ContextSlot.PERIOD, ContextSlot.COHORT])
def test_pending_slot_already_supplied_does_not_force_a_new_clarification(slot):
    context = QuestionContext(
        document_id="synthetic-source",
        **({"period": "second study year"} if slot is ContextSlot.PERIOD
           else {"cohort_code": "Delta"}),
    )
    provider = FakeJsonChatProvider(model="fake", responses=(json.dumps(_ready()),))
    decision = asyncio.run(ClarificationAgent(provider, source_bound_release=True).resolve(
        "Sinh viên B có được chuyển ngành không?", context,
        _evidence(slot), _pending(slot, context),
    ))

    assert decision.required is False
    assert decision.normalized_context == context
    assert len(provider.calls) == 1


def test_requested_case_listing_can_release_pending_without_selecting_a_personal_result():
    context = QuestionContext(document_id="synthetic-source")
    provider = FakeJsonChatProvider(model="fake", responses=(json.dumps(_ready(conditional=True)),))
    decision = asyncio.run(ClarificationAgent(provider, source_bound_release=True).resolve(
        "Tôi muốn xem từng khả năng cảnh báo theo năm học, chưa cần kết luận riêng cho mình.",
        context, _evidence(ContextSlot.PERIOD), _pending(ContextSlot.PERIOD, context),
    ))

    assert decision.required is False
    assert decision.normalized_context.period is None
    assert len(provider.calls) == 1


def _release(*, kind: str, evidence: Evidence, input_quote: str | None) -> dict[str, Any]:
    return {
        "kind": kind, "inputQuote": input_quote,
        "reason": "The cited rule and supplied facts determine the requested scope.",
        "evidenceRefs": [{
            "evidenceId": "E1", "nodeId": evidence.node_id, "quote": evidence.text,
        }],
    }


def test_decisive_supplied_negative_can_release_even_when_other_personal_slots_are_unknown():
    context = QuestionContext(document_id="synthetic-source")
    evidence = (_evidence(ContextSlot.PERIOD)[0].model_copy(update={
        "text": (
            "Synthetic rule: registration requires GPA at least 1.40 in the first study year "
            "and GPA at least 2.10 in the second study year."
        ),
    }),)
    question = "Em có GPA 0,20. Em có đủ điều kiện GPA để đăng ký học không?"
    payload = _ready()
    payload["release"] = _release(
        kind="DECISIVE_FACT", evidence=evidence[0], input_quote="GPA 0,20",
    )
    provider = FakeJsonChatProvider(model="fake", responses=(json.dumps(payload),))

    decision = asyncio.run(ClarificationAgent(provider, source_bound_release=True).resolve(
        question, context, evidence, _pending(ContextSlot.PERIOD, context),
    ))

    assert decision.required is False
    assert decision.normalized_context.period is None
    assert len(provider.calls) == 1


def test_source_bound_irrelevant_pending_does_not_force_full_personal_file():
    context = QuestionContext(document_id="synthetic-source")
    evidence = (_evidence(ContextSlot.COHORT)[0].model_copy(update={
        "text": "Synthetic rule: the GPA requirement is met when GPA is at least 2.00.",
    }),)
    payload = _ready()
    payload["release"] = _release(
        kind="IRRELEVANT_PENDING", evidence=evidence[0], input_quote=None,
    )
    provider = FakeJsonChatProvider(model="fake", responses=(json.dumps(payload),))

    decision = asyncio.run(ClarificationAgent(provider, source_bound_release=True).resolve(
        "Em có đủ điều kiện GPA để đăng ký học không? GPA của em là 2,70.",
        context, evidence, _pending(ContextSlot.COHORT, context),
    ))

    assert decision.required is False
    assert decision.normalized_context.cohort_code is None
    assert len(provider.calls) == 1


@pytest.mark.parametrize("defect", ["missing", "foreign-quote", "foreign-node", "invented-fact"])
def test_untrusted_release_proof_is_rejected_after_bounded_correction(defect):
    context = QuestionContext(document_id="synthetic-source")
    evidence = _evidence(ContextSlot.PERIOD)
    payload = _ready()
    payload["release"] = _release(
        kind="DECISIVE_FACT", evidence=evidence[0], input_quote="GPA 0,20",
    )
    if defect == "missing":
        payload["release"] = None
    elif defect == "foreign-quote":
        payload["release"]["evidenceRefs"][0]["quote"] = "Absent exemption."
    elif defect == "foreign-node":
        payload["release"]["evidenceRefs"][0]["nodeId"] = "unretrieved-node"
    else:
        payload["release"]["inputQuote"] = "GPA 3,90"
    provider = FakeJsonChatProvider(model="fake", responses=(json.dumps(payload),) * 2)

    with pytest.raises(ProviderResponseError) as raised:
        asyncio.run(ClarificationAgent(provider, source_bound_release=True).resolve(
            "Em có GPA 0,20. Em có bị cảnh báo học vụ không?", context,
            evidence, _pending(ContextSlot.PERIOD, context),
        ))

    assert raised.value.code is ProviderResponseCode.INVALID_JSON
    assert len(provider.calls) == 2


@pytest.mark.parametrize("conditional", [False, True])
def test_conditional_release_kind_cannot_disguise_an_unconditional_ready_verdict(conditional):
    context = QuestionContext(document_id="synthetic-source")
    evidence = _evidence(ContextSlot.PERIOD)
    payload = _ready(conditional=conditional)
    payload["release"] = _release(
        kind="CONDITIONAL_CASES", evidence=evidence[0], input_quote=None,
    )
    provider = FakeJsonChatProvider(model="fake", responses=(json.dumps(payload),) * 2)
    agent = ClarificationAgent(provider, source_bound_release=True)
    operation = agent.resolve(
        "Em có GPA 1,80. Em có bị cảnh báo học vụ không?", context,
        evidence, _pending(ContextSlot.PERIOD, context),
    )
    if not conditional:
        with pytest.raises(ProviderResponseError) as raised:
            asyncio.run(operation)
        assert raised.value.code is ProviderResponseCode.INVALID_JSON
        assert len(provider.calls) == 2
    else:
        decision = asyncio.run(operation)
        assert decision.required is False
        assert decision.answerable_conditionally is True
        assert len(provider.calls) == 1


class _Retriever:
    async def retrieve(self, request: RetrievalRequest) -> tuple[Evidence, ...]:
        return _evidence(ContextSlot.PERIOD)


class _Sources:
    def resolve(self, node_id: str) -> CitationMetadata:
        item = _evidence(ContextSlot.PERIOD)[0]
        assert node_id == item.node_id
        return CitationMetadata(
            node_id=item.node_id, document_id=item.document_id,
            document_number="Synthetic reference", document_title="Synthetic regulation",
            hierarchy_path=item.hierarchy_path, excerpt=item.text,
            canonical_path="data/main_data/canonical/synthetic.pdf",
            canonical_page_start=1, canonical_page_end=1,
        )


def _draft(status: str) -> str:
    return json.dumps({"sections": [{
        "questionId": "Q1", "status": status, "missingInformation": None,
        "claims": [{
            "text": "Kết quả phụ thuộc năm học; cần đối chiếu ngưỡng tương ứng.",
            "references": [{
                "evidenceId": "E1", "nodeId": _evidence(ContextSlot.PERIOD)[0].node_id,
            }],
        }],
    }]})


def _review(*, supported: bool) -> str:
    return json.dumps({
        "claims": [{"supported": supported}], "complete": True,
        "applicable": True, "granular": True,
    })


def _workflow(route: Route, responses: tuple[str, ...]):
    context = QuestionContext(document_id="synthetic-source")
    resolved = _ready(conditional=True)
    resolved["release"] = _release(
        kind="CONDITIONAL_CASES", evidence=_evidence(ContextSlot.PERIOD)[0], input_quote=None,
    )
    provider = FakeJsonChatProvider(model="fake", responses=(
        _pending(ContextSlot.PERIOD, context).model_dump_json(by_alias=True),
        json.dumps({"route": route.value, "confidence": 0.98, "reason": "DIRECT_PROVISION"}),
        json.dumps(resolved), *responses,
    ))
    workflow = AdaptiveWorkflow(
        provider=provider, retriever=_Retriever(), hybrid_retriever=_Retriever(),
        sources=_Sources(), source_bound_clarification_release=True,
    )
    return workflow, provider, context


@pytest.mark.parametrize("route", [Route.HYBRID_RAG, Route.HIERARCHICAL_RAG])
def test_conditional_release_cannot_become_unconditional_even_with_pass_available(route):
    workflow, _, context = _workflow(route, (
        _draft("ANSWERED"), _draft("ANSWERED"), _review(supported=True),
    ))
    run = asyncio.run(workflow.run(
        "Em có GPA 1,80. Em có bị cảnh báo học vụ không?", context,
        request_id="synthetic-conditional-block",
    ))

    assert run.response.type == "ERROR"
    assert run.response.code == "PROVIDER_OUTPUT_ERROR"
    assert run.response.trace.failures[-1].stage == "generation"
    assert "verification" not in run.response.trace.stage_timings_ms
    assert run.clarification_reviews[0].resolved.answerable_conditionally is True
    assert run.response.trace.normalized_context.period is None


@pytest.mark.parametrize("route", [Route.HYBRID_RAG, Route.HIERARCHICAL_RAG])
def test_source_bound_conditional_release_accepts_conditional_generation_and_keeps_context(route):
    workflow, _, context = _workflow(route, (_draft("CONDITIONAL"), _review(supported=True)))
    run = asyncio.run(workflow.run(
        "Em có GPA 1,80. Em có bị cảnh báo học vụ không?", context,
        request_id="synthetic-conditional-accepted",
    ))

    assert run.response.type == "ANSWER"
    assert run.audit.initial_draft.sections[0].status.value == "CONDITIONAL"
    assert run.response.trace.normalized_context.period is None
    assert run.clarification_reviews[0].resolved.answerable_conditionally is True


@pytest.mark.parametrize("route", [Route.HYBRID_RAG, Route.HIERARCHICAL_RAG])
def test_repair_cannot_drop_conditional_contract_after_initial_verifier_rejection(route):
    workflow, _, context = _workflow(route, (
        _draft("CONDITIONAL"), _review(supported=False),
        _draft("ANSWERED"), _draft("ANSWERED"), _review(supported=True),
    ))
    run = asyncio.run(workflow.run(
        "Em có GPA 1,80. Em có bị cảnh báo học vụ không?", context,
        request_id="synthetic-conditional-repair",
    ))

    assert run.response.type == "ERROR"
    assert run.response.code == "PROVIDER_OUTPUT_ERROR"
    assert run.response.trace.failures[-1].stage == "repair_generation"
    assert run.audit.initial_draft.sections[0].status.value == "CONDITIONAL"
    assert run.response.trace.normalized_context.period is None


@pytest.mark.parametrize("flat_legacy", [False, True])
def test_verifier_rejects_unconditional_or_flat_draft_before_llm_pass(flat_legacy):
    context = QuestionContext(document_id="synthetic-source")
    evidence = _evidence(ContextSlot.PERIOD)
    question = "Em có GPA 1,80. Em có bị cảnh báo học vụ không?"
    generator = GroundedGenerator(
        FakeJsonChatProvider(model="fake", responses=(_draft("ANSWERED"),)), _Sources(),
    )
    draft = asyncio.run(generator.generate(question, context, evidence))
    if flat_legacy:
        draft = draft.model_copy(update={"sections": ()})
    reviewer = FakeJsonChatProvider(model="fake", responses=(_review(supported=True),))

    result = asyncio.run(CitationVerifier(reviewer, _Sources()).verify(
        question, context, evidence, draft, conditional_answer=True,
    ))

    assert result.status is VerificationStatus.FAIL
    assert "UNCONDITIONAL_PERSONAL_CONCLUSION" in result.issues
    assert reviewer.calls == ()
