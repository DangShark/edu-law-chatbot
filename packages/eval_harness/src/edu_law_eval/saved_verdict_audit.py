"""Offline, exact-input verifier replay; review labels are not legal certification."""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from edu_law_rag.providers.chat import ChatMessage
from edu_law_rag.providers.output_schema import current_output_schema
from edu_law_rag.retrieval.contracts import Evidence
from edu_law_rag.workflow.contracts import QuestionContext
from edu_law_rag.workflow.grounded import GroundedDraft, QuestionPart
from edu_law_rag.workflow.runtime import bookrag_sources
from edu_law_rag.workflow.verification import CitationVerifier

from edu_law_eval.baseline_comparison import _digest
from edu_law_eval.fixed_presentation import validate_presentation_freeze


class ReplayProvider:
    """Consume saved responses only when the current prompt/schema matches exactly."""

    model = "OFFLINE_SAVED_RESPONSE_REPLAY"

    def __init__(self, starts: Sequence[Mapping[str, Any]], responses: Sequence[str]):
        if len(starts) != len(responses):
            raise ValueError("Saved call/response lineage differs")
        self._starts, self._responses, self._index = starts, responses, 0

    async def complete_json(self, messages: Sequence[ChatMessage]) -> str:
        if self._index >= len(self._starts):
            raise ValueError("Unexpected replay call; no live fallback")
        start = self._starts[self._index]
        if [message.model_dump() for message in messages] != start["messages"] or (
            current_output_schema() != start["schema"]
        ):
            raise ValueError("INPUT_DRIFT: replay messages/schema differ")
        response = self._responses[self._index]
        self._index += 1
        return response

    def assert_consumed(self) -> None:
        if self._index != len(self._starts):
            raise ValueError("Unconsumed saved verifier calls")


def core_verdict_counts(rows: Sequence[Mapping[str, Any]]) -> dict[str, int]:
    """Core-only reviewer comparison, not Strict accuracy or calibrated labels."""
    counts = dict.fromkeys(("trueAccept", "falseAccept", "falseReject", "trueReject"), 0)
    for row in rows:
        supported, verdict = row["coreSupported"], row["verifierStatus"]
        if type(supported) is not bool:
            raise ValueError("Core review label must be boolean")
        if verdict not in {"PASS", "FAIL"}:
            raise ValueError("Unknown verifier verdict")
        key = ("trueAccept" if supported else "falseAccept") if verdict == "PASS" else (
            "falseReject" if supported else "trueReject"
        )
        counts[key] += 1
    return counts


def _jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf8").splitlines() if line]


def _index_unique(rows: Sequence[Mapping[str, Any]], keys: tuple[str, ...]) -> dict[
    tuple[Any, ...], Mapping[str, Any]
]:
    result: dict[tuple[Any, ...], Mapping[str, Any]] = {}
    for row in rows:
        key = tuple(row[field] for field in keys)
        if key in result:
            raise ValueError("Duplicate saved identity")
        result[key] = row
    return result


