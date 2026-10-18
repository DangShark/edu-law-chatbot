"""Bounded common post-retrieval workflow, separate from the legacy gate path."""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Literal

from edu_law_rag.providers.chat import ProviderRequestError, ProviderResponseError
from edu_law_rag.providers.diagnostics import provider_failure_code
from edu_law_rag.providers.telemetry import measure_stage
from edu_law_rag.providers.workflow import AsyncJsonChatProvider
from edu_law_rag.retrieval.contracts import Evidence
from edu_law_rag.workflow.answer_led import AnswerLedDraft, AnswerLedGenerator, render_answer_led
from edu_law_rag.workflow.answer_led_review import AnswerLedReviewer, AnswerLedVerification
from edu_law_rag.workflow.contracts import (
    AbstentionResponse,
    AnswerResponse,
    ClarificationResponse,
    ContextSlot,
    ErrorResponse,
    MissingFact,
    QuestionContext,
    Route,
    VerificationStatus,
    WorkflowFailureTrace,
    WorkflowResponse,
    WorkflowTrace,
)
from edu_law_rag.workflow.diagnostics import ContextSnapshot
from edu_law_rag.workflow.grounded import QuestionPart, SourceLookup


@dataclass(frozen=True)
class AnswerLedAudit:
    context: QuestionContext
    candidate_evidence_ids: tuple[str, ...]
    evidence_ids: tuple[str, ...]
    initial_evidence: tuple[Evidence, ...]
    final_evidence: tuple[Evidence, ...]
    initial_draft: AnswerLedDraft
    first_result: AnswerLedVerification
    repair_eligible: bool
    repaired_draft: AnswerLedDraft | None = None
    final_result: AnswerLedVerification | None = None
    profile: Literal["ANSWER_LED_V1"] = "ANSWER_LED_V1"


def compile_outcome(
    draft: AnswerLedDraft,
    parts: tuple[QuestionPart, ...],
    *,
    request_id: str,
    route: Route,
    trace: WorkflowTrace,
) -> WorkflowResponse:
    """Map a draft to presentation; the caller owns release eligibility (or PRE labeling)."""
    if route is Route.GENERAL_LLM:
        raise ValueError("Answer-led outcome requires a grounded route")
    text = render_answer_led(draft, parts)
    if draft.has_answer:
        # Rule-only NEEDS_FACTS claims are private and not rendered as resolved answers.
        keys = {
            (r.evidence_id, r.node_id)
            for s in draft.sections
            if not s.missing_facts
            for c in s.claims
            for r in c.references
        }
        citations = tuple(c for c in draft.citations if (c.evidence_id, c.node_id) in keys)
        return AnswerResponse(
            request_id=request_id,
            route=route,
            answer=text,
            citations=citations,
            trace=trace.model_copy(update={"cited_evidence_count": len(citations)}),
        )
    slot_names = {s.value for s in ContextSlot}
    slots = tuple(
        dict.fromkeys(
            ContextSlot(f.name)
            for s in draft.sections
            for f in s.missing_facts
            if f.name in slot_names
        )
    )
    facts = tuple(
        MissingFact(name=f.name, question=f.question)
        for s in draft.sections
        for f in s.missing_facts
        if f.name not in slot_names
    )
    if facts or slots:
        return ClarificationResponse(
            request_id=request_id,
            question=text,
            missing_slots=slots,
            missing_facts=facts,
            trace=trace.model_copy(update={"clarification_required": True, "missing_slots": slots}),
        )
    return AbstentionResponse(request_id=request_id, route=route, reason=text, trace=trace)


