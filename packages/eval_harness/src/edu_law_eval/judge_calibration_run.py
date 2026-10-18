"""Bounded calibration journals and fixed-tolerance, denominator-preserving reports."""

from __future__ import annotations

import json
import os
from collections import Counter
from collections.abc import Callable, Sequence
from pathlib import Path
from time import perf_counter
from typing import Any

from edu_law_rag.providers.chat import (
    ChatMessage,
    JsonChatProvider,
    ProviderRequestError,
    ProviderResponseError,
)

from edu_law_eval.answer_judge import (
    AnswerJudge,
    JudgeInstructionProfile,
    JudgeResult,
    JudgeStatus,
    SourceLookup,
)
from edu_law_eval.calibration_freeze import _hash, _output, validate_frozen_calibration
from edu_law_eval.judge_calibration import CalibrationReview


def summarize_judge_calibration(
    reviews: Sequence[CalibrationReview], results: Sequence[JudgeResult],
) -> dict[str, Any]:
    """Report agreement against declared reviewers, not legal truth or superiority."""
    by_id = {row.case_id: row for row in reviews}
    if len(reviews) != 32 or len(by_id) != 32 or len({r.case_id for r in results}) != len(
        results
    ) or set(by_id) != {r.case_id for r in results}:
        raise ValueError("Calibration requires exactly 32 unique matching review/result IDs")
    if len({r.family_id for r in reviews}) < 8 or any(
        r.citation_score is None or r.reasoning_score is None or r.conclusion_score is None
        for r in reviews
    ):
        raise ValueError("Calibration requires at least eight families and complete labels")
    errors = [r.case_id for r in results if r.status != JudgeStatus.SCORED or (
        r.strict_success is None
    )]

    def confusion(axis: str) -> dict[str, int]:
        counts = dict.fromkeys(("trueAccept", "trueReject", "falseAccept", "falseReject",
                                "positiveCount", "negativeCount"), 0)
        for result in results:
            review = by_id[result.case_id]
            expected = (int((review.citation_score, review.reasoning_score,
                             review.conclusion_score) == (1, 1, 1)) if axis == "strict"
                        else getattr(review, f"{axis}_score"))
            counts["positiveCount" if expected else "negativeCount"] += 1
            if result.case_id in errors:
                continue
            observed = (result.strict_success if axis == "strict"
                        else getattr(result, f"{axis}_score"))
            key = ("trueAccept" if observed else "falseReject") if expected else (
                "falseAccept" if observed else "trueReject")
            counts[key] += 1
        return counts

    strict = confusion("strict")
    if strict["positiveCount"] != 16 or strict["negativeCount"] != 16:
        raise ValueError("Frozen calibration requires reviewed Strict balance 16/16")
    mismatches = [r.case_id for r in results if r.case_id not in errors and (
        (r.citation_score, r.reasoning_score, r.conclusion_score) !=
        (by_id[r.case_id].citation_score, by_id[r.case_id].reasoning_score,
         by_id[r.case_id].conclusion_score)
    )]
    gate = "INCOMPLETE" if errors else (
        "PASS" if strict["falseAccept"] == 0 and strict["falseReject"] <= 2 else "FAIL")
    return {
        "gate": gate, "totalCount": 32, "evaluationErrorCount": len(errors),
        "evaluationErrorCaseIds": errors, "strict": strict,
        "axes": {axis: confusion(axis) for axis in ("citation", "reasoning", "conclusion")},
        "axisMismatchCaseIds": mismatches,
        "reviewerKinds": dict(Counter(r.reviewer_kind for r in reviews)),
        "humanReviewed": all(r.reviewer_kind == "HUMAN" for r in reviews),
        "familyCount": len({r.family_id for r in reviews}),
        "families": {family: {
            "caseIds": [r.case_id for r in reviews if r.family_id == family],
            "axisMismatchCaseIds": [r.case_id for r in reviews if r.family_id == family
                                    and r.case_id in mismatches],
            "errorCaseIds": [r.case_id for r in reviews if r.family_id == family
                             and r.case_id in errors],
        } for family in sorted({r.family_id for r in reviews})},
        "tolerances": {"strictFalseAcceptMaximum": 0, "strictFalseRejectMaximum": 2,
                       "evaluationErrorsMaximum": 0},
        "heldOut": False, "legalCertification": False,
    }


