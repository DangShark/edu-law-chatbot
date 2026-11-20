import asyncio
import json

import httpx
import pytest
from edu_law_rag.providers.remote import QWEN_MODEL, RemoteChatClient, RemoteChatSettings
from edu_law_rag.providers.workflow import AsyncChatAdapter, FakeJsonChatProvider
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod, RetrievalRequest
from edu_law_rag.retrieval.sources import CitationMetadata
from edu_law_rag.workflow.contracts import QuestionContext, Route, RouteDecision, RouteReason
from edu_law_rag.workflow.engine import AdaptiveWorkflow


class RecordingRetriever:
    def __init__(self, node_id: str) -> None:
        self.node_id = node_id
        self.calls = 0

    async def retrieve(self, request: RetrievalRequest) -> tuple[Evidence, ...]:
        self.calls += 1
        return (
            Evidence(
                node_id=self.node_id,
                document_id="vnu_qd_3626_2022",
                text="Điều kiện có căn cứ.",
                hierarchy_path=("Điều 1",),
                page_start=1,
                page_end=1,
                score=1,
                retrieval_methods=(RetrievalMethod.DENSE,),
            ),
        )


class UnusedSources:
    def resolve(self, node_id: str) -> None:
        raise AssertionError("retrieval must not silently expand sources")


class Sources:
    def resolve(self, node_id: str) -> CitationMetadata:
        return CitationMetadata(
            node_id=node_id,
            document_id="vnu_qd_3626_2022",
            document_number="3626/2022",
            document_title="Quy chế",
            hierarchy_path=("Điều 1",),
            excerpt="Điều kiện có căn cứ. Phần khác không đưa vào context.",
            canonical_path="data/main_data/canonical/test.pdf",
            canonical_page_start=1,
            canonical_page_end=1,
        )


class EmptyRetriever:
    def __init__(self) -> None:
        self.calls = 0
        self.requests: list[RetrievalRequest] = []

    async def retrieve(self, request: RetrievalRequest) -> tuple[Evidence, ...]:
        self.calls += 1
        self.requests.append(request)
        return ()


@pytest.mark.parametrize("route", (Route.HYBRID_RAG, Route.HIERARCHICAL_RAG))
def test_numeric_rule_lookup_is_not_forced_into_arithmetic_repair(route: Route) -> None:
    provider = FakeJsonChatProvider(model="fake", responses=(
        json.dumps({"route": route.value, "confidence": 0.9, "reason": "DIRECT_PROVISION"}),
        '{"sections":[{"questionId":"Q1","status":"ANSWERED","claims":['
        '{"text":"Điều kiện có căn cứ.","references":['
        '{"evidenceId":"E1","nodeId":"proof"}]}]}]}',
        '{"claims":[{"supported":true}],"complete":true,"applicable":true,"granular":true}',
    ))
    hierarchy, hybrid = RecordingRetriever("proof"), RecordingRetriever("proof")
    run = asyncio.run(AdaptiveWorkflow(
        provider=provider, retriever=hierarchy, hybrid_retriever=hybrid, sources=Sources(),
    ).run(
        "Theo quy chế 2022, GPA 2,73/4,00, học 138 tín chỉ; "
        "xét riêng điều kiện GPA thì đủ không?",
        QuestionContext(document_id="vnu_qd_3626_2022"),
        request_id="numeric-lookup",
    ))
    assert run.response.type == "ANSWER"
    assert run.response.trace.final_verification.value == "PASS"
    assert not run.response.trace.repair_attempted
    assert len(provider.calls) == 3
    assert hybrid.calls == (1 if route is Route.HYBRID_RAG else 0)
    assert hierarchy.calls == (1 if route is Route.HIERARCHICAL_RAG else 0)


@pytest.mark.parametrize("route", [Route.HYBRID_RAG, Route.HIERARCHICAL_RAG])
def test_retrieval_boundary_uses_router_without_generation(route):
    provider = FakeJsonChatProvider(
        model="test",
        responses=[
            json.dumps(
                {
                    "route": route.value,
                    "confidence": 0.9,
                    "reason": "DIRECT_PROVISION",
                }
            )
        ],
    )
    hierarchy, hybrid = RecordingRetriever("hierarchy"), RecordingRetriever("hybrid")
    workflow = AdaptiveWorkflow(
        provider=provider,
        retriever=hierarchy,
        hybrid_retriever=hybrid,
        sources=UnusedSources(),
    )
    result = asyncio.run(
        workflow.retrieve(
            "Theo quy chế 2022, điều kiện đăng ký học là gì?",
            QuestionContext(document_id="vnu_qd_3626_2022"),
            request_id="retrieval-test",
        )
    )
    assert result.status == "READY"
    assert result.trace.initial_route is route and result.trace.route_decision.route is route
    assert result.evidence[0].node_id == ("hybrid" if route is Route.HYBRID_RAG else "hierarchy")
    assert len(provider.calls) == 1
    assert "generation" not in result.trace.stage_timings_ms


