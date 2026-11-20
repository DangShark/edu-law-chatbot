"""Router V4 (ADR-0102): thesis split — lookups → Hybrid, reasoning/cross-document →
HierarchicalRAG."""

from __future__ import annotations

import asyncio
import json

import pytest
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.workflow.contracts import QuestionContext, Route, RouteReason
from edu_law_rag.workflow.routing import RouterProfile, RoutingAgent

QUESTION = "Theo Quy chế 2022, sinh viên năm hai có GPA 1,1 có bị cảnh báo học vụ không?"


def _route(response: str) -> tuple[object, FakeJsonChatProvider]:
    provider = FakeJsonChatProvider(model="fake", responses=(response,))
    agent = RoutingAgent(provider, profile=RouterProfile.V4)
    return asyncio.run(agent.route(QUESTION, QuestionContext())), provider


def test_v4_prompt_describes_both_branch_roles_and_keeps_model_choice() -> None:
    decision, provider = _route(json.dumps(
        {"route": "HIERARCHICAL_RAG", "confidence": 0.8, "reason": "MULTI_PROVISION"}))
    assert decision.route is Route.HIERARCHICAL_RAG  # type: ignore[attr-defined]
    system = provider.calls[0][0].content
    assert "tra cứu đơn giản" in system and "phải tính" in system
    assert "MẶC ĐỊNH chọn HYBRID_RAG" not in system


@pytest.mark.parametrize("response", ["{", json.dumps(
    {"route": "HIERARCHICAL_RAG", "confidence": 0.2, "reason": "MULTI_PROVISION"})])
def test_v4_falls_back_to_hybrid(response: str) -> None:
    decision, _ = _route(response)
    assert decision.route is Route.HYBRID_RAG  # type: ignore[attr-defined]
    assert decision.reason is RouteReason.LOW_CONFIDENCE_FALLBACK  # type: ignore[attr-defined]
