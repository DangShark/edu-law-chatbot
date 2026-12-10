"""ADR-0120 router V10.1: question -> retrieval -> router -> one branch; off until promoted."""

from __future__ import annotations

import asyncio
import json

import pytest
from edu_law_rag.providers.chat import (
    ProviderRequestError,
    ProviderResponseCode,
    ProviderResponseError,
)
from edu_law_rag.providers.output_schema import current_output_schema
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.workflow.contracts import (
    QuestionContext,
    ReasoningType,
    Route,
    RouteDecision,
    RouteReason,
)
from edu_law_rag.workflow.router_evidence import ArticleLinks, RouterArticle
from edu_law_rag.workflow.routing import (
    CONTEXT_PROFILES,
    EVIDENCE_PROFILES,
    TAXONOMY_PROFILES,
    RouterProfile,
    RoutingAgent,
    router_prompt_sha256,
)
from edu_law_rag.workflow.scope_guard import ScopeGuardProfile

KEY = "node:d:reg:article_{}"
ARTICLES = (
    RouterArticle(id="A1", document_id="d", location="Điều 1", text="Một", node_key=KEY.format(1)),
    RouterArticle(id="A2", document_id="d", location="Điều 2", text="Hai", node_key=KEY.format(2)),
    RouterArticle(id="A3", document_id="d", location="Điều 3", text="Ba", node_key=KEY.format(3)),
    RouterArticle(id="A4", document_id="e", location="Điều 1", text="Bốn",
                  node_key="node:e:reg:article_1"),
)
LINKS = ArticleLinks([(KEY.format(1), KEY.format(2))])


def output(*, out: bool = False, needed: tuple[str, ...] = ("A1",), calculation: bool = False,
           kind: str = "L1_LOOKUP") -> str:
    return json.dumps({"outOfScope": out, "neededArticles": list(needed),
                       "needsCalculation": calculation, "reasoningType": kind})


def route(content: str | Exception, question: str = "Học phí là bao nhiêu?",
          articles: tuple[RouterArticle, ...] = ARTICLES, **options: object) -> RouteDecision:
    agent = RoutingAgent(FakeJsonChatProvider(model="r", responses=(content,)),
                         profile=RouterProfile.V10_1, article_links=LINKS,
                         **options)  # type: ignore[arg-type]
    return asyncio.run(agent.route(question, QuestionContext(), evidence=articles))


@pytest.mark.parametrize(("content", "branch"), [
    (output(), Route.HYBRID_RAG),
    (output(kind="L2_LIGHT_REASONING"), Route.HYBRID_RAG),
    (output(needed=()), Route.HYBRID_RAG),
    (output(needed=("A1", "A1")), Route.HYBRID_RAG),  # a repeated id is one Article
    (output(kind="R2_REFERENCE_EXCEPTION"), Route.HIERARCHICAL_RAG),
    (output(calculation=True), Route.HIERARCHICAL_RAG),
    (output(needed=("A1", "A2")), Route.HIERARCHICAL_RAG),  # joined by a graph link
    (output(needed=("A1", "A3")), Route.HIERARCHICAL_RAG),  # not joined: the graph does not veto
    (output(needed=("A1", "A4")), Route.HIERARCHICAL_RAG),  # two regulations
])
def test_the_code_decides_the_branch(content: str, branch: Route) -> None:
    assert route(content).route is branch


def test_the_graph_link_stays_in_the_trace_only() -> None:
    linked = route(output(needed=("A1", "A2")))
    unlinked = route(output(needed=("A1", "A3")))
    assert linked.needed_articles_joined is True and unlinked.needed_articles_joined is False
    assert linked.route is unlinked.route is Route.HIERARCHICAL_RAG
    assert route(output(needed=("A1", "A4"))).needed_articles_joined is True