def test_forced_hierarchical_rag_boundary_bypasses_router():
    provider = FakeJsonChatProvider(model="test", responses=[])
    hierarchy, hybrid = RecordingRetriever("hierarchy"), EmptyRetriever()
    workflow = AdaptiveWorkflow(
        provider=provider,
        retriever=hierarchy,
        hybrid_retriever=hybrid,
        sources=UnusedSources(),
    )
    result = asyncio.run(
        workflow.retrieve(
            "Theo quy chế 2022, điều kiện đăng ký học là gì?",
            QuestionContext(),
            request_id="hierarchical-rag-test",
            hierarchical_rag_only=True,
        )
    )
    assert result.status == "READY" and result.evidence[0].node_id == "hierarchy"
    assert hierarchy.calls == 1 and hybrid.calls == 0 and not provider.calls
    assert "routing" not in result.trace.stage_timings_ms


def test_retrieval_boundary_preserves_production_escalation():
    provider = FakeJsonChatProvider(
        model="test",
        responses=['{"route":"HYBRID_RAG","confidence":0.9,"reason":"DIRECT_PROVISION"}'],
    )
    hierarchy, hybrid = RecordingRetriever("hierarchy"), EmptyRetriever()
    workflow = AdaptiveWorkflow(
        provider=provider,
        retriever=hierarchy,
        hybrid_retriever=hybrid,
        sources=UnusedSources(),
    )
    result = asyncio.run(
        workflow.retrieve(
            "Theo quy chế 2022, điều kiện đăng ký học là gì?",
            QuestionContext(),
            request_id="escalation",
        )
    )
    assert result.trace.initial_route is Route.HYBRID_RAG
    assert result.trace.route_decision.route is Route.HIERARCHICAL_RAG
    assert result.trace.retrieval_escalation_reason == "HYBRID_EVIDENCE_OR_DOCUMENT_COVERAGE_GAP"
    assert hierarchy.calls == hybrid.calls == 1 and result.status == "READY"


def test_retrieval_boundary_captures_provider_failure():
    def fail(request):
        return httpx.Response(503, json={"error": "unavailable"})

    with RemoteChatClient(
        RemoteChatSettings.from_mapping(
            {"REMOTE_LLM_BASE_URL": "https://test.example/v1", "REMOTE_LLM_TOKEN": "fake"}
        ),
        httpx.Client(transport=httpx.MockTransport(fail)),
    ) as client:
        result = asyncio.run(
            AdaptiveWorkflow(
                provider=AsyncChatAdapter(client),
                retriever=EmptyRetriever(),
                sources=UnusedSources(),
            ).retrieve(
                "Theo quy chế 2022, điều kiện đăng ký học là gì?",
                QuestionContext(),
                request_id="error",
            )
        )
    assert result.status == "ERROR" and result.error_code == "PROVIDER_REQUEST_ERROR"
    assert not result.evidence


def test_pending_clarification_with_empty_retrieval_abstains_after_router():
    provider = FakeJsonChatProvider(
        model="fake",
        responses=[
            '{"required":true,"missingSlots":["PROGRAM"],'
            '"question":"Bạn đang học chương trình nào?"}',
            '{"route":"HIERARCHICAL_RAG","confidence":0.9,"reason":"DIRECT_PROVISION"}',
        ],
    )
    retriever = EmptyRetriever()
    result = asyncio.run(
        AdaptiveWorkflow(
            provider=provider,
            retriever=retriever,
            sources=UnusedSources(),
        ).retrieve("Tôi có thể chuyển ngành không?", QuestionContext(), request_id="clarification")
    )
    assert result.status == "ABSTENTION" and len(provider.calls) == 2
    assert not result.evidence and retriever.calls == 1
    assert result.trace.initial_route is Route.HIERARCHICAL_RAG
    assert not result.trace.clarification_required
    assert "routing" in result.trace.stage_timings_ms
    assert "retrieval" in result.trace.stage_timings_ms
    assert "clarification_grounding" not in result.trace.stage_timings_ms
    assert "generation" not in result.trace.stage_timings_ms


def test_retrieval_boundary_preserves_general_without_retrieving():
    provider = FakeJsonChatProvider(
        model="fake",
        responses=[
            '{"required":false,"missingSlots":[],"question":null}',
            '{"route":"GENERAL_LLM","confidence":0.99,"reason":"OUTSIDE_DOMAIN"}',
        ],
    )
    retriever = EmptyRetriever()
    result = asyncio.run(
        AdaptiveWorkflow(
            provider=provider,
            retriever=retriever,
            sources=UnusedSources(),
        ).retrieve("Viết một bài thơ về biển", QuestionContext(), request_id="general")
    )
    assert result.status == "GENERAL_ANSWER" and not result.evidence
    assert retriever.calls == 0


