"""F22.1 (user 09/11): the admission year written in the question decides the regulation.

VNU has many schools and each numbers its cohorts its own way, so a cohort label only tells that the
year next to it is an admission year. A label alone never yields a year."""

from __future__ import annotations

import pytest
from edu_law_rag.workflow.contracts import QuestionContext
from edu_law_rag.workflow.question_scope import DOCUMENTS, analyze_question

D2010, D2014, D2022 = DOCUMENTS


def analyzed(question: str):
    return analyze_question(question, QuestionContext())


@pytest.mark.parametrize(("question", "year", "document"), [
    # bench-049, the reported case.
    ("Em K67 (vào năm 2022). Em vừa thi được IELTS 6.5, có được miễn không?", 2022, D2022),
    # The same forms with the labels of other schools: the year decides, never the label.
    ("Em K65CA (vào năm 2020), điều kiện tốt nghiệp là gì?", 2020, D2014),
    ("Em CN27 (vào năm 2019), điều kiện tốt nghiệp là gì?", 2019, D2014),
    ("Mình khóa 65 (vào năm 2011) hỏi về thang điểm.", 2011, D2010),
    ("Em K67 (2022) hỏi về tín chỉ.", 2022, D2022),
    ("Em K67 năm 2022 hỏi về tín chỉ.", 2022, D2022),
    ("Em K67, vào năm 2022, hỏi về tín chỉ.", 2022, D2022),
    ("Em K67 - 2022 hỏi về tín chỉ.", 2022, D2022),
    ("Em K67 (vào trường năm 2022) hỏi về tín chỉ.", 2022, D2022),
    # A person entering in a year.
    ("Em vào năm 2022, điều kiện tốt nghiệp là gì?", 2022, D2022),
    ("Tôi vào năm 2015, điều kiện tốt nghiệp là gì?", 2015, D2014),
    ("Sinh viên vào năm 2012 được học cải thiện không?", 2012, D2010),
    # A year of admission with its own word.
    ("Em vừa nhận giấy báo trúng tuyển năm 2023, có được bảo lưu không?", 2023, D2022),
    # The forms that always worked keep working.
    ("Em nhập học năm 2022, tín chỉ tính thế nào?", 2022, D2022),
    ("Em vào trường năm 2015, tín chỉ tính thế nào?", 2015, D2014),
    ("Em là K68 (khóa 2023), GPA tính thế nào?", 2023, D2022),
])
def test_an_admission_year_written_in_the_question_decides(question: str, year: int,
                                                           document: str) -> None:
    analysis = analyzed(question)
    assert analysis.document_ids == (document,)
    assert analysis.context.admission_year == year
    assert analysis.context.document_id == document
    assert analysis.applicability_resolved


@pytest.mark.parametrize("question", [
    # A cohort label alone: its year depends on the school, so nothing is inferred.
    "K67",
    "Em là sinh viên K67, điều kiện tốt nghiệp là gì?",
    "Em CN27 hỏi về tín chỉ.",
    "Em khóa 65 hỏi về tín chỉ.",
    # A year of some other event in the student's life is not the admission year.
    "Em nghỉ học vào năm 2016, có được học lại không?",
    "Em bị cảnh báo học vụ (vào năm 2016), có sao không?",
    "Em bị cảnh báo học vụ vào năm 2016, có sao không?",
    "Học kỳ HK2 năm 2022 em bị cảnh báo, có sao không?",
    "Em đăng ký TC3 năm 2022 được không?",
    # A provision number next to a year is not a cohort label.
    "Điều 10 (vào năm 2016) nói gì về học phần?",
])
def test_nothing_else_is_read_as_an_admission_year(question: str) -> None:
    analysis = analyzed(question)
    assert analysis.context.admission_year is None
    assert analysis.document_ids == DOCUMENTS
    assert not analysis.applicability_resolved


def test_a_named_regulation_still_outranks_the_admission_year() -> None:
    analysis = analyzed("Em K67 (vào năm 2022), theo Quy chế 2014 thì tín chỉ tính thế nào?")
    assert analysis.document_ids == (D2014,)
    assert analysis.context.admission_year == 2022
    assert analysis.explicit_documents


def test_the_admission_year_is_not_a_named_regulation() -> None:
    assert not analyzed("Em K67 (vào năm 2022) hỏi về tín chỉ.").explicit_documents


def test_comparing_regulations_stays_multi_document_with_a_personal_year_beside_it() -> None:
    analysis = analyzed("Em K67 (vào năm 2022), Quy chế 2010 và 2014 khác nhau thế nào?")
    assert analysis.document_ids == (D2010, D2014)


def test_the_caller_context_still_wins_over_the_text() -> None:
    context = QuestionContext(admission_year=2015)
    analysis = analyze_question("Em K67 (vào năm 2022) hỏi về tín chỉ.", context)
    assert analysis.context.admission_year == 2015
    assert analysis.document_ids == (D2014,)