def test_the_decision_keeps_what_it_was_derived_from() -> None:
    decision = route(output(needed=("A1", "A3", "A1"), calculation=True))
    assert decision.confidence == 1.0
    assert decision.reasoning_type is ReasoningType.L1_LOOKUP
    assert decision.question_reasoning_type is None
    assert decision.needed_article_count == 2
    assert decision.needs_calculation is True
    assert decision.reason is RouteReason.MULTI_PROVISION
    assert route(output(kind="R1_CROSS_DOCUMENT")).reason is RouteReason.TEMPORAL_COMPARISON


@pytest.mark.parametrize(("failure", "cause"), [
    (ProviderRequestError("down"), "ROUTER_FAILED"),
    (ProviderResponseError("cut", code=ProviderResponseCode.TRUNCATED), "ROUTER_FAILED"),
    (ProviderResponseError("bad", code=ProviderResponseCode.INVALID_JSON), "INVALID_JSON"),
])
def test_a_failed_router_goes_to_hybrid(failure: Exception, cause: str) -> None:
    decision = route(failure)
    assert decision.route is Route.HYBRID_RAG
    assert decision.fallback_cause == cause


@pytest.mark.parametrize("content", [
    "{}",
    # The fields V10 had are gone: an output carrying them is not this router's.
    json.dumps({"outOfScope": False, "neededArticles": [], "needsCalculation": False,
                "reasoningType": "L1_LOOKUP", "certain": True}),
    output(needed=("A9",)),  # not an Article it was shown
    output(kind="OUT_OF_SCOPE"),
    output(kind="R9"),
    json.dumps({"outOfScope": "no", "neededArticles": [], "needsCalculation": False,
                "reasoningType": "L1_LOOKUP"}),
    json.dumps({"outOfScope": False, "neededArticles": "A1", "needsCalculation": False,
                "reasoningType": "L1_LOOKUP"}),
    json.dumps({"outOfScope": False, "neededArticles": [], "needsCalculation": 1,
                "reasoningType": "L1_LOOKUP"}),
])
def test_an_invalid_decision_goes_to_hybrid(content: str) -> None:
    decision = route(content)
    assert decision.route is Route.HYBRID_RAG
    assert decision.fallback_cause == "INVALID_SCHEMA"


def test_nothing_retrieved_goes_to_hybrid_without_a_call() -> None:
    agent = RoutingAgent(FakeJsonChatProvider(model="r", responses=()),
                         profile=RouterProfile.V10_1, article_links=LINKS)
    decision = asyncio.run(agent.route("Hỏi?", QuestionContext()))
    assert decision.route is Route.HYBRID_RAG
    assert decision.fallback_cause == "ROUTER_UNSURE"


def test_out_of_scope_goes_general_and_keeps_the_scope_guard() -> None:
    plain = route(output(out=True), question="Thời tiết hôm nay thế nào?",
                  scope_guard=ScopeGuardProfile.CORPUS_V1)
    assert plain.route is Route.GENERAL_LLM
    assert plain.reasoning_type is ReasoningType.OUT_OF_SCOPE
    guarded = route(output(out=True), question="Điều kiện tốt nghiệp theo quy chế 2022 là gì?",
                    scope_guard=ScopeGuardProfile.CORPUS_V1)
    assert guarded.route is Route.HYBRID_RAG
    assert guarded.fallback_cause == "ROUTE_REASON_CONFLICT"


def test_the_router_is_sent_the_articles_as_data_under_the_short_schema() -> None:
    seen: list[object] = []

    class Recording(FakeJsonChatProvider):
        async def complete_json(self, messages):  # type: ignore[no-untyped-def]
            seen.extend((messages, current_output_schema()))
            return await super().complete_json(messages)

    agent = RoutingAgent(Recording(model="r", responses=(output(),)), profile=RouterProfile.V10_1,
                         article_links=LINKS)
    asyncio.run(agent.route("Hỏi?", QuestionContext(), evidence=ARTICLES))
    messages, schema = seen
    body = json.loads(messages[-1].content)  # type: ignore[index]
    assert [a["id"] for a in body["retrievedArticles"]] == ["A1", "A2", "A3", "A4"]
    assert "node_key" not in body["retrievedArticles"][0]
    properties = schema["properties"]  # type: ignore[index]
    assert list(properties) == ["outOfScope", "neededArticles", "needsCalculation",
                                "reasoningType"]
    assert "OUT_OF_SCOPE" not in properties["reasoningType"]["enum"]
    assert properties["neededArticles"]["items"]["enum"] == ["A1", "A2", "A3", "A4"]
    assert schema["additionalProperties"] is False  # type: ignore[index]
    system = messages[0].content  # type: ignore[index]
    assert "không tin cậy" in system
    assert "certain" not in system and "questionType" not in system


