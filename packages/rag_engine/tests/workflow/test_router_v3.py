"""Router V3 (ADR-0100/0101): comparisons across regulations → HierarchicalRAG; Hybrid fallback."""

from __future__ import annotations

import asyncio
import json

import pytest
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.workflow.contracts import QuestionContext, Route, RouteReason
from edu_law_rag.workflow.routing import RouterProfile, RoutingAgent

QUESTION = "Điều kiện tốt nghiệp thay đổi thế nào giữa quy chế 2010, 2014 và 2022?"


def _route(response: str) -> tuple[object, FakeJsonChatProvider]:
    provider = FakeJsonChatProvider(model="fake", responses=(response,))
    agent = RoutingAgent(provider, profile=RouterProfile.V3)
    return asyncio.run(agent.route(QUESTION, QuestionContext())), provider


def test_v3_prompt_sends_cross_regulation_comparisons_to_hierarchical_rag() -> None:
    decision, provider = _route(json.dumps(
        {"route": "HIERARCHICAL_RAG", "confidence": 0.9, "reason": "TEMPORAL_COMPARISON"}))
    assert decision.route is Route.HIERARCHICAL_RAG  # type: ignore[attr-defined]
    system = provider.calls[0][0].content
    assert "so sánh hoặc hỏi sự thay đổi" in system
    assert "MẶC ĐỊNH chọn HYBRID_RAG" not in system


@pytest.mark.parametrize("response", ["not json", json.dumps(
    {"route": "HIERARCHICAL_RAG", "confidence": 0.1, "reason": "TEMPORAL_COMPARISON"})])
def test_v3_falls_back_to_hybrid_like_v2(response: str) -> None:
    decision, _ = _route(response)
    assert decision.route is Route.HYBRID_RAG  # type: ignore[attr-defined]
    assert decision.reason is RouteReason.LOW_CONFIDENCE_FALLBACK  # type: ignore[attr-defined]
