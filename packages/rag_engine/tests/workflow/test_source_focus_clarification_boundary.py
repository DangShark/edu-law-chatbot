"""Evidence for pending clarification must survive until its grounded decision."""

import asyncio
import json
from collections.abc import Sequence

import pytest
from edu_law_rag.providers.chat import ChatMessage
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod, RetrievalRequest
from edu_law_rag.retrieval.sources import CitationMetadata
from edu_law_rag.workflow.contracts import QuestionContext, Route, RouteDecision, RouteReason
from edu_law_rag.workflow.engine import AdaptiveWorkflow
from edu_law_rag.workflow.evidence_selection import ReasoningMode
from edu_law_rag.workflow.source_selection import SourceSelector

DOC = "vnu_qd_3626_2022"
QUESTION = "Hãy xác định lộ trình tuyển sinh phù hợp riêng với tôi."
CONTEXT = QuestionContext(document_id=DOC)


def evidence(node: str, text: str) -> Evidence:
    return Evidence(
        node_id=node, document_id=DOC, text=text, hierarchy_path=("Synthetic clause",),
        page_start=1, page_end=1, score=1, retrieval_methods=(RetrievalMethod.TREE,),
        covered_node_ids=(node + "-child",),
    )


SOURCES = (
    evidence("synthetic-applicability", "The individual admission route depends on the program."),
    evidence("synthetic-answer", "A limited condition K is fulfilled in the stated circumstances."),
)
PENDING = json.dumps({
    "required": True, "missingSlots": ["PROGRAM"], "question": "Bạn học chương trình nào?",
})
ROUTE = json.dumps({
    "route": "HIERARCHICAL_RAG", "confidence": 0.9, "reason": "STRUCTURAL_CONTEXT",
})


def grounded(required: bool) -> str:
    return json.dumps({
        "required": required, "missingSlots": ["PROGRAM"] if required else [],
        "question": "Bạn học chương trình nào?" if required else None,
        "answerableConditionally": not required,
        "requirements": [{
            "slot": "PROGRAM", "evidenceId": "E1", "nodeId": SOURCES[0].node_id,
            "quote": "individual admission route depends on the program",
            "reason": "The program determines the requested individual outcome.",
        }] if required else [],
    })


class RecordingProvider(FakeJsonChatProvider):
    def __init__(self, events: list[str], *, unresolved: bool, route: Route):
        routing = json.loads(ROUTE)
        routing["route"] = route.value
        responses = [PENDING, json.dumps(routing), grounded(unresolved)]
        if unresolved:
            responses.append(grounded(True))  # Current broken grounding may need correction.
        else:
            responses.extend([json.dumps({"sections": [{
                "questionId": "Q1", "status": "ANSWERED", "claims": [{
                    "text": "A limited condition K is fulfilled in the stated circumstances.",
                    "references": [{"evidenceId": "E1", "nodeId": SOURCES[1].node_id}],
                }],
            }]}), json.dumps({
                "claims": [{"supported": True}],
                "complete": True, "applicable": True, "granular": True,
            })])
        super().__init__(model="offline-boundary", responses=responses)
        self.events = events
        self.grounding_inputs: list[tuple[str, ...]] = []

    async def complete_json(self, messages: Sequence[ChatMessage]) -> str:
        payload = json.loads(messages[-1].content)
        if "pending" in payload:
            self.events.append("grounding")
            self.grounding_inputs.append(tuple(item["nodeId"] for item in payload["evidence"]))
        elif "citedSources" in payload:
            self.events.append("verification")
        elif "questionParts" in payload:
            self.events.append("generation")
        elif "regulatoryLookup" in payload:
            self.events.append("clarification")
        else:
            self.events.append("routing")
        return await super().complete_json(messages)


class FocusSpy(SourceSelector):
    def __init__(self, events: list[str]):
        self.events = events
        self.calls: list[tuple[Evidence, ...]] = []

    async def select(self, question, evidence, document_ids, budget):
        self.events.append("focus")
        self.calls.append(evidence)
        return tuple(item for item in evidence if item.node_id == SOURCES[1].node_id)


class Retriever:
    async def retrieve(self, request: RetrievalRequest) -> tuple[Evidence, ...]:
        return SOURCES


