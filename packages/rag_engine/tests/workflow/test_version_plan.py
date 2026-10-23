import pytest
from edu_law_rag.workflow.contracts import QuestionContext
from edu_law_rag.workflow.question_scope import DOCUMENTS, analyze_question
from edu_law_rag.workflow.version_plan import (
    VersionAblation,
    VersionMode,
    resolve_version_plan,
    retrieval_documents,
)

Q2010, Q2014, Q2022 = DOCUMENTS


def test_named_single_regulation_is_apply() -> None:
    plan = resolve_version_plan("Theo quy chế 2014, điều kiện tốt nghiệp là gì?", QuestionContext())
    assert plan.mode is VersionMode.APPLY
    assert plan.documents == (Q2014,)


def test_decision_number_is_apply() -> None:
    plan = resolve_version_plan("Theo QĐ 3626 thì học cải thiện thế nào?", QuestionContext())
    assert plan.mode is VersionMode.APPLY
    assert plan.documents == (Q2022,)


def test_cohort_resolves_applicable_regulation() -> None:
    plan = resolve_version_plan("Khóa QH2015 bị cảnh báo học vụ khi nào?", QuestionContext())
    assert plan.mode is VersionMode.APPLY
    assert plan.documents == (Q2014,)


def test_admission_year_in_context_resolves_regulation() -> None:
    plan = resolve_version_plan(
        "Điểm nào được học cải thiện?", QuestionContext(admission_year=2023)
    )
    assert plan.mode is VersionMode.APPLY
    assert plan.documents == (Q2022,)


def test_two_named_regulations_is_compare_in_chronological_order() -> None:
    plan = resolve_version_plan(
        "Điều kiện tốt nghiệp ở quy chế 2022 và quy chế 2014 khác nhau thế nào?", QuestionContext()
    )
    assert plan.mode is VersionMode.COMPARE
    assert plan.documents == (Q2014, Q2022)


def test_no_applicability_is_unresolved_over_all_regulations() -> None:
    plan = resolve_version_plan("Điểm nào được học cải thiện?", QuestionContext())
    assert plan.mode is VersionMode.UNRESOLVED
    assert plan.documents == DOCUMENTS


def test_three_regulations_without_years_is_compare_over_corpus() -> None:
    plan = resolve_version_plan(
        "Mức kỷ luật khi gian lận được nêu thế nào trong ba quy chế?", QuestionContext()
    )
    assert plan.mode is VersionMode.COMPARE
    assert plan.documents == DOCUMENTS


def test_three_regulations_phrase_does_not_override_a_resolved_cohort() -> None:
    plan = resolve_version_plan(
        "Khóa QH2015 thì theo ba quy chế bị cảnh báo khi nào?", QuestionContext()
    )
    assert plan.mode is VersionMode.APPLY
    assert plan.documents == (Q2014,)


def test_documents_match_question_scope_analysis() -> None:
    questions = (
        "Theo quy chế 2010 thì sao?",
        "Khóa QH-2022 cần bao nhiêu tín chỉ?",
        "So sánh quy chế 2010, 2014 và 2022 về thang điểm.",
        "Em tuyển sinh năm 2016, học cải thiện?",
        "tôi học năm 2011 thì điểm nào được học cải thiện?",
        "Điều kiện gì?",
    )
    for question in questions:
        assert resolve_version_plan(question, QuestionContext()).documents == (
            analyze_question(question, QuestionContext()).document_ids
        )


def test_subquery_naming_one_regulation_is_masked_to_it() -> None:
    plan = resolve_version_plan(
        "So sánh điều kiện tốt nghiệp giữa quy chế 2014 và 2022.",
        QuestionContext(),
        subqueries=("Điều kiện tốt nghiệp theo quy chế 2014", "Điều kiện tốt nghiệp theo QĐ 3626"),
    )
    assert plan.documents_for("Điều kiện tốt nghiệp theo quy chế 2014") == (Q2014,)
    assert plan.documents_for("Điều kiện tốt nghiệp theo QĐ 3626") == (Q2022,)


def test_subquery_without_regulation_inherits_question_scope() -> None:
    plan = resolve_version_plan(
        "So sánh điều kiện tốt nghiệp giữa quy chế 2014 và 2022.",
        QuestionContext(),
        subqueries=("Điều kiện xét tốt nghiệp gồm những gì",),
    )
    assert plan.documents_for("Điều kiện xét tốt nghiệp gồm những gì") == (Q2014, Q2022)


def test_planner_subquery_cannot_widen_question_scope() -> None:
    plan = resolve_version_plan(
        "Khóa QH2015 bị cảnh báo học vụ khi nào?",
        QuestionContext(),
        subqueries=(
            "Cảnh báo học vụ theo quy chế 2022",
            "Cảnh báo học vụ theo quy chế 2014 và 2022",
        ),
    )
    assert plan.documents_for("Cảnh báo học vụ theo quy chế 2022") == (Q2014,)
    assert plan.documents_for("Cảnh báo học vụ theo quy chế 2014 và 2022") == (Q2014,)


def test_question_itself_and_unknown_query_use_question_scope() -> None:
    question = "So sánh thang điểm quy chế 2010 và 2014."
    plan = resolve_version_plan(question, QuestionContext())
    assert plan.documents_for(question) == (Q2010, Q2014)
    assert plan.documents_for("một câu con không được khai báo") == (Q2010, Q2014)


def test_subquery_scope_is_normalized_for_whitespace() -> None:
    plan = resolve_version_plan(
        "So sánh quy chế 2014 và 2022.", QuestionContext(),
        subqueries=("  Học phí   theo quy chế 2014 ",),
    )
    assert plan.documents_for("Học phí theo quy chế 2014") == (Q2014,)


def _documents(question: str, ablation: VersionAblation) -> tuple[str, ...]:
    return retrieval_documents(analyze_question(question, QuestionContext()), ablation)


def test_no_ablation_keeps_question_scope() -> None:
    assert _documents("Khóa QH2015 học cải thiện?", VersionAblation.NONE) == (Q2014,)
    assert _documents("Theo quy chế 2022 thì sao?", VersionAblation.NONE) == (Q2022,)


def test_no_doc_filter_removes_every_scope() -> None:
    assert _documents("Theo quy chế 2022 thì sao?", VersionAblation.NO_DOC_FILTER) == ()
    assert _documents("Khóa QH2015 học cải thiện?", VersionAblation.NO_DOC_FILTER) == ()


def test_no_applicability_drops_only_inferred_scope() -> None:
    assert _documents("Khóa QH2015 học cải thiện?", VersionAblation.NO_APPLICABILITY) == DOCUMENTS
    assert _documents("Em vào trường năm 2022, học cải thiện?",
                      VersionAblation.NO_APPLICABILITY) == DOCUMENTS
    assert _documents("Theo quy chế 2022 thì sao?",
                      VersionAblation.NO_APPLICABILITY) == (Q2022,)
    assert _documents("So sánh quy chế 2014 và 2022.",
                      VersionAblation.NO_APPLICABILITY) == (Q2014, Q2022)


@pytest.mark.parametrize("mode", list(VersionMode))
def test_mode_values_are_stable(mode: VersionMode) -> None:
    assert mode.value in {"APPLY", "COMPARE", "UNRESOLVED"}
