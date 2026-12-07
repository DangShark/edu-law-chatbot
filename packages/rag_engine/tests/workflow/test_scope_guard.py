"""T164-F P1: the router's out-of-scope decision checked against the corpus (0 LLM in checks)."""

from __future__ import annotations

import asyncio
import json

import pytest
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.workflow.contracts import QuestionContext, Route
from edu_law_rag.workflow.routing import RouterProfile, RoutingAgent
from edu_law_rag.workflow.scope_guard import (
    ScopeGuardProfile,
    mentions_domain,
    names_other_institution,
    out_of_scope_kept,
)


@pytest.mark.parametrize("question", [
    "Phòng thi 30 người chỉ có một cán bộ coi thi có đúng không?",
    "Nhờ người thi hộ lần hai thì bị xử lý thế nào?",
    "Theo Quy chế 2022 em có được miễn không?",
    "Quyết định 5115/QĐ-ĐHQGHN quy định gì về học kỳ phụ?",
])
def test_corpus_topics_and_corpus_names_are_in_domain(question: str) -> None:
    assert mentions_domain(question)
    assert not out_of_scope_kept(question, regulatory_lookup=False)


@pytest.mark.parametrize("question", [
    "Hôm nay Hà Nội có mưa không, em có nên mang áo mưa đi học không?",
    "Vé xe buýt tháng ưu tiên cho sinh viên ở Hà Nội giá bao nhiêu?",
    "Thủ tục đăng ký ở ký túc xá cho sinh viên gồm những gì?",
    "Em nên chọn ngành Khoa học máy tính hay Kinh tế?",
])
def test_everyday_questions_with_generic_words_stay_out_of_scope(question: str) -> None:
    assert out_of_scope_kept(question, regulatory_lookup=False)


@pytest.mark.parametrize(("question", "other"), [
    ("Quy chế đào tạo của Đại học Bách khoa Hà Nội cho học cải thiện điểm thế nào?", True),
    ("Quy chế của Đại học Kinh tế Quốc dân về học lại?", True),
    ("Trường Đại học Công nghệ cho học lại thế nào?", False),  # a VNU member
    ("Ở ĐH Ngoại ngữ - ĐHQGHN học phần tiếng Anh tính thế nào?", False),
    ("Em học ở VNU, đại học khác có công nhận tín chỉ không?", False),
])
def test_another_institution_is_named_only_outside_vnu(question: str, other: bool) -> None:
    assert names_other_institution(question) is other


def test_another_institution_keeps_out_of_scope_even_with_a_regulation_lookup() -> None:
    question = "Quy chế đào tạo của Đại học Bách khoa Hà Nội cho học cải thiện điểm thế nào?"
    assert mentions_domain(question)
    assert out_of_scope_kept(question, regulatory_lookup=True)


def _route(question: str, guard: ScopeGuardProfile) -> Route:
    provider = FakeJsonChatProvider(model="fake", responses=(json.dumps(
        {"reasoningType": "OUT_OF_SCOPE", "confidence": 0.95}),))
    agent = RoutingAgent(provider, profile=RouterProfile.V7, scope_guard=guard)
    return asyncio.run(agent.route(question, QuestionContext())).route


def test_the_router_sends_an_in_domain_refusal_to_retrieval_only_with_the_guard() -> None:
    question = "Em khóa 2012 thi trong phòng 30 sinh viên chỉ có một cán bộ coi thi, có đúng không?"
    assert _route(question, ScopeGuardProfile.OFF) is Route.GENERAL_LLM
    assert _route(question, ScopeGuardProfile.CORPUS_V1) is Route.HYBRID_RAG


def test_the_router_keeps_another_universitys_regulation_out_of_scope_with_the_guard() -> None:
    question = "Quy chế đào tạo của Đại học Bách khoa Hà Nội cho học cải thiện điểm thế nào?"
    assert _route(question, ScopeGuardProfile.OFF) is Route.HYBRID_RAG  # the 07/11 behaviour
    assert _route(question, ScopeGuardProfile.CORPUS_V1) is Route.GENERAL_LLM
    assert _route("Hôm nay trời có mưa không?", ScopeGuardProfile.CORPUS_V1) is Route.GENERAL_LLM


# --- F65: the check before routing (CORPUS_V2) ---------------------------------------------

