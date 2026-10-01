from __future__ import annotations

from enum import StrEnum
from typing import Annotated, Literal

from pydantic import Field, TypeAdapter, model_validator

from edu_law_rag.retrieval.contracts import ContractModel, Evidence


class Route(StrEnum):
    HYBRID_RAG = "HYBRID_RAG"
    STANDARD_RAG = "HYBRID_RAG"  # Deprecated source-level alias.
    HIERARCHICAL_RAG = "HIERARCHICAL_RAG"
    GENERAL_LLM = "GENERAL_LLM"

    @classmethod
    def _missing_(cls, value: object) -> Route | None:
        if value == "STANDARD_RAG":
            return cls.HYBRID_RAG
        return None


class RetrievalStrategy(StrEnum):
    HYBRID_ONLY = "HYBRID_ONLY"
    STANDARD_ONLY = "HYBRID_ONLY"  # Deprecated source-level alias.
    HIERARCHICAL_ONLY = "HIERARCHICAL_ONLY"
    BOTH = "BOTH"
    NOT_APPLICABLE = "NOT_APPLICABLE"

    @classmethod
    def _missing_(cls, value: object) -> RetrievalStrategy | None:
        if value == "STANDARD_ONLY":
            return cls.HYBRID_ONLY
        return None


class RouteReason(StrEnum):
    DIRECT_PROVISION = "DIRECT_PROVISION"
    MULTI_PROVISION = "MULTI_PROVISION"
    TEMPORAL_COMPARISON = "TEMPORAL_COMPARISON"
    AMENDMENT_OR_EXCEPTION = "AMENDMENT_OR_EXCEPTION"
    STRUCTURAL_CONTEXT = "STRUCTURAL_CONTEXT"
    OUTSIDE_DOMAIN = "OUTSIDE_DOMAIN"
    LOW_CONFIDENCE_FALLBACK = "LOW_CONFIDENCE_FALLBACK"


class ContextSlot(StrEnum):
    SUBJECT = "SUBJECT"
    PROGRAM = "PROGRAM"
    DOCUMENT = "DOCUMENT"
    COHORT = "COHORT"
    ADMISSION_YEAR = "ADMISSION_YEAR"
    PERIOD = "PERIOD"


class VerificationStatus(StrEnum):
    PENDING = "PENDING"
    PASS = "PASS"
    FAIL = "FAIL"
    NOT_REQUIRED = "NOT_REQUIRED"


class QuestionContext(ContractModel):
    subject: str | None = Field(default=None, min_length=1, max_length=120)
    program: str | None = Field(default=None, min_length=1, max_length=120)
    document_id: str | None = Field(default=None, min_length=1, max_length=120)
    cohort_code: str | None = Field(default=None, min_length=1, max_length=40)
    admission_year: int | None = Field(default=None, ge=1900, le=2200)
    period: str | None = Field(default=None, min_length=1, max_length=120)


class RouteDecision(ContractModel):
    route: Route
    confidence: float = Field(ge=0, le=1, allow_inf_nan=False)
    reason: RouteReason
    retrieval_strategy: RetrievalStrategy | None = None
    normalized_context: QuestionContext = Field(default_factory=QuestionContext)


class Citation(ContractModel):
    evidence_id: str = Field(pattern=r"^E[1-9][0-9]*$")
    node_id: str = Field(min_length=1)
    document_id: str = Field(min_length=1)
    document_number: str = Field(min_length=1)
    hierarchy_path: tuple[str, ...] = Field(min_length=1)
    canonical_page: int = Field(ge=1)


class WorkflowTrace(ContractModel):
    initial_route: Route | None = None
    retrieval_escalation_reason: str | None = None
    clarification_required: bool = False
    missing_slots: tuple[ContextSlot, ...] = ()
    normalized_context: QuestionContext = Field(default_factory=QuestionContext)
    route_decision: RouteDecision | None = None
    evidence_count: int = Field(default=0, ge=0)
    evidence_ids: tuple[str, ...] = ()
    candidate_evidence_count: int = Field(default=0, ge=0)
    selected_evidence_count: int = Field(default=0, ge=0)
    cited_evidence_count: int = Field(default=0, ge=0)
    reasoning_mode: Literal["FAST", "DEEP", "FAST_TO_DEEP"] | None = None
    stage_timings_ms: dict[str, float] = Field(default_factory=dict)
    provider_call_count: int = Field(default=0, ge=0)
    provider_prompt_tokens: int | None = Field(default=None, ge=0)
    provider_completion_tokens: int | None = Field(default=None, ge=0)
    provider_reasoning_tokens: int | None = Field(default=None, ge=0)
    provider_total_tokens: int | None = Field(default=None, ge=0)
    first_verification: VerificationStatus | None = None
    first_issues: tuple[str, ...] = ()
    repair_eligible: bool = False
    repair_attempted: bool = False
    final_verification: VerificationStatus | None = None
    final_issues: tuple[str, ...] = ()


