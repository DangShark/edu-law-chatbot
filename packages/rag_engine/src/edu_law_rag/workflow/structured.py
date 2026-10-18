"""Repair a role's malformed JSON without treating it as a semantic verdict."""

import json
from collections.abc import Callable
from typing import Any, TypeVar

from pydantic import ValidationError

from edu_law_rag.providers.chat import ChatMessage, ProviderResponseCode, ProviderResponseError
from edu_law_rag.providers.diagnostics import (
    OutputConstraintError,
    observe_output,
    validation_constraints,
)
from edu_law_rag.providers.output_schema import output_schema
from edu_law_rag.providers.workflow import AsyncJsonChatProvider
from edu_law_rag.retrieval.contracts import ContractModel

Payload = TypeVar("Payload", bound=ContractModel)


async def complete_structured(
    provider: AsyncJsonChatProvider,
    messages: tuple[ChatMessage, ...],
    model: type[Payload],
    *,
    valid_shape: Callable[[Payload], bool],
    shape_instruction: str,
    schema: dict[str, Any] | None = None,
    correction_preamble: str | None = None,
) -> Payload:
    original = messages
    effective_schema = schema or model.model_json_schema(by_alias=True)
    for attempt in range(2):
        constraints: tuple[dict[str, object], ...] = ()
        try:
            with (
                observe_output(messages, effective_schema) as observation,
                output_schema(effective_schema),
            ):
                content = await provider.complete_json(messages)
                observation.content = content
                result = model.model_validate_json(content)
                if valid_shape(result):
                    return result
                raise OutputConstraintError("DOMAIN_SHAPE")
        except ProviderResponseError as exc:
            if exc.code not in {
                ProviderResponseCode.INVALID_JSON, ProviderResponseCode.EMPTY_CONTENT,
                ProviderResponseCode.TRUNCATED, ProviderResponseCode.INCOMPLETE,
            }:
                raise
        except ValidationError as exc:
            constraints = validation_constraints(exc, effective_schema)
        except OutputConstraintError as exc:
            constraints = ({"fieldPath": exc.field_path, "errorType": exc.reason},)
        if attempt == 0:
            # Keep the question/draft/evidence unchanged. Never ask generation to
            # fix an answer because the verifier itself broke its output contract.
            preamble = correction_preamble or (
                "\nPhản hồi kiểm tra trước sai cấu trúc JSON, chưa phải kết luận nội dung. "
                "Đánh giá lại đúng đầu vào, giữ đủ mọi phần tử kể cả supported=false. "
            )
            correction = (
                preamble + shape_instruction
                + "\nRàng buộc đã vi phạm (chỉ field/type/số, không có nội dung phản hồi): "
                + json.dumps(constraints, ensure_ascii=False)
                + "\nSửa các field này, không cắt chuỗi bằng chương trình, không đổi verdict "
                "để làm hợp lệ output."
                + "\nJSON schema: " + json.dumps(effective_schema, ensure_ascii=False)
            )
            messages = (
                ChatMessage(role="system", content=original[0].content + correction),
                *original[1:],
            )
    raise ProviderResponseError(
        "Verification provider returned invalid structured output after correction",
        code=ProviderResponseCode.INVALID_JSON,
    )