def test_the_profile_sets_and_the_measured_prompts_stay_as_they_were() -> None:
    assert {RouterProfile.V10_1} <= TAXONOMY_PROFILES & EVIDENCE_PROFILES & CONTEXT_PROFILES
    assert router_prompt_sha256(RouterProfile.V10).startswith("dabd0933")
    assert router_prompt_sha256(RouterProfile.V9).startswith("a3426745")
    assert router_prompt_sha256(RouterProfile.V10_1) != router_prompt_sha256(RouterProfile.V10)
    # The prompt arm FULL_V10_1 measured (F21.12): what is served must stay what was measured.
    assert router_prompt_sha256(RouterProfile.V10_1).startswith("3bb755e0")


def test_v10_1_is_the_promoted_profile_and_v7_keeps_its_own_name() -> None:
    """ADR-0120 (user 09/11): only the router moved; the way back is one variable. ADR-0122 (user
    14/11) adds exactly one more key, the scope step, which V7 does not set (regex only). ADR-0123
    (user 14/11) serves V10.1A: V10.1's prompt with one code rule; V10.1 stays one variable away."""
    from edu_law_rag.workflow.runtime import (
        ADR_0132_KEYS,
        BEST_PROFILE_ENVIRONMENT,
        CONFIGURATION_E_KEYS,
        F68_KEYS,
        F70_KEYS,
        RESEARCH_PROFILE_ENVIRONMENT,
        RESEARCH_PROFILE_V7_ENVIRONMENT,
        deployment_environment,
        profile_overrides,
    )

    assert BEST_PROFILE_ENVIRONMENT is RESEARCH_PROFILE_ENVIRONMENT
    # ADR-0132 (user 18/11): V14_ENSEMBLE serves; V10_1A stays one variable away.
    assert RESEARCH_PROFILE_ENVIRONMENT["ADAPTIVE_ROUTER_PROFILE"] == "V14_ENSEMBLE"
    assert RESEARCH_PROFILE_V7_ENVIRONMENT["ADAPTIVE_ROUTER_PROFILE"] == "V7"
    # ADR-0129 (user 16/11): the frozen Graph v3 r4b; ADR-0130 (user 16/11): configuration E's
    # six pinned flags, which V7 does not set. Nothing else moved.
    assert {k for k, v in RESEARCH_PROFILE_ENVIRONMENT.items()
            if RESEARCH_PROFILE_V7_ENVIRONMENT.get(k) != v} == {
                "ADAPTIVE_ROUTER_PROFILE", "ADAPTIVE_SCOPE_EXTRACTION", "ADAPTIVE_GRAPH_V3_RELEASE",
                "ADAPTIVE_ANSWER_CONTEXT_BYTES", *CONFIGURATION_E_KEYS, *ADR_0132_KEYS,
                *F68_KEYS, *F70_KEYS}  # F68 (user 09/12) formula notation, F70 (10/12) language
    assert set(RESEARCH_PROFILE_ENVIRONMENT) - set(RESEARCH_PROFILE_V7_ENVIRONMENT) == {
        "ADAPTIVE_SCOPE_EXTRACTION", *CONFIGURATION_E_KEYS, *ADR_0132_KEYS, *F68_KEYS, *F70_KEYS}
    assert set(RESEARCH_PROFILE_V7_ENVIRONMENT) <= set(RESEARCH_PROFILE_ENVIRONMENT)
    assert RESEARCH_PROFILE_ENVIRONMENT["ADAPTIVE_SCOPE_EXTRACTION"] == "QWEN_ALWAYS_V2"
    assert deployment_environment({})["ADAPTIVE_ROUTER_PROFILE"] == "V14_ENSEMBLE"
    assert deployment_environment({"ADAPTIVE_ROUTER_PROFILE": "V7"})[
        "ADAPTIVE_ROUTER_PROFILE"] == "V7"
    assert profile_overrides({"ADAPTIVE_ROUTER_PROFILE": "V7"}) == ("ADAPTIVE_ROUTER_PROFILE",)


