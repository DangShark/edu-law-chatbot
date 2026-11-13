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

    # Given GPA and a grade-classification question are not an explicit request
    # to compute a new value. Whether a retake ratio matters needs legal support.
    assert calculation_issues(question, (_evidence("Điều kiện xếp hạng tốt nghiệp."),), ()) == ()


def test_cohort_year_is_not_counted_as_a_calculation_operand() -> None:
    assert calculation_issues("QH-2022, GPA 3,68", (), ()) == ()


def test_inline_calculation_cannot_bypass_exact_arithmetic_validation() -> None:
    claim = GroundedClaim(
        text="Trần là 29 tín chỉ. Phép tính: 22 + 4 = 29 tín chỉ.",
        references=(ClaimReference(evidence_id="E1", node_id="node"),),
    )
    neutral = _evidence("Synthetic rule.").model_copy(update={"node_id": "node"})
    assert calculation_issues("Trần tối đa bao nhiêu?", (neutral,), (claim,)) == (
        "CALCULATION_INVALID_1",
    )


@pytest.mark.parametrize("gpa", ("1,49", "2.73", "3,86"))
@pytest.mark.parametrize("question", (
    "GPA học kỳ {gpa}, đăng ký 23 tín chỉ và có 23 tín chỉ F; "
    "chỉ xét ngưỡng GPA thì bị cảnh báo không?",
    "GPA {gpa}/4,00, học 138 tín chỉ; xét riêng điều kiện điểm thì đủ không?",
    "Đã có GPA {gpa}, học 138 tín chỉ và học lại 9 tín chỉ; thuộc nhóm điểm nào?",
))
def test_given_gpa_and_incidental_numbers_do_not_require_new_arithmetic(
    gpa: str, question: str
) -> None:
    assert calculation_issues(
        question.format(gpa=gpa), (_evidence("Synthetic rule."),), (_claim("Đối chiếu ngưỡng."),),
    ) == ()


@pytest.mark.parametrize("question", (
    "Những học phần nào bị loại khỏi cách tính điểm trung bình theo 2010, 2014 và 2022?",
    "Điểm thi chiếm tối thiểu bao nhiêu phần trăm theo 2010 và 2014?",
    "So sánh tỷ lệ tối đa 5% và 10% trong hai quy chế.",
    "Cách tính GPA trên thang 4,00 với chương trình 138 tín chỉ là gì?",
    "Công thức tính điểm trung bình cho 3 học phần, mỗi học phần 2 tín chỉ là gì?",
    "Có cần tính tỷ lệ học lại khi GPA là 2,73 và đã học 138 tín chỉ không?",
    "Điểm thi chiếm bao nhiêu phần trăm tổng điểm theo quy chế 2010?",
    "Tôi không cần tính GPA từ 3 tín chỉ điểm 2 và 4 tín chỉ điểm 3; chỉ hỏi công thức.",
    "GPA được tính thế nào với chương trình 138 tín chỉ trên thang 4?",
    # T164-R bench-267: a passive "được" governs both coordinated verbs (how it is treated).
    "Em khóa 2011, chương trình yêu cầu sáu tín chỉ tự chọn tự do. Môn tự chọn tự do được ghi "
    "bảng điểm và tính GPA thế nào?",
    "Học phần được miễn và tính GPA ra sao?",
))
def test_rule_or_formula_lookup_does_not_require_a_worked_example(question: str) -> None:
    assert calculation_issues(
        question, (_evidence("Synthetic rule."),), (_claim("Quy định theo nguồn."),),
    ) == ()


