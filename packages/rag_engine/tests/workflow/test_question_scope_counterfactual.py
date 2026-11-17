"""F44.5 (17/11): a counterfactual question keeps the student's own regulation in scope.

"Em khóa 2016 ... ? Nếu theo Quy chế 2022 thì sao?" asks for the result under the regulation that
governs the student's cohort and under the named one. The named regulation used to replace the
cohort's regulation (``requested or applicable``), so retrieval searched 2022 only and every branch
missed the governing rule. A regulation named as a plain request ("theo Quy chế 2014 thì...") still
outranks the cohort (F22.1, AGENT-SCOPE-004 keeps the requested document; it never asked to drop the
applicable one). Questions here are written for the test, not copied from a benchmark."""

from __future__ import annotations

import pytest
from edu_law_rag.workflow.contracts import QuestionContext
from edu_law_rag.workflow.question_scope import (
    DOCUMENTS,
    ScopeExtraction,
    ScopeExtractionStatus,
    analyze_question,
)
from edu_law_rag.workflow.version_plan import VersionMode, resolve_version_plan

D2010, D2014, D2022 = DOCUMENTS


@pytest.mark.parametrize(("question", "applicable", "named"), [
    ("Em khóa 2016 bị điểm F môn bắt buộc, em có phải học lại không? Nếu theo Quy chế 2022 "
     "thì sao?", D2014, D2022),
    ("Em khóa 2012 xin nghỉ ốm được bao lâu? Nếu áp Quy chế 2022 thì có khác không?",
     D2010, D2022),
    ("Em nhập học năm 2023, điểm D có được tính tích lũy không? Giả sử theo Quy chế 2014 "
     "thì kết quả thế nào?", D2022, D2014),
    ("Em khóa 2019 muốn học song song hai chương trình, cần điều kiện gì? Còn theo QC 2010 "
     "thì sao?", D2014, D2010),
    ("Em vào trường năm 2015, điều kiện tốt nghiệp của em so với Quy chế 2022 có khác không?",
     D2014, D2022),
    ("Em khóa 2013, nếu là Quyết định 3626 thì em có bị cảnh báo học vụ không?", D2010, D2022),
])
def test_a_counterfactual_regulation_keeps_the_cohort_regulation(
    question: str, applicable: str, named: str,
) -> None:
    analysis = analyze_question(question, QuestionContext())
    assert analysis.document_ids == tuple(d for d in DOCUMENTS if d in {applicable, named})
    assert analysis.context.document_id == applicable
    assert analysis.explicit_documents
    # The normalized context is analyzed again downstream; the scope must not collapse.
    assert analyze_question(question, analysis.context) == analysis
    assert resolve_version_plan(question, analysis.context).mode is VersionMode.COMPARE


def test_the_caller_context_counts_as_the_students_regulation() -> None:
    question = "Em có bị buộc thôi học không? Nếu theo Quy chế 2022 thì sao?"
    for context in (QuestionContext(admission_year=2016),
                    QuestionContext(document_id=D2014)):
        assert analyze_question(question, context).document_ids == (D2014, D2022)


def test_the_extraction_path_keeps_the_cohort_regulation_too() -> None:
    question = "Em khóa 2016 có bị hạ hạng tốt nghiệp không? Nếu theo quy chế mới nhất thì sao?"
    scope = ScopeExtraction(ScopeExtractionStatus.EXTRACTED, named_documents=(D2022,),
                            admission_years=(2016,))
    analysis = analyze_question(question, QuestionContext(), scope)
    assert analysis.document_ids == (D2014, D2022)
    assert analyze_question(question, analysis.context, scope) == analysis


@pytest.mark.parametrize("question", [
    # A plain request for one regulation still outranks the cohort (F22.1).
    "Em khóa 2016, theo Quy chế 2022 thì học lại tính thế nào?",
    "Em K67 (vào năm 2022), theo Quy chế 2014 thì tín chỉ tính thế nào?",
])
def test_a_plain_named_regulation_still_outranks_the_cohort(question: str) -> None:
    analysis = analyze_question(question, QuestionContext())
    assert len(analysis.document_ids) == 1
    assert analysis.context.document_id not in analysis.document_ids


def test_a_counterfactual_naming_the_students_own_regulation_stays_single() -> None:
    analysis = analyze_question(
        "Em khóa 2023 có được học vượt không? Nếu theo Quy chế 2022 thì sao?", QuestionContext())
    assert analysis.document_ids == (D2022,)


def test_without_a_known_cohort_the_named_regulation_alone_is_the_scope() -> None:
    analysis = analyze_question("Nếu theo Quy chế 2022 thì điểm D có được tích lũy không?",
                                QuestionContext())
    assert analysis.document_ids == (D2022,)
