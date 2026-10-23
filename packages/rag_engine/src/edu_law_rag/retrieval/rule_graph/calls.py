"""DeepSeek calls for the offline Legal Rule Graph build (ADR-0104 decision 5).

Every attempt is written to an append-only ledger with the prompt and response
hashes; raw responses are kept as untrusted data. Retries are bounded per unit
(transport twice, invalid output once) and the run stops on a configuration or
authentication error, on three consecutive transport errors, or when more than 10% of
the last 50 window events failed. A window event is a transport error or a finished
unit (failed if its output stayed invalid after the retry); an output that a validator
rejected and the retry repaired is the checks working, not a failure (ADR-0104
addendum, 18/10). Counters are rebuilt from the ledger on resume, so a restart never
resets them; only a recorded resume reopens the window.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from time import perf_counter
from typing import Any, Literal, TypeVar

from edu_law_rag.providers.chat import (
    ChatMessage,
    JsonChatProvider,
    ProviderRequestError,
    ProviderResponseError,
    ProviderSettingsError,
)
from edu_law_rag.retrieval.rule_graph.contracts import Provenance

T = TypeVar("T")
# Request errors that retrying cannot fix: bad payload, auth, balance, missing model.
FATAL_STATUS = frozenset({400, 401, 402, 403, 404, 422})
OK, TRANSPORT_ERROR, OUTPUT_REJECTED, FATAL = "OK", "TRANSPORT_ERROR", "OUTPUT_REJECTED", "FATAL"
RESUME = "RESUME"


class BuildStop(RuntimeError):
    """The build must stop and be investigated before any further call."""


class OutputRejected(ValueError):
    """Model output failed parsing or validation; the message is ours, not the model's."""


@dataclass(frozen=True)
class StopPolicy:
    transport_retries: int = 2
    output_retries: int = 1
    transport_streak: int = 3
    window: int = 50
    window_failures: int = 6  # more than 10% of the window


def _window_events(entries: Sequence[dict[str, Any]]) -> list[bool]:
    """Failure flags per transport error and per finished unit, rebuilt from the ledger."""
    events: list[bool] = []
    for index, entry in enumerate(entries):
        status = entry["status"]
        if status in (OK, TRANSPORT_ERROR):
            events.append(status == TRANSPORT_ERROR)
        elif status == OUTPUT_REJECTED:
            following = entries[index + 1] if index + 1 < len(entries) else None
            retried = following is not None and (following["stage"], following["unitId"]) == (
                entry["stage"], entry["unitId"])
            if not retried:
                events.append(True)
    return events


