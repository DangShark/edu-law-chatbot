import asyncio
import json
from types import SimpleNamespace

import pytest
from edu_law_eval.canonical_chunk_bridge import CanonicalChunkBridge
from edu_law_eval.common_baseline_workflow import (
    CommonWorkflowSuite,
    NativeContextPreparer,
    run_common_case,
)
from edu_law_eval.native_baselines import NativeRetrievers
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod, RetrievalRequest
from edu_law_rag.retrieval.sources import CitationMetadata
from edu_law_rag.workflow.contracts import QuestionContext, Route, RouteDecision, RouteReason
from edu_law_rag.workflow.engine import AdaptiveWorkflow

DOC = "vnu_qd_3626_2022"
NODE = f"node:{DOC}:attached_regulation:article_1"
TEXT = "Điều 1. Quy định đăng ký học phần theo quy chế."
QUESTION = "Theo quy chế 2022, đăng ký học phần thế nào?"
RECORD = {
    "id": "qd3626_quy_che_dieu1",
    "text": TEXT,
    "metadata": {
        "document_id": DOC,
        "segment": "quy_che",
        "article": "Điều 1",
        "clause": None,
        "point": None,
        "source": DOC + ".md",
    },
}
ROUTE = '{"route":"HYBRID_RAG","confidence":0.9,"reason":"DIRECT_PROVISION"}'
DRAFT = json.dumps(
    {
        "sections": [
            {
                "questionId": "Q1",
                "status": "ANSWERED",
                "claims": [
                    {
                        "text": "Quy định đăng ký học phần.",
                        "references": [{"evidenceId": "E1", "nodeId": NODE}],
                    }
                ],
            }
        ]
    }
)
PASS = '{"claims":[{"supported":true}],"complete":true,"applicable":true,"granular":true}'


class Sources:
    def resolve(self, node_id):
        assert node_id == NODE
        return CitationMetadata(
            node_id=NODE,
            document_id=DOC,
            document_number="3626/QĐ-ĐHQGHN",
            document_title="Quy chế",
            hierarchy_path=("Điều 1",),
            excerpt=TEXT,
            canonical_path="data/main_data/canonical/test.pdf",
            canonical_page_start=2,
            canonical_page_end=2,
        )


class Native:
    def __init__(self):
        self.calls = []

    def retrieve(self, question, *, top_k):
        self.calls.append((question, top_k))
        return [
            SimpleNamespace(
                id=RECORD["id"],
                text=TEXT,
                source=DOC + ".md",
                metadata=RECORD["metadata"],
                score=1.0,
            )
        ]


class AdaptiveRetriever:
    async def retrieve(self, request):
        return (
            Evidence(
                node_id=NODE,
                document_id=DOC,
                text=TEXT,
                hierarchy_path=("Điều 1",),
                page_start=2,
                page_end=2,
                score=1,
                retrieval_methods=(RetrievalMethod.DENSE,),
            ),
        )


def suite(responses=None, *, route_count=4):
    decision = FakeJsonChatProvider(model="fake-qwen4b", responses=[ROUTE] * route_count)
    generation = FakeJsonChatProvider(model="fake-qwen4b", responses=responses or [DRAFT, PASS] * 4)
    sources = Sources()
    adaptive = AdaptiveWorkflow(
        provider=decision,
        reasoning_provider=generation,
        deep_reasoning_provider=generation,
        sources=sources,
        retriever=AdaptiveRetriever(),
        hybrid_retriever=AdaptiveRetriever(),
    )
    native = {method: Native() for method in ("B1_DENSE", "B2_HYBRID", "B3_GRAPH")}
    bridge = CanonicalChunkBridge(chunks=[RECORD], node_ids=[NODE], sources=sources)
    return (
        CommonWorkflowSuite(
            native=NativeRetrievers(native),
            bridge=bridge,
            adaptive=adaptive,
            decision=decision,
            fast=generation,
            deep=generation,
        ),
        decision,
        generation,
        native,
    )


def test_four_methods_share_generation_verification_and_keep_native_identity():
    runtime, decision, generation, native = suite()
    results = [
        asyncio.run(
            run_common_case(
                runtime,
                method=method,
                question=QUESTION,
                context=QuestionContext(document_id=DOC),
                request_id=method,
            )
        )
        for method in runtime.methods
    ]
    assert all(record["postVerifier"]["response"]["type"] == "ANSWER" for record in results)
    assert len(decision.calls) == 4 and len(generation.calls) == 8
    assert all(generation.calls[0] == generation.calls[index] for index in (2, 4, 6))
    assert all(generation.calls[1] == generation.calls[index] for index in (3, 5, 7))
    assert [record["methodIdentity"] for record in results] == [
        "DENSE_ONLY",
        "DENSE_BM25_RRF",
        "ENTITY_GRAPH_TRAVERSAL",
        "ADAPTIVE_ROUTER",
    ]
    assert all(record["preVerifier"]["draft"] for record in results)
    assert all(record["preVerifier"]["stage"] == "PRE_VERIFIER" for record in results)
    assert all(record["postVerifier"]["stage"] == "POST_VERIFIER" for record in results)
    assert all(retriever.calls == [(QUESTION, 100)] for retriever in native.values())
    assert results[2]["condition"] == "COMMON_WORKFLOW"
    assert results[2]["rawBaselineContext"][0]["chunk_id"] == RECORD["id"]
    assert results[2]["finalContext"][0]["text"] == TEXT


