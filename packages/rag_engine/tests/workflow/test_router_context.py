"""F21.9 router V10: question -> retrieval -> router -> one branch; the code decides the branch."""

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
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod
from edu_law_rag.workflow.contracts import (
    QuestionContext,
    ReasoningType,
    Route,
    RouteDecision,
    RouteReason,
)
from edu_law_rag.workflow.router_evidence import (
    ROUTER_CONTEXT_ARTICLES,
    ArticleLinks,
    RouterArticle,
    article_digest,
)
from edu_law_rag.workflow.routing import (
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
LINKS = ArticleLinks([(KEY.format(1) + ":clause_2", KEY.format(2))])


def output(*, out: bool = False, question: str = "L1_LOOKUP", needed: tuple[str, ...] = ("A1",),
           calculation: bool = False, final: str = "L1_LOOKUP", certain: bool = True) -> str:
    return json.dumps({"outOfScope": out, "questionType": question, "neededArticles": list(needed),
                       "needsCalculation": calculation, "finalType": final, "certain": certain})


def agent(*responses: str | Exception, **options: object) -> RoutingAgent:
    return RoutingAgent(FakeJsonChatProvider(model="r", responses=responses),
                        profile=RouterProfile.V10, article_links=LINKS, **options)  # type: ignore[arg-type]


def route(content: str | Exception, question: str = "Học phí là bao nhiêu?",
          articles: tuple[RouterArticle, ...] = ARTICLES, **options: object) -> RouteDecision:
    return asyncio.run(agent(content, **options).route(question, QuestionContext(),
                                                       evidence=articles))


@pytest.mark.parametrize(("content", "branch"), [
    (output(), Route.HYBRID_RAG),
    (output(final="L2_LIGHT_REASONING"), Route.HYBRID_RAG),
    (output(question="R3_MULTI_HOP_CHAIN"), Route.HIERARCHICAL_RAG),
    (output(final="R2_REFERENCE_EXCEPTION"), Route.HIERARCHICAL_RAG),
    (output(calculation=True), Route.HIERARCHICAL_RAG),
    (output(needed=("A1", "A2")), Route.HIERARCHICAL_RAG),  # joined by a graph link
    (output(needed=("A1", "A4")), Route.HIERARCHICAL_RAG),  # two regulations
    (output(needed=("A1", "A3")), Route.HYBRID_RAG),  # two Articles, nothing joins them
    (output(needed=("A1", "A1", "A1")), Route.HYBRID_RAG),
])
def test_the_code_decides_the_branch(content: str, branch: Route) -> None:
    assert route(content).route is branch


def test_the_decision_keeps_what_it_was_derived_from() -> None:
    decision = route(output(question="R4_CALCULATION", needed=("A1", "A2", "A1")))
    assert decision.confidence == 1.0
    assert decision.reasoning_type is ReasoningType.L1_LOOKUP
    assert decision.question_reasoning_type is ReasoningType.R4_CALCULATION
    assert decision.needed_article_count == 2
    assert decision.needed_articles_joined is True
    assert decision.needs_calculation is False
    assert decision.reason is RouteReason.MULTI_PROVISION


def test_a_final_reasoning_type_keeps_its_own_reason() -> None:
    assert route(output(final="R1_CROSS_DOCUMENT")).reason is RouteReason.TEMPORAL_COMPARISON


@pytest.mark.parametrize("content", [
    output(certain=False),
    output(certain=False, question="R3_MULTI_HOP_CHAIN", final="R3_MULTI_HOP_CHAIN"),
    output(certain=False, out=True),  # unsure wins: the worst case is the Hybrid branch
])
def test_unsure_goes_to_hybrid(content: str) -> None:
    decision = route(content)
    assert decision.route is Route.HYBRID_RAG
    assert decision.fallback_cause == "ROUTER_UNSURE"
    assert decision.reasoning_type is None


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
    json.dumps({"finalType": "L1_LOOKUP"}),
    output(needed=("A9",)),  # not an Article it was shown
    output(question="OUT_OF_SCOPE"),
    output(final="R9"),
    json.dumps({"outOfScope": "no", "questionType": "L1_LOOKUP", "neededArticles": [],
                "needsCalculation": False, "finalType": "L1_LOOKUP", "certain": True}),
    json.dumps({"outOfScope": False, "questionType": "L1_LOOKUP", "neededArticles": "A1",
                "needsCalculation": False, "finalType": "L1_LOOKUP", "certain": True}),
])
def test_an_invalid_decision_goes_to_hybrid(content: str) -> None:
    decision = route(content)
    assert decision.route is Route.HYBRID_RAG
    assert decision.fallback_cause == "INVALID_SCHEMA"


