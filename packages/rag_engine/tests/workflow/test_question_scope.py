import pytest
from edu_law_rag.workflow.contracts import QuestionContext
from edu_law_rag.workflow.question_scope import DocumentScope, analyze_question


def test_study_year_2011_selects_historical_regulation_without_inventing_admission() -> None:
    analysis = analyze_question(
        "tôi học năm 2011 thì điểm nào được học cải thiện?", QuestionContext()
    )
    assert analysis.scope is DocumentScope.SINGLE
    assert analysis.document_ids == ("vnu_qd_3079_2010",)
    assert analysis.context.admission_year is None
    assert analysis.context.period == "2011"


def test_no_time_reference_consults_all_three_regulations() -> None:
    analysis = analyze_question("Điểm nào được học cải thiện?", QuestionContext())
    assert analysis.scope is DocumentScope.MULTI
    assert analysis.document_ids == (
        "vnu_qd_3079_2010",
        "vnu_qd_5115_2014",
        "vnu_qd_3626_2022",
    )


def test_admission_and_cohort_are_not_confused_with_study_year() -> None:
    admitted = analyze_question("Em tuyển sinh năm 2022, học cải thiện?", QuestionContext())
    assert admitted.document_ids == ("vnu_qd_3626_2022",)
    assert admitted.context.admission_year == 2022
    cohort = analyze_question("Khóa QH2018 có được cải thiện?", QuestionContext())
    assert cohort.document_ids == ("vnu_qd_5115_2014",)
    studied = analyze_question("Em học năm 2018, điểm cải thiện?", QuestionContext())
    assert studied.scope is DocumentScope.MULTI
    assert studied.context.admission_year is None


def test_hyphenated_qh_cohort_selects_2022_without_explicit_context() -> None:
    analysis = analyze_question(
        "Sinh viên A thuộc khóa QH-2022, GPA 3,68, hỏi điều kiện tốt nghiệp?",
        QuestionContext(),
    )
    assert analysis.scope is DocumentScope.SINGLE
    assert analysis.document_ids == ("vnu_qd_3626_2022",)
    assert analysis.context.cohort_code == "QH2022"
    assert analysis.context.admission_year is None


def test_user_document_and_explicit_two_document_comparison_control_scope() -> None:
    explicit = analyze_question(
        "Điều kiện gì?", QuestionContext(document_id="vnu_qd_3626_2022")
    )
    assert explicit.document_ids == ("vnu_qd_3626_2022",)
    comparison = analyze_question("So sánh quy chế 2010 và 2014", QuestionContext())
    assert comparison.document_ids == ("vnu_qd_3079_2010", "vnu_qd_5115_2014")


def test_regulation_year_list_does_not_require_repeating_the_regulation_label() -> None:
    analysis = analyze_question(
        "Các quy định thay đổi thế nào theo Quy chế 2010, 2014 và 2022?",
        QuestionContext(),
    )

    assert analysis.scope is DocumentScope.MULTI
    assert analysis.document_ids == (
        "vnu_qd_3079_2010",
        "vnu_qd_5115_2014",
        "vnu_qd_3626_2022",
    )
    assert analysis.context.document_id is None


def test_multiple_locked_corpus_years_define_the_requested_scope() -> None:
    analysis = analyze_question(
        "Nội dung này được quy định thế nào ở 2014 và 2022?", QuestionContext()
    )

    assert analysis.scope is DocumentScope.MULTI
    assert analysis.document_ids == ("vnu_qd_5115_2014", "vnu_qd_3626_2022")


def test_regulation_abbreviation_and_decision_number_define_single_scope() -> None:
    abbreviated = analyze_question("QC 2014 quy định thế nào?", QuestionContext())
    numbered = analyze_question("Quyết định 3626/QĐ-ĐHQGHN quy định gì?", QuestionContext())

    assert abbreviated.document_ids == ("vnu_qd_5115_2014",)
    assert numbered.document_ids == ("vnu_qd_3626_2022",)


