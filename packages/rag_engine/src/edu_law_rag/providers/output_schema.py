"""Per-call schema, propagated by asyncio.to_thread without shared client state."""

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Any

_SCHEMA: ContextVar[dict[str, Any] | None] = ContextVar("edu_law_output_schema", default=None)


@contextmanager
def output_schema(schema: dict[str, Any]) -> Iterator[None]:
    token = _SCHEMA.set(schema)
    try:
        yield
    finally:
        _SCHEMA.reset(token)


def current_output_schema() -> dict[str, Any] | None:
    return _SCHEMA.get()