@pytest.mark.parametrize("expression,result", (("128 - 92", "36"), ("128 - 92", "35")))
def test_four_methods_apply_identical_calculation_layout_guard(monkeypatch, expression, result):
    import test_common_baseline_workflow as fixtures

    source = "Điều 1. Chương trình có 128 tín chỉ, sinh viên đã tích lũy 92 tín chỉ."
    monkeypatch.setattr(fixtures, "TEXT", source)
    monkeypatch.setattr(fixtures, "RECORD", {**RECORD, "text": source})
    text = f"Phép tính: {expression} = {result} tín chỉ. Kết quả theo dữ kiện."
    draft = json.dumps({"sections": [{"questionId": "Q1", "status": "ANSWERED",
        "claims": [{"text": text, "references": [{"evidenceId": "E1", "nodeId": NODE}]}]}]})
    runtime, _, generation, _ = suite([draft, PASS] * 4 if result == "36" else [draft] * 12)
    records = [asyncio.run(run_common_case(runtime, method=method, question=QUESTION,
        context=QuestionContext(document_id=DOC), request_id=method)) for method in runtime.methods]
    if result == "36":
        assert all(record["postVerifier"]["response"]["type"] == "ANSWER" for record in records)
        assert len(generation.calls) == 8
    else:
        assert all(record["verificationAudit"]["firstResult"]["issues"] == [
            "CALCULATION_MISMATCH_1"] for record in records)
        assert all(record["postVerifier"]["response"]["type"] == "ABSTENTION" for record in records)
        assert len(generation.calls) == 12


def test_native_empty_does_not_fallback_to_hierarchy():
    runtime, _, _, native = suite()
    native["B3_GRAPH"].retrieve = lambda question, top_k: []
    result = asyncio.run(
        run_common_case(
            runtime,
            method="B3_GRAPH",
            question=QUESTION,
            context=QuestionContext(document_id=DOC),
            request_id="empty",
        )
    )
    assert result["postVerifier"]["response"]["type"] == "ABSTENTION"
    assert not result["finalContext"] and not result["rawBaselineContext"]
    assert not native["B1_DENSE"].calls and not native["B2_HYBRID"].calls


def test_whole_chunk_budget_not_full_article_or_mid_text_cut():
    runtime, _, _, _ = suite()
    preparer = NativeContextPreparer(runtime.native, runtime.bridge, "B1_DENSE", context_bytes=1)
    selection, candidates = asyncio.run(
        preparer.prepare(
            RetrievalRequest(question=QUESTION, document_ids=(DOC,), top_k=100),
            RouteDecision(
                route=Route.HYBRID_RAG, confidence=0.9, reason=RouteReason.DIRECT_PROVISION
            ),
            (),
        )
    )
    assert candidates == (RECORD["id"],)
    assert selection.evidence == () and selection.missing_document_ids == (DOC,)
    assert preparer.raw_hits[0].text == TEXT


def test_provider_failure_preserves_context_and_missing_pre_stage():
    from edu_law_rag.providers.chat import ProviderRequestError

    runtime, _, _, _ = suite([ProviderRequestError("not-for-log")])
    result = asyncio.run(
        run_common_case(
            runtime,
            method="B1_DENSE",
            question=QUESTION,
            context=QuestionContext(document_id=DOC),
            request_id="failure",
        )
    )
    assert result["postVerifier"]["response"]["type"] == "ERROR"
    assert result["preVerifier"]["draft"] is None
    assert result["finalContext"][0]["text"] == TEXT
    assert "not-for-log" not in json.dumps(result)


def test_unknown_method_fails_before_provider_calls():
    runtime, decision, generation, _ = suite()
    with pytest.raises(ValueError):
        asyncio.run(
            run_common_case(
                runtime,
                method="HIERARCHICAL_RAG_ONLY",
                question=QUESTION,
                context=QuestionContext(),
                request_id="bad",
            )
        )
    assert not decision.calls and not generation.calls


