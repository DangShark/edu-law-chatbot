from __future__ import annotations

import re
from dataclasses import dataclass

from edu_law_rag.providers.chat import (
    ProviderRateLimitError,
    ProviderRequestError,
    ProviderResponseError,
    ProviderTimeoutError,
)
from edu_law_rag.providers.telemetry import (
    WorkflowTelemetry,
    capture_workflow_telemetry,
    measure_stage,
)
from edu_law_rag.providers.workflow import AsyncJsonChatProvider
from edu_law_rag.retrieval.bookrag.retriever import BookRAGRetriever
from edu_law_rag.retrieval.contracts import Evidence, RetrievalRequest, Retriever
from edu_law_rag.workflow.answer_format import render_grounded_answer, render_grounded_sections
from edu_law_rag.workflow.clarification import ClarificationAgent
from edu_law_rag.workflow.contracts import (
    AbstentionResponse,
    AnswerResponse,
    ClarificationResponse,
    ErrorResponse,
    QuestionContext,
    RetrievalStrategy,
    Route,
    RouteDecision,
    RouteReason,
    VerificationStatus,
    WorkflowResponse,
    WorkflowState,
    WorkflowTrace,
)
from edu_law_rag.workflow.evidence_selection import (
    EvidenceSelection,
    ReasoningMode,
    _reasoning_mode,
)
from edu_law_rag.workflow.general import GeneralAgent
from edu_law_rag.workflow.grounded import (
    GroundedDraft,
    GroundedGenerator,
    QuestionPart,
    SourceLookup,
)
from edu_law_rag.workflow.hybrid_context import select_hybrid_context
from edu_law_rag.workflow.question_scope import analyze_question, extract_question_facets
from edu_law_rag.workflow.routing import RoutingAgent
from edu_law_rag.workflow.verification import CitationVerifier, VerificationResult

_RETRIEVAL_CANDIDATE_LIMIT = 100
_MAX_REPAIR_ATTEMPTS = 2


@dataclass(frozen=True)
class VerificationAudit:
    """Internal verifier record; never serialized into a public API response."""

    context: QuestionContext
    candidate_evidence_ids: tuple[str, ...]
    evidence_ids: tuple[str, ...]
    initial_evidence: tuple[Evidence, ...]
    final_evidence: tuple[Evidence, ...]
    initial_draft: GroundedDraft
    first_result: VerificationResult
    repair_eligible: bool
    repaired_draft: GroundedDraft | None = None
    final_result: VerificationResult | None = None


@dataclass(frozen=True)
class WorkflowRun:
    response: WorkflowResponse
    audit: VerificationAudit | None = None


