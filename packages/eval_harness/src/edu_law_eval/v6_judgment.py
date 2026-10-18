"""Bounded, blinded saved-answer judgment under the approved diagnostic protocol."""

from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path
from time import monotonic, time
from typing import Any

import httpx
from edu_law_rag.providers.chat import (
    ChatMessage,
    JsonChatProvider,
    ProviderRequestError,
    ProviderResponseError,
)

from edu_law_eval.answer_judge import AnswerJudge, JudgeInput, JudgeResult, SourceLookup
from edu_law_eval.baseline_comparison import _digest, _write_new
from edu_law_eval.diagnostic_budget import DiagnosticStop, append_receipt


class BoundedJudgeProvider:
    """Write ahead before every physical attempt, including parser corrections."""

    def __init__(self, provider: JsonChatProvider, journal: Path, *, batch: str,
                 deadline_epoch: float | None = None, max_calls: int | None = None):
        if batch not in ("DEVELOPMENT", "FIXED_EVIDENCE"):
            raise ValueError("Unknown judge batch")
        default_cap = 720 if batch == "DEVELOPMENT" else 24
        if max_calls is not None and (
            type(max_calls) is not int or not 1 <= max_calls <= default_cap
        ):
            raise ValueError("Judge cap may only reduce the existing batch cap")
        if journal.exists():
            raise ValueError("Judge journal exists; no resume or counter reset")
        if (provider.model != "deepseek-flash" or getattr(provider, "temperature", None) != 0
                or getattr(provider, "max_tokens", None) != 2048
                or getattr(provider, "thinking", None) != "disabled"):
            raise ValueError("Judge requires official DeepSeek/temperature0/output2048/thinkingOFF")
        journal.touch(exist_ok=False)
        self.provider, self.journal = provider, journal
        self.model = provider.model
        self.cap = default_cap if max_calls is None else max_calls
        self.calls = self.transport_streak = 0
        self.deadline = deadline_epoch if deadline_epoch is not None else time() + 28800
        self.identity = ""
        self.stop_reason: str | None = None
        self.counts: dict[str, int] = {}

    def complete_json(self, messages: Sequence[ChatMessage]) -> str:
        if time() >= self.deadline:
            self.stop_reason = "BATCH_DEADLINE"
        if self.calls >= self.cap:
            self.stop_reason = "BATCH_CAP"
        if not self.identity or self.counts.get(self.identity, 0) >= 2:
            self.stop_reason = self.stop_reason or "INPUT_ATTEMPT_CAP"
        if self.stop_reason:
            raise DiagnosticStop(self.stop_reason)
        self.calls += 1
        self.counts[self.identity] = self.counts.get(self.identity, 0) + 1
        base = {"call": self.calls, "identity": self.identity,
                "attempt": self.counts[self.identity]}
        append_receipt(self.journal, base | {"event": "START",
            "messages": [message.model_dump(mode="json") for message in messages]})
        started = monotonic()
        outcome: dict[str, Any] = {"status": "INTERRUPTED_OR_UNEXPECTED_FAILURE"}
        wire: dict[str, Any] = {}
        client = getattr(self.provider, "_client", None)

        def capture(response: httpx.Response) -> None:
            if response.status_code != 200:
                return
            response.read()
            try:
                payload = response.json()
            except ValueError:
                return
            if isinstance(payload, dict):
                wire.update({key: payload.get(key) for key in ("model", "usage")})

        if isinstance(client, httpx.Client):
            client.event_hooks["response"].append(capture)
        try:
            response = self.provider.complete_json(messages)
            if isinstance(client, httpx.Client) and wire.get("model") != self.model:
                self.stop_reason = "MODEL_DRIFT"
                raise DiagnosticStop(self.stop_reason)
            self.transport_streak = 0
            outcome = {"status": "RESPONSE", "responseText": response}
            return response
        except ProviderRequestError as error:
            outcome = {"status": "PROVIDER_REQUEST_ERROR", "statusCode": error.status_code}
            if error.status_code in (400, 401, 403, 404):
                self.stop_reason = (
                    "AUTH_FAILURE" if error.status_code in (401, 403) else "CONFIG_FAILURE")
            else:
                self.transport_streak += 1
                if self.transport_streak >= 3:
                    self.stop_reason = "TRANSPORT_STREAK"
            raise
        except ProviderResponseError as error:
            self.transport_streak = 0
            outcome = {"status": "PROVIDER_RESPONSE_ERROR", "code": error.code.value,
                       "responseText": error.response_content}
            if error.code.value == "INVALID_ENVELOPE":
                self.stop_reason = "RESPONSE_CONTRACT_DRIFT"
            raise
        except Exception:
            self.stop_reason = "UNEXPECTED_PROVIDER_FAILURE"
            raise DiagnosticStop(self.stop_reason) from None
        finally:
            if isinstance(client, httpx.Client):
                client.event_hooks["response"].remove(capture)
            append_receipt(self.journal, base | {"event": "FINISH", **outcome,
                "elapsedSeconds": monotonic() - started, "stopReason": self.stop_reason,
                "wireResponse": wire})