class SourceLookup:
    def resolve(self, node_id: str) -> CitationMetadata:
        item = next(
            item for item in SOURCES if node_id in (item.node_id, *item.covered_node_ids)
        )
        return CitationMetadata(
            node_id=node_id, document_id=DOC, document_number="Synthetic",
            document_title="Synthetic source", hierarchy_path=item.hierarchy_path,
            excerpt=item.text, canonical_path="data/main_data/canonical/synthetic.pdf",
            canonical_page_start=1, canonical_page_end=1,
        )


def workflow(*, unresolved: bool, route: Route = Route.HIERARCHICAL_RAG):
    events: list[str] = []
    provider = RecordingProvider(events, unresolved=unresolved, route=route)
    focus = FocusSpy(events)
    engine = AdaptiveWorkflow(
        provider=provider, retriever=Retriever(), hybrid_retriever=Retriever(),
        sources=SourceLookup(),
        source_selector=focus, select_hierarchy_sources=True,
    )
    return engine, provider, focus, events


@pytest.mark.parametrize("route", [Route.HYBRID_RAG, Route.HIERARCHICAL_RAG])
def test_unresolved_pending_clarification_returns_before_any_answer_source_focus(route: Route):
    engine, provider, focus, events = workflow(unresolved=True, route=route)

    result = asyncio.run(engine.run(QUESTION, CONTEXT, request_id="synthetic-pending"))

    assert result.response.type == "CLARIFICATION"
    assert focus.calls == []
    assert events == ["clarification", "routing", "grounding"]
    assert provider.grounding_inputs == [tuple(item.node_id for item in SOURCES)]
    assert result.clarification_reviews[0].evidence == SOURCES
    assert result.audit is None


@pytest.mark.parametrize("route", [Route.HYBRID_RAG, Route.HIERARCHICAL_RAG])
def test_resolved_pending_focuses_once_after_grounding_and_before_generation(route: Route):
    engine, provider, focus, events = workflow(unresolved=False, route=route)

    result = asyncio.run(engine.run(QUESTION, CONTEXT, request_id="synthetic-resolved"))

    assert result.response.type == "ANSWER"
    assert provider.grounding_inputs == [tuple(item.node_id for item in SOURCES)]
    assert focus.calls == [SOURCES]
    assert events == [
        "clarification", "routing", "grounding", "focus", "generation", "verification",
    ]
    assert result.clarification_reviews[0].evidence == SOURCES
    assert result.audit is not None
    assert result.audit.initial_evidence == (SOURCES[1],)
    assert result.response.trace.candidate_evidence_count == 2
    assert result.response.trace.selected_evidence_count == 1


@pytest.mark.parametrize("deferred", [False, True])
def test_prepare_evidence_defer_flag_only_delays_focus_not_original_candidate_receipt(deferred):
    engine, _, focus, _ = workflow(unresolved=False)
    decision = RouteDecision(
        route=Route.HIERARCHICAL_RAG, confidence=0.9, reason=RouteReason.STRUCTURAL_CONTEXT,
        normalized_context=CONTEXT,
    )

    selected, candidate_ids = asyncio.run(engine._prepare_evidence(
        RetrievalRequest(question=QUESTION, document_ids=(DOC,)), decision, (),
        force_mode=ReasoningMode.DEEP, defer_source_focus=deferred,
    ))

    assert selected.evidence == (SOURCES if deferred else (SOURCES[1],))
    assert candidate_ids == tuple(item.node_id for item in SOURCES)
    assert len(focus.calls) == (0 if deferred else 1)


@pytest.mark.parametrize("mode", [ReasoningMode.FAST, ReasoningMode.DEEP])
def test_deferred_hybrid_preserves_grounding_sources_before_answer_byte_packing(mode):
    engine, _, focus, _ = workflow(unresolved=True, route=Route.HYBRID_RAG)
    engine._hybrid_context_bytes = len(SOURCES[0].text.encode("utf-8"))
    decision = RouteDecision(
        route=Route.HYBRID_RAG, confidence=0.9, reason=RouteReason.STRUCTURAL_CONTEXT,
        normalized_context=CONTEXT,
    )

    selected, candidate_ids = asyncio.run(engine._prepare_evidence(
        RetrievalRequest(question=QUESTION, document_ids=(DOC,)), decision, (),
        force_mode=mode, defer_source_focus=True,
    ))

    assert selected.evidence == SOURCES
    assert candidate_ids == tuple(item.node_id for item in SOURCES)
    assert focus.calls == []