def messages_sha256(messages: Sequence[ChatMessage]) -> str:
    payload = json.dumps([m.model_dump(mode="json") for m in messages],
                         ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


class CallLedger:
    def __init__(self, directory: Path) -> None:
        self.directory = directory
        self.path = directory / "ledger.jsonl"
        (directory / "raw").mkdir(parents=True, exist_ok=True)

    def entries(self) -> list[dict[str, Any]]:
        if not self.path.exists():
            return []
        return [json.loads(line) for line in self.path.read_text("utf-8").splitlines() if line]

    def append(self, entry: dict[str, Any]) -> None:
        with self.path.open("a", encoding="utf-8") as sink:
            sink.write(json.dumps(entry, ensure_ascii=False, sort_keys=True) + "\n")

    def record_resume(self, note: str) -> None:
        """Record the investigation that allows a stopped build to continue."""
        if len(note.strip()) < 20:
            raise ValueError("A resume needs a note naming the cause and the fix")
        self.append({"status": RESUME, "note": note.strip(),
                     "at": datetime.now(UTC).isoformat(timespec="seconds")})

    def store_raw(self, content: str) -> str:
        digest = hashlib.sha256(content.encode("utf-8")).hexdigest()
        raw = self.directory / "raw" / f"{digest}.txt"
        if not raw.exists():
            raw.write_text(content, encoding="utf-8")
        return digest


class RuleGraphCaller:
    def __init__(self, client: JsonChatProvider, ledger: CallLedger,
                 policy: StopPolicy | None = None) -> None:
        self.client = client
        self.ledger = ledger
        self.policy = policy or StopPolicy()
        entries = ledger.entries()
        attempts = [entry for entry in entries if entry["status"] != RESUME]
        # Stop counters restart only after a recorded investigation; totals never do.
        last_resume = max((i for i, e in enumerate(entries) if e["status"] == RESUME), default=-1)
        since = [entry for entry in entries[last_resume + 1:] if entry["status"] != RESUME]
        if any(entry["status"] == FATAL for entry in since):
            raise BuildStop("Ledger holds a fatal stop; investigate and record a resume first")
        self._failures = _window_events(since)
        self._streak = 0
        for entry in reversed(since):
            if entry["status"] != TRANSPORT_ERROR:
                break
            self._streak += 1
        self.calls = len(attempts)
        self._check_stop()

    def _check_stop(self) -> None:
        if self._streak >= self.policy.transport_streak:
            raise BuildStop(f"{self._streak} consecutive transport errors")
        recent = self._failures[-self.policy.window:]
        if sum(recent) >= self.policy.window_failures:
            raise BuildStop(f"{sum(recent)} failed units/transport errors in the last "
                            f"{len(recent)} events")

    def _record(self, stage: str, unit_id: str, attempt: int, status: str, prompt: str,
                started: float, response: str | None = None, error: str | None = None) -> str:
        self.calls += 1
        ledger_id = f"{stage}:{self.calls:06d}"
        self.ledger.append({
            "ledgerId": ledger_id, "stage": stage, "unitId": unit_id, "attempt": attempt,
            "status": status, "error": error, "model": self.client.model,
            "thinking": getattr(self.client, "thinking", None),
            "promptSha256": prompt, "responseSha256": response,
            "elapsedMs": round((perf_counter() - started) * 1000, 1),
            "at": datetime.now(UTC).isoformat(timespec="seconds"),
        })
        if status in (OK, TRANSPORT_ERROR):
            self._failures.append(status == TRANSPORT_ERROR)
        self._streak = self._streak + 1 if status == TRANSPORT_ERROR else 0
        return ledger_id

    def call(self, stage: str, unit_id: str, messages: Sequence[ChatMessage],
             parse: Callable[[str], T]) -> tuple[T, Provenance] | None:
        """Parsed output and its provenance, or ``None`` when the unit's output stays invalid."""
        conversation = list(messages)
        transport_left, output_left = self.policy.transport_retries, self.policy.output_retries
        attempt = 0
        while True:
            attempt += 1
            prompt = messages_sha256(conversation)
            started = perf_counter()
            try:
                content = self.client.complete_json(conversation)
            except ProviderSettingsError as exc:
                self._record(stage, unit_id, attempt, FATAL, prompt, started,
                             error=type(exc).__name__)
                raise BuildStop("DeepSeek configuration error") from exc
            except ProviderRequestError as exc:
                status = getattr(exc, "status_code", None)
                if status in FATAL_STATUS:
                    self._record(stage, unit_id, attempt, FATAL, prompt, started,
                                 error=f"{type(exc).__name__}:{status}")
                    raise BuildStop(f"DeepSeek request rejected with HTTP {status}") from exc
                self._record(stage, unit_id, attempt, TRANSPORT_ERROR, prompt, started,
                             error=f"{type(exc).__name__}:{status}")
                self._check_stop()
                if transport_left == 0:
                    return None
                transport_left -= 1
                continue
            except ProviderResponseError as exc:
                self._record(stage, unit_id, attempt, OUTPUT_REJECTED, prompt, started,
                             error=type(exc).__name__)
                reason = "phản hồi không phải JSON hợp lệ"
            else:
                response = self.ledger.store_raw(content)
                try:
                    parsed = parse(content)
                except OutputRejected as exc:
                    self._record(stage, unit_id, attempt, OUTPUT_REJECTED, prompt, started,
                                 response=response, error=str(exc)[:500])
                    reason = str(exc)[:500]
                else:
                    ledger_id = self._record(stage, unit_id, attempt, OK, prompt, started,
                                             response=response)
                    return parsed, Provenance(model=self.client.model, prompt_sha256=prompt,
                                              response_sha256=response, ledger_id=ledger_id)
            if output_left == 0:
                self._failures.append(True)  # the unit stays invalid after its retry
                self._check_stop()
                return None
            output_left -= 1
            conversation = [*messages, ChatMessage(
                role="user",
                content=f"Kết quả trước không hợp lệ: {reason}. "
                        "Hãy trả lại đúng một đối tượng JSON theo schema đã nêu.")]


def deepseek_caller(environment: dict[str, str], directory: Path, max_tokens: int = 8192,
                    reasoning_effort: Literal["high", "max"] | None = None) -> RuleGraphCaller:
    """Build-time DeepSeek V4.1 Flash client (temperature 0, JSON); config errors stop first.

    ``reasoning_effort`` turns thinking mode on (LRG v2, ADR-0112); v1 builds keep it off."""
    from edu_law_rag.providers.chat import DeepSeekChatSettings, DeepSeekOpenAIChatClient

    settings = DeepSeekChatSettings.from_mapping(
        environment, max_tokens=max_tokens,
        thinking="enabled" if reasoning_effort else "disabled", reasoning_effort=reasoning_effort)
    return RuleGraphCaller(DeepSeekOpenAIChatClient(settings), CallLedger(directory))
