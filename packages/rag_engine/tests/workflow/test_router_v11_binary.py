"""ADR-0131 router V11_BINARY (F45.5, experiment): does the Hybrid pack decide the question?

Hybrid by default; Hierarchical when no shown Article decides the asked matter or a provision
outside the pack is needed. The served profile keeps V10_1A until the experiment is measured."""

from __future__ import annotations

import asyncio
import json

import pytest
from edu_law_rag.providers.output_schema import current_output_schema
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.workflow.contracts import QuestionContext, Route, RouteDecision, RouteReason
from edu_law_rag.workflow.router_evidence import ArticleLinks, RouterArticle
from edu_law_rag.workflow.routing import (
    CONTEXT_PROFILES,
    EVIDENCE_PROFILES,
    THINKING_PROFILES,
    RouterProfile,
    RoutingAgent,
    router_prompt_sha256,
)
from edu_law_rag.workflow.runtime import RESEARCH_PROFILE_ENVIRONMENT

ARTICLES = (
    RouterArticle(id="A1", document_id="d", location="Điều 1", text="Một", node_key="node:d:a_1"),
    RouterArticle(id="A2", document_id="d", location="Điều 2", text="Hai", node_key="node:d:a_2"),
)


def output(*, out: bool = False, direct: tuple[str, ...] = ("A1",),
           missing: bool = False) -> str:
    return json.dumps({"outOfScope": out, "directArticles": list(direct),
                       "missingProvision": missing})


def route(content: str, articles: tuple[RouterArticle, ...] = ARTICLES) -> RouteDecision:
    agent = RoutingAgent(FakeJsonChatProvider(model="r", responses=(content,)),
                         profile=RouterProfile.V11_BINARY, article_links=ArticleLinks([]))
    return asyncio.run(agent.route("Học phí là bao nhiêu?", QuestionContext(), evidence=articles))


@pytest.mark.parametrize(("content", "branch", "reason"), [
    (output(), Route.HYBRID_RAG, RouteReason.DIRECT_PROVISION),
    (output(direct=("A1", "A2")), Route.HYBRID_RAG, RouteReason.DIRECT_PROVISION),
    (output(direct=()), Route.HIERARCHICAL_RAG, RouteReason.STRUCTURAL_CONTEXT),
    (output(missing=True), Route.HIERARCHICAL_RAG, RouteReason.MULTI_PROVISION),
])
def test_the_branch_follows_the_binary_answer(content: str, branch: Route,
                                              reason: RouteReason) -> None:
    decision = route(content)
    assert (decision.route, decision.reason) == (branch, reason)
    assert decision.reasoning_type is None


@pytest.mark.parametrize("content", [
    output(direct=("A9",)),  # an Article the router was not shown
    json.dumps({"outOfScope": False, "directArticles": ["A1"]}),  # a field left out
    json.dumps({"outOfScope": False, "directArticles": ["A1"], "missingProvision": "no"}),
    "not json",
])
def test_an_unusable_answer_falls_back_to_hybrid(content: str) -> None:
    decision = route(content)
    assert decision.route is Route.HYBRID_RAG
    assert decision.fallback_cause in {"INVALID_JSON", "INVALID_SCHEMA"}


def test_nothing_to_read_is_hybrid_without_a_call() -> None:
    provider = FakeJsonChatProvider(model="r", responses=())
    agent = RoutingAgent(provider, profile=RouterProfile.V11_BINARY,
                         article_links=ArticleLinks([]))
    decision = asyncio.run(agent.route("Học phí?", QuestionContext(), evidence=()))
    assert decision.route is Route.HYBRID_RAG
    assert not provider.calls


def test_the_schema_offers_only_the_shown_articles() -> None:
    seen: list[dict[str, object]] = []

    class Capture(FakeJsonChatProvider):
        async def complete_json(self, messages):  # type: ignore[no-untyped-def]
            seen.append(current_output_schema() or {})
            return await super().complete_json(messages)

    agent = RoutingAgent(Capture(model="r", responses=(output(),)),
                         profile=RouterProfile.V11_BINARY, article_links=ArticleLinks([]))
    asyncio.run(agent.route("Học phí?", QuestionContext(), evidence=ARTICLES))
    properties = seen[0]["properties"]
    assert set(properties) == {"outOfScope", "directArticles", "missingProvision"}  # type: ignore[arg-type]
    assert properties["directArticles"]["items"]["enum"] == ["A1", "A2"]  # type: ignore[index]


def test_v11_reads_the_answer_context_on_the_thinking_client_and_is_not_served() -> None:
    profile = RouterProfile.V11_BINARY
    assert profile in EVIDENCE_PROFILES and profile in CONTEXT_PROFILES
    assert profile in THINKING_PROFILES
    assert router_prompt_sha256(profile) != router_prompt_sha256(RouterProfile.V10_1A)
    assert RESEARCH_PROFILE_ENVIRONMENT["ADAPTIVE_ROUTER_PROFILE"] == "V14_ENSEMBLE"  # ADR-0132
