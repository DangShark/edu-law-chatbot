from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, Protocol, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from edu_law_rag.providers.chat import ChatMessage
from edu_law_rag.providers.remote import QWEN_MODEL, QWEN_REVISION


class TemplateOptions(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    enable_thinking: bool = False


class JsonFormat(BaseModel):
    model_config = ConfigDict(extra="forbid")
    type: Literal["json_object"] = "json_object"


class CompletionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    model: str
    model_revision: str
    messages: list[ChatMessage] = Field(min_length=1, max_length=64)
    temperature: Literal[0] = 0
    max_tokens: int = Field(ge=128, le=32768)
    stream: Literal[False] = False
    response_format: JsonFormat = Field(default_factory=JsonFormat)
    chat_template_kwargs: TemplateOptions = Field(default_factory=TemplateOptions)

    @model_validator(mode="after")
    def validate_model(self) -> Self:
        if self.model != QWEN_MODEL or self.model_revision != QWEN_REVISION:
            raise ValueError("Model/revision mismatch")
        return self


class HostFailure(RuntimeError):
    def __init__(self, code: str, status: int) -> None:
        super().__init__(code)
        self.code = code
        self.status = status


@dataclass(frozen=True)
class GenerationOutput:
    content: str
    prompt_tokens: int
    completion_tokens: int
    finish_reason: str = "stop"


class InferenceBackend(Protocol):
    def complete(self, request: CompletionRequest) -> GenerationOutput: ...
    def capabilities(self) -> dict[str, object]: ...


def check_context_budget(prompt_tokens: int, output_tokens: int, context_tokens: int) -> None:
    if prompt_tokens + output_tokens > context_tokens:
        raise HostFailure("CONTEXT_LIMIT", 422)
