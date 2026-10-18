"""Prompt contract only: fake verdicts do not measure model clarification accuracy."""

import asyncio
import json

import pytest
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.workflow.clarification import ClarificationAgent
from edu_law_rag.workflow.contracts import QuestionContext
from test_evidence_clarification import _evidence, _payload, _pending


@pytest.mark.parametrize("post_retrieval", [True, False])
def test_both_clarification_prompts_distinguish_personal_outcome_from_rule_listing(post_retrieval):
    provider = FakeJsonChatProvider(model="fake", responses=(
        json.dumps(_payload(required=True, conditional=False)) if post_retrieval else
        _pending().model_dump_json(by_alias=True),
    ))
    agent = ClarificationAgent(provider)
    question = "Hãy xác định lộ trình tuyển sinh phù hợp riêng với tôi."
    context = QuestionContext()
    if post_retrieval:
        decision = asyncio.run(agent.resolve(question, context, _evidence(), _pending()))
    else:
        decision = asyncio.run(agent.evaluate(question, context))
    assert decision.required
    system = provider.calls[0][0].content
    assert "PHÂN BIỆT ĐÍCH TRẢ LỜI VÀ THÔNG TIN THIẾU" in system
    assert "không tự giải quyết yêu cầu kết luận cá nhân" in system
    assert "dữ kiện đã cho đủ quyết định kết luận" in system
    assert "người dùng muốn biết các khả năng" in system
    assert "không đủ căn cứ pháp lý" in system
