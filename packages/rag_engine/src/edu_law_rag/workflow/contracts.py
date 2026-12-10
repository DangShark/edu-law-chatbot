from __future__ import annotations

from enum import StrEnum
from typing import Annotated, Any, Literal

from pydantic import (
    Field,
    SerializerFunctionWrapHandler,
    TypeAdapter,
    model_serializer,
    model_validator,
)

from edu_law_rag.providers.diagnostics import ProviderFailureCode
from edu_law_rag.providers.telemetry import FinishReason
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


class ReasoningType(StrEnum):
    """Benchmark v2 reasoning types a router may assign (ADR-0114; taxonomy §1)."""

    OUT_OF_SCOPE = "OUT_OF_SCOPE"
    L1_LOOKUP = "L1_LOOKUP"
    L2_LIGHT_REASONING = "L2_LIGHT_REASONING"
    R1_CROSS_DOCUMENT = "R1_CROSS_DOCUMENT"
    R2_REFERENCE_EXCEPTION = "R2_REFERENCE_EXCEPTION"
    R3_MULTI_HOP_CHAIN = "R3_MULTI_HOP_CHAIN"
    R4_CALCULATION = "R4_CALCULATION"
    R5_STRUCTURE_AGGREGATE = "R5_STRUCTURE_AGGREGATE"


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
    fallback_cause: Literal[
        "INVALID_JSON", "INVALID_SCHEMA", "LOW_CONFIDENCE", "ROUTE_REASON_CONFLICT",
        "ROUTER_UNSURE", "ROUTER_FAILED",
    ] | None = None
    route: Route
    confidence: float = Field(ge=0, le=1, allow_inf_nan=False)
    reason: RouteReason
    retrieval_strategy: RetrievalStrategy | None = None
    normalized_context: QuestionContext = Field(default_factory=QuestionContext)
    # Router V7 (ADR-0114): the reasoning type the route was derived from.
    reasoning_type: ReasoningType | None = None
    # Router V9 (F21.2): what the branch was derived from besides the type.
    needed_article_count: int | None = Field(default=None, ge=0)
    needs_calculation: bool | None = None
    # Router V10 (F21.9): the type read from the question alone, and whether the Articles it needs
    # are joined by a graph link or come from two regulations.
    question_reasoning_type: ReasoningType | None = None
    needed_articles_joined: bool | None = None

    @model_serializer(mode="wrap")
    def _omit_absent_reasoning_type(self, handler: SerializerFunctionWrapHandler) -> Any:
        """Other router profiles keep the exact trace they produced before router V7."""
        data = handler(self)
        if isinstance(data, dict):
            if self.reasoning_type is None:
                data.pop("reasoningType", None)
                data.pop("reasoning_type", None)
            if self.needed_article_count is None:
                data.pop("neededArticleCount", None)
                data.pop("needed_article_count", None)
            if self.needs_calculation is None:
                data.pop("needsCalculation", None)
                data.pop("needs_calculation", None)
            if self.question_reasoning_type is None:
                data.pop("questionReasoningType", None)
                data.pop("question_reasoning_type", None)
            if self.needed_articles_joined is None:
                data.pop("neededArticlesJoined", None)
                data.pop("needed_articles_joined", None)
        return data


class Citation(ContractModel):
    evidence_id: str = Field(pattern=r"^E[1-9][0-9]*$")
    node_id: str = Field(min_length=1)
    document_id: str = Field(min_length=1)
    document_number: str = Field(min_length=1)
    hierarchy_path: tuple[str, ...] = Field(min_length=1)
    canonical_page: int = Field(ge=1)


class ProviderCallTrace(ContractModel):
    stage: str | None = None
    elapsed_ms: float = Field(ge=0)
    prompt_tokens: int | None = Field(default=None, ge=0)
    completion_tokens: int | None = Field(default=None, ge=0)
    total_tokens: int | None = Field(default=None, ge=0)
    finish_reason: FinishReason | None = None


class OutputAttemptTrace(ContractModel):
    stage: str | None = None
    attempt: int = Field(ge=1)
    schema_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    input_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    response_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    error_code: Literal[
        "INVALID_SCHEMA", "INVALID_ENVELOPE", "INVALID_JSON", "EMPTY_CONTENT",
        "TRUNCATED", "INCOMPLETE", "PROVIDER_REQUEST_ERROR", "PROVIDER_CONTEXT_LIMIT",
        "PROVIDER_TIMEOUT", "PROVIDER_RATE_LIMIT", "UNCLASSIFIED_FAILURE",
    ] | None = None
    field_paths: tuple[str, ...] = ()
    status_code: int | None = Field(default=None, ge=100, le=599)
    finish_reason: FinishReason | None = None


