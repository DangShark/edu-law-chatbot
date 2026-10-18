"""Synthetic pending/grounded decisions must survive full workflow boundaries."""

import asyncio
import json

import pytest
from edu_law_rag.providers.chat import ProviderRequestError
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.workflow.contracts import ContextSlot, QuestionContext, Route
from edu_law_rag.workflow.engine import AdaptiveWorkflow
from pydantic import TypeAdapter
from test_evidence_clarification import _payload, _pending
from test_failure_diagnostics import DRAFT, EVIDENCE, PASS, Retriever, Sources


def _run(route, *, required, conditional, failure=False, invalid=False):
    payload = _payload(required=required, conditional=conditional)
    for requirement in payload["requirements"]:
        requirement.update(
            nodeId="node", quote=EVIDENCE[0].text,
            reason="Dữ kiện giả lập về chương trình quyết định điều kiện đang hỏi.",
        )
    if invalid:
        payload["requirements"][0]["quote"] = "NOT IN SOURCE"
    provider = FakeJsonChatProvider(model="fake", responses=(
        _pending().model_dump_json(by_alias=True),
        json.dumps({"route": route.value, "confidence": 0.99, "reason": "DIRECT_PROVISION"}),
        json.dumps(payload),
        ProviderRequestError("synthetic-private-error") if failure else DRAFT,
        PASS,
    ))
    workflow = AdaptiveWorkflow(
        provider=provider, retriever=Retriever(), hybrid_retriever=Retriever(), sources=Sources(),
    )
    return asyncio.run(workflow.run(
        "Sinh viên B có đủ điều kiện đăng ký học không?",
        QuestionContext(document_id="vnu_qd_3626_2022"), request_id="synthetic-review",
    ))


@pytest.mark.parametrize("route", [Route.HYBRID_RAG, Route.HIERARCHICAL_RAG])
@pytest.mark.parametrize("required,conditional", [(True, False), (False, True), (False, False)])
def test_private_review_preserves_exact_validated_decision_and_selected_evidence(
    route, required, conditional,
):
    result = _run(route, required=required, conditional=conditional)
    assert result.response.type == ("CLARIFICATION" if required else "ANSWER")
    assert len(result.clarification_reviews) == 1
    review = result.clarification_reviews[0]
    assert review.pending.required
    assert review.pending.missing_slots == (ContextSlot.PROGRAM,)
    assert review.evidence == EVIDENCE
    assert review.resolved.required is required
    assert review.resolved.answerable_conditionally is conditional
    assert bool(review.resolved.requirements) is required
    serialized = TypeAdapter(type(result)).dump_python(result, mode="json", by_alias=True)
    stored = serialized["clarification_reviews"][0]["resolved"]
    assert stored["answerableConditionally"] is conditional
    assert bool(stored["requirements"]) is required
    public = result.response.model_dump_json(by_alias=True)
    assert "clarification_reviews" not in public and "clarificationReviews" not in public
    assert "answerableConditionally" not in public and "requirements" not in public
    assert "Dữ kiện giả lập" not in public


@pytest.mark.parametrize("invalid", [True, False])
def test_review_survives_grounding_or_later_generation_error_without_raw_error(invalid):
    result = _run(
        Route.HYBRID_RAG, required=invalid, conditional=not invalid,
        failure=True, invalid=invalid,
    )
    assert result.response.type == "ERROR"
    assert len(result.clarification_reviews) == 1
    review = result.clarification_reviews[0]
    assert review.pending.required and review.evidence == EVIDENCE
    assert (review.resolved is None) is invalid
    assert result.response.trace.failures[-1].stage == (
        "clarification_grounding" if invalid else "generation"
    )
    assert "synthetic-private-error" not in repr(review)
    assert "NOT IN SOURCE" not in repr(review)


def test_private_reviews_do_not_leak_between_workflows():
    result = _run(Route.HYBRID_RAG, required=True, conditional=False)
    from test_failure_diagnostics import run

    other = run([DRAFT, PASS])
    assert len(result.clarification_reviews) == 1
    assert other.clarification_reviews == ()
