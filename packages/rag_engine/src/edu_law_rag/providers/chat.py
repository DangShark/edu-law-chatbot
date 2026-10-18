from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from enum import StrEnum
from time import perf_counter
from typing import Literal, Protocol, Self

import httpx
from pydantic import BaseModel, ConfigDict, Field, HttpUrl, SecretStr, ValidationError

from edu_law_rag.providers.telemetry import record_provider_call

_MAX_CHAT_MESSAGE_CHARACTERS = 2_000_000


class ProviderSettingsError(ValueError):
    """Raised before network access when provider settings are unsafe or incomplete."""


class ProviderRequestError(RuntimeError):
    """Raised for a sanitized provider or transport failure."""

    def __init__(self, message: str, *, status_code: int | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code


class ProviderRateLimitError(ProviderRequestError):
    """Raised when the provider rejects a request because of quota or rate limits."""


class ProviderTimeoutError(ProviderRequestError):
    """Raised when the bounded provider request times out."""


class ProviderContextLimitError(ProviderRequestError):
    """Raised when the host rejects prompt plus output reserve, not transport."""


class ProviderResponseCode(StrEnum):
    INVALID_ENVELOPE = "INVALID_ENVELOPE"
    INVALID_JSON = "INVALID_JSON"
    EMPTY_CONTENT = "EMPTY_CONTENT"
    TRUNCATED = "TRUNCATED"
    INCOMPLETE = "INCOMPLETE"


class ProviderResponseError(RuntimeError):
    """Raised when an external model response does not satisfy the envelope contract."""

    def __init__(
        self,
        message: str,
        *,
        code: ProviderResponseCode = ProviderResponseCode.INVALID_ENVELOPE,
        response_content: str | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        # Selected assistant content only, never HTTP headers/API-error envelopes.
        # Remains untrusted data; deliberately excluded from the error message.
        self.response_content = response_content


class ChatMessage(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    role: Literal["system", "user", "assistant"]
    content: str = Field(min_length=1, max_length=_MAX_CHAT_MESSAGE_CHARACTERS)


class JsonChatProvider(Protocol):
    @property
    def model(self) -> str: ...

    def complete_json(self, messages: Sequence[ChatMessage]) -> str: ...


class DeepSeekChatSettings(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    api_key: SecretStr
    base_url: HttpUrl
    model: str = Field(min_length=1)
    timeout_seconds: float = Field(default=180.0, gt=0, le=600)
    temperature: float = Field(default=0.0, ge=0, le=2)
    max_tokens: int = Field(default=8192, ge=256, le=393_216)
    thinking: Literal["enabled", "disabled"] = "disabled"
    reasoning_effort: Literal["low", "high", "max"] | None = None

    @property
    def chat_completions_endpoint(self) -> str:
        return f"{str(self.base_url).rstrip('/')}/chat/completions"

    @classmethod
    def from_mapping(
        cls,
        values: Mapping[str, str],
        *,
        max_tokens: int = 8192,
        timeout_seconds: float = 180.0,
        thinking: Literal["enabled", "disabled"] = "disabled",
        reasoning_effort: Literal["low", "high", "max"] | None = None,
    ) -> Self:
        api_key = values.get("DEEPSEEK_API_KEY", "").strip()
        base_url = values.get("DEEPSEEK_API_BASE_URL", "").strip()
        model = values.get("DEEPSEEK_MODEL", "").strip()
        if not api_key:
            raise ProviderSettingsError("DEEPSEEK_API_KEY is required before network access")
        if not base_url:
            raise ProviderSettingsError("DEEPSEEK_API_BASE_URL is required before network access")
        if not model:
            raise ProviderSettingsError("DEEPSEEK_MODEL is required before network access")
        try:
            settings = cls.model_validate(
                {
                    "api_key": SecretStr(api_key),
                    "base_url": base_url,
                    "model": model,
                    "max_tokens": max_tokens,
                    "timeout_seconds": timeout_seconds,
                    "thinking": thinking,
                    "reasoning_effort": reasoning_effort,
                }
            )
        except ValidationError as exc:
            raise ProviderSettingsError("DeepSeek API settings are invalid") from exc
        settings._validate_fixed_provider()
        if settings.thinking == "disabled" and settings.reasoning_effort is not None:
            raise ProviderSettingsError(
                "reasoning_effort requires DeepSeek thinking mode to be enabled"
            )
        return settings

    def _validate_fixed_provider(self) -> None:
        _validate_deepseek_base_url(self.base_url)
        if self.model != "deepseek-flash":
            raise ProviderSettingsError(
                "DEEPSEEK_MODEL must be deepseek-flash for DeepSeek-V4.1-Flash"
            )


def _validate_deepseek_base_url(base_url: HttpUrl) -> None:
    if str(base_url).rstrip("/") != "https://api.deepseek.com":
        raise ProviderSettingsError("DEEPSEEK_API_BASE_URL must be https://api.deepseek.com")


def _safe_provider_error_code(response: httpx.Response) -> str | None:
    try:
        payload = response.json()
    except ValueError:
        return None
    if not isinstance(payload, dict):
        return None
    error = payload.get("error")
    code = error.get("code") if isinstance(error, dict) else payload.get("code")
    if isinstance(code, str) and re.fullmatch(r"[A-Za-z0-9._-]{1,80}", code):
        return code
    return None


def _usage_value(value: object) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) and value >= 0 else None


def _provider_usage(payload: object) -> tuple[int | None, int | None, int | None, int | None]:
    if not isinstance(payload, dict) or not isinstance(payload.get("usage"), dict):
        return None, None, None, None
    usage = payload["usage"]
    prompt = _usage_value(usage.get("prompt_tokens"))
    completion = _usage_value(usage.get("completion_tokens"))
    total = _usage_value(usage.get("total_tokens"))
    reasoning = _usage_value(usage.get("reasoning_tokens"))
    details = usage.get("completion_tokens_details")
    if reasoning is None and isinstance(details, dict):
        reasoning = _usage_value(details.get("reasoning_tokens"))
    return prompt, completion, reasoning, total


class DeepSeekOpenAIChatClient:
    """Non-streaming JSON client for the official DeepSeek API."""

    def __init__(
        self,
        settings: DeepSeekChatSettings,
        client: httpx.Client | None = None,
    ) -> None:
        settings._validate_fixed_provider()
        self._settings = settings
        self._client = client or httpx.Client(timeout=settings.timeout_seconds)

    @property
    def model(self) -> str:
        return self._settings.model

    @property
    def temperature(self) -> float:
        return self._settings.temperature

    @property
    def max_tokens(self) -> int:
        return self._settings.max_tokens

    @property
    def thinking(self) -> str:
        return self._settings.thinking

    def complete_json(self, messages: Sequence[ChatMessage]) -> str:
        if not messages:
            raise ValueError("chat completion requires at least one message")
        payload: dict[str, object] = {
            "model": self._settings.model,
            "messages": [message.model_dump(mode="json") for message in messages],
            "temperature": self._settings.temperature,
            "max_tokens": self._settings.max_tokens,
            "thinking": {"type": self._settings.thinking},
            "response_format": {"type": "json_object"},
            "stream": False,
        }
        if self._settings.reasoning_effort is not None:
            payload["reasoning_effort"] = self._settings.reasoning_effort
        endpoint = self._settings.chat_completions_endpoint
        started = perf_counter()
        usage: tuple[int | None, int | None, int | None, int | None] = (
            None,
            None,
            None,
            None,
        )
        try:
            try:
                response = self._client.post(
                    endpoint,
                    headers={
                        "Authorization": (f"Bearer {self._settings.api_key.get_secret_value()}"),
                        "Content-Type": "application/json",
                    },
                    json=payload,
                )
            except httpx.TimeoutException as exc:
                raise ProviderTimeoutError("DeepSeek API request timed out") from exc
            except httpx.HTTPError as exc:
                raise ProviderRequestError("DeepSeek API request failed") from exc
            if response.status_code == 429:
                raise ProviderRateLimitError(
                    "DeepSeek API request failed with HTTP 429", status_code=429
                )
            if response.status_code != 200:
                provider_code = _safe_provider_error_code(response)
                suffix = f" (code={provider_code})" if provider_code else ""
                raise ProviderRequestError(
                    f"DeepSeek API request failed with HTTP {response.status_code}{suffix}",
                    status_code=response.status_code,
                )
            try:
                envelope = response.json()
                choice = envelope["choices"][0]
                content = choice["message"]["content"]
                finish_reason = choice.get("finish_reason")
                usage = _provider_usage(envelope)
            except (KeyError, IndexError, TypeError, ValueError) as exc:
                raise ProviderResponseError(
                    "DeepSeek API returned an invalid response envelope",
                    code=ProviderResponseCode.INVALID_ENVELOPE,
                ) from exc
            if finish_reason == "length":
                raise ProviderResponseError(
                    "DeepSeek API response was truncated",
                    code=ProviderResponseCode.TRUNCATED,
                    response_content=content if isinstance(content, str) else None,
                )
            if finish_reason != "stop":
                raise ProviderResponseError(
                    "DeepSeek API response did not complete normally",
                    code=ProviderResponseCode.INCOMPLETE,
                    response_content=content if isinstance(content, str) else None,
                )
            if not isinstance(content, str) or not content.strip():
                raise ProviderResponseError(
                    "DeepSeek API returned empty content",
                    code=ProviderResponseCode.EMPTY_CONTENT,
                )
            return content
        finally:
            record_provider_call(
                model=self._settings.model,
                elapsed_ms=(perf_counter() - started) * 1000,
                prompt_tokens=usage[0],
                completion_tokens=usage[1],
                reasoning_tokens=usage[2],
                total_tokens=usage[3],
            )

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()


__all__ = [
    "ChatMessage",
    "DeepSeekChatSettings",
    "DeepSeekOpenAIChatClient",
    "JsonChatProvider",
    "ProviderContextLimitError",
    "ProviderRateLimitError",
    "ProviderRequestError",
    "ProviderResponseCode",
    "ProviderResponseError",
    "ProviderSettingsError",
    "ProviderTimeoutError",
]
