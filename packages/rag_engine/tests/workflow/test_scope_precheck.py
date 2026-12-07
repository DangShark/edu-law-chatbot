"""F65: under CORPUS_V2 the served engine refuses, before any model call or retrieval, a question
about another institution or with an admission year the three regulations cannot govern."""

from __future__ import annotations

import asyncio

import pytest
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.retrieval.contracts import Evidence, RetrievalRequest
from edu_law_rag.retrieval.sources import CitationMetadata
from edu_law_rag.workflow import scope_guard
from edu_law_rag.workflow.contracts import QuestionContext, Route
from edu_law_rag.workflow.engine import AdaptiveWorkflow
from edu_law_rag.workflow.scope_guard import ScopeGuardProfile


class CountingRetriever:
    def __init__(self) -> None:
        self.calls: list[RetrievalRequest] = []

    async def retrieve(self, request: RetrievalRequest) -> tuple[Evidence, ...]:
        self.calls.append(request)
        return ()


class NoSources:
    def resolve(self, node_id: str) -> CitationMetadata:
        raise AssertionError("a refused question resolves no source")


def _answer(question: str, guard: ScopeGuardProfile) -> tuple[object, CountingRetriever,
                                                               FakeJsonChatProvider]:
    retriever = CountingRetriever()
    provider = FakeJsonChatProvider(model="fake", responses=())  # any call would fail
    workflow = AdaptiveWorkflow(provider=provider, retriever=retriever, hybrid_retriever=retriever,
                                sources=NoSources(), scope_guard=guard)
    response = asyncio.run(workflow.answer(question, QuestionContext(), request_id="f65"))
    return response, retriever, provider


@pytest.mark.parametrize(("question", "named"), [
    ("Em nhập học 2023 tại đại học bách khoa HN thì điểm nào được học cải thiện", "bách khoa"),
    ("Tôi nhập học năm 2029 thì điểm nào đc học cải thiện", "2029"),
    ("Em nhập học năm 2008 thì bị cảnh báo học vụ khi nào?", "2008"),
])
def test_corpus_v2_refuses_with_the_reason_and_no_call(monkeypatch: pytest.MonkeyPatch,
                                                       question: str, named: str) -> None:
    monkeypatch.setattr(scope_guard, "vietnam_year", lambda: 2026)
    response, retriever, _ = _answer(question, ScopeGuardProfile.CORPUS_V2)
    assert response.type == "GENERAL_ANSWER"
    assert named in response.answer
    assert response.citations == ()
    assert response.trace.route_decision is not None
    assert response.trace.route_decision.route is Route.GENERAL_LLM
    assert retriever.calls == []


def test_corpus_v1_does_not_run_the_check(monkeypatch: pytest.MonkeyPatch) -> None:
    """The measured CORPUS_V1 profile keeps its behaviour: the question is not refused before
    routing (here the fake provider has nothing for the later steps, so no answer comes back)."""
    monkeypatch.setattr(scope_guard, "vietnam_year", lambda: 2026)
    response, _, _ = _answer("Tôi nhập học năm 2029 thì điểm nào đc học cải thiện",
                             ScopeGuardProfile.CORPUS_V1)
    assert "năm nhập học 2029" not in str(getattr(response, "answer", ""))
