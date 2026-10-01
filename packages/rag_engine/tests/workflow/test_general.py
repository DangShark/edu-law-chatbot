import asyncio

from edu_law_rag.workflow.general import GeneralAgent


def test_outside_domain_is_declined_without_a_model_provider() -> None:
    response = asyncio.run(GeneralAgent().answer("Thời tiết hôm nay thế nào?", "req-1"))

    assert response.type == "GENERAL_ANSWER"
    assert response.answer_mode == "GENERAL_KNOWLEDGE"
    assert response.citations == ()
    assert "ngoài phạm vi hỗ trợ" in response.answer.lower()
    assert "chỉ hỗ trợ tra cứu" in response.answer.lower()
    assert "thời tiết" not in response.answer.lower()
    assert "không sử dụng" in response.notice.lower()
