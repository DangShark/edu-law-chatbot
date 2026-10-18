"""Opt-in development instrumentation; not an evaluation or production policy."""

from __future__ import annotations

import json
import os
from collections.abc import Sequence
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
from threading import Lock

from edu_law_rag.providers.chat import ChatMessage, ProviderRequestError, ProviderResponseError
from edu_law_rag.providers.diagnostics import provider_failure_code
from edu_law_rag.providers.empiriolabs import EmpirioLabsChatClient
from edu_law_rag.providers.output_schema import current_output_schema
from edu_law_rag.providers.query_factory import QueryProviders


def _hash(value: object) -> str:
    return sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


class InferenceBudget:
    """One process/run, all roles, including correction; journal before transport.

    Existing directory is rejected so a server restart cannot silently reset cap.
    Caller must not use multiple processes, workers or auto-reload for this run.
    """

    def __init__(self, directory: Path) -> None:
        directory.mkdir(parents=True, exist_ok=False)
        self.directory = directory
        self._count = 0
        self._halted = False
        self._lock = Lock()
        self._journal = directory / "attempts.jsonl"
        self._journal.touch(exist_ok=False)

    @property
    def attempt_count(self) -> int:
        with self._lock:
            return self._count

    def _append(self, record: dict[str, object]) -> None:
        with self._journal.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(record, ensure_ascii=False) + "\n")
            stream.flush()
            os.fsync(stream.fileno())

    def reserve(self, role: str, schema_hash: str, input_hash: str) -> int:
        with self._lock:
            if self._halted or self._count >= 40:
                raise ProviderRequestError("DEVELOPMENT_SMOKE_INFERENCE_STOP")
            self._count += 1
            self._append(
                {
                    "event": "attempt",
                    "attempt": self._count,
                    "role": role,
                    "schemaSha256": schema_hash,
                    "inputSha256": input_hash,
                }
            )
            return self._count

    def finish(self, attempt: int, code: str, response_hash: str | None, *, halt: bool) -> None:
        with self._lock:
            self._halted = self._halted or halt
            self._append(
                {
                    "event": "result",
                    "attempt": attempt,
                    "code": code,
                    "responseSha256": response_hash,
                }
            )


class _BoundedClient(EmpirioLabsChatClient):
    def __init__(self, original: EmpirioLabsChatClient, budget: InferenceBudget, role: str) -> None:
        super().__init__(original.settings, original.client)
        self._budget = budget
        self._role = role

    def complete_json(self, messages: Sequence[ChatMessage]) -> str:
        attempt = self._budget.reserve(
            self._role, _hash(current_output_schema()), _hash([m.model_dump() for m in messages])
        )
        code, response_hash, halt = "UNEXPECTED_FAILURE", None, True
        try:
            content = super().complete_json(messages)
            code, response_hash, halt = "PASS", sha256(content.encode()).hexdigest(), False
            return content
        except (ProviderRequestError, ProviderResponseError) as error:
            code = provider_failure_code(error)
            halt = isinstance(error, ProviderRequestError)
            raise
        finally:
            self._budget.finish(attempt, code, response_hash, halt=halt)


def bounded_providers(providers: QueryProviders, budget: InferenceBudget) -> QueryProviders:
    roles = ("decision", "fast", "deep", "planner", "rerank", "support")
    originals = [getattr(providers, role) for role in roles]
    if not all(isinstance(client, EmpirioLabsChatClient) for client in originals):
        raise ValueError("Development smoke requires EmpirioLabs for every role")
    clients = [
        _BoundedClient(client, budget, role) for role, client in zip(roles, originals, strict=True)
    ]
    return replace(
        providers,
        decision=clients[0],
        fast=clients[1],
        deep=clients[2],
        planner=clients[3],
        rerank=clients[4],
        support=clients[5],
    )
