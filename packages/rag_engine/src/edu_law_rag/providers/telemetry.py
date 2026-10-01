"""Request-local provider and stage telemetry without prompt or response bodies."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from time import perf_counter


@dataclass(frozen=True)
class ProviderCallMetric:
    stage: str | None
    model: str
    elapsed_ms: float
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    reasoning_tokens: int | None = None
    total_tokens: int | None = None


@dataclass
class WorkflowTelemetry:
    stage_timings_ms: dict[str, float] = field(default_factory=dict)
    provider_calls: list[ProviderCallMetric] = field(default_factory=list)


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
        )
    )


__all__ = [
    "ProviderCallMetric",
    "WorkflowTelemetry",
    "capture_workflow_telemetry",
    "measure_stage",
    "provider_stage",
    "record_provider_call",
]
