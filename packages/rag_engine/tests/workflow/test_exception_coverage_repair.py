"""Exercise the shared repair loop, without benchmark answers or live inference."""

import asyncio
import json

import pytest
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.workflow.contracts import QuestionContext, Route, VerificationStatus
from edu_law_rag.workflow.engine import AdaptiveWorkflow
from test_failure_diagnostics import DRAFT, EVIDENCE, PASS, Sources

EVIDENCE_WITH_EXCEPTION = (*EVIDENCE, EVIDENCE[0].model_copy(update={
    "node_id": "exception", "text": "Quy tắc giả lập: quyền thay đổi nếu điều kiện Y xảy ra.",
}))


class Retriever:
    async def retrieve(self, request):
        return EVIDENCE_WITH_EXCEPTION


class ExceptionSources(Sources):
    def resolve(self, node_id):
        base = super().resolve(node_id)
        return base.model_copy(update={
            "excerpt": EVIDENCE_WITH_EXCEPTION[1].text if node_id == "exception" else base.excerpt,
        })


@pytest.mark.parametrize("route", [Route.HYBRID_RAG, Route.HIERARCHICAL_RAG])
@pytest.mark.parametrize("forced", [True, False])
def test_uncited_exception_enters_existing_bounded_repair_for_both_branches(route, forced):
    repaired = json.loads(DRAFT)
    repaired["sections"][0]["claims"][0].update(
        text="Quyền còn phụ thuộc điều kiện Y theo căn cứ giả lập.",
        references=[
            {"evidenceId": "E1", "nodeId": "node"},
            {"evidenceId": "E2", "nodeId": "exception"},
        ],
    )
    provider = FakeJsonChatProvider(model="fake", responses=(
        json.dumps({"route": route.value, "confidence": 0.99, "reason": "DIRECT_PROVISION"}),
        DRAFT, PASS,
        json.dumps({
            "evidenceAudit": [
                {"evidenceId": "E1", "relevant": True, "covered": True},
                {"evidenceId": "E2", "relevant": True, "covered": False},
            ], "consistent": True, "applicable": True,
        }),
        json.dumps(repaired), PASS,
    ))
    workflow = AdaptiveWorkflow(
        provider=provider, retriever=Retriever(), hybrid_retriever=Retriever(),
        sources=ExceptionSources(),
    )
    result = asyncio.run(workflow.run(
        "Theo quy chế 2022, điều kiện đăng ký học là gì?",
        QuestionContext(document_id="vnu_qd_3626_2022"), request_id="synthetic-exception",
        retrieval_route=route if forced else None,
    ))
    assert result.response.type == "ANSWER"
    assert result.response.trace.initial_route is route
    assert result.audit.first_result.status is VerificationStatus.FAIL
    assert "UNCOVERED_RELEVANT_EVIDENCE:E2" in result.audit.first_result.issues
    assert result.audit.final_result.status is VerificationStatus.PASS
    assert result.response.trace.repair_attempted
    assert "điều kiện Y" in result.response.answer
    repair_prompt = json.loads(provider.calls[4][1].content)
    assert "E2" in repair_prompt["repairFeedback"]
    assert result.audit.initial_evidence == result.audit.final_evidence == EVIDENCE_WITH_EXCEPTION
    assert len(provider.calls) == 6