class WorkflowFailureTrace(ContractModel):
    """Allowlisted failure metadata only; never raw exception text or model output."""

    stage: str
    error_code: ProviderFailureCode
    response_code: Literal[
        "INVALID_ENVELOPE", "INVALID_JSON", "EMPTY_CONTENT", "TRUNCATED", "INCOMPLETE",
    ] | None = None
    status_code: int | None = Field(default=None, ge=100, le=599)


class ScopeExtractionTrace(ContractModel):
    """F28.2: what the scope-extraction step did; absent when the step is OFF."""

    status: Literal["NOT_NEEDED", "EXTRACTED", "FALLBACK"]
    cues: tuple[str, ...] = ()
    named_document_ids: tuple[str, ...] = ()
    admission_years: tuple[int, ...] = ()
    rejected_count: int = Field(default=0, ge=0)
    rejections: tuple[str, ...] = ()
    fallback_cause: str | None = None


class WorkflowTrace(ContractModel):
    initial_route: Route | None = None
    retrieval_escalation_reason: str | None = None
    clarification_required: bool = False
    missing_slots: tuple[ContextSlot, ...] = ()
    normalized_context: QuestionContext = Field(default_factory=QuestionContext)
    route_decision: RouteDecision | None = None
    # F28.2: left out of dumps while the step is OFF, so that trace keeps its earlier shape.
    scope_extraction: ScopeExtractionTrace | None = Field(
        default=None, exclude_if=lambda value: value is None)
    # ADR-0125 B4 (ADR-0130): the neighbours packing added and the units it trimmed; absent
    # while packing is OFF, so that trace keeps its earlier shape.
    structural_packing: dict[str, Any] | None = Field(
        default=None, exclude_if=lambda value: value is None)
    # ADR-0131 (F45.2): the Hierarchical plan the retriever validated (category, intent, subqueries,
    # entities, F38.2 text seeds), for diagnosis only; absent on the Hybrid branch.
    retrieval_plan: dict[str, Any] | None = Field(
        default=None, exclude_if=lambda value: value is None)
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
    provider_max_prompt_tokens: int | None = Field(default=None, ge=0)
    provider_max_total_tokens: int | None = Field(default=None, ge=0)
    provider_calls: tuple[ProviderCallTrace, ...] = ()
    failures: tuple[WorkflowFailureTrace, ...] = ()
    output_attempts: tuple[OutputAttemptTrace, ...] = ()
    first_verification: VerificationStatus | None = None
    first_issues: tuple[str, ...] = ()
    repair_eligible: bool = False
    repair_attempted: bool = False
    final_verification: VerificationStatus | None = None
    final_issues: tuple[str, ...] = ()


# F70 (user 10/12/2026): the one length limit of a question, from the API and the web input box
# to every question part the answer step writes; a longer question once passed the API (4.000) and
# failed inside the workflow (QuestionPart, 2.000) with an internal error.
MAX_QUESTION_CHARACTERS = 2000


class WorkflowState(ContractModel):
    question: str = Field(min_length=1, max_length=MAX_QUESTION_CHARACTERS)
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


class MissingFact(ContractModel):
    name: str = Field(min_length=1, max_length=120)
    question: str = Field(min_length=1, max_length=500)


class ClarificationResponse(ContractModel):
    type: Literal["CLARIFICATION"] = "CLARIFICATION"
    request_id: str = Field(min_length=1)
    question: str = Field(min_length=1)
    missing_slots: tuple[ContextSlot, ...]
    missing_facts: tuple[MissingFact, ...] = Field(
        default=(), max_length=6, exclude_if=lambda value: not value,
    )
    trace: WorkflowTrace = Field(default_factory=WorkflowTrace)

    @model_validator(mode="after")
    def require_missing_information(self) -> ClarificationResponse:
        if not self.missing_slots and not self.missing_facts:
            raise ValueError("Clarification requires missingSlots or missingFacts")
        return self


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
    "MAX_QUESTION_CHARACTERS",
    "AbstentionResponse",
    "AnswerResponse",
    "Citation",
    "ClarificationResponse",
    "ContextSlot",
    "ErrorResponse",
    "GeneralAnswerResponse",
    "MissingFact",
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
