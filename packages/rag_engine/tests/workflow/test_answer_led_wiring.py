import asyncio
import json

import pytest
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.workflow.answer_led import AnswerLedDraft, AnswerWorkflowProfile
from edu_law_rag.workflow.contracts import QuestionContext, Route
from edu_law_rag.workflow.diagnostics import ContextSnapshot, PrivateDraftAdapter
from edu_law_rag.workflow.engine import AdaptiveWorkflow
from edu_law_rag.workflow.runtime import build_workflow_runtime
from pydantic import ValidationError
from test_answer_led_review import review
from test_source_reference_wiring import NODE, QUESTION, DecisionProvider, Retriever, Sources


def data(status="ANSWERED"):
    return {
        "sections": [
            {
                "questionId": "Q1",
                "status": status,
                "claims": []
                if status in ("NO_SOURCE", "NEEDS_FACTS")
                else [
                    {
                        "text": "Kết luận từ nguồn đã chọn.",
                        "references": [{"evidenceId": "E1", "nodeId": NODE}],
                    }
                ],
                "missingFacts": [
                    {
                        "name": "GPA",
                        "question": "GPA là bao nhiêu?",
                        "reason": "Dữ kiện quyết định.",
                        "ruleReferences": [{"evidenceId": "E1", "nodeId": NODE}],
                    }
                ]
                if status == "NEEDS_FACTS"
                else [],
                "missingReason": "Chưa có nguồn quy định cần thiết."
                if status == "NO_SOURCE"
                else None,
            }
        ]
    }


def make_workflow(decision, generator, **updates):
    return AdaptiveWorkflow(
        provider=decision,
        reasoning_provider=generator,
        deep_reasoning_provider=generator,
        sources=Sources(),
        retriever=Retriever(),
        hybrid_retriever=Retriever(),
        source_bound_clarification_release=True,
        answer_workflow_profile=AnswerWorkflowProfile.ANSWER_LED_V1,
        **updates,
    )


@pytest.mark.parametrize("route", [Route.HYBRID_RAG, Route.HIERARCHICAL_RAG])
@pytest.mark.parametrize(
    "status,outcome",
    [
        ("ANSWERED", "ANSWER"),
        ("CONDITIONAL", "ANSWER"),
        ("NEEDS_FACTS", "CLARIFICATION"),
        ("NO_SOURCE", "ABSTENTION"),
    ],
)
def test_both_branches_skip_pending_release_and_review_all_statuses(route, status, outcome):
    decision = DecisionProvider(route=route)
    generator = FakeJsonChatProvider(
        model="fake",
        responses=[
            json.dumps(data(status)),
            json.dumps(review(claims=1 if outcome == "ANSWER" else 0)),
        ],
    )
    run = asyncio.run(
        make_workflow(decision, generator).run(
            QUESTION,
            QuestionContext(),
            request_id="answer-led",
        )
    )
    assert run.response.type == outcome
    assert len(decision.calls) == 2  # initial context/router only, never post-retrieval release
    assert len(generator.calls) == 2
    assert run.audit.profile == "ANSWER_LED_V1"
    assert isinstance(run.audit.initial_draft, AnswerLedDraft)
    assert run.audit.first_result.decision.passed
    assert not run.clarification_reviews
    for snapshot in run.context_snapshots:
        assert ContextSnapshot.model_validate(snapshot.model_dump()) == snapshot


def test_one_repair_only_same_evidence_and_preserves_first_and_final_review():
    decision = DecisionProvider()
    generator = FakeJsonChatProvider(
        model="fake",
        responses=[
            json.dumps(x)
            for x in (
                data(),
                review(supported=False),
                data(),
                review(complete=False),
            )
        ],
    )
    run = asyncio.run(
        make_workflow(decision, generator).run(
            QUESTION,
            QuestionContext(),
            request_id="reject",
        )
    )
    assert run.response.type == "ABSTENTION"
    assert "Chưa xác minh" in run.response.reason
    assert run.audit.initial_evidence == run.audit.final_evidence
    assert run.audit.first_result.decision.claims[0].supported is False
    assert run.audit.final_result.decision.sections[0].complete is False
    assert len(generator.calls) == 4


def test_error_during_repair_keeps_pre_draft_and_review():
    generator = FakeJsonChatProvider(
        model="fake",
        responses=[
            json.dumps(data()),
            json.dumps(review(supported=False)),
            "{}",
            "{}",
        ],
    )
    run = asyncio.run(
        make_workflow(DecisionProvider(), generator).run(
            QUESTION,
            QuestionContext(),
            request_id="bad-repair",
        )
    )
    assert run.response.type == "ERROR" and run.audit.initial_draft
    assert run.response.trace.failures[-1].stage == "repair_generation"


@pytest.mark.parametrize(
    "option",
    [
        "source_reference_clarification",
        "sources_first_presentation",
        "question_bound_answerability",
        "rule_bound_review",
        "frozen_requirement_review",
    ],
)
def test_incompatible_profiles_rejected_before_network(option):
    with pytest.raises(ValueError, match="answer-led|Answer-led"):
        make_workflow(
            DecisionProvider(), FakeJsonChatProvider(model="fake", responses=[]), **{option: True}
        )


@pytest.mark.parametrize(
    "environment",
    [
        {"HIERARCHICAL_RAG_SUPPORT_MODE": "SPAN_SUPPORT"},
        {"RETRIEVAL_RERANKER": "VIETNAMESE_REMOTE"},
    ],
)
def test_runtime_incompatibility_is_checked_before_provider_or_bundle(tmp_path, environment):
    with pytest.raises(ValueError, match="answer-led|Answer-led"):
        build_workflow_runtime(tmp_path, environment, answer_workflow_profile="ANSWER_LED_V1")


def test_unknown_private_tag_fails_not_legacy_fallback():
    with pytest.raises(ValidationError):
        PrivateDraftAdapter.validate_python({"profile": "UNRECOGNIZED", "sections": []})