class CalibrationJournalProvider:
    """Two attempts/input, write-ahead journal; no score-based retries or resume."""

    def __init__(self, provider: JsonChatProvider, journal: Path, *, max_calls: int = 64):
        if not 1 <= max_calls <= 64 or journal.exists():
            raise ValueError("Invalid call budget or existing journal; never overwrite")
        self._provider, self._journal, self._max_calls = provider, journal, max_calls
        self.identity = ""
        self.model = provider.model
        self.call_count = 0
        self._counts: dict[str, int] = {}

    def _append(self, value: dict[str, Any]) -> None:
        with self._journal.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(value, ensure_ascii=False) + "\n")
            stream.flush()
            os.fsync(stream.fileno())

    def complete_json(self, messages: Sequence[ChatMessage]) -> str:
        attempt = self._counts.get(self.identity, 0) + 1
        if not self.identity or attempt > 2 or self.call_count >= self._max_calls:
            raise ValueError("Calibration attempt/call budget cap reached")
        self._counts[self.identity] = attempt
        self.call_count += 1
        base = {"identity": self.identity, "attempt": attempt, "callNumber": self.call_count}
        self._append({**base, "event": "START",
                      "messages": [m.model_dump(mode="json") for m in messages]})
        started = perf_counter()
        outcome: dict[str, Any] = {"status": "INTERRUPTED_OR_UNEXPECTED_FAILURE"}
        try:
            text = self._provider.complete_json(messages)
            outcome = {"status": "RESPONSE", "responseText": text}
            return text
        except ProviderRequestError as error:
            outcome = {"status": "PROVIDER_REQUEST_ERROR", "statusCode": error.status_code}
            raise
        except ProviderResponseError as error:
            outcome = {"status": "PROVIDER_RESPONSE_ERROR", "code": error.code.value,
                       "responseText": error.response_content}
            raise
        finally:
            self._append({**base, "event": "FINISH", "elapsedSeconds": perf_counter() - started,
                          **outcome})


def run_frozen_judge_calibration(
    *, repository_root: Path, frozen_dir: Path, output_dir: Path,
    provider: JsonChatProvider, sources: SourceLookup, confirm_live_api: bool = False,
    allow_delegated_ai: bool = False, progress: Callable[[str], None] | None = None,
    instruction_profile: JudgeInstructionProfile | str = JudgeInstructionProfile.LEGACY,
) -> dict[str, Any]:
    """One immutable run, no automatic resume/rejudging; failures remain in denominator."""
    if not confirm_live_api:
        raise ValueError("Explicit live confirmation is required before calibration")
    if provider.model != "deepseek-flash":
        raise ValueError("Calibration requires the pinned DeepSeek judge model")
    if (getattr(provider, "temperature", None) != 0
            or getattr(provider, "max_tokens", None) != 2048
            or getattr(provider, "thinking", None) != "disabled"):
        raise ValueError("Actual judge provider configuration differs from frozen profile")
    root = repository_root.resolve()
    output = _output(root, output_dir)
    frozen = validate_frozen_calibration(
        repository_root=root, frozen_dir=frozen_dir, sources=sources,
        allow_delegated_ai=allow_delegated_ai,
        instruction_profile=instruction_profile,
    )
    witness_receipt = frozen_dir / 'witness-run.jsonl'
    if JudgeInstructionProfile(instruction_profile) is JudgeInstructionProfile.ANSWER_WITNESS_V3:
        with witness_receipt.open('x', encoding='utf8') as stream:
            json.dump({'event': 'START', 'outputPath': output.relative_to(root).as_posix(),
                       'frozenManifestSha256': _hash(frozen_dir / 'manifest.json')}, stream)
            stream.write('\n')
    output.mkdir(parents=True, exist_ok=False)
    manifest = {
        "status": "RUN_STARTED", "caseCount": 32, "heldOut": False,
        "humanReviewed": frozen.manifest["humanReviewed"],
        "frozenManifestSha256": _hash(frozen_dir / "manifest.json"),
        "judgeProfile": frozen.manifest["judgeProfile"],
        "maxProviderCalls": 64, "maxAttemptsPerInput": 2,
        "reviewBasis": "HUMAN" if frozen.manifest["humanReviewed"] else "USER_DELEGATED_AI",
    }
    with (output / "manifest.json").open("x", encoding="utf-8") as stream:
        json.dump(manifest, stream, ensure_ascii=False, indent=2)
    journal = CalibrationJournalProvider(provider, output / "judge-attempts.jsonl")
    judge = AnswerJudge(journal, sources, max_attempts=2, instruction_profile=instruction_profile,
                        required_claims=frozen.required_claims)
    results: list[JudgeResult] = []
    observed_by_identity: dict[str, JudgeResult] = {}
    started = perf_counter()
    for index, item in enumerate(frozen.inputs, 1):
        identity = judge.input_identity(item)
        journal.identity = identity
        if identity in observed_by_identity:
            result = observed_by_identity[identity].model_copy(update={"case_id": item.case_id})
        else:
            result = judge.evaluate(item)
            observed_by_identity[identity] = result
        results.append(result)
        with (output / "case-results.jsonl").open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(result.model_dump(mode="json", by_alias=True),
                                    ensure_ascii=False) + "\n")
            stream.flush()
            os.fsync(stream.fileno())
        if progress:
            progress(f"{index}/32 {item.case_id}: {result.status}; calls={journal.call_count}")
    validate_frozen_calibration(
        repository_root=root, frozen_dir=frozen_dir, sources=sources,
        allow_delegated_ai=allow_delegated_ai,
        instruction_profile=instruction_profile,
    )
    report = summarize_judge_calibration(frozen.reviews, results)
    report.update(
        providerCalls=journal.call_count, uniqueInputCount=len(observed_by_identity),
        elapsedSeconds=perf_counter() - started,
        frozenManifestSha256=manifest["frozenManifestSha256"],
        judgeProfile=manifest["judgeProfile"],
        reviewBasis=manifest["reviewBasis"],
        measurementStatus="COMPLETE" if report["evaluationErrorCount"] == 0 else "INCOMPLETE",
    )
    with (output / "report.json").open("x", encoding="utf-8") as stream:
        json.dump(report, stream, ensure_ascii=False, indent=2)
    if JudgeInstructionProfile(instruction_profile) is JudgeInstructionProfile.ANSWER_WITNESS_V3:
        with witness_receipt.open('a', encoding='utf8') as stream:
            json.dump({'event': 'FINISH', 'gate': report['gate'],
                       'providerCalls': journal.call_count,
                       'reportSha256': _hash(output / 'report.json')}, stream)
            stream.write('\n')
    return report


