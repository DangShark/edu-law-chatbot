"""F29 router V10.2: V10.1 + the next pool Articles by heading + "decisive Article shown"."""

from __future__ import annotations

import asyncio
import json

import pytest
from edu_law_rag.providers.output_schema import current_output_schema
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod, RetrievalRequest
from edu_law_rag.workflow.contracts import QuestionContext, Route, RouteDecision
from edu_law_rag.workflow.engine import AdaptiveWorkflow
from edu_law_rag.workflow.router_evidence import (
    ROUTER_MORE_ARTICLES,
    ArticleLinks,
    RouterArticle,
    RouterHeading,
    article_headings,
)
from edu_law_rag.workflow.routing import (
    CONTEXT_PROFILES,
    EVIDENCE_PROFILES,
    HEADING_PROFILES,
    TAXONOMY_PROFILES,
    RouterProfile,
    RoutingAgent,
    router_prompt_sha256,
)

KEY = "node:d:reg:article_{}"
ARTICLES = (
    RouterArticle(id="A1", document_id="d", location="Điều 1", text="Một", node_key=KEY.format(1)),
    RouterArticle(id="A2", document_id="d", location="Điều 2", text="Hai", node_key=KEY.format(2)),
)
MORE = (
    RouterHeading(id="B1", document_id="d", location="Điều 9", heading="Điều 9. Chín",
                  node_key=KEY.format(9)),
    RouterHeading(id="B2", document_id="d", location="Điều 10", heading="Điều 10. Mười",
                  node_key=KEY.format(10)),
)
LINKS = ArticleLinks([])


def output(*, out: bool = False, shown: bool = True, needed: tuple[str, ...] = ("A1",),
           calculation: bool = False, kind: str = "L1_LOOKUP") -> str:
    return json.dumps({"outOfScope": out, "decisiveArticleShown": shown,
                       "neededArticles": list(needed), "needsCalculation": calculation,
                       "reasoningType": kind})


def agent_for(content: str | Exception, profile: RouterProfile = RouterProfile.V10_2
              ) -> tuple[RoutingAgent, FakeJsonChatProvider]:
    provider = FakeJsonChatProvider(model="r", responses=(content,))
    return RoutingAgent(provider, profile=profile, article_links=LINKS), provider


def route(content: str | Exception, more: tuple[RouterHeading, ...] = MORE) -> RouteDecision:
    agent, _ = agent_for(content)
    return asyncio.run(agent.route("Học phí là bao nhiêu?", QuestionContext(),
                                   evidence=ARTICLES, more=more))


def test_v10_2_is_a_reading_taxonomy_router_with_headings() -> None:
    profile = RouterProfile.V10_2
    assert profile in TAXONOMY_PROFILES and profile in EVIDENCE_PROFILES
    assert profile in CONTEXT_PROFILES and profile in HEADING_PROFILES
    assert RouterProfile.V10_1 not in HEADING_PROFILES
    assert router_prompt_sha256(profile) != router_prompt_sha256(RouterProfile.V10_1)


@pytest.mark.parametrize(("content", "branch"), [
    (output(), Route.HYBRID_RAG),                                  # V10.1 behaviour kept
    (output(kind="L2_LIGHT_REASONING"), Route.HYBRID_RAG),
    (output(needed=("A1", "A2")), Route.HIERARCHICAL_RAG),         # ≥ 2 Articles, as V10.1
    (output(calculation=True), Route.HIERARCHICAL_RAG),
    (output(kind="R3_MULTI_HOP_CHAIN"), Route.HIERARCHICAL_RAG),
    (output(shown=False, needed=()), Route.HIERARCHICAL_RAG),      # decisive rule not shown
    (output(shown=False, needed=("B2",)), Route.HIERARCHICAL_RAG),  # named by heading only
    (output(shown=True, needed=("B1",)), Route.HIERARCHICAL_RAG),  # beyond the answer pack
])
def test_the_code_decides_the_branch(content: str, branch: Route) -> None:
    assert route(content).route is branch


def test_the_trace_records_what_the_branch_came_from() -> None:
    decision = route(output(shown=False, needed=("B2",)))
    assert decision.decisive_article_shown is False
    assert decision.needed_beyond_context == 1
    assert decision.needed_article_count == 1
    kept = route(output())
    assert kept.decisive_article_shown is True and kept.needed_beyond_context == 0


def test_out_of_scope_is_kept_and_unknown_ids_fall_back_to_hybrid() -> None:
    assert route(output(out=True, needed=())).route is Route.GENERAL_LLM
    fallback = route(output(needed=("B9",)))
    assert fallback.route is Route.HYBRID_RAG and fallback.fallback_cause is not None
    missing_field = json.dumps({"outOfScope": False, "neededArticles": ["A1"],
                                "needsCalculation": False, "reasoningType": "L1_LOOKUP"})
    assert route(missing_field).fallback_cause is not None