def judge_saved_inputs(
    *, source: Path, output: Path, reservation: Path, provider: JsonChatProvider,
    sources: SourceLookup, batch: str, deadline_epoch: float, confirm_live_api: bool,
    max_calls: int | None = None,
) -> dict[str, Any]:
    """One result per saved stage, exact-prompt dedupe across methods and stages."""
    if not confirm_live_api:
        raise ValueError("Explicit live opt-in required")
    if output.exists() or reservation.exists():
        raise ValueError("Judge batch already reserved or output exists")
    entries = [json.loads(line) for line in source.read_text(encoding="utf8").splitlines()]
    keys = [(row["caseId"], row["method"], row["stage"]) for row in entries]
    if len(keys) != len(set(keys)):
        raise ValueError("Duplicate saved stage")
    inputs = [JudgeInput.model_validate(row["input"]) for row in entries]
    if any(item.case_id != row["caseId"] or item.stage.value != row["stage"]
           for row, item in zip(entries, inputs, strict=True)):
        raise ValueError("Saved stage/input binding differs")
    _write_new(reservation, {"sourceSha256": _digest(source), "output": str(output),
        "batch": batch, "resumeAllowed": False, "deadlineEpoch": deadline_epoch})
    output.mkdir(parents=True, exist_ok=False)
    journal = BoundedJudgeProvider(provider, output / "attempts.jsonl", batch=batch,
                                   deadline_epoch=deadline_epoch, max_calls=max_calls)
    judge = AnswerJudge(journal, sources, max_attempts=2, instruction_profile="LEGACY")
    observed: dict[str, JudgeResult] = {}
    rows = []
    for entry, item in zip(entries, inputs, strict=True):
        identity = judge.input_identity(item)
        if journal.stop_reason:
            row: dict[str, Any] = {"status": "NOT_RUN", "stopReason": journal.stop_reason}
        else:
            journal.identity = identity
            if identity not in observed:
                observed[identity] = judge.evaluate(item)
            result = observed[identity].model_copy(update={"case_id": item.case_id,
                                                          "stage": item.stage})
            row = result.model_dump(mode="json", by_alias=True)
            row["strictSuccess"] = result.strict_success
        saved = {"caseId": entry["caseId"], "method": entry["method"],
                 "stage": entry["stage"], "identity": identity, "result": row}
        rows.append(saved)
        append_receipt(output / "results.jsonl", saved)
        print(f"judge {batch} {entry['caseId']} {entry['stage']}: {row['status']} "
              f"calls={journal.calls}", flush=True)
    report = {"status": "INCOMPLETE" if journal.stop_reason or any(
        row["result"]["status"] in ("EVALUATION_FAILED", "NOT_RUN") for row in rows
    ) else "COMPLETE", "inputCount": len(rows), "uniqueInputs": len(observed),
        "physicalCalls": journal.calls, "stopReason": journal.stop_reason,
        "qualification": "PROVISIONAL_UNCALIBRATED", "sourceSha256": _digest(source)}
    _write_new(output / "report.json", report)
    return report
