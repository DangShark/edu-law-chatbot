"""Integration coverage for retrieval-first clarification and diagnostic boundaries."""

from __future__ import annotations

import asyncio
import json

import pytest
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod, RetrievalRequest
from edu_law_rag.retrieval.sources import CitationMetadata
from edu_law_rag.workflow.contracts import ContextSlot, QuestionContext, Route
from edu_law_rag.workflow.engine import AdaptiveWorkflow

PENDING = json.dumps(
    {
        "required": True,
        "missingSlots": ["PROGRAM"],
        "question": "Bạn học chương trình nào?",
    }
)
QUESTION = "Hãy xác định lộ trình tuyển sinh phù hợp riêng với tôi."
CONTEXT = QuestionContext(document_id="vnu_qd_3626_2022")
EVIDENCE = (
    Evidence(
        node_id="synthetic-condition",
        document_id="vnu_qd_3626_2022",
        text="Synthetic rule: the individual admission route depends on the program.",
        hierarchy_path=("Synthetic clause",),
        page_start=1,
        page_end=1,
        retrieval_methods=(RetrievalMethod.TREE,),
        score=1.0,
    ),
)


class RecordingRetriever:
    def __init__(self, evidence: tuple[Evidence, ...] = EVIDENCE) -> None:
        self.evidence = evidence
        self.calls: list[RetrievalRequest] = []

    async def retrieve(self, request: RetrievalRequest) -> tuple[Evidence, ...]:
        self.calls.append(request)
        return self.evidence


class FixtureSources:
    def resolve(self, node_id: str) -> CitationMetadata:
        # Clarification itself now validates canonical ownership before generation.
        assert node_id == EVIDENCE[0].node_id
        item = EVIDENCE[0]
        return CitationMetadata(
            node_id=node_id, document_id=item.document_id,
            document_number="Synthetic", document_title="Synthetic rule",
            hierarchy_path=item.hierarchy_path, excerpt=item.text,
            canonical_path="data/main_data/canonical/synthetic.pdf",
            canonical_page_start=item.page_start, canonical_page_end=item.page_end,
        )


def _route(route: Route) -> str:
    return json.dumps({"route": route.value, "confidence": 0.99, "reason": "DIRECT_PROVISION"})


def _resolved(required: bool) -> str:
    return json.dumps(
        {
            "required": required,
            "missingSlots": ["PROGRAM"] if required else [],
            "question": "Bạn học chương trình nào?" if required else None,
            "answerableConditionally": not required,
            "requirements": [
                {
                    "slot": "PROGRAM",
                    "evidenceId": "E1",
                    "nodeId": "synthetic-condition",
                    "quote": "the individual admission route depends on the program",
                    "reason": "The individual route requires the student's program.",
                }
            ]
            if required
            else [],
        }
    )


def _workflow(responses: tuple[str, ...], *, hybrid_empty: bool = False):
    provider = FakeJsonChatProvider(model="fake", responses=responses)
    hierarchy = RecordingRetriever()
    hybrid = RecordingRetriever(()) if hybrid_empty else RecordingRetriever()
    workflow = AdaptiveWorkflow(
        provider=provider,
        retriever=hierarchy,
        hybrid_retriever=hybrid,
        sources=FixtureSources(),
    )
    return workflow, provider, hierarchy, hybrid


@pytest.mark.parametrize("route", [Route.HYBRID_RAG, Route.HIERARCHICAL_RAG])
def test_pending_gate_releases_to_ready_after_retrieval(route: Route) -> None:
    workflow, provider, hierarchy, hybrid = _workflow((PENDING, _route(route), _resolved(False)))
    result = asyncio.run(workflow.retrieve(QUESTION, CONTEXT, request_id="released"))

    assert result.status == "READY"
    assert result.evidence == EVIDENCE
    assert result.candidate_ids == ("synthetic-condition",)
    assert result.trace.initial_route is route
    assert result.trace.clarification_required is False
    assert result.trace.missing_slots == ()
    assert result.diagnostics["clarification"]["pending"]["required"] is True
    assert result.diagnostics["clarification"]["resolved"]["required"] is False
    assert len(provider.calls) == 3
    assert len(hierarchy.calls) == (1 if route is Route.HIERARCHICAL_RAG else 0)
    assert len(hybrid.calls) == (1 if route is Route.HYBRID_RAG else 0)
    assert "clarification_grounding" in result.trace.stage_timings_ms
    assert "generation" not in result.trace.stage_timings_ms


def test_confirmed_gate_excludes_final_context_but_keeps_retrieval_diagnostics() -> None:
    workflow, provider, hierarchy, hybrid = _workflow(
        (PENDING, _route(Route.HIERARCHICAL_RAG), _resolved(True))
    )
    result = asyncio.run(workflow.retrieve(QUESTION, CONTEXT, request_id="confirmed"))

    assert result.status == "CLARIFICATION"
    assert result.evidence == ()
    assert result.candidate_ids == ("synthetic-condition",)
    assert result.trace.clarification_required is True
    assert result.trace.missing_slots == (ContextSlot.PROGRAM,)
    assert result.diagnostics["retrievedBeforeClarification"] == [
        EVIDENCE[0].model_dump(mode="json", by_alias=True)
    ]
    assert result.diagnostics["clarification"]["resolved"]["requirements"][0]["evidenceId"] == "E1"
    assert len(hierarchy.calls) == 1 and hybrid.calls == []
    assert len(provider.calls) == 3
    assert "generation" not in result.trace.stage_timings_ms


