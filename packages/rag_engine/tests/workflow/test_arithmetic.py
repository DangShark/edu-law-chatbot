import pytest
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod
from edu_law_rag.workflow.arithmetic import calculation_issues
from edu_law_rag.workflow.grounded import ClaimReference, GroundedClaim


def _evidence(text: str) -> Evidence:
    return Evidence(
        node_id="node-2022",
        document_id="doc-2022",
        text=text,
        hierarchy_path=("Điều 21",),
        page_start=12,
        page_end=12,
        retrieval_methods=(RetrievalMethod.DENSE,),
        score=0.9,
    )


def _claim(text: str) -> GroundedClaim:
    return GroundedClaim(
        text=text,
        references=(ClaimReference(evidence_id="E1", node_id="node-2022"),),
    )


def test_credit_difference_uses_question_values_and_exact_arithmetic() -> None:
    question = "CTĐT yêu cầu 128 tín chỉ, tôi đã tích lũy 92 tín chỉ; còn thiếu bao nhiêu?"
    evidence = (_evidence("Tín chỉ tích lũy hợp lệ được tính vào CTĐT."),)
    claims = (
        _claim("Bạn còn thiếu 36 tín chỉ theo dữ liệu đã cho."),
        _claim("Phép tính: 128 - 92 = 36 tín chỉ."),
    )

    assert calculation_issues(question, evidence, claims) == ()


def test_wrong_result_or_unseen_operand_fails_before_llm_verifier() -> None:
    question = "CTĐT yêu cầu 128 tín chỉ, tôi đã tích lũy 92 tín chỉ; còn thiếu bao nhiêu?"
    evidence = (_evidence("Tín chỉ tích lũy hợp lệ được tính vào CTĐT."),)

    wrong_result = calculation_issues(
        question, evidence, (_claim("Phép tính: 128 - 92 = 34 tín chỉ."),)
    )
    assert wrong_result == ("CALCULATION_MISMATCH_1",)
    unseen_operand = calculation_issues(
        question, evidence, (_claim("Phép tính: 130 - 92 = 38 tín chỉ."),)
    )
    assert unseen_operand == ("CALCULATION_UNSOURCED_INPUT_1",)


def test_credit_conclusion_must_agree_with_verified_calculation() -> None:
    question = "CTĐT yêu cầu 128 tín chỉ, tôi đã tích lũy 92 tín chỉ; còn thiếu bao nhiêu?"
    evidence = (_evidence("Tín chỉ tích lũy hợp lệ được tính vào CTĐT."),)
    claims = (
        _claim("Bạn còn thiếu 35 tín chỉ."),
        _claim("Phép tính: 128 - 92 = 36 tín chỉ."),
    )

    assert calculation_issues(question, evidence, claims) == ("CALCULATION_CONCLUSION_MISMATCH_2",)


def test_gpa_conclusion_must_agree_with_verified_calculation() -> None:
    question = "Tính GPA cho 3 tín chỉ điểm 3,7; 4 tín chỉ điểm 3,0; 2 tín chỉ điểm 2,5."
    evidence = (_evidence("Điểm trung bình được làm tròn đến hai chữ số thập phân."),)
    claims = (
        _claim("GPA của bạn là 3,13 theo dữ liệu đã cho."),
        _claim("Phép tính: (3.7*3 + 3.0*4 + 2.5*2)/(3+4+2) ≈ 3.12 GPA."),
    )

    assert calculation_issues(question, evidence, claims) == ("CALCULATION_CONCLUSION_MISMATCH_2",)


def test_gpa_threshold_is_not_mistaken_for_calculated_conclusion() -> None:
    question = "Tính GPA cho 3 tín chỉ điểm 3,7; 4 tín chỉ điểm 3,0; 2 tín chỉ điểm 2,5."
    evidence = (_evidence("GPA phải đạt tối thiểu 2,0 và làm tròn đến hai chữ số thập phân."),)
    claims = (
        _claim("GPA phải đạt tối thiểu 2,0; GPA của bạn là 3,12 theo dữ liệu đã cho."),
        _claim("Phép tính: (3.7*3 + 3.0*4 + 2.5*2)/(3+4+2) ≈ 3.12 GPA."),
    )

    assert calculation_issues(question, evidence, claims) == ()


def test_weighted_gpa_rounds_only_with_explicit_two_decimal_rule() -> None:
    question = "Tính GPA cho 3 tín chỉ điểm 3,7; 4 tín chỉ điểm 3,0; 2 tín chỉ điểm 2,5."
    expression = "(3.7 * 3 + 3.0 * 4 + 2.5 * 2) / (3 + 4 + 2)"
    rounded = _claim(f"Phép tính: {expression} ≈ 3.12 GPA.")

    assert (
        calculation_issues(
            question,
            (_evidence("Điểm trung bình được làm tròn đến hai chữ số thập phân."),),
            (rounded,),
        )
        == ()
    )
    assert calculation_issues(
        question,
        (_evidence("Điểm trung bình tính theo tín chỉ."),),
        (rounded,),
    ) == ("CALCULATION_ROUNDING_UNSUPPORTED_1",)


def test_rounding_rule_from_uncited_other_document_cannot_authorize_result() -> None:
    question = "Tính GPA cho 3 tín chỉ điểm 3,7; 4 tín chỉ điểm 3,0; 2 tín chỉ điểm 2,5."
    first = _evidence("Công thức GPA theo số tín chỉ.")
    second = _evidence("Làm tròn đến hai chữ số thập phân.").model_copy(
        update={"node_id": "node-2014", "document_id": "doc-2014"}
    )
    claim = _claim("Phép tính: (3.7*3 + 3.0*4 + 2.5*2)/(3+4+2) ≈ 3.12 GPA.")

    assert calculation_issues(question, (first, second), (claim,)) == (
        "CALCULATION_ROUNDING_UNSUPPORTED_1",
    )