class AnswerLedExecution:
    def __init__(self, provider: AsyncJsonChatProvider, sources: SourceLookup) -> None:
        self.generator = AnswerLedGenerator(provider, sources)
        self.reviewer = AnswerLedReviewer(provider, sources)

    async def run(
        self,
        question: str,
        context: QuestionContext,
        evidence: tuple[Evidence, ...],
        *,
        caller_context: QuestionContext,
        question_parts: tuple[QuestionPart, ...],
        required_document_ids: tuple[str, ...],
        candidate_ids: tuple[str, ...],
        request_id: str,
        route: Route,
        trace: WorkflowTrace,
        snapshots: list[ContextSnapshot],
    ) -> tuple[WorkflowResponse, AnswerLedAudit | None]:
        if route is Route.GENERAL_LLM:
            raise ValueError("Answer-led execution requires a grounded route")
        audit: AnswerLedAudit | None = None
        previous: AnswerLedDraft | None = None
        feedback: tuple[str, ...] = ()
        stage: Literal["generation", "verification", "repair_generation", "repair_verification"] = (
            "generation"
        )

        def capture(input_draft: AnswerLedDraft | None, attempt: int) -> None:
            snapshots.append(
                ContextSnapshot.capture(
                    question=question,
                    stage=stage,
                    attempt=attempt,
                    context=context,
                    evidence=evidence,
                    candidate_evidence_ids=candidate_ids,
                    question_parts=question_parts,
                    required_document_ids=required_document_ids,
                    input_draft=input_draft,
                    caller_context=caller_context,
                )
            )

        try:
            for attempt in range(2):
                stage = "generation" if attempt == 0 else "repair_generation"
                capture(previous, max(1, attempt))
                with measure_stage(stage):
                    draft = await self.generator.generate(
                        question,
                        context,
                        evidence,
                        caller_context=caller_context,
                        question_parts=question_parts,
                        required_document_ids=required_document_ids,
                        previous=previous,
                        feedback=feedback,
                    )
                stage = "verification" if attempt == 0 else "repair_verification"
                capture(draft, max(1, attempt))
                with measure_stage(stage):
                    result = await self.reviewer.verify(
                        question,
                        context,
                        evidence,
                        draft,
                        caller_context=caller_context,
                        question_parts=question_parts,
                        required_document_ids=required_document_ids,
                    )
                rejected = result.status is VerificationStatus.FAIL
                if attempt == 0:
                    audit = AnswerLedAudit(
                        context=context,
                        candidate_evidence_ids=candidate_ids,
                        evidence_ids=tuple(e.node_id for e in evidence),
                        initial_evidence=evidence,
                        final_evidence=evidence,
                        initial_draft=draft,
                        first_result=result,
                        repair_eligible=rejected,
                    )
                    trace = trace.model_copy(
                        update={
                            "first_verification": result.status,
                            "first_issues": result.issues,
                            "repair_eligible": rejected,
                        }
                    )
                else:
                    assert audit is not None
                    audit = replace(audit, repaired_draft=draft, final_result=result)
                    trace = trace.model_copy(
                        update={"final_verification": result.status, "final_issues": result.issues}
                    )
                if not rejected:
                    return compile_outcome(
                        draft, question_parts, request_id=request_id, route=route, trace=trace
                    ), audit
                previous = draft
                feedback = (*result.issues, *result.review_feedback)
                if attempt == 0:
                    trace = trace.model_copy(update={"repair_attempted": True})
            return AbstentionResponse(
                request_id=request_id,
                route=route,
                reason="Chưa xác minh được kết luận từ bản nháp và căn cứ đã chọn.",
                trace=trace,
            ), audit
        except (ProviderRequestError, ProviderResponseError) as exc:
            trace = trace.model_copy(
                update={
                    "failures": (
                        *trace.failures,
                        WorkflowFailureTrace(
                            stage=stage,
                            error_code=provider_failure_code(exc),
                            response_code=exc.code.value
                            if isinstance(exc, ProviderResponseError)
                            else None,
                            status_code=exc.status_code
                            if isinstance(exc, ProviderRequestError)
                            else None,
                        ),
                    )
                }
            )
            return ErrorResponse(
                request_id=request_id,
                code=provider_failure_code(exc),
                message="Dịch vụ trả lời tạm thời không khả dụng.",
                trace=trace,
            ), audit
