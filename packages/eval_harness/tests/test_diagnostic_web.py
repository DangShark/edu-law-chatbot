import asyncio

import pytest
from edu_law_eval.diagnostic_web import SingleSmokeSlot
from edu_law_rag.workflow.contracts import QuestionContext


def test_web_slot_cannot_generate_twice_or_accept_another_question():
    calls = []

    async def fake(*args, **kwargs):
        calls.append(kwargs)
        return {"postVerifier": {"response": {
            "type": "CLARIFICATION", "requestId": "one", "question": "Khóa nào?",
            "missingSlots": ["COHORT"],
        }}}

    slot = SingleSmokeSlot(None, "Question", run_case=fake)
    with pytest.raises(ValueError):
        asyncio.run(slot.answer("other", QuestionContext(), request_id="r"))
    assert not calls
    response = asyncio.run(slot.answer("Question", QuestionContext(), request_id="r"))
    assert response.type == "CLARIFICATION" and len(calls) == 1
    with pytest.raises(ValueError):
        asyncio.run(slot.answer("Question", QuestionContext(), request_id="r"))
    assert len(calls) == 1 and slot.record is not None