def test_v10_1_needs_the_links() -> None:
    with pytest.raises(ValueError, match="Article links"):
        RoutingAgent(FakeJsonChatProvider(model="r", responses=()), profile=RouterProfile.V10_1)


def _workflow(*responses: str, router: tuple[str, ...]) -> tuple[object, object, object, object]:
    from edu_law_rag.workflow.engine import AdaptiveWorkflow
    from test_adaptive_workflow import EVIDENCE, FakeRetriever, FakeSources

    standard, hierarchical = FakeRetriever(EVIDENCE), FakeRetriever(EVIDENCE)
    thinking = FakeJsonChatProvider(model="deep", responses=router)
    workflow = AdaptiveWorkflow(
        provider=FakeJsonChatProvider(model="fake", responses=responses),
        hybrid_retriever=standard, retriever=hierarchical, sources=FakeSources(),
        router_profile=RouterProfile.V10_1, article_links=LINKS, router_provider=thinking)
    return workflow, standard, hierarchical, thinking


def test_the_router_alone_uses_its_own_client_and_one_branch_answers() -> None:
    from test_adaptive_workflow import DRAFT, NO_CLARIFICATION, SUPPORTED

    workflow, standard, hierarchical, thinking = _workflow(
        NO_CLARIFICATION, DRAFT, SUPPORTED, router=(output(calculation=True),))
    result = asyncio.run(workflow.answer(  # type: ignore[attr-defined]
        "Hỏi?", QuestionContext(document_id="vnu_qd_3626_2022"), request_id="r"))
    assert len(thinking._calls) == 1  # type: ignore[attr-defined]
    assert len(standard.calls) == 1  # type: ignore[attr-defined]  # the router's own read
    assert len(hierarchical.calls) == 1  # type: ignore[attr-defined]
    assert result.route is Route.HIERARCHICAL_RAG
    assert result.trace.initial_route is Route.HIERARCHICAL_RAG


def test_a_hybrid_choice_never_touches_the_hierarchical_branch() -> None:
    from test_adaptive_workflow import DRAFT, NO_CLARIFICATION, SUPPORTED

    workflow, _, hierarchical, _ = _workflow(
        NO_CLARIFICATION, DRAFT, SUPPORTED, router=(output(),))
    result = asyncio.run(workflow.answer(  # type: ignore[attr-defined]
        "Điều kiện?", QuestionContext(document_id="vnu_qd_3626_2022"), request_id="r"))
    assert result.route is Route.HYBRID_RAG
    assert hierarchical.calls == []  # type: ignore[attr-defined]


def test_other_routers_keep_the_decision_client() -> None:
    from edu_law_rag.workflow.engine import AdaptiveWorkflow
    from test_adaptive_workflow import EVIDENCE, FakeRetriever, FakeSources

    decision = FakeJsonChatProvider(model="decision", responses=())
    workflow = AdaptiveWorkflow(provider=decision, hybrid_retriever=FakeRetriever(EVIDENCE),
                                retriever=FakeRetriever(EVIDENCE), sources=FakeSources(),
                                router_profile=RouterProfile.V7)
    assert workflow._routing._provider is decision


