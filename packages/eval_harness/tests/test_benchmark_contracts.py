import pytest
from edu_law_eval.contracts import (
    Behavior,
    EvaluationCase,
    EvaluationSplit,
    ExpectedRoute,
    ReviewStatus,
)
from edu_law_eval.leakage import LeakageError, validate_no_leakage
from pydantic import ValidationError


def _case(case_id: str, question: str, split: EvaluationSplit) -> EvaluationCase:
    return EvaluationCase(
        case_id=case_id,
        split=split,
        question=question,
        behavior=Behavior.GROUNDED_ANSWER,
        expected_route=ExpectedRoute.STANDARD_RAG,
        required_evidence_node_ids=(
            "node:vnu_qd_3626_2022:attached_regulation:article_23",
        ),
        citation_required=True,
        review_status=ReviewStatus.REVIEWED,
        tags=("direct",),
    )


def test_evaluation_case_enforces_route_evidence_and_citation_consistency() -> None:
    case = _case("dev-001", "Khi nào được rút học phần?", EvaluationSplit.DEVELOPMENT)

    assert case.citation_required is True
    with pytest.raises(ValidationError, match="GENERAL_LLM"):
        EvaluationCase(
            case_id="dev-invalid",
            split=EvaluationSplit.DEVELOPMENT,
            question="Ronaldo là ai?",
            behavior=Behavior.GENERAL_ANSWER,
            expected_route=ExpectedRoute.STANDARD_RAG,
            citation_required=False,
            review_status=ReviewStatus.REVIEWED,
            tags=("general",),
        )


def test_leakage_validator_rejects_exact_and_near_duplicate_questions() -> None:
    development = (_case("dev-001", "Điều kiện rút học phần là gì?", EvaluationSplit.DEVELOPMENT),)
    exact = (_case("test-001", "  điều kiện RÚT học phần là gì ", EvaluationSplit.BENCHMARK),)
    near = (_case("sft-001", "Điều kiện để được rút một học phần là gì?", EvaluationSplit.SFT),)

    with pytest.raises(LeakageError, match="dev-001.*test-001"):
        validate_no_leakage(development, exact, near_duplicate_threshold=0.75)
    with pytest.raises(LeakageError, match="dev-001.*sft-001"):
        validate_no_leakage(development, near, near_duplicate_threshold=0.6)


def test_leakage_validator_accepts_distinct_questions() -> None:
    development = (_case("dev-001", "Khi nào được rút học phần?", EvaluationSplit.DEVELOPMENT),)
    benchmark = (_case("test-001", "Điều kiện tốt nghiệp là gì?", EvaluationSplit.BENCHMARK),)

    validate_no_leakage(development, benchmark, near_duplicate_threshold=0.75)