class WorkflowState(ContractModel):
    question: str = Field(min_length=1, max_length=4000)
    context: QuestionContext = Field(default_factory=QuestionContext)
    route: RouteDecision | None = None
    evidence: tuple[Evidence, ...] = ()
    answer: str | None = Field(default=None, min_length=1)
    citations: tuple[Citation, ...] = ()
    verification: VerificationStatus = VerificationStatus.PENDING
    repair_count: int = Field(default=0, ge=0, le=1)
    trace: WorkflowTrace = Field(default_factory=WorkflowTrace)

    @model_validator(mode="after")
    def validate_general_boundary(self) -> WorkflowState:
        if (
            self.route
            and self.route.route is Route.GENERAL_LLM
            and (self.evidence or self.citations)
        ):
            raise ValueError("General route cannot carry corpus evidence or citations")
        return self


class AnswerResponse(ContractModel):
    type: Literal["ANSWER"] = "ANSWER"
    request_id: str = Field(min_length=1)
    answer_mode: Literal["GROUNDED"] = "GROUNDED"
    route: Literal[Route.HYBRID_RAG, Route.STANDARD_RAG, Route.HIERARCHICAL_RAG]
    answer: str = Field(min_length=1)
    citations: tuple[Citation, ...] = Field(min_length=1)
    trace: WorkflowTrace = Field(default_factory=WorkflowTrace)


class ClarificationResponse(ContractModel):
    type: Literal["CLARIFICATION"] = "CLARIFICATION"
    request_id: str = Field(min_length=1)
    question: str = Field(min_length=1)
    missing_slots: tuple[ContextSlot, ...] = Field(min_length=1)
    trace: WorkflowTrace = Field(default_factory=WorkflowTrace)


class GeneralAnswerResponse(ContractModel):
    type: Literal["GENERAL_ANSWER"] = "GENERAL_ANSWER"
    request_id: str = Field(min_length=1)
    answer_mode: Literal["GENERAL_KNOWLEDGE"] = "GENERAL_KNOWLEDGE"
    route: Literal[Route.GENERAL_LLM] = Route.GENERAL_LLM
    answer: str = Field(min_length=1)
    notice: str = "Không sử dụng cơ sở tri thức quy chế ĐHQGHN."
    citations: tuple[Citation, ...] = Field(default=(), max_length=0)
    trace: WorkflowTrace = Field(default_factory=WorkflowTrace)


class AbstentionResponse(ContractModel):
    type: Literal["ABSTENTION"] = "ABSTENTION"
    request_id: str = Field(min_length=1)
    answer_mode: Literal["INSUFFICIENT_EVIDENCE"] = "INSUFFICIENT_EVIDENCE"
    route: Literal[Route.HYBRID_RAG, Route.STANDARD_RAG, Route.HIERARCHICAL_RAG]
    reason: str = Field(min_length=1)
    citations: tuple[Citation, ...] = Field(default=(), max_length=0)
    trace: WorkflowTrace = Field(default_factory=WorkflowTrace)


class ErrorResponse(ContractModel):
    type: Literal["ERROR"] = "ERROR"
    request_id: str = Field(min_length=1)
    code: str = Field(min_length=1)
    message: str = Field(min_length=1)
    trace: WorkflowTrace = Field(default_factory=WorkflowTrace)


WorkflowResponse = Annotated[
    AnswerResponse
    | ClarificationResponse
    | GeneralAnswerResponse
    | AbstentionResponse
    | ErrorResponse,
    Field(discriminator="type"),
]
WorkflowResponseAdapter: TypeAdapter[WorkflowResponse] = TypeAdapter(WorkflowResponse)


__all__ = [
    "AbstentionResponse",
    "AnswerResponse",
    "Citation",
    "ClarificationResponse",
    "ContextSlot",
    "ErrorResponse",
    "GeneralAnswerResponse",
    "QuestionContext",
    "RetrievalStrategy",
    "Route",
    "RouteDecision",
    "RouteReason",
    "VerificationStatus",
    "WorkflowResponse",
    "WorkflowResponseAdapter",
    "WorkflowState",
    "WorkflowTrace",
]
