"""BOOKRAG_V5_EXPERIMENT: immutable request/response journal with explicit retry limits."""

from __future__ import annotations

import hashlib
import json
import os
import threading
from collections.abc import Callable
from pathlib import Path
from typing import TypeVar
from uuid import uuid4

from edu_law_rag.providers.chat import (
    ChatMessage,
    JsonChatProvider,
    ProviderRequestError,
    ProviderResponseError,
)

T = TypeVar("T")


class ExhaustedModelAttempts(RuntimeError):
    """A bounded journal phase ended without a valid model result."""


def write_immutable(path: Path, content: bytes) -> None:
    if path.resolve() != path.absolute():
        raise ValueError("journal/artifact path must not contain symlinks")
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if path.read_bytes() != content:
            raise FileExistsError("refusing to overwrite different experiment bytes")
        return
    # Keep the staging basename short for nested Windows experiment directories.
    temporary = path.with_name(f".{uuid4().hex}.partial")
    try:
        with temporary.open("xb") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        try:
            # Atomic create-if-absent on the same filesystem; never replace existing bytes.
            os.link(temporary, path)
        except FileExistsError:
            if path.read_bytes() != content:
                raise FileExistsError("conflicting concurrent experiment write") from None
    finally:
        # Only this function's unique staging file, never an input/user artifact.
        temporary.unlink(missing_ok=True)


def json_bytes(value: object) -> bytes:
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8")


class CallJournal:
    """One process owns a journal. Threads must process distinct source contexts.

    Only sanitized failure classes are saved. No exception repr, headers, credentials
    or provider transport details are recorded. Failed attempts cannot authorize NEW.
    """

    def __init__(
        self,
        directory: Path,
        provider: JsonChatProvider,
        *,
        attempts: int = 3,
        max_calls: int = 10_000,
        config_sha256: str = "",
    ) -> None:
        if attempts < 1 or max_calls < 0:
            raise ValueError("invalid journal attempt/call limit")
        self.directory = directory.absolute()
        self.provider = provider
        self.attempts = attempts
        self.max_calls = max_calls
        self.config_sha256 = config_sha256
        self.calls = 0
        self._lock = threading.Lock()

    def complete(self, messages: tuple[ChatMessage, ...], validate: Callable[[str], T]) -> T:
        for attempt in range(self.attempts):
            attempt_messages = (
                messages
                if attempt == 0
                else (
                    *messages,
                    ChatMessage(
                        role="user",
                        content="Previous attempt failed transport or schema/quote validation. "
                        "Return a fresh valid JSON response; obey exact source quotes "
                        "and endpoint types.",
                    ),
                )
            )
            request = json_bytes(
                {
                    "model": self.provider.model,
                    "configSha256": self.config_sha256,
                    "messages": [m.model_dump() for m in attempt_messages],
                    "attempt": attempt,
                }
            )
            request_hash = hashlib.sha256(request).hexdigest()
            write_immutable(self.directory / f"{request_hash}.request.json", request)
            response_path = self.directory / f"{request_hash}.response.json"
            failure_path = self.directory / f"{request_hash}.failure.json"
            if failure_path.exists():
                continue
            if response_path.exists():
                record = json.loads(response_path.read_bytes())
                response = record["response"]
                if (
                    record["requestSha256"] != request_hash
                    or hashlib.sha256(response.encode("utf-8")).hexdigest()
                    != record["responseSha256"]
                ):
                    raise ValueError("journal response hash mismatch")
            else:
                with self._lock:
                    if self.calls >= self.max_calls:
                        raise RuntimeError("explicit API call limit reached")
                    self.calls += 1
                try:
                    response = self.provider.complete_json(attempt_messages)
                except (ProviderRequestError, ProviderResponseError) as exc:
                    write_immutable(failure_path, json_bytes({"failureClass": type(exc).__name__}))
                    continue
                write_immutable(
                    response_path,
                    json_bytes(
                        {
                            "requestSha256": request_hash,
                            "response": response,
                            "responseSha256": hashlib.sha256(response.encode("utf-8")).hexdigest(),
                        }
                    ),
                )
            try:
                return validate(response)
            except ValueError:
                # Preserve rejected response; never mutate it to pass a contract.
                continue
        raise ExhaustedModelAttempts("model attempts exhausted; source/decision remains FAILED")
