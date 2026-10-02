import asyncio
import json

import pytest
from edu_law_rag.providers.chat import (
    ProviderResponseCode,
    ProviderResponseError,
    ProviderTimeoutError,
)
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.workflow.contracts import QuestionContext, Route
from edu_law_rag.workflow.routing import RoutingAgent


@pytest.mark.parametrize(
    "question",
    [
        "Quy định về học lại thay đổi thế nào giữa năm 2010, 2014 và 2022?",
        "Những học phần nào không tính vào GPA theo các quy chế 2010, 2014 và 2022?",
        "Quy chế 2022 quy định những điểm nào được đăng ký học cải thiện?",
    ],
)
def test_online_router_preserves_llm_hybrid_choice_and_scope(question: str) -> None:
    provider = FakeJsonChatProvider(
        model="fake",
        responses=(
            json.dumps(
                {
                    "route": "HYBRID_RAG",
                    "confidence": 0.9,
                    "reason": "TEMPORAL_COMPARISON",
                }
            ),
        ),
    )
    result = asyncio.run(RoutingAgent(provider).route(question, QuestionContext()))
    assert result.route is Route.HYBRID_RAG
    assert len(provider.calls) == 1


def test_online_router_preserves_scenario_hierarchy_choice() -> None:
    provider = FakeJsonChatProvider(
        model="fake",
        responses=(
            json.dumps(
                {
                    "route": "HIERARCHICAL_RAG",
                    "confidence": 0.9,
                    "reason": "MULTI_PROVISION",
                }
            ),
        ),
    )
    result = asyncio.run(
        RoutingAgent(provider).route(
            "Sinh viên QH2022 thiếu ngoại ngữ lúc hết thời gian học. "
            "Sau đó có được xét tốt nghiệp không?",
            QuestionContext(),
        )
    )
    assert result.route is Route.HIERARCHICAL_RAG
    assert result.normalized_context.cohort_code is not None


def test_router_keeps_transport_failure_distinct_from_uncertain_classification() -> None:
    provider = FakeJsonChatProvider(model="fake", responses=(ProviderTimeoutError("timeout"),))
    with pytest.raises(ProviderTimeoutError):
        asyncio.run(RoutingAgent(provider).route("Tra cứu quy chế 2022", QuestionContext()))


@pytest.mark.parametrize(
    "response",
    [
        "{}",
        '{"route":"HYBRID_RAG","confidence":0.1,"reason":"DIRECT_PROVISION"}',
    ],
)
def test_invalid_or_uncertain_router_falls_back_to_hierarchy(response: str) -> None:
    provider = FakeJsonChatProvider(model="fake", responses=(response,))
    result = asyncio.run(
        RoutingAgent(provider).route(
            "Điều kiện đăng ký môn học?",
            QuestionContext(),
        )
    )
    assert result.route is Route.HIERARCHICAL_RAG


def test_adapter_invalid_json_falls_back_without_masking_transport_errors() -> None:
    provider = FakeJsonChatProvider(
        model="fake",
        responses=(ProviderResponseError("Invalid JSON", code=ProviderResponseCode.INVALID_JSON),),
    )
    result = asyncio.run(RoutingAgent(provider).route("Tra cứu quy chế 2022", QuestionContext()))
    assert result.route is Route.HIERARCHICAL_RAG


def test_router_payload_preserves_requested_documents_separately_from_cohort() -> None:
    provider = FakeJsonChatProvider(
        model="fake",
        responses=('{"route":"HYBRID_RAG","confidence":0.9,"reason":"TEMPORAL_COMPARISON"}',),
    )
    result = asyncio.run(RoutingAgent(provider).route(
        "Khóa QH2022: đối chiếu quy chế 2014 và 2022 về đăng ký học.", QuestionContext()
    ))
    payload = json.loads(provider.calls[0][1].content)
    assert payload["documentScope"] == ["vnu_qd_5115_2014", "vnu_qd_3626_2022"]
    assert payload["context"]["cohortCode"] == "QH2022"
    assert result.route is Route.HYBRID_RAG


def test_prompt_contract_defines_evidence_dependency_not_surface_complexity() -> None:
    # This checks instructions, NOT the real model's classification accuracy.
    provider = FakeJsonChatProvider(
        model="fake",
        responses=('{"route":"HYBRID_RAG","confidence":0.9,"reason":"DIRECT_PROVISION"}',),
    )
    asyncio.run(RoutingAgent(provider).route("Tra cứu quy chế.", QuestionContext()))
    prompt = provider.calls[0][0].content
    assert "PHỤ THUỘC GIỮA CÁC CĂN CỨ" in prompt
    assert "không cần là tình huống cá nhân" in prompt
    assert "một công thức" in prompt
    assert "một phần cần multi-hop" in prompt
    assert "không phải xác suất" in prompt
