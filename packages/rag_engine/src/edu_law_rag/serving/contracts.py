"""Strict remote-v1 inputs and sanitized service failures."""

from typing import Annotated, Any, Literal, Protocol

from pydantic import BaseModel, ConfigDict, Field, StrictInt, model_validator

from .settings import MODEL, REVISION


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Message(StrictModel):
    role: Literal["system", "user", "assistant"]
    content: str = Field(min_length=1, max_length=2_000_000)


class TemplateSettings(StrictModel):
    # Deep thinking remains disabled until a separate live acceptance test.
    enable_thinking: Literal[False] = False


class JsonSchema(StrictModel):
    name: str = Field(pattern=r"^[A-Za-z0-9_-]{1,64}$")
    schema_definition: dict[str, Any] = Field(alias="schema")
    strict: Literal[True] = True


class ResponseFormat(StrictModel):
    type: Literal["json_object", "json_schema"] = "json_object"
    json_schema: JsonSchema | None = None

    @model_validator(mode="after")
    def validate_schema(self) -> "ResponseFormat":
        if (self.type == "json_schema") != (self.json_schema is not None):
            raise ValueError("json_schema format requires exactly one schema")
        return self


class CompletionRequest(StrictModel):
    model: Literal["Qwen/Qwen3.5-4B"] = MODEL
    model_revision: Literal["851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a"] = REVISION
    messages: list[Message] = Field(min_length=1, max_length=32)
    temperature: Literal[0] = 0
    max_tokens: Annotated[StrictInt, Field(ge=128, le=32768)]
    chat_template_kwargs: TemplateSettings = Field(default_factory=TemplateSettings)
    response_format: ResponseFormat = Field(default_factory=ResponseFormat)
    stream: Literal[False] = False


class HostFailure(Exception):
    def __init__(self, status: int, code: str) -> None:
        super().__init__(code)
        self.status = status
        self.code = code


class Backend(Protocol):
    async def is_ready(self) -> bool: ...

    async def token_count(self, request: CompletionRequest) -> int: ...

    async def complete(self, request: CompletionRequest, request_id: str) -> dict[str, Any]: ...