def test_router_only_diagnostic_bypasses_both_clarification_calls() -> None:
    workflow, provider, hierarchy, hybrid = _workflow((_route(Route.HYBRID_RAG),))
    result = asyncio.run(
        workflow.retrieve(QUESTION, CONTEXT, request_id="router-only", router_only=True)
    )

    assert result.status == "READY"
    assert result.trace.initial_route is Route.HYBRID_RAG
    assert result.evidence == EVIDENCE
    assert len(provider.calls) == 1
    assert len(hybrid.calls) == 1 and hierarchy.calls == []
    assert "clarification" not in result.trace.stage_timings_ms
    assert "clarification_grounding" not in result.trace.stage_timings_ms
    assert "routing" in result.trace.stage_timings_ms
    assert "generation" not in result.trace.stage_timings_ms


@pytest.mark.parametrize("forced", [Route.HYBRID_RAG, Route.HIERARCHICAL_RAG])
def test_forced_full_run_preserves_grounded_clarification_and_domain_gate(forced: Route) -> None:
    chosen = Route.HIERARCHICAL_RAG if forced is Route.HYBRID_RAG else Route.HYBRID_RAG
    workflow, provider, hierarchy, hybrid = _workflow((PENDING, _route(chosen), _resolved(True)))
    result = asyncio.run(
        workflow.run(QUESTION, CONTEXT, request_id="fixed-gate", retrieval_route=forced)
    ).response

    assert result.type == "CLARIFICATION"
    assert result.trace.route_decision.route is forced
    assert result.trace.missing_slots == (ContextSlot.PROGRAM,)
    assert result.trace.retrieval_escalation_reason is None
    assert len(hierarchy.calls) == (1 if forced is Route.HIERARCHICAL_RAG else 0)
    assert len(hybrid.calls) == (1 if forced is Route.HYBRID_RAG else 0)
    assert len(provider.calls) == 3
    assert "routing" in result.trace.stage_timings_ms
    assert "clarification_grounding" in result.trace.stage_timings_ms
    assert "generation" not in result.trace.stage_timings_ms


def test_forced_full_hybrid_does_not_escalate_when_its_evidence_is_empty() -> None:
    workflow, provider, hierarchy, hybrid = _workflow(
        (PENDING, _route(Route.HIERARCHICAL_RAG)), hybrid_empty=True
    )
    result = asyncio.run(
        workflow.run(QUESTION, CONTEXT, request_id="fixed-empty", retrieval_route=Route.HYBRID_RAG)
    ).response

    assert result.type == "ABSTENTION"
    assert result.trace.route_decision.route is Route.HYBRID_RAG
    assert result.trace.retrieval_escalation_reason is None
    assert len(hybrid.calls) == 1 and hierarchy.calls == []
    assert len(provider.calls) == 2
    assert "generation" not in result.trace.stage_timings_ms


def test_forced_full_retrieval_preserves_general_domain_refusal() -> None:
    workflow, provider, hierarchy, hybrid = _workflow(
        (
            '{"required":false,"missingSlots":[],"question":null}',
            '{"route":"GENERAL_LLM","confidence":0.99,"reason":"OUTSIDE_DOMAIN"}',
        )
    )
    result = asyncio.run(
        workflow.run(
            "Compose a poem about a distant planet.",
            QuestionContext(),
            request_id="fixed-general",
            retrieval_route=Route.HIERARCHICAL_RAG,
        )
    ).response

    assert result.type == "GENERAL_ANSWER"
    assert result.trace.route_decision.route is Route.GENERAL_LLM
    assert result.trace.retrieval_escalation_reason is None
    assert hierarchy.calls == hybrid.calls == []
    assert len(provider.calls) == 2


@pytest.mark.parametrize("forced", [Route.HYBRID_RAG, Route.HIERARCHICAL_RAG])
def test_forced_full_branch_keeps_router_semantics_and_normalized_context(forced: Route) -> None:
    routing = json.dumps(
        {
            "route": "HIERARCHICAL_RAG",
            "confidence": 0.93,
            "reason": "STRUCTURAL_CONTEXT",
        }
    )
    workflow, provider, hierarchy, hybrid = _workflow((PENDING, routing, _resolved(True)))
    # A confirmed pending gate stops before generation, while selection/trace
    # already expose the reasoning policy and normalized context.
    result = asyncio.run(
        workflow.run(
            QUESTION,
            CONTEXT.model_copy(update={"subject": "Sinh viên"}),
            request_id="fixed-semantics",
            retrieval_route=forced,
        )
    ).response
    assert result.trace.route_decision.route is forced
    assert result.trace.route_decision.reason.value == "STRUCTURAL_CONTEXT"
    assert result.trace.route_decision.confidence == 0.93
    assert result.type == "CLARIFICATION"
    assert result.trace.normalized_context.subject == "Sinh viên"
    assert result.trace.reasoning_mode == "DEEP"
    assert len(hierarchy.calls) == (1 if forced is Route.HIERARCHICAL_RAG else 0)
    assert len(hybrid.calls) == (1 if forced is Route.HYBRID_RAG else 0)
