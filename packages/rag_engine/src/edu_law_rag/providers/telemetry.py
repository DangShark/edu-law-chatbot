"""Request-local provider and stage telemetry without prompt or response bodies."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from time import perf_counter
from typing import Literal

FinishReason = Literal[
    "stop", "length", "content_filter", "tool_calls", "function_call", "UNKNOWN",
]
_FINISH_REASONS: tuple[FinishReason, ...] = (
    "stop", "length", "content_filter", "tool_calls", "function_call",
)


def _finish_reason(value: object) -> FinishReason | None:
    if value is None:
        return None
    for reason in _FINISH_REASONS:
        if value == reason:
            return reason
    return "UNKNOWN"


@dataclass(frozen=True)
class ProviderCallMetric:
    stage: str | None
    model: str
    elapsed_ms: float
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    reasoning_tokens: int | None = None
    total_tokens: int | None = None
    finish_reason: FinishReason | None = None


@dataclass(frozen=True)
class OutputAttemptMetric:
    stage: str | None
    attempt: int
    schema_sha256: str
    input_sha256: str
    response_sha256: str | None
    error_code: str | None
    field_paths: tuple[str, ...]
    status_code: int | None
    finish_reason: FinishReason | None


@dataclass
class WorkflowTelemetry:
    stage_timings_ms: dict[str, float] = field(default_factory=dict)
    provider_calls: list[ProviderCallMetric] = field(default_factory=list)
    output_attempts: list[OutputAttemptMetric] = field(default_factory=list)


_CURRENT_TELEMETRY: ContextVar[WorkflowTelemetry | None] = ContextVar(
    "edu_law_workflow_telemetry", default=None
)
_CURRENT_STAGE: ContextVar[str | None] = ContextVar("edu_law_provider_stage", default=None)


@contextmanager
def capture_workflow_telemetry() -> Iterator[WorkflowTelemetry]:
    telemetry = WorkflowTelemetry()
    token = _CURRENT_TELEMETRY.set(telemetry)
    started = perf_counter()
    try:
        yield telemetry
    finally:
        telemetry.stage_timings_ms["total"] = round((perf_counter() - started) * 1000, 3)
        _CURRENT_TELEMETRY.reset(token)


@contextmanager
def provider_stage(name: str) -> Iterator[None]:
    token = _CURRENT_STAGE.set(name)
    try:
        yield
    finally:
        _CURRENT_STAGE.reset(token)


@contextmanager
def measure_stage(name: str) -> Iterator[None]:
    telemetry = _CURRENT_TELEMETRY.get()
    started = perf_counter()
    with provider_stage(name):
        try:
            yield
        finally:
            if telemetry is not None:
                elapsed = (perf_counter() - started) * 1000
                telemetry.stage_timings_ms[name] = round(
                    telemetry.stage_timings_ms.get(name, 0.0) + elapsed,
                    3,
                )


def record_provider_call(
    *,
    model: str,
    elapsed_ms: float,
    prompt_tokens: int | None = None,
    completion_tokens: int | None = None,
    reasoning_tokens: int | None = None,
    total_tokens: int | None = None,
    finish_reason: object = None,
) -> None:
    telemetry = _CURRENT_TELEMETRY.get()
    if telemetry is None:
        return
    telemetry.provider_calls.append(
        ProviderCallMetric(
            stage=_CURRENT_STAGE.get(),
            model=model,
            elapsed_ms=round(elapsed_ms, 3),
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            reasoning_tokens=reasoning_tokens,
            total_tokens=total_tokens,
            finish_reason=_finish_reason(finish_reason),
        )
    )


def current_workflow_telemetry() -> WorkflowTelemetry | None:
    """Instrumentation scope only; callers must not persist bodies in this object."""
    return _CURRENT_TELEMETRY.get()


def record_output_attempt(
    *, schema_sha256: str, input_sha256: str, response_sha256: str | None,
    error_code: str | None, field_paths: tuple[str, ...], status_code: int | None,
    provider_call_offset: int,
) -> None:
    telemetry = _CURRENT_TELEMETRY.get()
    if telemetry is None:
        return
    stage = _CURRENT_STAGE.get()
    calls = [call for call in telemetry.provider_calls[provider_call_offset:]
             if call.stage == stage]
    telemetry.output_attempts.append(OutputAttemptMetric(
        stage=stage, attempt=1 + sum(item.stage == stage for item in telemetry.output_attempts),
        schema_sha256=schema_sha256, input_sha256=input_sha256,
        response_sha256=response_sha256, error_code=error_code, field_paths=field_paths,
        status_code=status_code, finish_reason=calls[-1].finish_reason if calls else None,
    ))


__all__ = [
    "ProviderCallMetric",
    "WorkflowTelemetry",
    "capture_workflow_telemetry",
    "measure_stage",
    "provider_stage",
    "record_provider_call",
]