@pytest.mark.parametrize("question", (
    "Tính GPA cho 2 tín chỉ điểm 3 và 4 tín chỉ điểm 2.",
    "Tính giúp tôi điểm trung bình từ 2 tín chỉ điểm 3 và 4 tín chỉ điểm 2.",
    "Hãy tính tỷ lệ 9 tín chỉ học lại trên 138 tín chỉ.",
    "9 tín chỉ học lại trên 138 tín chỉ chiếm bao nhiêu phần trăm?",
    "Tôi học lại 9 trong tổng 138 tín chỉ; tỷ lệ là bao nhiêu?",
    "Chương trình 138 tín chỉ, đã tích lũy 109; còn thiếu bao nhiêu tín chỉ?",
    "Chương trình 138 tín chỉ, đã tích lũy 109; cần học thêm bao nhiêu tín chỉ?",
    "Tính 17 + 8.",
    "Tính GPA từ các điểm trong bảng đã trích dẫn.",
    "Cách tính GPA là gì? Sau đó hãy tính GPA cho 2 tín chỉ điểm 3 và 4 tín chỉ điểm 2.",
    "Môn tự chọn được ghi bảng điểm; hãy tính GPA cho 2 tín chỉ điểm 3 và 4 tín chỉ điểm 2.",
))
def test_explicit_derivation_requires_visible_arithmetic(question: str) -> None:
    assert calculation_issues(
        question, (_evidence("Synthetic rule."),), (_claim("Kết quả theo dữ kiện."),),
    ) == (
        "CALCULATION_MISSING",
    )


def test_explicit_request_without_question_numbers_can_use_cited_operands() -> None:
    assert calculation_issues(
        "Tính tổng số tín chỉ trong bảng này.",
        (_evidence("Học phần X: 3 tín chỉ; học phần Y: 2 tín chỉ."),),
        (_claim("Tổng là 5 tín chỉ."),),
    ) == ("CALCULATION_MISSING",)


def test_decimal_numerator_in_exact_reported_fraction_is_checked_without_crashing() -> None:
    assert calculation_issues(
        "Tính 3 / 4.", (_evidence("Synthetic rule."),), (_claim("Phép tính: 3 / 4 = 1.5/2."),)
    ) == ()


def test_numeric_lookup_still_rejects_an_invented_wrong_calculation() -> None:
    assert calculation_issues(
        "GPA 2,73, đã học 138 tín chỉ; đủ ngưỡng không?", (_evidence("Synthetic rule."),),
        (_claim("Phép tính: 138 - 2.73 = 100 tín chỉ."),),
    ) == ("CALCULATION_MISMATCH_1",)


@pytest.mark.parametrize("question,conclusion", (
    ("Đã học 109 tín chỉ trong chương trình 138 tín chỉ; đủ chưa?", "Bạn còn thiếu 29 tín chỉ."),
    ("Hai học phần có 2 và 3 tín chỉ với điểm 3 và 2; đủ ngưỡng chưa?", "GPA của bạn là 2,4."),
))
def test_new_numeric_conclusion_requires_a_worked_step_even_without_compute_verb(
    question: str, conclusion: str
) -> None:
    assert calculation_issues(
        question, (_evidence("Synthetic rule."),), (_claim(conclusion),),
    ) == ("CALCULATION_MISSING",)


def test_given_or_cited_numeric_conclusion_is_not_a_new_calculation() -> None:
    assert calculation_issues(
        "GPA của tôi là 2,4; đủ ngưỡng không?", (_evidence("Synthetic rule."),),
        (_claim("GPA của bạn là 2,4."),)
    ) == ()
    assert calculation_issues(
        "GPA tối thiểu là gì?", (_evidence("GPA tối thiểu là 2,4."),),
        (_claim("GPA là 2,4."),),
    ) == ()


def test_a_chained_calculation_checks_every_step_against_the_first(  # T164-R bench-299
) -> None:
    question = ("Một học kỳ có: Thuật toán 3 tín chỉ điểm A, Cơ sở dữ liệu 3 tín chỉ điểm B+, "
                "Xác suất 2 tín chỉ điểm C. Điểm trung bình chung học kỳ là bao nhiêu?")
    evidence = (_evidence("Quy đổi: A = 3,7; B+ = 3,5; C = 2,0."),)
    chained = "Phép tính: (3 * 3,7 + 3 * 3,5 + 2 * 2,0) / (3 + 3 + 2) = 25,6 / 8 = 3,20."

    assert calculation_issues(question, evidence, (_claim(chained),)) == ()
    wrong_step = chained.replace("25,6 / 8", "25,6 / 7")
    assert calculation_issues(question, evidence, (_claim(wrong_step),)) == (
        "CALCULATION_MISMATCH_1",)
    unsourced = chained.replace("3 * 3,7", "3 * 3,9")
    assert calculation_issues(question, evidence, (_claim(unsourced),)) == (
        "CALCULATION_UNSOURCED_INPUT_1",)
    prose_tail = "Phép tính: 25,6 / 8 = 3,2 điểm, tức là 3,2 = 3,2."
    assert calculation_issues(question, evidence, (_claim(prose_tail),)) == (
        "CALCULATION_INVALID_1",)


