from __future__ import annotations

import asyncio
import json
from collections import deque
from collections.abc import Sequence
from time import perf_counter
from typing import Protocol

from edu_law_rag.providers.chat import (
    ChatMessage,
    JsonChatProvider,
    ProviderResponseCode,
    ProviderResponseError,
)
from edu_law_rag.providers.telemetry import record_provider_call


class AsyncJsonChatProvider(Protocol):
    @property
    def model(self) -> str: ...

    async def complete_json(self, messages: Sequence[ChatMessage]) -> str: ...


class AsyncChatAdapter:
    """Run the existing bounded synchronous client outside the event loop."""

    def __init__(self, provider: JsonChatProvider) -> None:
        self._provider = provider

    @property
    def model(self) -> str:
        return self._provider.model

    async def complete_json(self, messages: Sequence[ChatMessage]) -> str:
        content = await asyncio.to_thread(self._provider.complete_json, tuple(messages))
        try:
            parsed = json.loads(content)
        except (TypeError, ValueError) as exc:
            raise ProviderResponseError(
                "Workflow provider returned invalid JSON",
                code=ProviderResponseCode.INVALID_JSON,
            ) from exc
        if not isinstance(parsed, dict):
            raise ProviderResponseError(
                "Workflow provider returned a non-object JSON value",
                code=ProviderResponseCode.INVALID_JSON,
            )
        return content


class FakeJsonChatProvider:
    """Scripted in-memory provider for deterministic workflow tests."""

    def __init__(self, *, model: str, responses: Sequence[str | Exception]) -> None:
        self._model = model
        self._responses = deque(responses)
        self._calls: list[tuple[ChatMessage, ...]] = []

    @property
    def model(self) -> str:
        return self._model

    @property
    def calls(self) -> tuple[tuple[ChatMessage, ...], ...]:
        return tuple(self._calls)

    async def complete_json(self, messages: Sequence[ChatMessage]) -> str:
        started = perf_counter()
        self._calls.append(tuple(messages))
        try:
            if not self._responses:
                raise ProviderResponseError("Fake provider has no scripted response")
            response = self._responses.popleft()
            if isinstance(response, Exception):
                raise response
            return response
        finally:
            record_provider_call(model=self._model, elapsed_ms=(perf_counter() - started) * 1000)


async def smoke_workflow_provider(provider: AsyncJsonChatProvider) -> bool:
    """Check a single bounded structured response without exposing its content."""
    content = await provider.complete_json(
        (
            ChatMessage(
                role="system",
                content="Chỉ trả về JSON có đúng một trường boolean tên là ok.",
            ),
            ChatMessage(role="user", content='Trả về {"ok": true}.'),
        )
    )
    try:
        payload = json.loads(content)
    except (TypeError, ValueError) as exc:
        raise ProviderResponseError(
            "Workflow provider returned invalid JSON",
            code=ProviderResponseCode.INVALID_JSON,
        ) from exc
    return isinstance(payload, dict) and payload == {"ok": True}


__all__ = [
    "AsyncChatAdapter",
    "AsyncJsonChatProvider",
    "FakeJsonChatProvider",
    "smoke_workflow_provider",
]
