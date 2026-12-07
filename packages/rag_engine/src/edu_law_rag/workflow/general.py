from __future__ import annotations

from edu_law_rag.workflow.contracts import (
    GeneralAnswerResponse,
    VerificationStatus,
    WorkflowTrace,
)

_OUTSIDE_DOMAIN_ANSWER = (
    "Xin lỗi, câu hỏi này nằm ngoài phạm vi hỗ trợ của chatbot.\n\n"
    "Tôi chỉ hỗ trợ tra cứu và giải thích các quy định đào tạo đại học trong ba "
    "Quy chế của ĐHQGHN ban hành năm 2010, 2014 và 2022, như tín chỉ, điểm học "
    "phần, cảnh báo học vụ, học lại, tốt nghiệp và các vấn đề học vụ liên quan."
)


class GeneralAgent:
    async def answer(
        self, _question: str, request_id: str, trace: WorkflowTrace | None = None,
        *, message: str | None = None,
    ) -> GeneralAnswerResponse:
        """The fixed refusal; F65 passes a ``message`` naming why (another institution, an
        admission year the regulations cannot govern)."""
        active_trace = trace or WorkflowTrace()
        return GeneralAnswerResponse(
            request_id=request_id,
            answer=message or _OUTSIDE_DOMAIN_ANSWER,
            trace=active_trace.model_copy(
                update={
                    "first_verification": VerificationStatus.NOT_REQUIRED,
                    "final_verification": VerificationStatus.NOT_REQUIRED,
                }
            ),
        )


__all__ = ["GeneralAgent"]