def test_percentage_uses_exact_fraction_before_rounding() -> None:
    question = "7 tín chỉ F trên tổng 120 tín chỉ; làm tròn tỷ lệ đến 2 chữ số thập phân."
    claim = _claim("Phép tính: 7 / 120 * 100 ≈ 5.83 %.")

    assert calculation_issues(question, (_evidence("Tỷ lệ tín chỉ F."),), (claim,)) == ()


def test_nonterminating_ratio_can_be_reported_exactly_without_rounding_rule() -> None:
    question = "Tính tỷ lệ 7 tín chỉ F trên tổng 120 tín chỉ."
    claim = _claim("Phép tính: 7 / 120 * 100 = 35/6 %.")

    assert calculation_issues(question, (_evidence("Tỷ lệ tín chỉ F."),), (claim,)) == ()


def test_percentage_threshold_in_cited_rule_allows_exact_base_100_conversion() -> None:
    question = "Chương trình 120 tín chỉ, từng học lại 7 tín chỉ; xếp hạng nào?"
    cited_rule = (_evidence("Hạ một hạng nếu học phần phải học lại vượt quá 5%."),)
    claim = _claim("Phép tính: 120 * 5 / 100 = 6 tín chỉ.")

    assert calculation_issues(question, cited_rule, (claim,)) == ()
    assert calculation_issues(
        question, (_evidence("Hạng tốt nghiệp dựa trên GPA."),), (claim,)
    ) == ("CALCULATION_UNSOURCED_INPUT_1",)


@pytest.mark.parametrize(
    ("total", "rate", "threshold"),
    [(140, "10", "14"), (80, "7.5", "6"), (180, "2.5", "4.5")],
)
def test_percentage_threshold_is_not_tied_to_one_program_or_rate(
    total: int, rate: str, threshold: str
) -> None:
    question = f"Chương trình có {total} tín chỉ; ngưỡng được tính thế nào?"
    cited_rule = (_evidence(f"Ngưỡng tín chỉ phải học lại là {rate}%."),)
    claim = _claim(f"Phép tính: {total} * {rate} / 100 = {threshold} tín chỉ.")

    assert calculation_issues(question, cited_rule, (claim,)) == ()


def test_halfway_rounding_is_not_guessed_without_an_explicit_tie_rule() -> None:
    question = "Tính 1 / 8 và làm tròn đến 2 chữ số thập phân."
    claim = _claim("Phép tính: 1 / 8 ≈ 0.13.")

    assert calculation_issues(question, (_evidence("Tính tỷ lệ."),), (claim,)) == (
        "CALCULATION_ROUNDING_TIE_UNSPECIFIED_1",
    )


def test_division_by_zero_and_executable_expression_are_rejected() -> None:
    question = "Tính từ 128 tín chỉ và 92 tín chỉ."
    evidence = (_evidence("Tín chỉ tích lũy."),)

    assert calculation_issues(question, evidence, (_claim("Phép tính: 128 / 0 = 0."),)) == (
        "CALCULATION_INVALID_1",
    )
    assert calculation_issues(
        question, evidence, (_claim("Phép tính: __import__('os').system('x') = 0."),)
    ) == ("CALCULATION_INVALID_1",)


def test_explicit_arithmetic_question_requires_visible_step_but_missing_data_does_not() -> None:
    evidence = (_evidence("Tín chỉ tích lũy hợp lệ được tính vào CTĐT."),)
    conclusion = (_claim("Bạn còn thiếu 36 tín chỉ."),)

    assert calculation_issues(
        "CTĐT 128 tín chỉ, tôi tích lũy 92 tín chỉ, còn thiếu bao nhiêu?",
        evidence,
        conclusion,
    ) == ("CALCULATION_MISSING",)
    assert (
        calculation_issues(
            "Tôi đã tích lũy 92 tín chỉ, còn thiếu bao nhiêu?",
            evidence,
            (_claim("Chưa đủ dữ liệu về tổng tín chỉ CTĐT để tính."),),
        )
        == ()
    )
    assert (
        calculation_issues(
            "Quy chế 2022 yêu cầu bao nhiêu tín chỉ?",
            evidence,
            (_claim("Quy chế nêu ngưỡng theo chương trình."),),
        )
        == ()
    )


@pytest.mark.parametrize("gpa", ("3,68/4,00", "3.68/4.00"))
def test_decimal_gpa_with_cohort_year_does_not_crash_calculation_check(gpa: str) -> None:
    question = (
        "Sinh viên A thuộc khóa QH-2022, chương trình 120 tín chỉ, "
        f"GPA {gpa}, từng học lại 7 tín chỉ. Nếu tốt nghiệp thì xếp hạng nào?"
    )

    assert calculation_issues(question, (_evidence("Điều kiện xếp hạng tốt nghiệp."),), ()) == (
        "CALCULATION_MISSING",
    )


def test_cohort_year_is_not_counted_as_a_calculation_operand() -> None:
    assert calculation_issues("QH-2022, GPA 3,68", (), ()) == ()


def test_inline_calculation_cannot_bypass_exact_arithmetic_validation() -> None:
    claim = GroundedClaim(
        text="Trần là 29 tín chỉ. Phép tính: 22 + 4 = 29 tín chỉ.",
        references=(ClaimReference(evidence_id="E1", node_id="node"),),
    )
    assert calculation_issues("Trần tối đa bao nhiêu?", (), (claim,)) == ("CALCULATION_INVALID_1",)
