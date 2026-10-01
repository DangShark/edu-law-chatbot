from __future__ import annotations

import asyncio
from collections.abc import Mapping, Sequence
from time import perf_counter
from typing import Literal

import httpx
from pydantic import BaseModel, Field, SecretStr, ValidationInfo, field_validator

from edu_law_rag.providers.chat import (
    ChatMessage,
    ProviderRequestError,
    ProviderResponseError,
    ProviderSettingsError,
    ProviderTimeoutError,
)
from edu_law_rag.providers.telemetry import record_provider_call
from edu_law_rag.providers.workflow import AsyncJsonChatProvider

SYSTEM_PROMPT = """You plan retrieval for Vietnamese university training regulations.
Return exactly one JSON object and no prose:
{"category":"SINGLE_HOP|MULTI_HOP|GLOBAL_AGGREGATION",
 "subqueries":["..."], "entities":["..."]}
Use MULTI_HOP when answering requires connecting two or more provisions, conditions,
exceptions, procedures, documents, or time stages. Use GLOBAL_AGGREGATION only for
whole-document summaries/counts. Split the question into 1-4 self-contained Vietnamese
retrieval subqueries. Extract 0-8 explicit legal concepts, actors, procedures, outcomes,
or named regulations. Do not answer the question and do not invent article numbers."""


def _usage_counter(value: object) -> int | None:
    if value is None:
        return None
    if type(value) is not int or value < 0:
        raise ValueError("Invalid provider usage counter")
    return value


class RetrievalPlan(BaseModel):
    category: Literal["SINGLE_HOP", "MULTI_HOP", "GLOBAL_AGGREGATION"]
    subqueries: list[str] = Field(min_length=1, max_length=4)
    entities: list[str] = Field(default_factory=list, max_length=8)

    @field_validator("subqueries", "entities", mode="before")
    @classmethod
    def normalize(cls, values: list[str], info: ValidationInfo) -> list[str]:
        if not isinstance(values, list) or any(not isinstance(item, str) for item in values):
            raise ValueError("Planner entries must be strings")
        limit = 4 if info.field_name == "subqueries" else 8
        return list(dict.fromkeys(" ".join(item.split()) for item in values if item.strip()))[
            :limit
        ]


def parse_plan(content: str) -> RetrievalPlan:
    value = content.strip()
    if value.startswith("```") and value.endswith("```"):
        value = "\n".join(value.splitlines()[1:-1])
    return RetrievalPlan.model_validate_json(value)


class QueryPlanner:
    def __init__(self, provider: AsyncJsonChatProvider) -> None:
        self.provider = provider

    async def plan(self, question: str) -> RetrievalPlan:
        messages = [
            ChatMessage(role="system", content=SYSTEM_PROMPT),
            ChatMessage(role="user", content=question),
        ]
        first = await self.provider.complete_json(messages)
        try:
            return parse_plan(first)
        except ValueError:
            repair = await self.provider.complete_json(
                [
                    *messages,
                    ChatMessage(role="assistant", content=first),
                    ChatMessage(
                        role="user",
                        content="Convert the previous output to the exact JSON schema only.",
                    ),
                ]
            )
            try:
                return parse_plan(repair)
            except ValueError as exc:
                raise ProviderResponseError("BookRAG planner returned invalid JSON/schema") from exc


class FPTPlannerProvider:
    """The measured FPT planner, with sanitized failures and no secret persistence."""

    def __init__(self, environment: Mapping[str, str], client: httpx.Client | None = None) -> None:
        value = (environment.get("FPT_API_KEY") or environment.get("FPT_LLM_API_KEY") or "").strip()
        if not value:
            raise ProviderSettingsError("FPT_API_KEY is required for the BookRAG planner")
        self._key = SecretStr(value)
        self._model = environment.get("FPT_MODEL", "DeepSeek-V4-Flash").strip()
        if self._model != "DeepSeek-V4-Flash":
            raise ProviderSettingsError(
                "FPT_MODEL must be DeepSeek-V4-Flash for this retrieval release"
            )
        self.client = client or httpx.Client(timeout=180.0)

    @property
    def model(self) -> str:
        return self._model

    def close(self) -> None:
        self.client.close()

    async def complete_json(self, messages: Sequence[ChatMessage]) -> str:
        return await asyncio.to_thread(self._complete, messages)

    def _complete(self, messages: Sequence[ChatMessage]) -> str:
        started = perf_counter()
        prompt_tokens = completion_tokens = total_tokens = None
        try:
            try:
                response = self.client.post(
                    "https://mkp-api.fptcloud.com/chat/completions",
                    headers={"Authorization": f"Bearer {self._key.get_secret_value()}"},
                    json={
                        "model": self.model,
                        "messages": [item.model_dump() for item in messages],
                        "temperature": 0,
                        "max_tokens": 900,
                        "reasoning_effort": "none",
                    },
                )
            except httpx.TimeoutException as exc:
                raise ProviderTimeoutError("BookRAG planner timed out") from exc
            except httpx.RequestError as exc:
                raise ProviderRequestError("BookRAG planner transport failure") from exc
            if response.status_code != 200:
                raise ProviderRequestError(
                    "BookRAG planner request failed", status_code=response.status_code
                )
            try:
                payload = response.json()
                usage = payload.get("usage", {})
                counters = tuple(
                    _usage_counter(usage.get(key))
                    for key in ("prompt_tokens", "completion_tokens", "total_tokens")
                )
                prompt_tokens, completion_tokens, total_tokens = counters
                choice = payload["choices"][0]
                content = choice["message"]["content"]
                if (
                    choice.get("finish_reason") != "stop"
                    or not isinstance(content, str)
                    or not content.strip()
                ):
                    raise ValueError("Incomplete planner response")
            except (ValueError, KeyError, IndexError, TypeError, AttributeError) as exc:
                raise ProviderResponseError("BookRAG planner returned an invalid envelope") from exc
            return content
        finally:
            record_provider_call(
                model=self.model,
                elapsed_ms=(perf_counter() - started) * 1000,
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                total_tokens=total_tokens,
            )