def test_remote_context_error_becomes_service_error_not_abstention_or_retry():
    calls = []

    def handle(request):
        calls.append(request)
        if len(calls) == 1:
            return httpx.Response(
                200,
                json={
                    "model": QWEN_MODEL,
                    "choices": [
                        {
                            "message": {
                                "content": json.dumps(
                                    {
                                        "route": "HYBRID_RAG",
                                        "confidence": 0.9,
                                        "reason": "DIRECT_PROVISION",
                                    }
                                )
                            },
                            "finish_reason": "stop",
                        }
                    ],
                },
            )
        return httpx.Response(422, json={"error": {"code": "CONTEXT_LIMIT"}})

    with RemoteChatClient(
        RemoteChatSettings.from_mapping(
            {
                "REMOTE_LLM_BASE_URL": "https://remote.example/v1",
                "REMOTE_LLM_TOKEN": "test-only",
            }
        ),
        httpx.Client(transport=httpx.MockTransport(handle)),
    ) as client:
        provider = AsyncChatAdapter(client)
        workflow = AdaptiveWorkflow(
            provider=provider,
            reasoning_provider=provider,
            deep_reasoning_provider=provider,
            retriever=RecordingRetriever("hierarchy"),
            hybrid_retriever=RecordingRetriever("hybrid"),
            sources=Sources(),
        )
        result = asyncio.run(
            workflow.answer(
                "Theo quy chế 2022, điều kiện đăng ký học là gì?",
                QuestionContext(document_id="vnu_qd_3626_2022"),
                request_id="context-test",
            )
        )
    assert result.type == "ERROR" and result.code == "PROVIDER_CONTEXT_LIMIT"
    assert "context" in result.message
    assert "kiểm tra cấu hình context trên dịch vụ llm remote" in result.message.lower()
    assert result.trace.initial_route is Route.HYBRID_RAG
    assert result.trace.evidence_count == 1 and result.trace.provider_call_count == 2
    assert "generation" in result.trace.stage_timings_ms and len(calls) == 2


@pytest.mark.parametrize("route", [Route.HYBRID_RAG, Route.HIERARCHICAL_RAG])
def test_remote_qwen_answers_both_routes_without_vendor_calls(route: Route) -> None:
    node = "hybrid" if route is Route.HYBRID_RAG else "hierarchy"
    responses = iter(
        [
            json.dumps({"route": route.value, "confidence": 0.9, "reason": "DIRECT_PROVISION"}),
            json.dumps(
                {
                    "sections": [
                        {
                            "questionId": "Q1",
                            "status": "ANSWERED",
                            "claims": [
                                {
                                    "text": "Điều kiện có căn cứ.",
                                    "references": [{"evidenceId": "E1", "nodeId": node}],
                                }
                            ],
                        }
                    ]
                }
            ),
            '{"claims":[{"supported":true}],"complete":true,"applicable":true,"granular":true}',
        ]
    )
    calls: list[str] = []

    def handle(request: httpx.Request) -> httpx.Response:
        calls.append(str(request.url))
        payload = json.loads(request.content)
        assert payload["model"] == QWEN_MODEL
        return httpx.Response(
            200,
            json={
                "model": QWEN_MODEL,
                "choices": [{"message": {"content": next(responses)}, "finish_reason": "stop"}],
            },
        )

    with RemoteChatClient(
        RemoteChatSettings.from_mapping(
            {
                "REMOTE_LLM_BASE_URL": "https://remote.example/v1",
                "REMOTE_LLM_TOKEN": "test-only",
            }
        ),
        httpx.Client(transport=httpx.MockTransport(handle)),
    ) as client:
        provider = AsyncChatAdapter(client)
        workflow = AdaptiveWorkflow(
            provider=provider,
            reasoning_provider=provider,
            deep_reasoning_provider=provider,
            retriever=RecordingRetriever("hierarchy"),
            hybrid_retriever=RecordingRetriever("hybrid"),
            sources=Sources(),
        )
        result = asyncio.run(
            workflow.answer(
                "Theo quy chế 2022, điều kiện đăng ký học là gì?",
                QuestionContext(document_id="vnu_qd_3626_2022"),
                request_id="remote-test",
            )
        )
    assert result.type == "ANSWER" and result.route is route
    assert len(calls) == 3
    assert set(calls) == {"https://remote.example/v1/chat/completions"}


