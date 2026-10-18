"""Router V2 (ADR-0098): Hybrid-first prompt and Hybrid fallback; LEGACY unchanged."""

from __future__ import annotations

import asyncio
import json

import pytest
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.workflow.contracts import QuestionContext, RetrievalStrategy, Route, RouteReason
from edu_law_rag.workflow.routing import RouterProfile, RoutingAgent

QUESTION = "Theo Quy chế 2022, sinh viên năm hai có GPA 1,1 có bị cảnh báo học vụ không?"


def _route(profile: RouterProfile, response: str) -> tuple[object, FakeJsonChatProvider]:
    provider = FakeJsonChatProvider(model="fake", responses=(response,))
    agent = RoutingAgent(provider, profile=profile)
    return asyncio.run(agent.route(QUESTION, QuestionContext())), provider


@pytest.mark.parametrize(
    ("profile", "route"),
    [(RouterProfile.LEGACY, Route.HIERARCHICAL_RAG), (RouterProfile.V2, Route.HYBRID_RAG)],
)
@pytest.mark.parametrize("response", ["not json", json.dumps(
    {"route": "HYBRID_RAG", "confidence": 0.2, "reason": "DIRECT_PROVISION"})])
def test_fallback_branch_depends_on_profile(
    profile: RouterProfile, route: Route, response: str,
) -> None:
    decision, _ = _route(profile, response)
    assert decision.route is route  # type: ignore[attr-defined]
    assert decision.reason is RouteReason.LOW_CONFIDENCE_FALLBACK  # type: ignore[attr-defined]
    expected = (RetrievalStrategy.HYBRID_ONLY if route is Route.HYBRID_RAG
                else RetrievalStrategy.HIERARCHICAL_ONLY)
    assert decision.retrieval_strategy is expected  # type: ignore[attr-defined]


def test_v2_uses_hybrid_first_prompt_and_keeps_model_choice() -> None:
    decision, provider = _route(RouterProfile.V2, json.dumps(
        {"route": "HIERARCHICAL_RAG", "confidence": 0.9, "reason": "STRUCTURAL_CONTEXT"}))
    assert decision.route is Route.HIERARCHICAL_RAG  # type: ignore[attr-defined]
    system = provider.calls[0][0].content
    assert system.startswith("Bạn là bộ điều hướng") and "MẶC ĐỊNH chọn HYBRID_RAG" in system


def test_legacy_prompt_is_unchanged() -> None:
    _, provider = _route(RouterProfile.LEGACY, json.dumps(
        {"route": "HYBRID_RAG", "confidence": 0.9, "reason": "DIRECT_PROVISION"}))
    assert "MẶC ĐỊNH chọn HYBRID_RAG" not in provider.calls[0][0].content
