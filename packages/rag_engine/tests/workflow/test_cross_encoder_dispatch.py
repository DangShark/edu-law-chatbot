import asyncio
import json

import pytest
from edu_law_rag.providers.chat import ProviderSettingsError
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.retrieval.cross_encoder import CrossEncoderResult
from edu_law_rag.workflow.contracts import QuestionContext
from edu_law_rag.workflow.engine import AdaptiveWorkflow
from edu_law_rag.workflow.runtime import build_workflow_runtime
from test_hybrid_dispatch import RecordingRetriever, UnusedSources


class Ranker:
    def __init__(self):
        self.calls = []

    async def rerank(self, question, evidence):
        self.calls.append((question, evidence))
        return CrossEncoderResult(
            evidence, {"status": "APPLIED", "inputEvidenceIds": [e.node_id for e in evidence]}
        )


@pytest.mark.parametrize("route", ["HYBRID_RAG", "HIERARCHICAL_RAG"])
def test_actual_router_uses_same_ranker_after_either_selected_branch(route):
    ranker = Ranker()
    provider = FakeJsonChatProvider(
        model="fake",
        responses=[json.dumps({"route": route, "confidence": 0.9, "reason": "DIRECT_PROVISION"})],
    )
    hierarchy, hybrid = RecordingRetriever("book"), RecordingRetriever("hybrid")
    workflow = AdaptiveWorkflow(
        provider=provider,
        retriever=hierarchy,
        hybrid_retriever=hybrid,
        sources=UnusedSources(),
        cross_encoder=ranker,
    )
    question = "Theo quy chế 2022, điều kiện đăng ký học là gì?"
    result = asyncio.run(workflow.retrieve(question, QuestionContext(), request_id="test"))
    assert result.status == "READY"
    assert result.trace.route_decision.route == route
    assert len(ranker.calls) == 1 and ranker.calls[0][0] == question
    assert ranker.calls[0][1] == result.evidence
    assert result.diagnostics["crossEncoderReranking"]["status"] == "APPLIED"
    assert hierarchy.calls + hybrid.calls == 1


@pytest.mark.parametrize(
    "environment",
    [
        {"RETRIEVAL_RERANKER": "unknown"},
        {"RETRIEVAL_RERANKER": "VIETNAMESE_REMOTE"},
        {
            "RETRIEVAL_RERANKER": "VIETNAMESE_REMOTE",
            "HIERARCHICAL_RAG_EVIDENCE_RERANK_MODE": "RELEVANCE",
        },
    ],
)
def test_invalid_cross_encoder_configuration_fails_before_model_and_index(tmp_path, environment):
    with pytest.raises(ProviderSettingsError, match="RERANK"):
        build_workflow_runtime(tmp_path, environment)