@pytest.mark.parametrize("route", [Route.HYBRID_RAG, Route.HIERARCHICAL_RAG])
def test_route_dispatches_only_selected_retriever(route: Route) -> None:
    hybrid, hierarchy = RecordingRetriever("hybrid"), RecordingRetriever("hierarchy")
    workflow = AdaptiveWorkflow(
        provider=FakeJsonChatProvider(model="fake", responses=()),
        retriever=hierarchy,
        hybrid_retriever=hybrid,
        sources=UnusedSources(),
    )  # type: ignore[arg-type]
    decision = RouteDecision(
        route=route,
        confidence=0.9,
        reason=RouteReason.DIRECT_PROVISION,
        normalized_context=QuestionContext(),
    )
    selected, _ = asyncio.run(
        workflow._prepare_evidence(
            RetrievalRequest(question="Tra cứu", document_ids=("vnu_qd_3626_2022",)),
            decision,
            (),
        )
    )
    assert selected.evidence[0].node_id == ("hybrid" if route is Route.HYBRID_RAG else "hierarchy")
    assert hybrid.calls == (1 if route is Route.HYBRID_RAG else 0)
    assert hierarchy.calls == (1 if route is Route.HIERARCHICAL_RAG else 0)


@pytest.mark.parametrize("empty_hybrid", [False, True])
def test_online_workflow_answers_and_escalates_only_on_coverage_gap(empty_hybrid: bool) -> None:
    hybrid = EmptyRetriever() if empty_hybrid else RecordingRetriever("hybrid")
    hierarchy = RecordingRetriever("hierarchy")
    cited_node = "hierarchy" if empty_hybrid else "hybrid"
    provider = FakeJsonChatProvider(
        model="fake",
        responses=(
            '{"route":"HYBRID_RAG","confidence":0.9,"reason":"DIRECT_PROVISION"}',
            json.dumps(
                {
                    "sections": [
                        {
                            "questionId": "Q1",
                            "status": "ANSWERED",
                            "claims": [
                                {
                                    "text": "Điều kiện có căn cứ.",
                                    "references": [{"evidenceId": "E1", "nodeId": cited_node}],
                                }
                            ],
                        }
                    ]
                }
            ),
            '{"claims":[{"supported":true}],"complete":true,"applicable":true,"granular":true}',
        ),
    )
    workflow = AdaptiveWorkflow(
        provider=provider, retriever=hierarchy, hybrid_retriever=hybrid, sources=Sources()
    )
    response = asyncio.run(
        workflow.answer(
            "Theo quy chế 2022, điều kiện đăng ký học là gì?",
            QuestionContext(document_id="vnu_qd_3626_2022"),
            request_id="test",
        )
    )
    assert response.type == "ANSWER"
    assert response.route is (Route.HIERARCHICAL_RAG if empty_hybrid else Route.HYBRID_RAG)
    assert response.trace.initial_route is Route.HYBRID_RAG
    assert bool(response.trace.retrieval_escalation_reason) is empty_hybrid
    assert hierarchy.calls == (1 if empty_hybrid else 0)
    assert hybrid.calls == 1
    verifier_payload = json.loads(provider.calls[-1][-1].content)
    assert verifier_payload["citedSources"][0][0]["excerpt"] == "Điều kiện có căn cứ."


@pytest.mark.parametrize("route", [Route.HYBRID_RAG, Route.HIERARCHICAL_RAG])
def test_requested_scope_reaches_retrieval_after_clarification_and_router(route: Route) -> None:
    hybrid, hierarchy = EmptyRetriever(), EmptyRetriever()
    provider = FakeJsonChatProvider(
        model="fake",
        responses=(
            json.dumps(
                {
                    "route": route.value,
                    "confidence": 0.9,
                    "reason": "TEMPORAL_COMPARISON",
                }
            ),
        ),
    )
    workflow = AdaptiveWorkflow(
        provider=provider,
        retriever=hierarchy,
        hybrid_retriever=hybrid,
        sources=UnusedSources(),
    )  # type: ignore[arg-type]
    response = asyncio.run(
        workflow.answer(
            "Sinh viên QH2022 muốn đối chiếu quy chế 2014 và 2022 về đăng ký học.",
            QuestionContext(),
            request_id="scope-regression",
        )
    )
    assert response.type == "ABSTENTION"  # Deliberately empty corpus fixture.
    assert response.trace.initial_route is route
    assert response.trace.normalized_context.cohort_code == "QH2022"
    requests = hybrid.requests + hierarchy.requests
    assert requests
    assert all(
        request.document_ids
        == (
            "vnu_qd_5115_2014",
            "vnu_qd_3626_2022",
        )
        for request in requests
    )
    assert len(provider.calls) == 1  # Clarification bypass; one routing call contract.
