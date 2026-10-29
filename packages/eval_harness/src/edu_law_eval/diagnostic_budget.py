"""Serial v5 attempt accounting, shared by workflow roles before transport."""

from __future__ import annotations

import hashlib
import json
import os
from collections.abc import Callable, Sequence
from dataclasses import replace
from pathlib import Path
from threading import Lock
from time import monotonic, sleep
from typing import Literal

import httpx
from edu_law_rag.providers.chat import (
    ChatMessage,
    ProviderRateLimitError,
    ProviderRequestError,
    ProviderResponseCode,
    ProviderResponseError,
)
from edu_law_rag.providers.diagnostics import provider_failure_code
from edu_law_rag.providers.empiriolabs import EmpirioLabsChatClient
from edu_law_rag.providers.output_schema import current_output_schema
from edu_law_rag.providers.query_factory import QueryProviders

Batch = Literal[
    "SMOKE", "DEVELOPMENT", "FIXED_EVIDENCE", "SHARED_CONTRACT", "PRESENTATION",
    "ANSWER_LED_SAFETY", "ANSWER_LED_CONTROLS",
]
# T164 (26/10): two live runs side by side hit EmpirioLabs 429 and three in a row stopped a run
# as a transport streak. A rate-limited call waits and is sent again (each attempt journaled and
# counted); 429 never feeds the transport streak.
RATE_LIMIT_WAITS = (30.0, 60.0, 120.0)
_sleep = sleep

CAPS = {"SMOKE": 320, "DEVELOPMENT": 6400, "FIXED_EVIDENCE": 72,
        "SHARED_CONTRACT": 128, "PRESENTATION": 80,
        "ANSWER_LED_SAFETY": 48, "ANSWER_LED_CONTROLS": 3072}


class DiagnosticStop(ProviderRequestError):
    """A locally enforced limit, never an upstream legal-evidence failure."""


def append_receipt(path: Path, value: object) -> None:
    with path.open("a", encoding="utf8") as stream:
        stream.write(json.dumps(value, ensure_ascii=False) + "\n")
        stream.flush()
        os.fsync(stream.fileno())


class DiagnosticBudget:
    def __init__(self, directory: Path, batch: Batch, *, clock: Callable[[], float] = monotonic,
                 prior_calls: int = 0, prior_elapsed_seconds: float = 0):
        if batch not in CAPS:
            raise ValueError("Unknown diagnostic batch")
        if not 0 <= prior_calls < CAPS[batch] or not 0 <= prior_elapsed_seconds < 28800:
            raise ValueError("Invalid carried diagnostic budget")
        directory.mkdir(parents=True, exist_ok=False)
        self.journal = directory / "attempts.jsonl"
        self.journal.touch(exist_ok=False)
        self.batch, self.cap, self.clock = batch, CAPS[batch], clock
        self.started = clock() - prior_elapsed_seconds
        self.prior_calls = prior_calls
        self.calls = prior_calls
        self.workflow_calls = self.transport_streak = 0
        self.workflow_limit = 6 if batch in ("FIXED_EVIDENCE", "PRESENTATION") else 32
        if batch == "ANSWER_LED_SAFETY":
            self.workflow_limit = 2
        self.stop_reason: str | None = None
        self._active: tuple[str, str] | None = None
        self._lock = Lock()

    def _check(self) -> None:
        if self.clock() >= self.started + 28800:
            self.stop_reason = "BATCH_DEADLINE"
        if self.stop_reason:
            raise DiagnosticStop(self.stop_reason)

    def begin(self, case_id: str, method: str, *, max_calls: int | None = None) -> None:
        with self._lock:
            self._check()
            if self._active is not None:
                raise DiagnosticStop("CONCURRENT_WORKFLOW")
            if max_calls is not None:
                if self.batch != "PRESENTATION" or max_calls not in (2, 6):
                    raise ValueError("Only presentation stage limits 2 or 6 are permitted")
                self.workflow_limit = max_calls
            self._active = (case_id, method)
            self.workflow_calls = 0

    def end(self) -> None:
        with self._lock:
            self._active = None

    def reserve(self, role: str, messages: Sequence[ChatMessage]) -> int:
        with self._lock:
            self._check()
            if self._active is None:
                raise DiagnosticStop("NO_ACTIVE_WORKFLOW")
            if self.calls >= self.cap:
                self.stop_reason = "BATCH_CAP"
                raise DiagnosticStop(self.stop_reason)
            if self.workflow_calls >= self.workflow_limit:
                self.stop_reason = "WORKFLOW_CAP"
                raise DiagnosticStop(self.stop_reason)
            if role in ("rerank", "support"):
                self.stop_reason = "DISABLED_ROLE_CALLED"
                raise DiagnosticStop(self.stop_reason)
            self.calls += 1
            self.workflow_calls += 1
            payload = [message.model_dump() for message in messages]
            append_receipt(self.journal, {
                "event": "START", "call": self.calls, "caseId": self._active[0],
                "method": self._active[1], "role": role, "messages": payload,
                "schema": current_output_schema(),
                "inputSha256": hashlib.sha256(
                    json.dumps(payload, ensure_ascii=False).encode()
                ).hexdigest(),
            })
            return self.calls

    def finish(self, call: int, *, response: str | None = None,
               error: ProviderRequestError | ProviderResponseError | None = None,
               wire: dict[str, object] | None = None, elapsed_ms: float | None = None) -> None:
        with self._lock:
            code = provider_failure_code(error) if error else None
            if isinstance(error, ProviderRateLimitError):
                pass  # waited and retried by the client; see RATE_LIMIT_WAITS
            elif isinstance(error, ProviderRequestError):
                if error.status_code in (400, 401, 403, 404):
                    self.stop_reason = (
                        "AUTH_FAILURE" if error.status_code in (401, 403) else "CONFIG_FAILURE"
                    )
                else:
                    self.transport_streak += 1
                    if self.transport_streak >= 3:
                        self.stop_reason = "TRANSPORT_STREAK"
            else:
                self.transport_streak = 0
                if isinstance(error, ProviderResponseError) and (
                    error.code == ProviderResponseCode.INVALID_ENVELOPE
                ):
                    self.stop_reason = "RESPONSE_CONTRACT_DRIFT"
            append_receipt(self.journal, {
                "event": "FINISH", "call": call,
                "status": "ERROR" if error else "RESPONSE", "errorCode": code,
                "wireResponse": wire, "elapsedMs": elapsed_ms,
                "responseText": response if response is not None else (
                    error.response_content if isinstance(error, ProviderResponseError) else None
                ),
            })