def test_nothing_retrieved_goes_to_hybrid_without_a_call() -> None:
    provider = FakeJsonChatProvider(model="r", responses=())
    routed = RoutingAgent(provider, profile=RouterProfile.V10, article_links=LINKS)
    decision = asyncio.run(routed.route("Hỏi?", QuestionContext()))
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


def test_the_router_is_sent_the_articles_as_data_in_the_declared_order() -> None:
    seen: list[object] = []

    class Recording(FakeJsonChatProvider):
        async def complete_json(self, messages):  # type: ignore[no-untyped-def]
            seen.extend((messages, current_output_schema()))
            return await super().complete_json(messages)

    routed = RoutingAgent(Recording(model="r", responses=(output(),)), profile=RouterProfile.V10,
                          article_links=LINKS)
    asyncio.run(routed.route("Hỏi?", QuestionContext(), evidence=ARTICLES))
    messages, schema = seen
    body = json.loads(messages[-1].content)  # type: ignore[index]
    assert [a["id"] for a in body["retrievedArticles"]] == ["A1", "A2", "A3", "A4"]
    assert "node_key" not in body["retrievedArticles"][0]  # the LLM never sees the code's handle
    properties = schema["properties"]  # type: ignore[index]
    assert list(properties) == ["outOfScope", "questionType", "neededArticles", "needsCalculation",
                                "finalType", "certain"]
    assert "OUT_OF_SCOPE" not in properties["finalType"]["enum"]
    assert properties["neededArticles"]["items"]["enum"] == ["A1", "A2", "A3", "A4"]
    assert schema["additionalProperties"] is False  # type: ignore[index]
    assert "không tin cậy" in messages[0].content  # type: ignore[index]


def test_v10_needs_the_links_and_is_off_by_default() -> None:
    with pytest.raises(ValueError, match="Article links"):
        RoutingAgent(FakeJsonChatProvider(model="r", responses=()), profile=RouterProfile.V10)
    assert RouterProfile.V10 in TAXONOMY_PROFILES and RouterProfile.V10 in EVIDENCE_PROFILES
    from edu_law_rag.workflow.runtime import RESEARCH_PROFILE_ENVIRONMENT

    assert RESEARCH_PROFILE_ENVIRONMENT["ADAPTIVE_ROUTER_PROFILE"] != RouterProfile.V10.value


def test_earlier_measured_prompts_and_other_traces_did_not_change() -> None:
    assert router_prompt_sha256(RouterProfile.V9).startswith("a3426745")
    plain = RouteDecision(route=Route.HYBRID_RAG, confidence=0.9,
                          reason=RouteReason.DIRECT_PROVISION)
    dumped = plain.model_dump(by_alias=True)
    assert "questionReasoningType" not in dumped and "neededArticlesJoined" not in dumped
    assert ARTICLES[0].payload() == {"id": "A1", "document_id": "d", "location": "Điều 1",
                                     "text": "Một"}


def test_links_read_both_directions_and_any_depth_and_ignore_one_article() -> None:
    assert LINKS.joined([KEY.format(2), KEY.format(1)]) is True
    assert LINKS.joined([KEY.format(1), KEY.format(3), KEY.format(2)]) is True
    assert LINKS.joined([KEY.format(1), KEY.format(3)]) is False
    assert LINKS.joined([KEY.format(1)]) is False
    assert len(ArticleLinks([(KEY.format(1) + ":clause_1", KEY.format(1) + ":clause_2")])) == 0


