"""F70 (user 10/12/2026): a clarification output that marks as missing a slot the context
already holds (or that the model filled itself) drops that slot instead of failing the
question. Demo QA: "asdfghjkl" came back with subject="asdfghjkl" and SUBJECT missing, and the
whole request answered PROVIDER_OUTPUT_ERROR every time."""

from __future__ import annotations

import asyncio
import json

import pytest
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.workflow.clarification import ClarificationAgent, ClarificationProfile
from edu_law_rag.workflow.contracts import ContextSlot, QuestionContext


def _decide(output: dict[str, object], question: str,
            profile: ClarificationProfile) -> object:
    provider = FakeJsonChatProvider(model="fake", responses=(json.dumps(output),))
    agent = ClarificationAgent(provider, profile=profile)
    return asyncio.run(agent.evaluate(question, QuestionContext()))


@pytest.mark.parametrize("profile", list(ClarificationProfile))
def test_a_slot_the_model_filled_is_not_missing(profile: ClarificationProfile) -> None:
    decision = _decide({"required": True, "missingSlots": ["SUBJECT"],
                        "question": "Bạn hỏi về môn học nào?",
                        "normalizedContext": {"subject": "asdfghjkl"}}, "asdfghjkl", profile)
    assert decision.required is False  # type: ignore[attr-defined]
    assert decision.missing_slots == ()  # type: ignore[attr-defined]
    assert decision.question is None  # type: ignore[attr-defined]


def test_only_the_contradicting_slots_are_dropped() -> None:
    decision = _decide({"required": True, "missingSlots": ["SUBJECT", "ADMISSION_YEAR"],
                        "question": "Bạn nhập học năm nào?",
                        "normalizedContext": {"subject": "asdfghjkl"}}, "asdfghjkl",
                       ClarificationProfile.APPLICABILITY_V1)
    assert decision.required is True  # type: ignore[attr-defined]
    assert decision.missing_slots == (ContextSlot.ADMISSION_YEAR,)  # type: ignore[attr-defined]
    assert decision.question == "Bạn nhập học năm nào?"  # type: ignore[attr-defined]
