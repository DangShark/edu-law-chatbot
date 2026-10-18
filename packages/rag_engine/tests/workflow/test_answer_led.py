import asyncio
import json

import pytest
from edu_law_rag.providers.chat import ProviderResponseError
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.workflow.answer_led import (
    AnswerLedDraft,
    AnswerLedGenerator,
    AnswerLedPayload,
    compile_draft,
    render_answer_led,
)
from edu_law_rag.workflow.contracts import ClarificationResponse, QuestionContext
from edu_law_rag.workflow.grounded import QuestionPart
from pydantic import ValidationError
from test_grounded import FakeSources, evidence


def section(status="ANSWERED", **changes):
    result = {
        "questionId": "Q1",
        "status": status,
        "claims": [
            {
                "text": "Điều kiện được quy định tại đây.",
                "references": [{"evidenceId": "E1", "nodeId": "child"}],
            }
        ],
        "missingFacts": [],
        "missingReason": None,
    }
    result.update(changes)
    return result


def fact():
    return {
        "name": "GPA",
        "question": "GPA của bạn là bao nhiêu?",
        "reason": "Cần so với điều kiện áp dụng.",
        "ruleReferences": [{"evidenceId": "E1", "nodeId": "child"}],
    }


@pytest.mark.parametrize(
    "data",
    [
        section(claims=[]),
        section(missingFacts=[fact()]),
        section("NEEDS_FACTS"),
        section("NO_SOURCE", claims=[]),
        section("NO_SOURCE", missingReason="Thiếu nguồn."),
    ],
)
def test_status_content_coupling(data):
    with pytest.raises(ValidationError):
        AnswerLedPayload.model_validate({"sections": [data]})


def test_total_facts_bound_and_question_order_are_not_silently_truncated():
    needs = section("NEEDS_FACTS", claims=[], missingFacts=[fact()] * 4)
    with pytest.raises(ValidationError):
        AnswerLedPayload.model_validate({"sections": [needs, {**needs, "questionId": "Q2"}]})
    payload = AnswerLedPayload.model_validate({"sections": [section()]})
    with pytest.raises(ValueError, match="question"):
        compile_draft(
            payload,
            (evidence(),),
            FakeSources(),
            (QuestionPart(question_id="Q2", question="Ý thứ hai?"),),
        )


def test_compile_resolves_sources_and_tagged_render_preserves_partial_decisions():
    payload = AnswerLedPayload.model_validate(
        {
            "sections": [
                section(),
                {
                    **section("NEEDS_FACTS", claims=[], missingFacts=[fact()]),
                    "questionId": "Q2",
                },
                {
                    **section(
                        "NO_SOURCE",
                        claims=[],
                        missingReason="Chưa có quy định trong nguồn đã chọn.",
                    ),
                    "questionId": "Q3",
                },
            ]
        }
    )
    parts = tuple(QuestionPart(question_id=f"Q{i}", question=f"Ý {i}?") for i in range(1, 4))
    draft = compile_draft(payload, (evidence(),), FakeSources(), parts)
    assert draft.profile == "ANSWER_LED_V1"
    assert len(draft.citations) == 1
    assert draft.citations[0].canonical_page == 5
    assert AnswerLedDraft.model_validate(draft.model_dump()) == draft
    text = render_answer_led(draft, parts)
    assert "[E1]" in text and "GPA của bạn" in text and "nguồn đã chọn" in text


def test_missing_rule_reference_is_validated_even_without_claims():
    bad = fact() | {"ruleReferences": [{"evidenceId": "E2", "nodeId": "child"}]}
    payload = AnswerLedPayload.model_validate(
        {
            "sections": [
                section(
                    "NEEDS_FACTS",
                    claims=[],
                    missingFacts=[bad],
                )
            ]
        }
    )
    with pytest.raises(ProviderResponseError) as error:
        compile_draft(
            payload,
            (evidence(),),
            FakeSources(),
            (QuestionPart(question_id="Q1", question="Tôi đủ điều kiện không?"),),
        )
    assert "evidence" in str(error.value).lower()


