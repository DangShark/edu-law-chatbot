import asyncio

from edu_law_eval.legacy_workflow.routing import RoutingAgent
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.workflow.contracts import (
    QuestionContext,
    RetrievalStrategy,
    Route,
    RouteReason,
)


def test_router_uses_structured_direct_and_general_decisions() -> None:
    provider = FakeJsonChatProvider(
        model="fake",
        responses=(
            '{"route":"STANDARD_RAG","confidence":0.9,"reason":"DIRECT_PROVISION"}',
            '{"route":"GENERAL_LLM","confidence":0.95,"reason":"OUTSIDE_DOMAIN"}',
        ),
    )
    agent = RoutingAgent(provider)
    direct = asyncio.run(
        agent.route(
            "Theo quy chế 2022, điều kiện học cải thiện?",
            QuestionContext(),
        )
    )
    general = asyncio.run(agent.route("Thời tiết hôm nay?", QuestionContext()))
    assert direct.route is Route.STANDARD_RAG
    assert direct.retrieval_strategy is RetrievalStrategy.STANDARD_ONLY
    assert general.route is Route.GENERAL_LLM
    assert general.retrieval_strategy is RetrievalStrategy.NOT_APPLICABLE


def test_router_falls_back_to_hierarchical_for_low_confidence_or_invalid_output() -> None:
    provider = FakeJsonChatProvider(
        model="fake",
        responses=(
            '{"route":"STANDARD_RAG","confidence":0.2,"reason":"DIRECT_PROVISION"}',
            '{"route":"GENERAL_LLM","confidence":0.9,"reason":"DIRECT_PROVISION"}',
            '{"route":"UNKNOWN","confidence":3,"reason":"INVALID"}',
        ),
    )
    agent = RoutingAgent(provider)
    for _ in range(3):
        decision = asyncio.run(agent.route("Quy định học vụ?", QuestionContext()))
        assert decision.route is Route.HIERARCHICAL_RAG
        assert decision.reason is RouteReason.LOW_CONFIDENCE_FALLBACK
        assert decision.retrieval_strategy is RetrievalStrategy.BOTH


def test_router_cannot_override_explicit_context_slot() -> None:
    provider = FakeJsonChatProvider(
        model="fake",
        responses=(
            '{"route":"STANDARD_RAG","confidence":0.9,"reason":"DIRECT_PROVISION",'
            '"normalizedContext":{"cohortCode":"QH2010"}}',
        ),
    )
    decision = asyncio.run(
        RoutingAgent(provider).route("Quy định nào áp dụng?", QuestionContext(cohort_code="QH2022"))
    )
    assert decision.normalized_context.cohort_code == "QH2022"


def test_router_accepts_null_optional_normalized_context_from_live_provider() -> None:
    provider = FakeJsonChatProvider(
        model="fake",
        responses=(
            '{"route":"STANDARD_RAG","confidence":0.9,"reason":"DIRECT_PROVISION",'
            '"normalizedContext":null}',
        ),
    )
    decision = asyncio.run(
        RoutingAgent(provider).route(
            "Theo quy chế 2022, sinh viên đăng ký học phần như thế nào?",
            QuestionContext(),
        )
    )
    assert decision.route is Route.STANDARD_RAG
    assert decision.confidence == 0.9
    assert decision.reason is RouteReason.DIRECT_PROVISION


def test_router_prompt_separates_single_topic_lookup_from_cross_provision_reasoning() -> None:
    provider = FakeJsonChatProvider(
        model="fake",
        responses=(
            '{"route":"STANDARD_RAG","confidence":0.9,"reason":"DIRECT_PROVISION"}',
        ),
    )
    asyncio.run(RoutingAgent(provider).route("Nghĩa vụ sinh viên ở điều nào?", QuestionContext()))
    system_prompt = provider.calls[0][0].content
    assert "một chủ đề hoặc một quy định cụ thể" in system_prompt
    assert "nhiều điều hoặc nhiều văn bản" in system_prompt


def test_router_forces_multi_document_scope_to_hierarchical() -> None:
    provider = FakeJsonChatProvider(
        model="fake",
        responses=(
            '{"route":"STANDARD_RAG","confidence":0.9,"reason":"DIRECT_PROVISION"}',
        ),
    )
    decision = asyncio.run(
        RoutingAgent(provider).route("Điểm nào được học cải thiện?", QuestionContext())
    )
    assert decision.route is Route.HIERARCHICAL_RAG
    assert decision.retrieval_strategy is RetrievalStrategy.BOTH
    assert decision.reason is RouteReason.MULTI_PROVISION


def test_clear_multi_document_lookup_does_not_wait_for_provider() -> None:
    provider = FakeJsonChatProvider(model="fake", responses=())

    decision = asyncio.run(
        RoutingAgent(provider).route("Điểm nào được học cải thiện?", QuestionContext())
    )

    assert decision.route is Route.HIERARCHICAL_RAG
    assert decision.retrieval_strategy is RetrievalStrategy.BOTH
    assert decision.reason is RouteReason.MULTI_PROVISION
    assert provider.calls == ()


def test_router_keeps_single_2011_scope_on_standard() -> None:
    provider = FakeJsonChatProvider(
        model="fake",
        responses=(
            '{"route":"STANDARD_RAG","confidence":0.9,"reason":"DIRECT_PROVISION"}',
        ),
    )
    decision = asyncio.run(
        RoutingAgent(provider).route(
            "tôi học năm 2011 thì điểm nào được học cải thiện?", QuestionContext()
        )
    )
    assert decision.route is Route.STANDARD_RAG
    assert decision.normalized_context.document_id == "vnu_qd_3079_2010"
    assert decision.retrieval_strategy is RetrievalStrategy.STANDARD_ONLY


def test_router_corrects_confident_hierarchical_label_for_simple_single_document_lookup() -> None:
    provider = FakeJsonChatProvider(
        model="fake",
        responses=(
            '{"route":"HIERARCHICAL_RAG","confidence":0.8,'
            '"reason":"TEMPORAL_COMPARISON"}',
        ),
    )

    decision = asyncio.run(
        RoutingAgent(provider).route(
            "Theo Quyết định 3626/2022, điểm nào được học cải thiện?",
            QuestionContext(document_id="vnu_qd_3626_2022"),
        )
    )

    assert decision.route is Route.STANDARD_RAG
    assert decision.reason is RouteReason.DIRECT_PROVISION
    assert decision.retrieval_strategy is RetrievalStrategy.STANDARD_ONLY