def run_conditional_judge_calibration(
    *, repository_root: Path, development_dir: Path, confirmation_dir: Path, output_dir: Path,
    provider: JsonChatProvider, sources: SourceLookup, confirm_live_api: bool = False,
    allow_delegated_ai: bool = False, progress: Callable[[str], None] | None = None,
    instruction_profile: JudgeInstructionProfile | str = (
        JudgeInstructionProfile.EXPLICIT_FRAMEWORK_V2
    ),
) -> dict[str, Any]:
    """One V2 hypothesis: disjoint families frozen first, second batch only after PASS."""
    if not confirm_live_api:
        raise ValueError("Explicit live confirmation is required for both calibration batches")
    root = repository_root.resolve()
    output = _output(root, output_dir)
    profile = JudgeInstructionProfile(instruction_profile)
    if profile not in (JudgeInstructionProfile.EXPLICIT_FRAMEWORK_V2,
                       JudgeInstructionProfile.ANSWER_WITNESS_V3):
        raise ValueError('Conditional calibration requires a versioned development profile')
    cohorts = [validate_frozen_calibration(
        repository_root=root, frozen_dir=directory, sources=sources,
        allow_delegated_ai=allow_delegated_ai, instruction_profile=profile,
    ) for directory in (development_dir, confirmation_dir)]
    if {r.family_id for r in cohorts[0].reviews}.intersection(
        r.family_id for r in cohorts[1].reviews
    ):
        raise ValueError("Confirmation and development families must not overlap")
    snapshots = {name: _hash(directory / "manifest.json") for name, directory in (
        ("development", development_dir), ("confirmation", confirmation_dir))}
    output.mkdir(parents=True, exist_ok=False)
    with (output / "preflight.json").open("x", encoding="utf-8") as stream:
        json.dump({"frozenManifestHashes": snapshots, "maxProviderCalls": 128}, stream, indent=2)
    first = run_frozen_judge_calibration(
        repository_root=root, frozen_dir=development_dir, output_dir=output / "development",
        provider=provider, sources=sources, confirm_live_api=True,
        allow_delegated_ai=allow_delegated_ai, progress=progress, instruction_profile=profile,
    )
    second = None
    if snapshots != {name: _hash(directory / "manifest.json") for name, directory in (
        ("development", development_dir), ("confirmation", confirmation_dir))}:
        raise ValueError("Pre-live freeze snapshot changed; confirmation inference prohibited")
    if first["gate"] == "PASS":
        second = run_frozen_judge_calibration(
            repository_root=root, frozen_dir=confirmation_dir, output_dir=output / "confirmation",
            provider=provider, sources=sources, confirm_live_api=True,
            allow_delegated_ai=allow_delegated_ai, progress=progress, instruction_profile=profile,
        )
    if snapshots != {name: _hash(directory / "manifest.json") for name, directory in (
        ("development", development_dir), ("confirmation", confirmation_dir))}:
        raise ValueError("Pre-live freeze snapshot changed; calibration report prohibited")
    report = {
        "instructionProfile": profile.value, "development": first, "confirmation": second,
        "confirmationStatus": "COMPLETE" if second is not None else "SKIPPED_BY_DEVELOPMENT_GATE",
        "gate": second["gate"] if second is not None else first["gate"],
        "totalProviderCalls": first["providerCalls"] + (second["providerCalls"] if second else 0),
        "maxProviderCalls": 128, "heldOut": False, "automaticPromotion": False,
        "frozenManifestHashes": snapshots,
    }
    with (output / "report.json").open("x", encoding="utf-8") as stream:
        json.dump(report, stream, ensure_ascii=False, indent=2)
    return report
