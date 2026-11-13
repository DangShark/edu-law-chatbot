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