def test_the_router_reads_the_headings_and_may_name_them() -> None:
    agent, provider = agent_for(output())
    seen: list[dict[str, object]] = []
    original = provider.complete_json

    async def capture(messages):  # type: ignore[no-untyped-def]
        seen.append(current_output_schema() or {})
        return await original(messages)

    provider.complete_json = capture  # type: ignore[method-assign]
    asyncio.run(agent.route("Hỏi?", QuestionContext(), evidence=ARTICLES, more=MORE))
    payload = json.loads(provider.calls[0][1].content)
    assert [item["id"] for item in payload["moreArticles"]] == ["B1", "B2"]
    assert payload["moreArticles"][0] == {"id": "B1", "document_id": "d",
                                          "location": "Điều 9", "heading": "Điều 9. Chín"}
    schema = seen[0]
    assert schema["properties"]["neededArticles"]["items"]["enum"] == [  # type: ignore[index]
        "A1", "A2", "B1", "B2"]
    assert "decisiveArticleShown" in schema["required"]  # type: ignore[operator]


def test_v10_1_never_sees_headings() -> None:
    agent, provider = agent_for(json.dumps({"outOfScope": False, "neededArticles": ["A1"],
                                            "needsCalculation": False,
                                            "reasoningType": "L1_LOOKUP"}),
                                profile=RouterProfile.V10_1)
    decision = asyncio.run(agent.route("Hỏi?", QuestionContext(), evidence=ARTICLES, more=MORE))
    assert "moreArticles" not in json.loads(provider.calls[0][1].content)
    assert decision.route is Route.HYBRID_RAG and decision.decisive_article_shown is None


def test_headings_skip_shown_articles_and_unknown_ones_and_stop_at_the_limit() -> None:
    pool = [KEY.format(n) for n in range(1, 40)]

    def heading_of(key: str) -> tuple[str, str, str] | None:
        number = int(key.rsplit("_", 1)[1])
        return None if number == 5 else ("d", f"Điều {number}", f"Điều {number}.  Tên   {number}")

    headings = article_headings(pool, [KEY.format(1), KEY.format(2)], heading_of)
    assert len(headings) == ROUTER_MORE_ARTICLES
    assert [h.node_key for h in headings[:3]] == [KEY.format(3), KEY.format(4), KEY.format(6)]
    assert headings[0].id == "B1" and headings[0].heading == "Điều 3. Tên 3"


# --- engine: one retrieval feeds both lists; the evaluation view can drop an Article ----------

D = "vnu_qd_3626_2022"


def _unit(article: int, score: float) -> Evidence:
    return Evidence(node_id=f"node:{D}:attached_regulation:article_{article}:clause_1",
                    document_id=D, text=f"Điều {article}.",
                    hierarchy_path=("3626/QĐ-ĐHQGHN", f"Điều {article}", "Khoản 1"),
                    page_start=1, page_end=1, score=score,
                    retrieval_methods=(RetrievalMethod.DENSE,))


class _Pool:
    async def retrieve(self, request: RetrievalRequest) -> tuple[Evidence, ...]:
        return tuple(_unit(article, 1 - article / 100) for article in range(1, 13))


class _Sources:
    def resolve(self, node_id: str) -> None:
        raise AssertionError("not used")

    def resolve_own(self, node_id: str) -> object:
        number = node_id.rsplit("_", 1)[1]

        class Node:
            document_id = D
            hierarchy_path = ("3626/QĐ-ĐHQGHN", f"Điều {number}")
            excerpt = f"Điều {number}. Tiêu đề {number}"
        return Node()


def _workflow(content: str) -> tuple[AdaptiveWorkflow, FakeJsonChatProvider]:
    router = FakeJsonChatProvider(model="r", responses=(content,))
    workflow = AdaptiveWorkflow(provider=FakeJsonChatProvider(model="t", responses=[]),
                                retriever=_Pool(), sources=_Sources(), hybrid_retriever=_Pool(),
                                router_provider=router, router_profile=RouterProfile.V10_2,
                                article_links=LINKS)
    return workflow, router


def test_the_exclusion_view_drops_the_article_from_both_lists_without_a_call() -> None:
    workflow, router = _workflow(output())
    gold = f"node:{D}:attached_regulation:article_1"
    shown, pool = asyncio.run(workflow.router_view("Hỏi?", QuestionContext(),
                                                   exclude=frozenset({gold})))
    assert gold not in pool and gold not in [article.node_key for article in shown]
    full_shown, full_pool = asyncio.run(workflow.router_view("Hỏi?", QuestionContext()))
    assert full_pool[0] == gold and full_shown[0].node_key == gold
    more = workflow.router_headings(full_pool, full_shown)
    assert more and more[0].heading.startswith("Điều ")
    assert {h.node_key for h in more}.isdisjoint(a.node_key for a in full_shown)
    assert not router.calls


def test_the_served_router_input_carries_the_headings() -> None:
    workflow, router = _workflow(output(shown=False, needed=()))
    decision = asyncio.run(workflow.route_decision("Hỏi?", QuestionContext()))
    payload = json.loads(router.calls[0][1].content)
    assert payload["moreArticles"] and payload["moreArticles"][0]["id"] == "B1"
    assert decision.route is Route.HIERARCHICAL_RAG