def test_links_from_the_graph_skip_version_pairs() -> None:
    from types import SimpleNamespace as Fake

    def graph(relation: str, source: str, target: str) -> Fake:
        return Fake(relation=Fake(value=relation), source=source, target=target)

    links = ArticleLinks.from_graph(
        [graph("EXCEPTION_TO", KEY.format(1), KEY.format(2)),
         graph("CORRESPONDS_TO", KEY.format(3), KEY.format(4))],
        [Fake(source=Fake(node_id=KEY.format(5)), target=Fake(node_id=KEY.format(6)))])
    assert links.joined([KEY.format(1), KEY.format(2)]) is True
    assert links.joined([KEY.format(3), KEY.format(4)]) is False
    assert links.joined([KEY.format(5), KEY.format(6)]) is True


def unit(article: int, text: str, score: float) -> Evidence:
    return Evidence(node_id=KEY.format(article), document_id="d", text=text,
                    hierarchy_path=("p", f"Điều {article}"), page_start=1, page_end=1,
                    retrieval_methods=(RetrievalMethod.DENSE,), score=score)


def test_the_digest_can_keep_whole_articles_and_stop_at_a_count() -> None:
    evidence = tuple(unit(i, "điều " * 200, 1.0 / (i + 1)) for i in range(12))  # 1600 bytes each
    digest = article_digest(evidence, total_bytes=24000, article_bytes=24000,
                            max_articles=ROUTER_CONTEXT_ARTICLES)
    assert len(digest) == 8
    assert digest[0].text == ("điều " * 200).strip()  # not cut at 1000 bytes
    assert digest[0].node_key == KEY.format(0)
    tight = article_digest(evidence, total_bytes=4000, article_bytes=4000, max_articles=8)
    assert sum(len(a.text.encode("utf-8")) for a in tight) <= 4000


def _workflow(*responses: str) -> tuple[object, object, object]:
    from edu_law_rag.workflow.engine import AdaptiveWorkflow
    from test_adaptive_workflow import EVIDENCE, FakeRetriever, FakeSources

    standard, hierarchical = FakeRetriever(EVIDENCE), FakeRetriever(EVIDENCE)
    workflow = AdaptiveWorkflow(
        provider=FakeJsonChatProvider(model="fake", responses=responses),
        hybrid_retriever=standard, retriever=hierarchical, sources=FakeSources(),
        router_profile=RouterProfile.V10, article_links=LINKS)
    return workflow, standard, hierarchical


def test_the_engine_retrieves_routes_and_then_answers_on_one_branch_only() -> None:
    from test_adaptive_workflow import DRAFT, NO_CLARIFICATION, SUPPORTED

    workflow, standard, hierarchical = _workflow(
        NO_CLARIFICATION, output(final="R4_CALCULATION"), DRAFT, SUPPORTED)
    result = asyncio.run(workflow.answer(  # type: ignore[attr-defined]
        "Tính điểm?", QuestionContext(document_id="vnu_qd_3626_2022"), request_id="r"))
    assert len(standard.calls) == 1  # type: ignore[attr-defined]
    assert hierarchical.calls[0].reasoning_type == "R4_CALCULATION"  # type: ignore[attr-defined]
    assert result.route is Route.HIERARCHICAL_RAG
    assert result.trace.provider_call_count == 4


def test_the_engine_stays_on_hybrid_when_the_router_chooses_it() -> None:
    from test_adaptive_workflow import DRAFT, NO_CLARIFICATION, SUPPORTED

    workflow, _, hierarchical = _workflow(NO_CLARIFICATION, output(), DRAFT, SUPPORTED)
    result = asyncio.run(workflow.answer(  # type: ignore[attr-defined]
        "Điều kiện?", QuestionContext(document_id="vnu_qd_3626_2022"), request_id="r"))
    assert result.route is Route.HYBRID_RAG
    assert hierarchical.calls == []  # type: ignore[attr-defined]


def test_the_runtime_refuses_v10_without_the_graph_releases() -> None:
    from edu_law_rag.providers.chat import ProviderSettingsError
    from edu_law_rag.workflow.runtime import _router_links

    assert _router_links(RouterProfile.V7, None, None) is None
    with pytest.raises(ProviderSettingsError, match="Router V10"):
        _router_links(RouterProfile.V10, None, None)
