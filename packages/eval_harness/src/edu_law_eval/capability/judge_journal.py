"""Journal and hard call cap around the judge provider, shared by both judges.

START is written before a call is sent and FINISH/ERROR after it. The cap counts STARTs
across resumptions. The n-th identical request in a scoring pass replays the n-th recorded
response, so re-scoring an unchanged run costs no call and a retry after a schema error gets
the same response it got the first time. Without a live provider an unrecorded request fails
as a provider error, which the judges turn into a failed (not a zero) score.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Sequence
from pathlib import Path

from edu_law_rag.providers.chat import (
    ChatMessage,
    JsonChatProvider,
    ProviderRequestError,
    ProviderResponseError,
)

from edu_law_eval.diagnostic_budget import append_receipt


class JudgeCapReached(RuntimeError):
    """The judge call cap is spent; nothing more is sent (not a provider error)."""


def request_sha256(messages: Sequence[ChatMessage]) -> str:
    payload = json.dumps([[m.role, m.content] for m in messages], ensure_ascii=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


class JournalingProvider:
    def __init__(self, provider: JsonChatProvider | None, journal: Path, cap: int,
                 *, model: str = "deepseek-flash") -> None:
        if cap < 0:
            raise ValueError("judge cap must be non-negative")
        self._provider, self._journal, self._cap = provider, journal, cap
        self._model = provider.model if provider is not None else model
        self._recorded: dict[str, list[str]] = {}
        self._served: dict[str, int] = {}
        self.calls = 0
        if journal.exists():
            for line in journal.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                entry = json.loads(line)
                if entry["event"] == "START":
                    self.calls += 1
                elif entry["event"] == "FINISH":
                    self._recorded.setdefault(entry["requestSha256"], []).append(entry["raw"])

    @property
    def model(self) -> str:
        return self._model

    def complete_json(self, messages: Sequence[ChatMessage]) -> str:
        sha = request_sha256(messages)
        index = self._served.get(sha, 0)
        self._served[sha] = index + 1
        recorded = self._recorded.get(sha, [])
        if index < len(recorded):
            return recorded[index]
        if self._provider is None:
            raise ProviderRequestError("not judged yet and no live judge (replay only)")
        if self.calls >= self._cap:
            raise JudgeCapReached(f"judge cap {self._cap} reached")
        self.calls += 1
        append_receipt(self._journal, {"event": "START", "requestSha256": sha, "call": self.calls})
        try:
            raw = self._provider.complete_json(messages)
        except (ProviderRequestError, ProviderResponseError) as exc:
            append_receipt(self._journal, {"event": "ERROR", "requestSha256": sha,
                                           "error": type(exc).__name__})
            raise
        append_receipt(self._journal, {"event": "FINISH", "requestSha256": sha, "raw": raw})
        self._recorded.setdefault(sha, []).append(raw)
        return raw