class AdaptiveWorkflow:
    def __init__(
        self,
        *,
        provider: AsyncJsonChatProvider,
        reasoning_provider: AsyncJsonChatProvider | None = None,
        deep_reasoning_provider: AsyncJsonChatProvider | None = None,
        retriever: Retriever,
        sources: SourceLookup,
        hybrid_retriever: Retriever | None = None,
        hybrid_context_bytes: int = 36000,
    ) -> None:
        self._clarification = ClarificationAgent(provider)
        self._routing = RoutingAgent(provider)
        self._general = GeneralAgent()
        fast_provider = reasoning_provider or provider
        deep_provider = deep_reasoning_provider or fast_provider
        self._fast_grounded = GroundedGenerator(fast_provider, sources)
        self._fast_verifier = CitationVerifier(fast_provider, sources)
        self._deep_grounded = GroundedGenerator(deep_provider, sources)
        self._deep_verifier = CitationVerifier(deep_provider, sources)
        self._sources = sources
        self._retriever = retriever
        self._hybrid_retriever = hybrid_retriever
        if hybrid_context_bytes < 1:
            raise ValueError("Hybrid context budget must be positive")
        self._hybrid_context_bytes = hybrid_context_bytes

    async def answer(
        self, question: str, context: QuestionContext, *, request_id: str
    ) -> WorkflowResponse:
        return (await self.run(question, context, request_id=request_id)).response

    async def run(self, question: str, context: QuestionContext, *, request_id: str) -> WorkflowRun:
        with capture_workflow_telemetry() as telemetry:
            result = await self._run(question, context, request_id=request_id)
        return self._attach_telemetry(result, telemetry)

    async def _run(
        self, question: str, context: QuestionContext, *, request_id: str
    ) -> WorkflowRun:
        state = WorkflowState(question=question, context=context)
        trace = WorkflowTrace()
        audit: VerificationAudit | None = None
        try:
            with measure_stage("clarification"):
                clarification = await self._clarification.evaluate(state.question, state.context)
            if clarification.required:
                trace = WorkflowTrace(
                    clarification_required=True,
                    missing_slots=clarification.missing_slots,
                    normalized_context=clarification.normalized_context,
                )
                return WorkflowRun(
                    ClarificationResponse(
                        request_id=request_id,
                        question=clarification.question or "Vui lòng bổ sung thông tin.",
                        missing_slots=clarification.missing_slots,
                        trace=trace,
                    )
                )
            with measure_stage("routing"):
                route = await self._routing.route(state.question, clarification.normalized_context)
            trace = WorkflowTrace(
                normalized_context=route.normalized_context, route_decision=route,
                initial_route=route.route,
            )
            if route.route is Route.GENERAL_LLM:
                return WorkflowRun(await self._general.answer(question, request_id, trace))
            active_context = route.normalized_context
            analysis = analyze_question(question, active_context)
            request = RetrievalRequest(
                question=question,
                document_ids=analysis.document_ids,
                cohort_code=active_context.cohort_code,
                admission_year=active_context.admission_year,
                top_k=_RETRIEVAL_CANDIDATE_LIMIT,
            )
            facets = self._question_facets(question)
            question_parts = tuple(
                QuestionPart(question_id=f"Q{index}", question=facet)
                for index, facet in enumerate(facets or (question,), 1)
            )
            with measure_stage("retrieval"):
                selection, candidate_ids = await self._prepare_evidence(request, route, facets)
            if self._hybrid_retriever is not None and route.route is Route.HYBRID_RAG and (
                not candidate_ids or not selection.evidence or selection.missing_document_ids
            ):
                trace = trace.model_copy(update={
                    "retrieval_escalation_reason": "HYBRID_EVIDENCE_OR_DOCUMENT_COVERAGE_GAP",
                })
                route = route.model_copy(update={
                    "route": Route.HIERARCHICAL_RAG,
                    "retrieval_strategy": RetrievalStrategy.HIERARCHICAL_ONLY,
                })
                with measure_stage("retrieval_escalation"):
                    selection, hierarchy_ids = await self._prepare_evidence(request, route, facets)
                candidate_ids = tuple(dict.fromkeys((*candidate_ids, *hierarchy_ids)))
                trace = trace.model_copy(update={"route_decision": route})
            assert route.route is not Route.GENERAL_LLM
            evidence = selection.evidence
            trace = trace.model_copy(
                update={
                    "evidence_count": len(evidence),
                    "evidence_ids": tuple(item.node_id for item in evidence),
                    "candidate_evidence_count": len(candidate_ids),
                    "selected_evidence_count": len(evidence),
                    "reasoning_mode": selection.reasoning_mode.value,
                }
            )
            if not candidate_ids:
                return WorkflowRun(
                    AbstentionResponse(
                        request_id=request_id,
                        route=route.route,
                        reason="Không đủ bằng chứng trong ba quy chế đã khóa.",
                        trace=trace,
                    )
                )
            required_document_ids = analysis.document_ids if len(analysis.document_ids) > 1 else ()
            if selection.missing_document_ids or not evidence:
                return WorkflowRun(
                    AbstentionResponse(
                        request_id=request_id,
                        route=route.route,
                        reason="Không đủ bằng chứng phủ các quy chế cần đối chiếu.",
                        trace=trace,
                    )
                )
            grounded = (
                self._fast_grounded
                if selection.reasoning_mode is ReasoningMode.FAST
                else self._deep_grounded
            )
            verifier = (
                self._fast_verifier
                if selection.reasoning_mode is ReasoningMode.FAST
                else self._deep_verifier
            )
            with measure_stage("generation"):
                draft = await grounded.generate(
                    question,
                    active_context,
                    evidence,
                    question_parts=question_parts,
                    required_document_ids=required_document_ids,
                )
            with measure_stage("verification"):
                first = await verifier.verify(
                    question,
                    active_context,
                    evidence,
                    draft,
                    question_parts=question_parts,
                    required_document_ids=required_document_ids,
                )
            repair_eligible = first.status is VerificationStatus.FAIL or not draft.claims
            trace = trace.model_copy(
                update={
                    "first_verification": first.status,
                    "first_issues": first.issues,
                    "repair_eligible": repair_eligible,
                }
            )
            audit = VerificationAudit(
                context=active_context,
                candidate_evidence_ids=candidate_ids,
                evidence_ids=tuple(item.node_id for item in evidence),
                initial_evidence=evidence,
                final_evidence=evidence,
                initial_draft=draft,
                first_result=first,
                repair_eligible=repair_eligible,
            )
            if first.status is VerificationStatus.PASS and draft.claims:
                trace = trace.model_copy(update={"cited_evidence_count": len(draft.citations)})
                return WorkflowRun(
                    self._answer_response(request_id, route.route, draft, trace), audit
                )
            current_draft = draft
            current_result = first
            repair_evidence = evidence
            if selection.reasoning_mode is ReasoningMode.FAST:
                repair_evidence = self._repair_evidence(
                    question, evidence, analysis.document_ids, facets, route.reason
                )
                if repair_evidence:
                    trace = trace.model_copy(
                        update={
                            "evidence_count": len(repair_evidence),
                            "evidence_ids": tuple(item.node_id for item in repair_evidence),
                            "selected_evidence_count": len(repair_evidence),
                            "reasoning_mode": "FAST_TO_DEEP",
                        }
                    )
            for _ in range(_MAX_REPAIR_ATTEMPTS):
                with measure_stage("repair_generation"):
                    repaired = await self._deep_grounded.generate(
                        question,
                        active_context,
                        repair_evidence,
                        repair_feedback=(
                            self._repair_feedback(current_result.issues)
                            if current_result.status is VerificationStatus.FAIL
                            else self._answerability_repair_feedback()
                        ),
                        previous_sections=current_draft.sections,
                        question_parts=question_parts,
                        required_document_ids=required_document_ids,
                    )
                with measure_stage("repair_verification"):
                    final = await self._deep_verifier.verify(
                        question,
                        active_context,
                        repair_evidence,
                        repaired,
                        question_parts=question_parts,
                        required_document_ids=required_document_ids,
                    )
                trace = trace.model_copy(
                    update={
                        "repair_attempted": True,
                        "final_verification": final.status,
                        "final_issues": final.issues,
                    }
                )
                audit = VerificationAudit(
                    context=active_context,
                    candidate_evidence_ids=audit.candidate_evidence_ids,
                    evidence_ids=tuple(item.node_id for item in repair_evidence),
                    initial_evidence=audit.initial_evidence,
                    final_evidence=repair_evidence,
                    initial_draft=draft,
                    first_result=first,
                    repair_eligible=True,
                    repaired_draft=repaired,
                    final_result=final,
                )
                if final.status is VerificationStatus.PASS and repaired.claims:
                    trace = trace.model_copy(
                        update={"cited_evidence_count": len(repaired.citations)}
                    )
                    return WorkflowRun(
                        self._answer_response(request_id, route.route, repaired, trace), audit
                    )
                current_draft = repaired
                current_result = final
            return WorkflowRun(
                AbstentionResponse(
                    request_id=request_id,
                    route=route.route,
                    reason="Không đủ căn cứ đã xác minh để trả lời trong corpus.",
                    trace=trace,
                ),
                audit,
            )
        except (ProviderRequestError, ProviderResponseError) as exc:
            return WorkflowRun(
                ErrorResponse(
                    request_id=request_id,
                    code=self._provider_error_code(exc),
                    message="Dịch vụ trả lời tạm thời không khả dụng.",
                    trace=trace,
                ),
                audit,
            )

    @staticmethod
    def _attach_telemetry(run: WorkflowRun, telemetry: WorkflowTelemetry) -> WorkflowRun:
        calls = telemetry.provider_calls

        def complete_sum(values: list[int | None]) -> int | None:
            if not values or any(value is None for value in values):
                return None
            return sum(value for value in values if value is not None)

        trace = run.response.trace.model_copy(
            update={
                "stage_timings_ms": dict(telemetry.stage_timings_ms),
                "provider_call_count": len(calls),
                "provider_prompt_tokens": complete_sum([call.prompt_tokens for call in calls]),
                "provider_completion_tokens": complete_sum(
                    [call.completion_tokens for call in calls]
                ),
                "provider_reasoning_tokens": complete_sum(
                    [call.reasoning_tokens for call in calls]
                ),
                "provider_total_tokens": complete_sum([call.total_tokens for call in calls]),
            }
        )
        response = run.response.model_copy(update={"trace": trace})
        return WorkflowRun(response=response, audit=run.audit)

    @staticmethod
    def _repair_feedback(issues: tuple[str, ...]) -> str:
        guidance = [", ".join(issues)]
        unsupported = [
            issue.rsplit("_", 1)[-1]
            for issue in issues
            if re.fullmatch(r"UNSUPPORTED_CLAIM_\d+", issue)
        ]
        if unsupported:
            guidance.append(
                "Nhận định "
                + ", ".join(unsupported)
                + " phải khớp nodeId được dẫn với đoạn trích citableSources; "
                "hãy thay citation không hỗ trợ hoặc sửa nội dung nhận định."
            )
        if "CLAIM_COUNT_MISMATCH" in issues:
            guidance.append("Trả đầy đủ danh sách nhận định, mỗi ý kèm mọi căn cứ cần thiết.")
        if "QUESTION_SECTION_MISMATCH" in issues or "SECTION_CLAIM_MISMATCH" in issues:
            guidance.append("Trả đúng một section cho từng questionId theo đúng thứ tự.")
        if "GRANULARITY" in issues:
            guidance.append("Dẫn điều khoản hoặc điểm hẹp nhất đủ hỗ trợ nhận định.")
        if "INCOMPLETE_EVIDENCE" in issues:
            guidance.append("Trả đủ các vế hỏi; bổ sung điều kiện/ngoại lệ có trong evidence.")
        uncovered = next(
            (
                issue.split(":", 1)[1]
                for issue in issues
                if issue.startswith("UNCOVERED_RELEVANT_EVIDENCE:")
            ),
            None,
        )
        if uncovered:
            guidance.append(f"Rà và phản ánh các evidence liên quan còn bị bỏ sót: {uncovered}.")
        if "INTERNAL_CONTRADICTION" in issues:
            guidance.append(
                "Đối chiếu mọi nhận định theo từng văn bản; bỏ hoặc sửa phần tổng hợp "
                "mâu thuẫn với phần chi tiết và evidence."
            )
        if "APPLICABILITY" in issues:
            guidance.append("Kiểm lại khóa, thời điểm, đối tượng; không trộn các quy chế.")
        if "CALCULATION_MISSING" in issues or any(
            issue.startswith("CALCULATION_MISMATCH") for issue in issues
        ):
            guidance.append("Tính lại từ đầu vào có nguồn; ghi Phép tính và kết quả chính xác.")
        if any(issue.startswith("CALCULATION_INVALID_") for issue in issues):
            guidance.append(
                "Tách phép tính thành text riêng bắt đầu bằng Phép tính: biểu thức = "
                "kết quả đơn vị; chỉ gồm + - * / và ngoặc, không % hay phép so sánh."
            )
        return " ".join(guidance)[:500]

    @staticmethod
    def _answerability_repair_feedback() -> str:
        return (
            "Rà lại toàn bộ evidence theo từng vế hỏi và từng văn bản. Nếu evidence "
            "đủ để suy ra câu trả lời thì phải tạo claim có citation; không được từ "
            "chối chỉ vì câu chữ nguồn khác câu hỏi. Chỉ giữ INSUFFICIENT_EVIDENCE "
            "khi sau khi rà lại vẫn thiếu căn cứ hoặc dữ kiện thiết yếu cụ thể."
        )

    @staticmethod
    def _question_facets(question: str) -> tuple[str, ...]:
        return extract_question_facets(question)

    async def _prepare_evidence(
        self, request: RetrievalRequest, route: RouteDecision, facets: tuple[str, ...]
    ) -> tuple[EvidenceSelection, tuple[str, ...]]:
        mode = _reasoning_mode(request.question, facets=facets, route_reason=route.reason)
        retriever = self._retriever
        if route.route is Route.HYBRID_RAG:
            if self._hybrid_retriever is None:
                raise ValueError("Hybrid route requires a configured Hybrid retriever")
            retriever = self._hybrid_retriever
        if isinstance(retriever, BookRAGRetriever):
            prepared = await retriever.retrieve_prepared(request)
            evidence, candidate_ids = prepared.evidence, prepared.candidate_ids
            if prepared.plan_category != "SINGLE_HOP":
                mode = ReasoningMode.DEEP
        else:
            evidence = await retriever.retrieve(request)
            candidate_ids = tuple(item.node_id for item in evidence)
        allowed = set(request.document_ids)
        evidence = tuple(item for item in evidence if not allowed or item.document_id in allowed)
        if route.route is Route.HYBRID_RAG:
            evidence = select_hybrid_context(
                evidence, request.document_ids, self._hybrid_context_bytes
            )
        present = {item.document_id for item in evidence}
        missing = tuple(doc for doc in request.document_ids if doc not in present)
        selection = EvidenceSelection(
            evidence=evidence,
            reasoning_mode=mode,
            candidate_count=len(candidate_ids),
            selected_count=len(evidence),
            missing_document_ids=missing,
        )
        return selection, candidate_ids

    def _repair_evidence(
        self,
        question: str,
        evidence: tuple[Evidence, ...],
        document_ids: tuple[str, ...],
        facets: tuple[str, ...],
        reason: RouteReason,
    ) -> tuple[Evidence, ...]:
        # Both branches already selected visible context; repair must not silently change it.
        return evidence

    @staticmethod
    def _answer_response(
        request_id: str, route: Route, draft: GroundedDraft, trace: WorkflowTrace
    ) -> AnswerResponse:
        if route is Route.GENERAL_LLM:
            raise ValueError("general route cannot produce a grounded answer")
        return AnswerResponse(
            request_id=request_id,
            route=route,
            answer=(
                render_grounded_sections(draft.sections, draft.citations)
                if draft.sections
                else render_grounded_answer(draft.claims, draft.citations)
            ),
            citations=draft.citations,
            trace=trace.model_copy(update={"final_verification": VerificationStatus.PASS}),
        )

    @staticmethod
    def _provider_error_code(exc: ProviderRequestError | ProviderResponseError) -> str:
        if isinstance(exc, ProviderTimeoutError):
            return "PROVIDER_TIMEOUT"
        if isinstance(exc, ProviderRateLimitError):
            return "PROVIDER_RATE_LIMIT"
        if isinstance(exc, ProviderResponseError):
            return "PROVIDER_OUTPUT_ERROR"
        return "PROVIDER_REQUEST_ERROR"


__all__ = ["AdaptiveWorkflow", "VerificationAudit", "WorkflowRun"]