class _DiagnosticClient(EmpirioLabsChatClient):
    def __init__(self, original: EmpirioLabsChatClient, budget: DiagnosticBudget, role: str):
        super().__init__(original.settings, original.client)
        self.original, self.budget, self.role = original, budget, role

    def complete_json(self, messages: Sequence[ChatMessage]) -> str:
        for wait in (*RATE_LIMIT_WAITS, None):
            try:
                return self._attempt(messages)
            except ProviderRateLimitError:
                if wait is None:
                    raise
                _sleep(wait)
        raise AssertionError("unreachable")

    def _attempt(self, messages: Sequence[ChatMessage]) -> str:
        call = self.budget.reserve(self.role, messages)
        started = monotonic()
        wire: dict[str, object] = {}

        def capture(response: httpx.Response) -> None:
            # Never persist headers, credentials or upstream HTTP-error envelopes.
            if response.status_code != 200:
                return
            response.read()
            try:
                body = response.json()
            except ValueError:
                return
            if not isinstance(body, dict):
                return
            wire.update({key: body.get(key) for key in ("model", "usage")})
            choices = body.get("choices")
            if isinstance(choices, list) and len(choices) == 1 and isinstance(choices[0], dict):
                choice = choices[0]
                message = choice.get("message")
                wire["finishReason"] = choice.get("finish_reason")
                if isinstance(message, dict) and isinstance(message.get("content"), str):
                    wire["assistantContent"] = message["content"][:2_000_000]

        hooks = self.original.client.event_hooks["response"]
        hooks.append(capture)
        try:
            content = self.original.complete_json(messages)
        except (ProviderRequestError, ProviderResponseError) as error:
            self.budget.finish(call, error=error, wire=wire,
                               elapsed_ms=(monotonic() - started) * 1000)
            raise
        except Exception:
            self.budget.stop_reason = "UNEXPECTED_PROVIDER_FAILURE"
            self.budget.finish(call, error=ProviderRequestError("Unexpected provider failure"))
            raise DiagnosticStop("UNEXPECTED_PROVIDER_FAILURE") from None
        finally:
            hooks.remove(capture)
        self.budget.finish(call, response=content, wire=wire,
                           elapsed_ms=(monotonic() - started) * 1000)
        return content


def validate_diagnostic_providers(
    providers: QueryProviders, *, allow_deep_thinking: bool = False,
) -> None:
    """Reject unsupported roles before an irreversible experiment reservation.

    ``allow_deep_thinking`` (ADR-0105) admits thinking on the DEEP role only, with the
    ADR-0069 budget; every other role must stay non-thinking.
    """
    for role in ("decision", "fast", "deep", "planner", "rerank", "support"):
        original = getattr(providers, role)
        if not isinstance(original, EmpirioLabsChatClient):
            raise ValueError("Diagnostic requires EmpirioLabs in every role")
        thinking = original.settings.enable_thinking
        if thinking and not (allow_deep_thinking and role == "deep"
                             and original.settings.thinking_budget == 1024):
            raise ValueError("Diagnostic requires non-thinking EmpirioLabs in every role")


def wrap_diagnostic_providers(
    providers: QueryProviders, budget: DiagnosticBudget, *, allow_deep_thinking: bool = False,
) -> QueryProviders:
    validate_diagnostic_providers(providers, allow_deep_thinking=allow_deep_thinking)

    def wrap(role: str) -> _DiagnosticClient:
        original = getattr(providers, role)
        return _DiagnosticClient(original, budget, role)

    return replace(providers, decision=wrap("decision"), fast=wrap("fast"), deep=wrap("deep"),
                   planner=wrap("planner"), rerank=wrap("rerank"), support=wrap("support"))