async def audit_saved_verdicts(
    root: Path, freeze: Path, source: Path, labels: Path,
) -> dict[str, Any]:
    """Replay T118 generation verdicts without providers, dotenv, retrieval or writes."""
    labels_digest = _digest(labels)
    definition = json.loads(labels.read_text(encoding="utf8"))
    if definition["reviewProvenance"] != "AI_SOURCE_REVIEW_NOT_HUMAN_CERTIFIED":
        raise ValueError("This audit requires the explicit AI-only review provenance")
    hashes = definition["inputHashes"]
    files = {"freeze": freeze, "cases": source / "cases.jsonl",
             "attempts": source / "attempts.jsonl", "review": source / "source-review.json"}
    if set(hashes) != set(files) or any(_digest(path) != hashes[key]
                                      for key, path in files.items()):
        raise ValueError("INPUT_DRIFT: review input hashes differ")
    manifest = validate_presentation_freeze(root, freeze)
    rows = _jsonl(files["cases"])
    if set(_index_unique(rows, ("caseId", "profile"))) != {
        (item["caseId"], item["profile"]) for item in manifest["pairs"]
    }:
        raise ValueError("Saved rows do not cover frozen pairs")
    controls = {item["caseId"]: item for item in manifest["cases"]}
    reviewed = _index_unique(definition["labels"], ("caseId", "profile"))
    generation = [row for row in rows if controls[row["caseId"]]["stage"] == "GENERATION"]
    if set(reviewed) != {(row["caseId"], row["profile"]) for row in generation}:
        raise ValueError("Review labels must cover every generation row exactly")
    core_verdict_counts([dict(label, verifierStatus="PASS") for label in reviewed.values()])
    journal = _jsonl(files["attempts"])
    if any(item["event"] not in {"START", "FINISH"} for item in journal):
        raise ValueError("Unknown journal event")
    starts = _index_unique([item for item in journal if item["event"] == "START"], ("call",))
    finishes = _index_unique([item for item in journal if item["event"] == "FINISH"], ("call",))
    if set(starts) != set(finishes):
        raise ValueError("Incomplete call lineage")
    for key, start in starts.items():
        digest = hashlib.sha256(
            json.dumps(start["messages"], ensure_ascii=False).encode()
        ).hexdigest()
        if digest != start["inputSha256"] or finishes[key]["status"] != "RESPONSE":
            raise ValueError("Saved journal request identity or response differs")
    sources, replayed = bookrag_sources(root), []
    for row in generation:
        if row["status"] != "COMPLETE" or not row.get("draft") or not row.get("verification"):
            raise ValueError("Generation replay requires a saved draft and verdict")
        key = (row["caseId"], row["profile"])
        calls = [start for start in starts.values() if
                 (start["caseId"], start["method"]) == key and
                 {"claims", "evidenceAudit"} & set(start["schema"]["properties"])]
        responses = [finishes[(start["call"],)]["responseText"] for start in calls]
        provider = ReplayProvider(calls, responses)
        control = controls[row["caseId"]]
        result = await CitationVerifier(
            provider, sources, sources_first_presentation=row["profile"] == "SOURCES_FIRST",
        ).verify(
            control["question"], QuestionContext.model_validate(control["context"]),
            tuple(Evidence.model_validate(item) for item in control["evidence"]),
            GroundedDraft.model_validate(row["draft"]),
            question_parts=tuple(
                QuestionPart.model_validate(item) for item in control["questionParts"]
            ),
            required_document_ids=tuple(control["requiredDocumentIds"]),
        )
        provider.assert_consumed()
        if result.model_dump(mode="json", by_alias=True) != row["verification"]:
            raise ValueError("VERDICT_DRIFT: replay differs from saved verdict")
        local = [json.loads(response) for start, response in zip(calls, responses, strict=True)
                 if "claims" in start["schema"]["properties"]]
        replayed.append({"caseId": key[0], "profile": key[1],
                         "coreSupported": reviewed[key]["coreSupported"],
                         "reviewReason": reviewed[key]["reason"],
                         "verifierStatus": result.status.value, "issues": list(result.issues),
                         "calls": [start["call"] for start in calls],
                         "localAllSupported": all(claim["supported"] for payload in local
                                                  for claim in payload["claims"]),
                         "localAllChecksPass": all(
                             payload[field] for payload in local
                             for field in ("complete", "applicable", "granular")),
                         "exactInputAndVerdictMatch": True})
    # Re-check immutable inputs, including the original frozen code/source bundle.
    validate_presentation_freeze(root, freeze)
    if _digest(labels) != labels_digest or any(
        _digest(path) != hashes[key] for key, path in files.items()
    ):
        raise ValueError("INPUT_DRIFT during replay")
    return {"profile": "C2_T118_OFFLINE_VERDICT_AUDIT_V1", "networkCalls": 0,
            "reviewProvenance": definition["reviewProvenance"], "scope": definition["scope"],
            "inputHashes": hashes, "labelsSha256": labels_digest,
            "allRows": len(rows), "rowStatuses": dict(Counter(row["status"] for row in rows)),
            "generationRows": len(replayed), "exactReplays": len(replayed),
            "coreOnlyComparison": core_verdict_counts(replayed), "rows": replayed}


def main() -> None:
    import asyncio

    parser = argparse.ArgumentParser(
        description="Offline saved T118 verifier replay; no writes/network",
    )
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--freeze", type=Path, required=True)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--labels", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(asyncio.run(audit_saved_verdicts(
        args.root, args.freeze, args.source, args.labels,
    )), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