def test_a_percent_weight_in_the_question_sources_its_decimal_form() -> None:  # bench-304
    question = ("Điểm bộ phận 7,0 chiếm 40% và điểm thi kết thúc 8,0 chiếm 60%. "
                "Điểm học phần sau tính trọng số là bao nhiêu?")
    evidence = (_evidence("Điểm học phần là tổng điểm thành phần nhân trọng số."),)
    claim = _claim("Phép tính: 7,0 × 0,40 + 8,0 × 0,60 = 7,6.")

    assert calculation_issues(question, evidence, (claim,)) == ()
    other = _claim("Phép tính: 7,0 × 0,45 + 8,0 × 0,55 = 7,55.")
    assert calculation_issues(question, evidence, (other,)) == ("CALCULATION_UNSOURCED_INPUT_1",)


def test_a_letter_x_between_operands_is_multiplication() -> None:  # bench-284
    question = "Giải tích 4 tín chỉ điểm B+, Vật lý 3 tín chỉ điểm C. Điểm trung bình là bao nhiêu?"
    evidence = (_evidence("Quy đổi: B+ = 3,5; C = 2,0."),)
    claim = _claim("Phép tính: (3,5 x 4 + 2,0 x 3) / (4 + 3) = 20/7.")

    assert calculation_issues(question, evidence, (claim,)) == ()


def test_an_equals_result_rounded_by_a_cited_rule_is_the_regulation_value() -> None:
    """T164-F (bench-288): "39,1 / 12 = 3,26" was blocked as a mismatch although the cited
    Article rounds the GPA to two decimal places; a wrong or unauthorized value still fails."""
    question = ("Em khóa 2017. Học kỳ vừa rồi em học: Kinh tế vi mô 3 tín chỉ điểm A, Toán kinh "
                "tế 3 tín chỉ điểm B, Tiếng Anh 4 tín chỉ điểm B+ và Pháp luật đại cương 2 tín chỉ "
                "điểm C+. Điểm trung bình chung học kỳ của em là bao nhiêu?")
    rule = _evidence("2. Điểm trung bình chung học kỳ … được tính theo công thức sau và được làm "
                     "tròn đến 2 chữ số thập phân. A tương ứng với 3,7; B tương ứng với 3,0; B+ "
                     "tương ứng với 3,5; C+ tương ứng với 2,5.")
    steps = "(3×3,7 + 3×3,0 + 4×3,5 + 2×2,5) / (3 + 3 + 4 + 2) = 39,1 / 12"
    conclusion = _claim("Điểm trung bình chung học kỳ của em là 3,26.")

    def issues(result: str, evidence: Evidence = rule) -> tuple[str, ...]:
        return calculation_issues(question, (evidence,),
                                  (conclusion, _claim(f"Phép tính: {steps} = {result}.")))

    assert issues("3,26") == ()
    assert issues("3,27") == ("CALCULATION_MISMATCH_2",)  # a wrong value is still blocked
    assert issues("3,3") == ("CALCULATION_MISMATCH_2",)  # one place: no cited rule for it
    no_rule = _evidence("A tương ứng với 3,7; B tương ứng với 3,0; B+ tương ứng với 3,5; C+ "
                        "tương ứng với 2,5.")
    assert issues("3,26", no_rule) == ("CALCULATION_MISMATCH_2",)  # rounding not authorized


def test_an_equals_result_on_an_exact_tie_still_needs_a_half_up_rule() -> None:
    question = "Tính 1 / 8 và làm tròn đến 2 chữ số thập phân."
    claim = _claim("Phép tính: 1 / 8 = 0,13.")

    assert calculation_issues(question, (_evidence("Tính tỷ lệ."),), (claim,)) == (
        "CALCULATION_MISMATCH_1",
    )
    assert calculation_issues(
        question, (_evidence("Từ 5 trở lên làm tròn lên."),), (claim,)) == ()
