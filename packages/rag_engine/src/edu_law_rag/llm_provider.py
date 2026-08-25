from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from enum import StrEnum
from typing import Literal, Protocol, Self

import httpx
from pydantic import BaseModel, ConfigDict, Field, HttpUrl, SecretStr, ValidationError


class ProviderSettingsError(ValueError):
    """Raised before network access when provider settings are unsafe or incomplete."""


class ProviderRequestError(RuntimeError):
    """Raised for a sanitized provider or transport failure."""

    def __init__(self, message: str, *, status_code: int | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code


class ProviderRateLimitError(ProviderRequestError):
    """Raised when the provider rejects a request because of quota or rate limits."""


class ProviderResponseCode(StrEnum):
    INVALID_ENVELOPE = "INVALID_ENVELOPE"
    EMPTY_CONTENT = "EMPTY_CONTENT"
    TRUNCATED = "TRUNCATED"


class ProviderResponseError(RuntimeError):
    """Raised when an external model response does not satisfy the envelope contract."""

    def __init__(
        self,
        message: str,
        *,
        code: ProviderResponseCode = ProviderResponseCode.INVALID_ENVELOPE,
    ) -> None:
        super().__init__(message)
        self.code = code


class ChatMessage(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    role: Literal["system", "user", "assistant"]
    content: str = Field(min_length=1, max_length=600_000)


class JsonChatProvider(Protocol):
    @property
    def model(self) -> str: ...

    def complete_json(self, messages: Sequence[ChatMessage]) -> str: ...


class FptChatSettings(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    api_key: SecretStr
    base_url: HttpUrl
    model: str = Field(min_length=1)
    timeout_seconds: float = Field(default=180.0, gt=0, le=600)
    temperature: float = Field(default=0.0, ge=0, le=2)
    max_tokens: int = Field(default=8192, ge=256, le=200_000)

    @classmethod
    def from_mapping(
        cls,
        values: Mapping[str, str],
        *,
        max_tokens: int = 8192,
        timeout_seconds: float = 180.0,
    ) -> FptChatSettings:
        api_key = values.get("FPT_LLM_API_KEY", "").strip()
        base_url = values.get("FPT_LLM_BASE_URL", "").strip()
        model = values.get("FPT_LLM_MODEL", "").strip()
        if not api_key:
            raise ProviderSettingsError("FPT_LLM_API_KEY is required before network access")
        if not base_url:
            raise ProviderSettingsError("FPT_LLM_BASE_URL is required before network access")
        if not model:
            raise ProviderSettingsError("FPT_LLM_MODEL is required before network access")
        try:
            settings = cls.model_validate(
                {
                    "api_key": SecretStr(api_key),
                    "base_url": base_url,
                    "model": model,
                    "max_tokens": max_tokens,
                    "timeout_seconds": timeout_seconds,
                }
            )
        except ValidationError as exc:
            raise ProviderSettingsError("FPT LLM settings are invalid") from exc
        settings._validate_fixed_provider()
        return settings

    def _validate_fixed_provider(self) -> None:
        if (
            self.base_url.scheme != "https"
            or self.base_url.host != "mkp-api.fptcloud.com"
            or (self.base_url.path or "").rstrip("/") != "/v1"
        ):
            raise ProviderSettingsError(
                "FPT_LLM_BASE_URL must be https://mkp-api.fptcloud.com/v1"
            )
        if self.model != "DeepSeek-V4-Flash":
            raise ProviderSettingsError(
                "FPT_LLM_MODEL must be DeepSeek-V4-Flash for graph extraction"
            )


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


class FptOpenAIChatClient:
    """Non-streaming JSON client for the FPT OpenAI-compatible endpoint."""

    def __init__(
        self, settings: FptChatSettings, client: httpx.Client | None = None
    ) -> None:
        settings._validate_fixed_provider()
        self._settings = settings
        self._client = client or httpx.Client(timeout=settings.timeout_seconds)

    @property
    def model(self) -> str:
        return self._settings.model

    def complete_json(self, messages: Sequence[ChatMessage]) -> str:
        if not messages:
            raise ValueError("chat completion requires at least one message")
        payload = {
            "model": self._settings.model,
            "messages": [message.model_dump(mode="json") for message in messages],
            "temperature": self._settings.temperature,
            "max_tokens": self._settings.max_tokens,
            "top_p": 1.0,
            "presence_penalty": 0.0,
            "frequency_penalty": 0.0,
            "stream": False,
        }
        endpoint = f"{str(self._settings.base_url).rstrip('/')}/chat/completions"
        try:
            response = self._client.post(
                endpoint,
                headers={
                    "Authorization": (
                        f"Bearer {self._settings.api_key.get_secret_value()}"
                    ),
                    "Content-Type": "application/json",
                },
                json=payload,
            )
        except httpx.HTTPError as exc:
            raise ProviderRequestError("FPT LLM request failed") from exc
        if response.status_code == 429:
            raise ProviderRateLimitError(
                "FPT LLM request failed with HTTP 429", status_code=429
            )
        if response.status_code != 200:
            provider_code = _safe_provider_error_code(response)
            suffix = f" (code={provider_code})" if provider_code else ""
            raise ProviderRequestError(
                f"FPT LLM request failed with HTTP {response.status_code}{suffix}",
                status_code=response.status_code,
            )
        try:
            choice = response.json()["choices"][0]
            content = choice["message"]["content"]
            finish_reason = choice.get("finish_reason")
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            raise ProviderResponseError(
                "FPT LLM returned an invalid response envelope",
                code=ProviderResponseCode.INVALID_ENVELOPE,
            ) from exc
        if finish_reason == "length":
            raise ProviderResponseError(
                "FPT LLM response was truncated",
                code=ProviderResponseCode.TRUNCATED,
            )
        if not isinstance(content, str) or not content.strip():
            raise ProviderResponseError(
                "FPT LLM returned empty content",
                code=ProviderResponseCode.EMPTY_CONTENT,
            )
        return content

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()


__all__ = [
    "ChatMessage",
    "FptChatSettings",
    "FptOpenAIChatClient",
    "JsonChatProvider",
    "ProviderRateLimitError",
    "ProviderRequestError",
    "ProviderResponseCode",
    "ProviderResponseError",
    "ProviderSettingsError",
]