from edu_law_rag.workflow.question_scope import admission_years  # noqa: E402
from edu_law_rag.workflow.scope_guard import (  # noqa: E402
    ScopeRefusal,
    other_institution,
    precheck,
)


@pytest.mark.parametrize("question", [
    "Em nhập học 2023 tại đại học bách khoa HN thì điểm nào được học cải thiện",
    "Em nhập học 2023 tại Đại học Bách khoa Hà Nội thì điểm nào được học cải thiện",
    "Quy chế của đại học kinh tế quốc dân về học lại?",
    "Sinh viên NEU bị cảnh báo học vụ khi nào?",
    "Em học ĐHQG TP.HCM thì tốt nghiệp cần bao nhiêu tín chỉ?",
    "Trường đh ngoại thương cho học cải thiện không?",
])
def test_another_institution_is_found_in_any_writing(question: str) -> None:
    assert other_institution(question) is not None


@pytest.mark.parametrize("question", [
    "Sinh viên đại học năm 2 được đăng ký tối đa bao nhiêu tín chỉ?",
    "Trường Đại học Công nghệ cho học lại thế nào?",
    "Em học đại học kinh tế, điểm nào được học cải thiện?",
    "Ở ĐH Ngoại ngữ - ĐHQGHN học phần tiếng Anh tính thế nào?",
    "Em học ĐHQGHN, muốn chuyển sang HUST thì cần điều kiện gì?",
    "Em học ở VNU, đại học khác có công nhận tín chỉ không?",
    "Điều kiện tốt nghiệp theo Quy chế 2022 là gì?",
    # Lower-case Vietnamese words after "đại học/cao đẳng" are not names (đ, ư, ơ are lower case).
    "Em cần bản sao bằng đại học để nộp hồ sơ xin việc, mỗi bản tốn bao nhiêu?",
    "Em đã tốt nghiệp cao đẳng đúng chuyên ngành thì được miễn học phần nào?",
    "Người đã có bằng đại học đầu tiên học văn bằng thứ hai cần điều kiện gì?",
    "Việc cấp bằng đại học được quy định ở đâu?",
    "Trường Đại học Kinh tế đã thông báo lịch thi, em có được thi bù không?",
])
def test_vnu_and_its_members_are_not_refused(question: str) -> None:
    assert other_institution(question) is None


def _years(question: str) -> tuple[int, ...]:
    return admission_years(question, QuestionContext())


def test_an_admission_year_after_the_current_year_is_refused() -> None:
    question = "Tôi nhập học năm 2029 thì điểm nào đc học cải thiện"
    refused = precheck(question, _years(question), current_year=2026)
    assert refused is not None and refused.reason is ScopeRefusal.FUTURE_ADMISSION
    assert "2029" in refused.message and "2026" in refused.message
    cohort = "Sinh viên khóa QH-2030 tốt nghiệp cần bao nhiêu tín chỉ?"
    assert precheck(cohort, _years(cohort), current_year=2026) is not None


def test_an_admission_year_before_2010_is_refused() -> None:
    question = "Em nhập học năm 2008 thì bị cảnh báo học vụ khi nào?"
    refused = precheck(question, _years(question), current_year=2026)
    assert refused is not None and refused.reason is ScopeRefusal.EARLY_ADMISSION


@pytest.mark.parametrize("question", [
    "Tôi nhập học năm 2026 thì điểm nào được học cải thiện?",
    "Em khóa 2010 bị cảnh báo học vụ khi nào?",
    "Em nhập học 2022, dự kiến tốt nghiệp năm 2029 thì cần bao nhiêu tín chỉ?",
    "Sinh viên khóa QH-2020 (nhập học năm 2020) nhưng đến năm 2024 mới xét tốt nghiệp thì áp dụng "
    "điều kiện tốt nghiệp của Quy chế 2014 hay Quy chế 2022?",
])
def test_possible_admission_years_and_other_years_pass(question: str) -> None:
    assert precheck(question, _years(question), current_year=2026) is None


def test_the_caller_context_year_counts_too() -> None:
    years = admission_years("Điểm nào được học cải thiện?", QuestionContext(admission_year=2031))
    assert precheck("Điểm nào được học cải thiện?", years, current_year=2026) is not None
