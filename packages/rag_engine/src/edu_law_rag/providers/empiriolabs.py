"""EmpirioLabs query-time JSON transport, distinct from the private Modal host."""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from time import perf_counter
from typing import Literal, Self
from uuid import uuid4

import httpx
from pydantic import BaseModel, ConfigDict, Field, SecretStr, ValidationError, model_validator

from edu_law_rag.providers.chat import (
    ChatMessage,
    ProviderRateLimitError,
    ProviderRequestError,
    ProviderResponseCode,
    ProviderResponseError,
    ProviderSettingsError,
    ProviderTimeoutError,
)
from edu_law_rag.providers.output_schema import current_output_schema
from edu_law_rag.providers.telemetry import record_provider_call

EMPIRIOLABS_BASE_URL = "https://api.empiriolabs.ai/v1"
EMPIRIOLABS_MODEL: Literal["qwen3-5-4b"] = "qwen3-5-4b"
_MODEL_IDS = frozenset({EMPIRIOLABS_MODEL, "qwen3.5-4b"})
_MAX_BODY_BYTES = 2_000_000


class EmpirioLabsChatSettings(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False)

    base_url: str = EMPIRIOLABS_BASE_URL
    # Consistent secret field with remote settings; manifest writers exclude token.
    token: SecretStr
    model: Literal["qwen3-5-4b"] = EMPIRIOLABS_MODEL
    max_tokens: int = Field(default=1024, ge=128, le=32768)
    timeout_seconds: float = Field(default=240, gt=0, le=600)
    enable_thinking: bool = Field(default=False, strict=True)
    thinking_budget: int | None = Field(default=None, strict=True, ge=1024, le=1024)

    @model_validator(mode="after")
    def validate_endpoint(self) -> Self:
        if self.base_url.rstrip("/") != EMPIRIOLABS_BASE_URL:
            raise ValueError("EmpirioLabs endpoint is not allowlisted")
        key = self.token.get_secret_value()
        if not key.strip() or any(ord(char) < 33 or ord(char) > 126 for char in key):
            raise ValueError("EmpirioLabs API key is empty")
        if self.enable_thinking != (self.thinking_budget is not None):
            raise ValueError("Thinking requires an explicit approved budget")
        if self.thinking_budget is not None and self.max_tokens <= self.thinking_budget:
            raise ValueError("Output budget must leave room for final JSON")
        return self

    @property
    def endpoint(self) -> str:
        return self.base_url.rstrip("/") + "/chat/completions"

    @classmethod
    def from_mapping(
        cls, values: Mapping[str, str], *, max_tokens: int = 1024, timeout_seconds: float = 240,
        enable_thinking: bool = False, thinking_budget: int | None = None,
    ) -> Self:
        if not values.get("EMPIRIOLABS_API_KEY", "").strip():
            raise ProviderSettingsError("EMPIRIOLABS_API_KEY is required before network access")
        try:
            return cls.model_validate(
                {
                    "base_url": values.get("EMPIRIOLABS_BASE_URL", EMPIRIOLABS_BASE_URL).strip(),
                    "token": SecretStr(values["EMPIRIOLABS_API_KEY"].strip()),
                    "model": values.get("EMPIRIOLABS_MODEL", EMPIRIOLABS_MODEL).strip(),
                    "max_tokens": max_tokens,
                    "timeout_seconds": timeout_seconds,
                    "enable_thinking": enable_thinking,
                    "thinking_budget": thinking_budget,
                }
            )
        except ValidationError:
            raise ProviderSettingsError("EmpirioLabs configuration is invalid") from None


def _json_object(text: str | bytes | bytearray) -> dict[str, object]:
    """Reject ambiguous duplicates and non-JSON NaN/Infinity, not just syntax errors."""

    def pairs(items: list[tuple[str, object]]) -> dict[str, object]:
        result: dict[str, object] = {}
        for key, value in items:
            if key in result:
                raise ValueError("Duplicate JSON key")
            result[key] = value
        return result

    def invalid_constant(_: str) -> object:
        raise ValueError("Invalid JSON constant")

    value = json.loads(text, object_pairs_hook=pairs, parse_constant=invalid_constant)
    if not isinstance(value, dict):
        raise ValueError("Not a JSON object")
    return value


