"""Bounded Qwen inference transport; never routes to a commercial provider."""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from time import perf_counter
from typing import Self
from urllib.parse import urlsplit
from uuid import uuid4

import httpx
from pydantic import BaseModel, ConfigDict, Field, SecretStr, ValidationError, model_validator

from edu_law_rag.providers.chat import (
    ChatMessage,
    ProviderContextLimitError,
    ProviderRateLimitError,
    ProviderRequestError,
    ProviderResponseCode,
    ProviderResponseError,
    ProviderSettingsError,
    ProviderTimeoutError,
)
from edu_law_rag.providers.modal_redirect import modal_result_url
from edu_law_rag.providers.output_schema import current_output_schema
from edu_law_rag.providers.telemetry import record_provider_call

QWEN_MODEL = "Qwen/Qwen3.5-4B"
QWEN_REVISION = "851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a"
QWEN_NATIVE_CONTEXT_TOKENS = 262144
MAX_RESPONSE_BYTES = 2_000_000

_HOST_ERROR_CODES = frozenset(
    {
        "CONTEXT_LIMIT",
        "INVALID_FINAL_JSON",
        "INVALID_ENGINE_RESPONSE",
        "INVALID_TOKEN_COUNT",
        "RESPONSE_TOO_LARGE",
        "DEADLINE_EXCEEDED",
        "ENGINE_UNAVAILABLE",
        "ENGINE_STARTUP_FAILED",
        "CLIENT_DISCONNECTED",
        "INVALID_REQUEST",
        "REQUEST_TOO_LARGE",
        "UNAUTHORIZED",
        "BUSY",
        "INVALID_REQUEST_ID",
        "REQUEST_ID_CONFLICT",
    }
)


class RemoteHostRequestError(ProviderRequestError):
    """Only an allowlisted gateway code, never arbitrary response text."""

    def __init__(self, status_code: int, host_code: str | None) -> None:
        super().__init__(
            f"Remote inference failed with HTTP {status_code}", status_code=status_code
        )
        self.host_code = host_code


def _host_error_code(response: httpx.Response) -> str | None:
    """Read only a bounded error envelope; never expose arbitrary host text."""
    body = bytearray()
    for chunk in response.iter_bytes(chunk_size=4096):
        body.extend(chunk)
        if len(body) > 4096:
            return None
    try:
        payload = json.loads(body)
    except ValueError:
        return None
    error = payload.get("error") if isinstance(payload, dict) else None
    code = error.get("code") if isinstance(error, dict) else None
    return code if isinstance(code, str) and code in _HOST_ERROR_CODES else None


def _is_context_limit(response: httpx.Response) -> bool:
    return _host_error_code(response) == "CONTEXT_LIMIT"


