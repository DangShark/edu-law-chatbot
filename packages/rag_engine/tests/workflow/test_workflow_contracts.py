from __future__ import annotations

import pytest
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod
from edu_law_rag.workflow.contracts import (
    AbstentionResponse,
    AnswerResponse,
    Citation,
    ClarificationResponse,
    ContextSlot,
    ErrorResponse,
    GeneralAnswerResponse,
    QuestionContext,
    Route,
    RouteDecision,
    RouteReason,
    VerificationStatus,
    WorkflowResponse,
    WorkflowResponseAdapter,
    WorkflowState,
    WorkflowTrace,
)
from pydantic import ValidationError


def test_state_round_trips_with_typed_route_and_context() -> None:
    state = WorkflowState(
        question="Điều kiện học cải thiện là gì?",
        context=QuestionContext(cohort_code="QH2022"),
        route=RouteDecision(
            route=Route.STANDARD_RAG,
            confidence=0.91,
            reason=RouteReason.DIRECT_PROVISION,
        ),
        verification=VerificationStatus.PENDING,
    )

    restored = WorkflowState.model_validate_json(state.model_dump_json(by_alias=True))
    assert restored == state
    assert restored.model_dump(by_alias=True)["context"]["cohortCode"] == "QH2022"


def test_legacy_standard_route_is_read_but_serialized_as_hybrid() -> None:
    decision = RouteDecision.model_validate(
        {
            "route": "STANDARD_RAG",
            "confidence": 0.9,
            "reason": "DIRECT_PROVISION",
            "retrievalStrategy": "STANDARD_ONLY",
        }
    )

    assert decision.route is Route.HYBRID_RAG
    assert decision.model_dump(mode="json", by_alias=True)["route"] == "HYBRID_RAG"
    assert decision.model_dump(mode="json", by_alias=True)["retrievalStrategy"] == "HYBRID_ONLY"


def test_trace_distinguishes_candidate_selected_and_cited_evidence() -> None:
    trace = WorkflowTrace(
        evidence_count=12,
        candidate_evidence_count=101,
        selected_evidence_count=12,
        cited_evidence_count=3,
        reasoning_mode="FAST",
        stage_timings_ms={"retrieval": 25.5, "generation": 1200.0},
    )

    payload = trace.model_dump(mode="json", by_alias=True)
    assert payload["candidateEvidenceCount"] == 101
    assert payload["selectedEvidenceCount"] == 12
    assert payload["citedEvidenceCount"] == 3
    assert payload["reasoningMode"] == "FAST"
    assert payload["stageTimingsMs"]["generation"] == 1200.0


def test_state_rejects_unbounded_repair_and_general_evidence() -> None:
    with pytest.raises(ValidationError):
        WorkflowState(question="Câu hỏi", repair_count=2)
    with pytest.raises(ValidationError, match="General route"):
        WorkflowState(
            question="Câu hỏi",
            route=RouteDecision(
                route=Route.GENERAL_LLM,
                confidence=1.0,
                reason=RouteReason.OUTSIDE_DOMAIN,
            ),
            evidence=(
                Evidence(
                    node_id="node-1",
                    document_id="doc-1",
                    text="Evidence",
                    hierarchy_path=("Điều 1",),
                    page_start=1,
                    page_end=1,
                    retrieval_methods=(RetrievalMethod.DENSE,),
                    score=1.0,
                ),
            ),
        )


def test_public_response_union_round_trips_and_rejects_general_citations() -> None:
    citation = Citation(
        evidence_id="E1",
        node_id="node-1",
        document_id="doc-1",
        document_number="3626/2022",
        hierarchy_path=("Điều 5",),
        canonical_page=3,
    )
    response = AnswerResponse(
        request_id="req-1",
        route=Route.STANDARD_RAG,
        answer="Có thể đăng ký theo điều kiện đã nêu.",
        citations=(citation,),
    )
    parsed = WorkflowResponseAdapter.validate_json(response.model_dump_json(by_alias=True))
    assert parsed == response
    assert parsed.model_dump(by_alias=True)["answerMode"] == "GROUNDED"

    with pytest.raises(ValidationError):
        GeneralAnswerResponse(
            request_id="req-2",
            answer="Kiến thức chung",
            citations=(citation,),
        )


@pytest.mark.parametrize(
    "response",
    [
        ClarificationResponse(
            request_id="req-1",
            question="Bạn nhập học khóa nào?",
            missing_slots=(ContextSlot.COHORT,),
        ),
        GeneralAnswerResponse(request_id="req-2", answer="Câu trả lời kiến thức chung."),
        AbstentionResponse(
            request_id="req-3",
            route=Route.HIERARCHICAL_RAG,
            reason="Không đủ bằng chứng trong corpus.",
        ),
        ErrorResponse(request_id="req-4", code="PROVIDER_ERROR", message="Dịch vụ tạm lỗi."),
    ],
)
def test_each_public_response_variant_round_trips(response: WorkflowResponse) -> None:
    json_value = response.model_dump_json(by_alias=True)
    assert WorkflowResponseAdapter.validate_json(json_value) == response