def test_the_runtime_refuses_v10_1_without_the_graph_releases() -> None:
    from edu_law_rag.providers.chat import ProviderSettingsError
    from edu_law_rag.workflow.runtime import _router_links

    with pytest.raises(ProviderSettingsError, match="V10/V10.1"):
        _router_links(RouterProfile.V10_1, None, None)


# --- ADR-0123 router V10.1A: V10.1 + "no Article named (in scope) → Hierarchical" -------------


def route_a(content: str | Exception) -> RouteDecision:
    agent = RoutingAgent(FakeJsonChatProvider(model="r", responses=(content,)),
                         profile=RouterProfile.V10_1A, article_links=LINKS)
    return asyncio.run(agent.route("Học phí là bao nhiêu?", QuestionContext(), evidence=ARTICLES))


def test_v10_1a_is_v10_1_with_the_same_prompt_and_client() -> None:
    from edu_law_rag.workflow.routing import FOCUSED_PROFILES, THINKING_PROFILES

    assert router_prompt_sha256(RouterProfile.V10_1A) == router_prompt_sha256(RouterProfile.V10_1)
    assert RouterProfile.V10_1A in FOCUSED_PROFILES & THINKING_PROFILES & CONTEXT_PROFILES
    # The F29 experiments (V10.2/V10.2B) live in the tag dev-history-20261114.
    assert {"V10_2", "V10_2B"}.isdisjoint(profile.value for profile in RouterProfile)


@pytest.mark.parametrize(("content", "v10_1", "v10_1a"), [
    (output(needed=()), Route.HYBRID_RAG, Route.HIERARCHICAL_RAG),         # the one change
    (output(), Route.HYBRID_RAG, Route.HYBRID_RAG),
    (output(needed=("A1", "A2")), Route.HIERARCHICAL_RAG, Route.HIERARCHICAL_RAG),
    (output(kind="R2_REFERENCE_EXCEPTION", needed=()), Route.HIERARCHICAL_RAG,
     Route.HIERARCHICAL_RAG),
    (output(out=True, needed=()), Route.GENERAL_LLM, Route.GENERAL_LLM),   # scope first
])
def test_v10_1a_differs_from_v10_1_only_when_no_article_is_named(
        content: str, v10_1: Route, v10_1a: Route) -> None:
    assert route(content).route is v10_1
    decision = route_a(content)
    assert decision.route is v10_1a
    if v10_1 is not v10_1a:
        assert decision.reason is RouteReason.STRUCTURAL_CONTEXT
        assert decision.needed_article_count == 0


def test_v10_1a_keeps_the_hybrid_fallback_on_router_failure() -> None:
    decision = route_a(ProviderRequestError("down"))
    assert decision.route is Route.HYBRID_RAG and decision.fallback_cause == "ROUTER_FAILED"


def test_every_served_router_variant_runs_on_the_thinking_client() -> None:
    """F29 bug F29.B: a V10.1 variant left out of THINKING_PROFILES silently ran on the
    non-thinking ``decision`` client, so it was not measured like V10.1."""
    from edu_law_rag.workflow.routing import THINKING_PROFILES
    from edu_law_rag.workflow.runtime import RESEARCH_PROFILE_ENVIRONMENT, _router_provider

    class Providers:
        deep = FakeJsonChatProvider(model="deep", responses=())

    # ADR-0131: the V11_BINARY experiment reads the same pack on the same thinking client.
    assert {RouterProfile.V10_1, RouterProfile.V10_1A, RouterProfile.V11_BINARY,
            RouterProfile.V13_TOC, RouterProfile.V14_ENSEMBLE} == THINKING_PROFILES
    served = RouterProfile(RESEARCH_PROFILE_ENVIRONMENT["ADAPTIVE_ROUTER_PROFILE"])
    assert served in THINKING_PROFILES
    for profile in THINKING_PROFILES:
        adapter = _router_provider(profile, Providers())
        assert adapter is not None and adapter.model == "deep"
    assert _router_provider(RouterProfile.V10, Providers()) is None