def test_route_with_view_routes_on_the_given_lists() -> None:
    workflow, router = _workflow(output(shown=False, needed=("B1",)))
    decision = asyncio.run(workflow.route_with_view("Hỏi?", QuestionContext(), ARTICLES, MORE))
    payload = json.loads(router.calls[0][1].content)
    assert [a["id"] for a in payload["retrievedArticles"]] == ["A1", "A2"]
    assert [h["id"] for h in payload["moreArticles"]] == ["B1", "B2"]
    assert decision.route is Route.HIERARCHICAL_RAG and decision.needed_beyond_context == 1


# --- V10.2B: V10.1 verbatim, the new questions asked last -----------------------------------


def output_b(*, out: bool = False, needed: tuple[str, ...] = ("A1",), calculation: bool = False,
             kind: str = "L1_LOOKUP", shown: bool = True, beyond: tuple[str, ...] = ()) -> str:
    return json.dumps({"outOfScope": out, "neededArticles": list(needed),
                       "needsCalculation": calculation, "reasoningType": kind,
                       "decisiveArticleShown": shown, "beyondArticles": list(beyond)})


def route_b(content: str) -> RouteDecision:
    agent, _ = agent_for(content, RouterProfile.V10_2B)
    return asyncio.run(agent.route("Học phí là bao nhiêu?", QuestionContext(),
                                   evidence=ARTICLES, more=MORE))


def test_v10_2b_keeps_the_v10_1_prompt_byte_for_byte_before_its_output_line() -> None:
    from edu_law_rag.workflow.routing import _SYSTEM_V10_1, _SYSTEM_V10_2B

    steps = _SYSTEM_V10_1[:_SYSTEM_V10_1.index("ĐẦU RA:")]
    assert _SYSTEM_V10_2B.startswith(steps)
    tail = _SYSTEM_V10_2B[len(steps):]
    assert tail.startswith("BƯỚC 5 — decisiveArticleShown") and "BƯỚC 6 — beyondArticles" in tail
    assert RouterProfile.V10_2B in HEADING_PROFILES and RouterProfile.V10_2B in CONTEXT_PROFILES


@pytest.mark.parametrize(("content", "branch"), [
    (output_b(), Route.HYBRID_RAG),
    (output_b(needed=("A1", "A2")), Route.HIERARCHICAL_RAG),
    (output_b(calculation=True), Route.HIERARCHICAL_RAG),
    (output_b(kind="R2_REFERENCE_EXCEPTION"), Route.HIERARCHICAL_RAG),
    (output_b(shown=False), Route.HIERARCHICAL_RAG),
    (output_b(beyond=("B1",)), Route.HIERARCHICAL_RAG),
    (output_b(out=True, needed=(), shown=False), Route.GENERAL_LLM),  # scope first
])
def test_v10_2b_adds_two_signals_on_top_of_the_v10_1_decision(content: str, branch: Route) -> None:
    assert route_b(content).route is branch


def test_v10_2b_rejects_a_heading_id_among_whole_articles_and_unknown_ids() -> None:
    assert route_b(output_b(needed=("B1",))).fallback_cause is not None
    assert route_b(output_b(beyond=("A1",))).fallback_cause is not None
    decision = route_b(output_b(beyond=("B1", "B1")))
    assert decision.needed_beyond_context == 1 and decision.needed_article_count == 2


def test_v10_2b_schema_puts_the_new_fields_last() -> None:
    agent, provider = agent_for(output_b(), RouterProfile.V10_2B)
    seen: list[dict[str, object]] = []
    original = provider.complete_json

    async def capture(messages):  # type: ignore[no-untyped-def]
        seen.append(current_output_schema() or {})
        return await original(messages)

    provider.complete_json = capture  # type: ignore[method-assign]
    asyncio.run(agent.route("Hỏi?", QuestionContext(), evidence=ARTICLES, more=MORE))
    assert list(seen[0]["properties"]) == [  # type: ignore[call-overload]
        "outOfScope", "neededArticles", "needsCalculation", "reasoningType",
        "decisiveArticleShown", "beyondArticles"]
    assert seen[0]["properties"]["neededArticles"]["items"]["enum"] == ["A1", "A2"]  # type: ignore[index]
    assert "moreArticles" in json.loads(provider.calls[0][1].content)


def test_every_v10_1_variant_runs_on_the_thinking_client() -> None:
    """F29 bug: V10.2/V10.2B were measured on the non-thinking ``decision`` client while V10.1
    ran on ``deep``; the comparison was not like for like."""
    from edu_law_rag.workflow.routing import THINKING_PROFILES
    from edu_law_rag.workflow.runtime import _router_provider

    class Providers:
        deep = FakeJsonChatProvider(model="deep", responses=())

    assert {RouterProfile.V10_1, RouterProfile.V10_1A,
                                 RouterProfile.V10_2, RouterProfile.V10_2B} == THINKING_PROFILES
    for profile in THINKING_PROFILES:
        adapter = _router_provider(profile, Providers())
        assert adapter is not None and adapter.model == "deep"
    assert _router_provider(RouterProfile.V10, Providers()) is None