@pytest.mark.parametrize(
    "context",
    [
        QuestionContext(),
        QuestionContext(cohort_code="QH2022"),
        QuestionContext(admission_year=2022),
        QuestionContext(document_id="vnu_qd_3626_2022"),
    ],
)
def test_requested_comparison_scope_survives_cohort_context_and_reanalysis(
    context: QuestionContext,
) -> None:
    question = "Sinh viên QH2022 muốn đối chiếu quy chế 2014 và 2022 về đăng ký học."
    analysis = analyze_question(question, context)
    assert analysis.document_ids == ("vnu_qd_5115_2014", "vnu_qd_3626_2022")
    assert analysis.context.document_id == "vnu_qd_3626_2022"
    assert analyze_question(question, analysis.context) == analysis


@pytest.mark.parametrize(
    "personal_reference",
    ["Sinh viên QH-2022", "Sinh viên nhập học năm 2022", "Sinh viên khóa 2022"],
)
def test_personal_year_is_not_added_to_requested_regulation_year_list(
    personal_reference: str,
) -> None:
    question = f"{personal_reference}: liệt kê quy định ở quy chế 2010 và 2014."
    analysis = analyze_question(question, QuestionContext())
    assert analysis.document_ids == ("vnu_qd_3079_2010", "vnu_qd_5115_2014")
    assert analysis.context.document_id == "vnu_qd_3626_2022"
    assert analyze_question(question, analysis.context).document_ids == analysis.document_ids


def test_mixed_decision_and_regulation_references_are_combined() -> None:
    analysis = analyze_question(
        "Đối chiếu Quyết định 3079/QĐ-ĐHQGHN với QC 2014 về lịch học.", QuestionContext()
    )
    assert analysis.document_ids == ("vnu_qd_3079_2010", "vnu_qd_5115_2014")


@pytest.mark.parametrize(
    ("question", "year", "document"),
    [
        ("Em vào trường năm 2018, học chương trình chuẩn, rút môn được không?", 2018,
         "vnu_qd_5115_2014"),
        ("Em vào trường năm 2022. Em đã bị cảnh báo học vụ 2 lần liên tiếp.", 2022,
         "vnu_qd_3626_2022"),
        ("Sinh viên vào trường 2012 cần bao nhiêu tín chỉ?", 2012, "vnu_qd_3079_2010"),
    ],
)
def test_entering_school_year_is_an_admission_year(
    question: str, year: int, document: str
) -> None:
    analysis = analyze_question(question, QuestionContext())
    assert analysis.document_ids == (document,)
    assert analysis.context.admission_year == year
    assert analysis.applicability_resolved


def test_entering_school_year_is_not_a_requested_regulation() -> None:
    analysis = analyze_question(
        "Em vào trường năm 2014, so sánh quy chế 2014 và 2022 về học cải thiện?",
        QuestionContext(),
    )
    assert analysis.document_ids == ("vnu_qd_5115_2014", "vnu_qd_3626_2022")


@pytest.mark.parametrize(
    ("question", "document_id"),
    [
        ("Em học khóa năm 2012, điểm nào được cải thiện?", "vnu_qd_3079_2010"),
        ("Em vào trường năm 2013 thì học lại thế nào?", "vnu_qd_3079_2010"),
        ("Em học khóa năm 2014, điều kiện tốt nghiệp?", "vnu_qd_5115_2014"),
        ("Em học khóa năm 2016, điều kiện tốt nghiệp?", "vnu_qd_5115_2014"),
        ("Em tuyển sinh năm 2021 thì bị cảnh báo học vụ khi nào?", "vnu_qd_5115_2014"),
        ("Khóa QH-2014 có được học cải thiện?", "vnu_qd_5115_2014"),
        ("Em nhập học năm 2022, điều kiện tốt nghiệp?", "vnu_qd_3626_2022"),
        ("Em học khóa năm 2023, điều kiện tốt nghiệp?", "vnu_qd_3626_2022"),
    ],
)
def test_cohort_year_selects_the_regulation_in_force_at_admission(
    question: str, document_id: str
) -> None:
    """User 28/10 (T166): 2010–2013 → 2010, 2014–2021 → 2014 (2014 itself included), 2022 on
    → 2022; a question with no regulation or cohort consults all three (test above)."""
    analysis = analyze_question(question, QuestionContext())
    assert analysis.scope is DocumentScope.SINGLE
    assert analysis.document_ids == (document_id,)