class EmpirioLabsChatClient:
    def __init__(
        self, settings: EmpirioLabsChatSettings, client: httpx.Client | None = None
    ) -> None:
        self.settings = settings
        self.client = client or httpx.Client(
            timeout=httpx.Timeout(settings.timeout_seconds, connect=10),
            follow_redirects=False,
            trust_env=False,
        )

    @property
    def model(self) -> str:
        return self.settings.model

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.settings.token.get_secret_value()}",
            "X-Request-ID": uuid4().hex,
        }

    def _body(
        self,
        method: str,
        url: str,
        *,
        payload: dict[str, object] | None,
        timeout: float,
        limit: int,
    ) -> bytearray:
        started = perf_counter()
        try:
            with self.client.stream(
                method,
                url,
                json=payload,
                headers=self._headers(),
                timeout=httpx.Timeout(timeout, connect=min(10, timeout)),
                follow_redirects=False,
            ) as response:
                if response.status_code == 429:
                    raise ProviderRateLimitError("EmpirioLabs rate limit", status_code=429)
                if response.status_code != 200:
                    # Never expose response bodies or transport messages containing secrets.
                    raise ProviderRequestError(
                        f"EmpirioLabs request failed with HTTP {response.status_code}",
                        status_code=response.status_code,
                    )
                body = bytearray()
                for chunk in response.iter_bytes(chunk_size=8192):
                    body.extend(chunk)
                    if len(body) > limit:
                        raise ProviderResponseError("EmpirioLabs response exceeds transport limit")
                    if perf_counter() - started >= timeout:
                        raise ProviderTimeoutError("EmpirioLabs request timed out")
                return body
        except httpx.TimeoutException:
            raise ProviderTimeoutError("EmpirioLabs request timed out") from None
        except httpx.HTTPError:
            raise ProviderRequestError("EmpirioLabs transport failure") from None

    def probe(self) -> bool:
        """Catalog/access check only; no inference or immutable revision guarantee."""
        body = self._body(
            "GET",
            self.settings.base_url.rstrip("/") + "/models/" + self.model,
            payload=None,
            timeout=5,
            limit=65536,
        )
        try:
            metadata = _json_object(body)
            return metadata.get("id") in _MODEL_IDS
        except (ValueError, TypeError):
            raise ProviderResponseError("EmpirioLabs model metadata is invalid") from None

    def complete_json(self, messages: Sequence[ChatMessage]) -> str:
        response_format: dict[str, object] = {"type": "json_object"}
        schema = current_output_schema()
        if schema is not None:
            response_format = {
                "type": "json_schema",
                "json_schema": {"name": "workflow_output", "schema": schema, "strict": True},
            }
        return self._complete(messages, response_format)

    def complete_text(self, messages: Sequence[ChatMessage]) -> str:
        """Free-text final content (no response_format), for external baselines only.

        Workflow roles keep using ``complete_json``; the same transport, envelope,
        truncation and telemetry checks apply, only the JSON-object check is skipped.
        """
        return self._complete(messages, None)

    def _complete(
        self, messages: Sequence[ChatMessage], response_format: dict[str, object] | None
    ) -> str:
        if not messages:
            raise ValueError("EmpirioLabs completion requires messages")
        payload: dict[str, object] = {
            "model": self.model,
            "messages": [message.model_dump() for message in messages],
            "temperature": 0,
            "enable_thinking": self.settings.enable_thinking,
            "web_search_linkup": False,
            "max_tokens": self.settings.max_tokens,
            "stream": False,
        }
        if response_format is not None:
            payload["response_format"] = response_format
        if self.settings.thinking_budget is not None:
            payload["thinking_budget"] = self.settings.thinking_budget
        if len(json.dumps(payload, ensure_ascii=False).encode("utf-8")) > _MAX_BODY_BYTES:
            raise ProviderRequestError(
                "EmpirioLabs request exceeds transport limit", status_code=413
            )
        started = perf_counter()
        usage: dict[str, object] = {}
        finish: object = None
        try:
            body = self._body(
                "POST",
                self.settings.endpoint,
                payload=payload,
                timeout=self.settings.timeout_seconds,
                limit=_MAX_BODY_BYTES,
            )
            try:
                envelope = _json_object(body)
                if envelope.get("model") not in _MODEL_IDS:
                    raise ValueError("Unexpected model")
                choices = envelope["choices"]
                if not isinstance(choices, list) or len(choices) != 1:
                    raise ValueError("Expected one choice")
                choice = choices[0]
                content = choice["message"]["content"]
                finish = choice.get("finish_reason")
                counters = envelope.get("usage")
                if isinstance(counters, dict):
                    usage = counters
            except (ValueError, KeyError, TypeError, AttributeError):
                raise ProviderResponseError("EmpirioLabs response envelope is invalid") from None
            if finish != "stop":
                raise ProviderResponseError(
                    "EmpirioLabs output is incomplete",
                    code=(
                        ProviderResponseCode.TRUNCATED
                        if finish == "length"
                        else ProviderResponseCode.INCOMPLETE
                    ),
                )
            if not isinstance(content, str) or not content.strip():
                raise ProviderResponseError(
                    "EmpirioLabs output is empty", code=ProviderResponseCode.EMPTY_CONTENT
                )
            if response_format is None:
                return content
            try:
                _json_object(content)
            except ValueError:
                raise ProviderResponseError(
                    "EmpirioLabs final content is not a JSON object",
                    code=ProviderResponseCode.INVALID_JSON,
                ) from None
            # Role-specific Pydantic validation still runs in workflow; never repair here.
            return content
        finally:

            def count(value: object) -> int | None:
                return value if type(value) is int and value >= 0 else None

            details = usage.get("completion_tokens_details")
            reasoning = details.get("reasoning_tokens") if isinstance(details, dict) else None
            record_provider_call(
                model=self.model,
                elapsed_ms=(perf_counter() - started) * 1000,
                prompt_tokens=count(usage.get("prompt_tokens")),
                completion_tokens=count(usage.get("completion_tokens")),
                reasoning_tokens=count(reasoning),
                total_tokens=count(usage.get("total_tokens")),
                finish_reason=finish,
            )

    def close(self) -> None:
        self.client.close()

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()
