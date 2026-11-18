"""ADR-0131 router V14_ENSEMBLE (user 18/11): V11_BINARY and V13_TOC asked concurrently.

Hierarchical when either member sends the question there; the general answer only when both find
it out of scope; otherwise Hybrid. A member that falls back never vetoes the other."""

from __future__ import annotations

import asyncio
import json
from collections.abc import Sequence

import pytest
from edu_law_rag.providers.chat import ChatMessage
from edu_law_rag.workflow.contracts import QuestionContext, Route, RouteDecision, RouteReason
from edu_law_rag.workflow.router_evidence import ArticleLinks, RouterArticle
from edu_law_rag.workflow.router_toc import OutlineEntry
from edu_law_rag.workflow.routing import (
    CONTEXT_PROFILES,
    EVIDENCE_PROFILES,
    THINKING_PROFILES,
    TOC_PROFILES,
    RouterProfile,
    RoutingAgent,
)
from edu_law_rag.workflow.runtime import RESEARCH_PROFILE_ENVIRONMENT

DOC = "vnu_qd_3626_2022"
A = f"node:{DOC}:attached_regulation:article_"
PACK = (RouterArticle(id="A1", document_id=DOC, location="Điều 21", text="...", node_key=A + "21"),)
OUTLINE = (OutlineEntry(id="2022/Điều 21", article=A + "21", line="Điều 21."),
           OutlineEntry(id="2022/Điều 44", article=A + "44", line="Điều 44."))

V11_HYBRID = json.dumps({"outOfScope": False, "directArticles": ["A1"], "missingProvision": False})
V11_HIER = json.dumps({"outOfScope": False, "directArticles": [], "missingProvision": False})
V11_OUT = json.dumps({"outOfScope": True, "directArticles": [], "missingProvision": False})
V13_HYBRID = json.dumps({"outOfScope": False, "asked": "2022/Điều 21", "facts": []})
V13_HIER = json.dumps({"outOfScope": False, "asked": "2022/Điều 21",
                       "facts": [{"fact": "f", "decidedBy": "2022/Điều 44"}]})
V13_OUT = json.dumps({"outOfScope": True, "asked": "NONE", "facts": []})


class ByPrompt:
    """Answers each member by its own prompt, so concurrent call order does not matter."""

    model = "r"

    def __init__(self, v11: str, v13: str) -> None:
        self.v11, self.v13, self.calls = v11, v13, 0

    async def complete_json(self, messages: Sequence[ChatMessage]) -> str:
        self.calls += 1
        return self.v13 if "regulationOutline" in messages[-1].content else self.v11


def route(v11: str, v13: str, question: str = "Em có bị buộc thôi học không?",
          ) -> tuple[RouteDecision, int]:
    provider = ByPrompt(v11, v13)
    agent = RoutingAgent(provider, profile=RouterProfile.V14_ENSEMBLE,  # type: ignore[arg-type]
                         article_links=ArticleLinks([]))
    decision = asyncio.run(agent.route(question, QuestionContext(), evidence=PACK,
                                       outline=OUTLINE))
    return decision, provider.calls


@pytest.mark.parametrize(("v11", "v13", "branch"), [
    (V11_HYBRID, V13_HYBRID, Route.HYBRID_RAG),
    (V11_HIER, V13_HYBRID, Route.HIERARCHICAL_RAG),
    (V11_HYBRID, V13_HIER, Route.HIERARCHICAL_RAG),
    (V11_HIER, V13_HIER, Route.HIERARCHICAL_RAG),
])
def test_hierarchical_when_either_member_sends_it_there(v11: str, v13: str,
                                                        branch: Route) -> None:
    decision, calls = route(v11, v13)
    assert decision.route is branch
    assert calls == 2


@pytest.mark.parametrize(("v13", "branch"), [
    (V13_OUT, Route.GENERAL_LLM),
    (V13_HYBRID, Route.HYBRID_RAG),  # one member alone never ends the retrieval
])
def test_the_general_answer_needs_both_members(v13: str, branch: Route) -> None:
    decision, _ = route(V11_OUT, v13, question="Thời tiết Hà Nội hôm nay thế nào?")
    assert decision.route is branch


def test_a_failed_member_does_not_veto_the_other() -> None:
    decision, _ = route("not json", V13_HIER)
    assert decision.route is Route.HIERARCHICAL_RAG
    decision, _ = route("not json", V13_HYBRID)
    assert (decision.route, decision.fallback_cause) == (Route.HYBRID_RAG, None)
    assert decision.reason is RouteReason.DIRECT_PROVISION


def test_both_failed_is_the_cautious_hybrid_fallback() -> None:
    decision, _ = route("not json", "not json")
    assert decision.route is Route.HYBRID_RAG
    assert decision.fallback_cause == "INVALID_JSON"


def test_v14_reads_the_pack_and_the_outline_on_the_thinking_client_and_is_served() -> None:
    profile = RouterProfile.V14_ENSEMBLE
    assert {profile} <= EVIDENCE_PROFILES & CONTEXT_PROFILES & THINKING_PROFILES & TOC_PROFILES
    assert RESEARCH_PROFILE_ENVIRONMENT["ADAPTIVE_ROUTER_PROFILE"] == "V14_ENSEMBLE"  # ADR-0132