def test_generator_keeps_raw_question_and_caller_context_and_two_attempt_bound():
    provider = FakeJsonChatProvider(
        model="fake",
        responses=[
            '{"sections":[]}',
            json.dumps({"sections": [section()]}, ensure_ascii=False),
        ],
    )
    draft = asyncio.run(
        AnswerLedGenerator(provider, FakeSources()).generate(
            "Tôi đã có GPA 3.2. Tôi đủ điều kiện không?",
            QuestionContext(program="Suy ra"),
            (evidence(),),
            question_parts=(QuestionPart(question_id="Q1", question="Đủ không?"),),
            caller_context=QuestionContext(program="Người dùng đã nêu"),
        )
    )
    assert draft.claims and len(provider.calls) == 2
    payload = json.loads(provider.calls[0][1].content)
    assert payload["question"].startswith("Tôi đã có GPA 3.2")
    assert payload["callerContext"]["program"] == "Người dùng đã nêu"
    assert payload["normalizedContext"]["program"] == "Suy ra"


def test_public_missing_facts_is_additive_and_legacy_wire_unchanged():
    legacy = ClarificationResponse(request_id="x", question="Khóa nào?", missing_slots=("COHORT",))
    assert "missingFacts" not in legacy.model_dump(mode="json", by_alias=True)
    response = ClarificationResponse.model_validate(
        {
            "requestId": "x",
            "question": "GPA?",
            "missingSlots": [],
            "missingFacts": [{"name": "GPA", "question": "GPA?"}],
        }
    )
    assert response.missing_facts[0].name == "GPA"
    with pytest.raises(ValidationError):
        ClarificationResponse(request_id="x", question="?", missing_slots=())


@pytest.mark.parametrize(
    "statuses,expected",
    [
        (("ANSWERED", "NEEDS_FACTS"), "ANSWER"),
        (("NEEDS_FACTS", "NO_SOURCE"), "CLARIFICATION"),
        (("NO_SOURCE", "NO_SOURCE"), "ABSTENTION"),
        (("NEEDS_FACTS", "NEEDS_FACTS"), "CLARIFICATION"),
    ],
)
def test_terminal_aggregation_preserves_each_part_and_rule_only_claims(statuses, expected):
    from edu_law_rag.workflow.answer_led_execution import compile_outcome
    from edu_law_rag.workflow.contracts import Route, WorkflowTrace

    sections = []
    for index, status in enumerate(statuses, 1):
        item = section(status)
        item["questionId"] = f"Q{index}"
        if status == "NEEDS_FACTS":
            item["missingFacts"] = [fact()]
        if status == "NO_SOURCE":
            item.update(claims=[], missingReason="Không có trong nguồn đã chọn.")
        sections.append(item)
    parts = tuple(QuestionPart(question_id=f"Q{i}", question=f"Ý {i}?") for i in (1, 2))
    draft = compile_draft(
        AnswerLedPayload.model_validate({"sections": sections}), (evidence(),), FakeSources(), parts
    )
    result = compile_outcome(
        draft, parts, request_id="mix", route=Route.HYBRID_RAG, trace=WorkflowTrace()
    )
    assert result.type == expected
    text = getattr(result, "answer", getattr(result, "question", getattr(result, "reason", "")))
    assert "Ý 1?" in text and "Ý 2?" in text
    if result.type == "CLARIFICATION":
        assert "[E1]" not in text and "citations" not in result.model_dump()


def test_known_context_slot_is_not_replaced_by_custom_missing_fact():
    from edu_law_rag.workflow.answer_led_execution import compile_outcome
    from edu_law_rag.workflow.contracts import Route, WorkflowTrace

    payload = AnswerLedPayload.model_validate(
        {
            "sections": [
                section(
                    "NEEDS_FACTS",
                    claims=[],
                    missingFacts=[
                        fact() | {"name": "PROGRAM", "question": "Bạn học chương trình nào?"},
                        fact(),
                    ],
                )
            ]
        }
    )
    parts = (QuestionPart(question_id="Q1", question="Đủ điều kiện không?"),)
    draft = compile_draft(payload, (evidence(),), FakeSources(), parts)
    response = compile_outcome(
        draft, parts, request_id="slots", route=Route.HYBRID_RAG, trace=WorkflowTrace()
    )
    assert response.type == "CLARIFICATION"
    assert response.missing_slots == ("PROGRAM",)
    assert [f.name for f in response.missing_facts] == ["GPA"]