def test_comparison_uses_identical_generation_role_budget_for_all_methods():
    # Adaptive's planner may otherwise switch FAST to DEEP after retrieval.
    # A controlled comparison fixes the same non-thinking DEEP role for every method.
    runtime, decision, _, _ = suite()
    fast = FakeJsonChatProvider(model="fake-qwen4b", responses=[])
    deep = FakeJsonChatProvider(model="fake-qwen4b", responses=[DRAFT, PASS] * 4)
    adaptive = AdaptiveWorkflow(
        provider=decision,
        reasoning_provider=fast,
        deep_reasoning_provider=deep,
        sources=Sources(),
        retriever=AdaptiveRetriever(),
        hybrid_retriever=AdaptiveRetriever(),
    )
    common = CommonWorkflowSuite(
        native=runtime.native,
        bridge=runtime.bridge,
        adaptive=adaptive,
        decision=decision,
        fast=fast,
        deep=deep,
    )
    results = [
        asyncio.run(
            run_common_case(
                common,
                method=method,
                question=QUESTION,
                context=QuestionContext(document_id=DOC),
                request_id=method,
            )
        )
        for method in common.methods
    ]
    assert all(record["postVerifier"]["response"]["type"] == "ANSWER" for record in results)
    assert not fast.calls and len(deep.calls) == 8


@pytest.mark.parametrize("adaptive_route", ["HYBRID_RAG", "HIERARCHICAL_RAG"])
def test_common_heading_is_in_all_four_actual_prompts_and_metric_text(adaptive_route):
    heading, body = "Điều 1. Đăng ký học phần", "1. Quy định đăng ký học phần theo quy chế."

    class HeadingSources(Sources):
        def resolve(self, node_id):
            return (
                super()
                .resolve(node_id)
                .model_copy(
                    update={
                        "excerpt": heading + " " + body,
                        "source_fragments": (heading, body),
                    }
                )
            )

    class BodyRetriever(AdaptiveRetriever):
        async def retrieve(self, request):
            return tuple(
                item.model_copy(update={"text": body}) for item in await super().retrieve(request)
            )

    class BodyNative(Native):
        def retrieve(self, question, *, top_k):
            return [
                SimpleNamespace(**vars(item) | {"text": body})
                for item in super().retrieve(question, top_k=top_k)
            ]

    sources = HeadingSources()
    decision = FakeJsonChatProvider(
        model="fake",
        responses=[ROUTE] * 3
        + [
            ROUTE.replace("HYBRID_RAG", adaptive_route),
        ],
    )
    generation = FakeJsonChatProvider(model="fake", responses=[DRAFT, PASS] * 4)
    native = NativeRetrievers(
        {method: BodyNative() for method in ("B1_DENSE", "B2_HYBRID", "B3_GRAPH")}
    )
    bridge = CanonicalChunkBridge(
        chunks=[RECORD | {"text": body}], node_ids=[NODE], sources=sources
    )
    adaptive = AdaptiveWorkflow(
        provider=decision,
        reasoning_provider=generation,
        deep_reasoning_provider=generation,
        sources=sources,
        retriever=BodyRetriever(),
        hybrid_retriever=BodyRetriever(),
    )
    runtime = CommonWorkflowSuite(
        native=native,
        bridge=bridge,
        adaptive=adaptive,
        decision=decision,
        fast=generation,
        deep=generation,
    )
    results = [
        asyncio.run(
            run_common_case(
                runtime,
                method=method,
                question=QUESTION,
                context=QuestionContext(document_id=DOC),
                request_id=method,
            )
        )
        for method in runtime.methods
    ]
    for record in results:
        assert record["postVerifier"]["response"]["type"] == "ANSWER"
        assert record["finalContext"][0]["text"] == heading + "\n" + body
        assert record["metricContext"][0]["text"] == record["finalContext"][0]["text"]
        assert record["rawSelectedContext"][0]["text"] == body
        assert record["rawMetricContext"][0]["text"] == body
    assert all(generation.calls[0] == generation.calls[index] for index in (2, 4, 6))
    assert all(generation.calls[1] == generation.calls[index] for index in (3, 5, 7))
    assert all(record["rawBaselineContext"][0]["text"] == body for record in results[:3])
    assert results[-1]["postVerifier"]["response"]["route"] == adaptive_route


def test_shared_presentation_budget_can_drop_whole_units_without_metric_credit():
    from edu_law_eval.common_evidence_presentation import CanonicalHeadingPresentation

    runtime, decision, generation, _ = suite(route_count=5)
    runtime.presentation = CanonicalHeadingPresentation(Sources(), context_bytes=1)
    results = [
        asyncio.run(
            run_common_case(
                runtime,
                method=method,
                question=QUESTION,
                context=QuestionContext(document_id=DOC),
                request_id=method,
            )
        )
        for method in runtime.methods
    ]
    assert not generation.calls and len(decision.calls) == 4
    for record in results:
        assert record["postVerifier"]["response"]["type"] == "ABSTENTION"
        assert record["finalContext"] == record["metricContext"] == []
        assert record["rawSelectedContext"][0]["text"] == TEXT
        assert record["presentationReceipt"]["finalTextBytes"] == 0
    # A comparison run's callback does not persist into the production workflow.
    response = asyncio.run(
        runtime.adaptive.answer(QUESTION, QuestionContext(document_id=DOC), request_id="default")
    )
    assert response.type == "ANSWER"
