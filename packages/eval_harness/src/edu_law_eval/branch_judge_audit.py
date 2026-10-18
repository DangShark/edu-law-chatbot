"""Offline replay of frozen judge inputs and physical responses, never a rejudge."""

from collections import Counter
from collections.abc import Mapping, Sequence
from typing import Any

from edu_law_rag.providers.chat import (
    ChatMessage,
    ProviderRequestError,
    ProviderResponseCode,
    ProviderResponseError,
)

from edu_law_eval.answer_judge import AnswerJudge, JudgeInput, SourceLookup


class _Replay:
    model = "deepseek-flash"

    def __init__(self, attempts: Sequence[tuple[Mapping[str, Any], Mapping[str, Any]]]):
        self.attempts = list(attempts)

    def complete_json(self, messages: Sequence[ChatMessage]) -> str:
        if not self.attempts:
            # A local budget stop has no physical START or upstream response.
            raise ProviderRequestError("Offline recorded boundary stop")
        start, finish = self.attempts.pop(0)
        if start["messages"] != [message.model_dump(mode="json") for message in messages]:
            raise ValueError("Judge physical prompt differs from saved input")
        status = finish["status"]
        if status == "RESPONSE":
            return str(finish["responseText"])
        if status == "PROVIDER_RESPONSE_ERROR":
            raise ProviderResponseError("Offline recorded output error",
                code=ProviderResponseCode(finish["code"]),
                response_content=finish.get("responseText"))
        raise ProviderRequestError("Offline recorded request error",
                                   status_code=finish.get("statusCode"))


def audit_judge_records(
    entries: Sequence[Mapping[str, Any]], rows: Sequence[Mapping[str, Any]],
    journal: Sequence[Mapping[str, Any]], report: Mapping[str, Any], sources: SourceLookup,
) -> str:
    """Recompute local parsing/citation gates from saved wire text; no model calls."""
    keys = [(row["caseId"], row["method"], row["stage"]) for row in entries]
    if len(keys) != len(set(keys)) or keys != [
        (row["caseId"], row["method"], row["stage"]) for row in rows
    ] or report["inputCount"] != len(entries):
        raise ValueError("Judge saved stage/count differs")
    starts, finishes = journal[::2], journal[1::2]
    if len(starts) != len(finishes) or len(starts) > 720 or report["physicalCalls"] != len(starts):
        raise ValueError("Judge counter or unfinished attempt")
    grouped: dict[str, list[tuple[Mapping[str, Any], Mapping[str, Any]]]] = {}
    counts: Counter[str] = Counter()
    for call, (start, finish) in enumerate(zip(starts, finishes, strict=True), 1):
        identity = start["identity"]
        counts[identity] += 1
        if (start["event"] != "START" or finish["event"] != "FINISH"
                or start["call"] != call or finish["call"] != call
                or finish["identity"] != identity or start["attempt"] != counts[identity]
                or finish["attempt"] != counts[identity] or counts[identity] > 2):
            raise ValueError("Judge physical lineage differs")
        if finish["status"] == "RESPONSE" and (
            finish.get("wireResponse") or {}
        ).get("model") != "deepseek-flash":
            raise ValueError("Judge wire model drift")
        grouped.setdefault(identity, []).append((start, finish))
    observed: dict[str, dict[str, Any]] = {}
    failed = False
    for entry, row in zip(entries, rows, strict=True):
        item = JudgeInput.model_validate(entry["input"])
        replay = _Replay(grouped.get(row["identity"], []))
        judge = AnswerJudge(replay, sources, max_attempts=2, instruction_profile="LEGACY")
        if item.case_id != row["caseId"] or item.stage.value != row["stage"] or (
            judge.input_identity(item) != row["identity"]
        ):
            raise ValueError("Judge input identity differs")
        if row["result"]["status"] == "NOT_RUN":
            failed = True
            if not report["stopReason"]:
                raise ValueError("Unexplained judge NOT_RUN")
            continue
        if row["identity"] not in observed:
            result = judge.evaluate(item)
            if replay.attempts:
                raise ValueError("Unused judge physical attempt")
            observed[row["identity"]] = result.model_dump(mode="json", by_alias=True) | {
                "strictSuccess": result.strict_success}
        expected = observed[row["identity"]] | {"caseId": item.case_id, "stage": item.stage.value}
        if expected != row["result"]:
            raise ValueError("Saved judge score differs from physical response replay")
        failed |= expected["status"] == "EVALUATION_FAILED"
    if set(grouped) - set(observed):
        raise ValueError("Unbound judge attempt identity")
    status = "INCOMPLETE" if failed or report["stopReason"] else "COMPLETE"
    if report["status"] != status or report["uniqueInputs"] != len(observed):
        raise ValueError("Judge completion/dedupe count differs")
    return status