class RemoteChatSettings(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    base_url: str
    token: SecretStr
    model: str = QWEN_MODEL
    max_tokens: int = Field(default=1024, ge=128, le=32768)
    timeout_seconds: float = Field(default=240, gt=0, le=600)
    enable_thinking: bool = False
    allow_loopback: bool = False

    @model_validator(mode="after")
    def validate_endpoint(self) -> Self:
        try:
            parsed = urlsplit(self.base_url)
            port = parsed.port
        except ValueError as exc:
            raise ValueError("Invalid remote endpoint") from exc
        loopback = parsed.hostname in ("127.0.0.1", "localhost", "::1")
        if (
            not parsed.hostname
            or parsed.username
            or parsed.password
            or parsed.query
            or parsed.fragment
            or parsed.path.rstrip("/") != "/v1"
            or parsed.scheme not in ("http", "https")
            or (parsed.scheme == "http" and not (loopback and self.allow_loopback))
            or parsed.hostname in ("api.deepseek.com", "mkp-api.fptcloud.com")
            or (port is not None and port == 0)
            or any(char.isspace() for char in self.base_url)
            or not self.token.get_secret_value().strip()
            or self.model != QWEN_MODEL
        ):
            raise ValueError("Invalid remote inference configuration")
        return self

    @property
    def endpoint(self) -> str:
        return self.base_url.rstrip("/") + "/chat/completions"

    @classmethod
    def from_mapping(
        cls,
        values: Mapping[str, str],
        *,
        max_tokens: int = 1024,
        enable_thinking: bool = False,
        timeout_seconds: float = 240,
    ) -> Self:
        for field in ("REMOTE_LLM_BASE_URL", "REMOTE_LLM_TOKEN"):
            if not values.get(field, "").strip():
                raise ProviderSettingsError(f"{field} is required before network access")
        try:
            return cls(
                base_url=values["REMOTE_LLM_BASE_URL"].strip(),
                token=SecretStr(values["REMOTE_LLM_TOKEN"].strip()),
                model=values.get("REMOTE_LLM_MODEL", QWEN_MODEL).strip(),
                max_tokens=max_tokens,
                enable_thinking=enable_thinking,
                timeout_seconds=timeout_seconds,
                allow_loopback=values.get("REMOTE_LLM_ALLOW_LOOPBACK") == "1",
            )
        except ValidationError:
            # Do not chain validation details that can contain credentials/URL input.
            raise ProviderSettingsError("Remote LLM configuration is invalid") from None


class RemoteChatClient:
    def __init__(self, settings: RemoteChatSettings, client: httpx.Client | None = None) -> None:
        self.settings = settings
        self.client = client or httpx.Client(
            timeout=httpx.Timeout(settings.timeout_seconds, connect=10),
            follow_redirects=False,
            trust_env=False,
        )

    @property
    def model(self) -> str:
        return self.settings.model

    def probe(self) -> bool:
        """Authenticated bounded readiness check; not an inference/quality measurement."""
        try:
            with self.client.stream(
                "GET",
                self.settings.base_url.rstrip("/").removesuffix("/v1") + "/health",
                headers={"Authorization": f"Bearer {self.settings.token.get_secret_value()}"},
                timeout=5,
                follow_redirects=False,
            ) as response:
                if response.status_code != 200:
                    raise ProviderRequestError(
                        "Remote readiness failed", status_code=response.status_code
                    )
                body = bytearray()
                for chunk in response.iter_bytes():
                    body.extend(chunk)
                    if len(body) > 65536:
                        raise ProviderResponseError("Remote readiness response too large")
                payload = json.loads(body)
                if not isinstance(payload, dict):
                    raise ValueError("Invalid readiness")
                return (
                    payload.get("status") == "READY"
                    and payload.get("model") == QWEN_MODEL
                    and payload.get("revision") == QWEN_REVISION
                )
        except httpx.TimeoutException:
            raise ProviderTimeoutError("Remote readiness timed out") from None
        except httpx.HTTPError:
            raise ProviderRequestError("Remote readiness transport failure") from None
        except ValueError:
            raise ProviderResponseError("Remote readiness envelope is invalid") from None

    def complete_json(self, messages: Sequence[ChatMessage]) -> str:
        if not messages:
            raise ValueError("Remote completion requires messages")
        payload = {
            "model": self.model,
            "model_revision": QWEN_REVISION,
            "messages": [item.model_dump() for item in messages],
            "temperature": 0,
            "max_tokens": self.settings.max_tokens,
            "chat_template_kwargs": {"enable_thinking": self.settings.enable_thinking},
            "response_format": {"type": "json_object"},
            "stream": False,
        }
        schema = current_output_schema()
        if schema is not None:
            payload["response_format"] = {
                "type": "json_schema",
                "json_schema": {"name": "workflow_output", "schema": schema, "strict": True},
            }
        if len(json.dumps(payload, ensure_ascii=False).encode("utf-8")) > MAX_RESPONSE_BYTES:
            raise ProviderRequestError("Remote request exceeds transport limit", status_code=413)
        started = perf_counter()
        usage: dict[str, object] = {}
        try:
            try:
                body = self._completion_body(payload, started)
            except httpx.TimeoutException:
                raise ProviderTimeoutError("Remote inference timed out") from None
            except httpx.HTTPError:
                raise ProviderRequestError("Remote inference transport failure") from None
            try:
                envelope = json.loads(body)
                if not isinstance(envelope, dict) or envelope.get("model") != self.model:
                    raise ValueError("Model mismatch")
                choice = envelope["choices"][0]
                content = choice["message"]["content"]
                finish = choice.get("finish_reason")
                if isinstance(envelope.get("usage"), dict):
                    usage = envelope["usage"]
            except (ValueError, KeyError, IndexError, TypeError, AttributeError):
                raise ProviderResponseError("Remote response envelope is invalid") from None
            if finish != "stop":
                raise ProviderResponseError(
                    "Remote output is incomplete",
                    code=(
                        ProviderResponseCode.TRUNCATED
                        if finish == "length"
                        else ProviderResponseCode.INCOMPLETE
                    ),
                )
            if not isinstance(content, str) or not content.strip():
                raise ProviderResponseError(
                    "Remote output is empty", code=ProviderResponseCode.EMPTY_CONTENT
                )
            try:
                parsed = json.loads(content)
                if not isinstance(parsed, dict):
                    raise ValueError("Not an object")
            except ValueError:
                raise ProviderResponseError(
                    "Remote final content is not a JSON object",
                    code=ProviderResponseCode.INVALID_JSON,
                ) from None
            return content
        finally:
            counters = [
                usage.get(key) for key in ("prompt_tokens", "completion_tokens", "total_tokens")
            ]
            clean = [value if type(value) is int and value >= 0 else None for value in counters]
            record_provider_call(
                model=self.model,
                elapsed_ms=(perf_counter() - started) * 1000,
                prompt_tokens=clean[0],
                completion_tokens=clean[1],
                total_tokens=clean[2],
            )

    def _completion_body(self, payload: dict[str, object], started: float) -> bytearray:
        headers = {
            "Authorization": f"Bearer {self.settings.token.get_secret_value()}",
            "X-Request-ID": uuid4().hex,
        }
        url = self.settings.endpoint
        for lookup in range(5):
            remaining = self.settings.timeout_seconds - (perf_counter() - started)
            if remaining <= 0:
                raise ProviderTimeoutError("Remote inference timed out")
            with self.client.stream(
                "POST" if lookup == 0 else "GET",
                url,
                json=payload if lookup == 0 else None,
                headers=headers,
                follow_redirects=False,
                timeout=httpx.Timeout(remaining, connect=min(10, remaining)),
            ) as response:
                if response.status_code == 303:
                    url = self._modal_result_url(response.headers.get("Location", ""))
                    continue
                if response.status_code == 429:
                    raise ProviderRateLimitError("Remote inference busy", status_code=429)
                if response.status_code != 200:
                    host_code = _host_error_code(response)
                    if response.status_code == 422 and host_code == "CONTEXT_LIMIT":
                        raise ProviderContextLimitError(
                            "Remote prompt plus output reserve exceeds host context",
                            status_code=422,
                        )
                    if host_code is not None:
                        raise RemoteHostRequestError(response.status_code, host_code)
                    raise ProviderRequestError(
                        f"Remote inference failed with HTTP {response.status_code}",
                        status_code=response.status_code,
                    )
                body = bytearray()
                for chunk in response.iter_bytes():
                    body.extend(chunk)
                    if len(body) > MAX_RESPONSE_BYTES:
                        raise ProviderResponseError("Remote response exceeds transport limit")
                    if perf_counter() - started >= self.settings.timeout_seconds:
                        raise ProviderTimeoutError("Remote inference timed out")
                return body
        raise ProviderRequestError("Remote result lookup limit exceeded", status_code=303)

    def _modal_result_url(self, location: str) -> str:
        """Modal 303 retrieves an existing result; only the original origin/path is trusted."""
        try:
            return modal_result_url(self.settings.endpoint, location)
        except ValueError:
            raise ProviderRequestError("Remote result redirect rejected", status_code=303) from None

    def close(self) -> None:
        self.client.close()

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()
