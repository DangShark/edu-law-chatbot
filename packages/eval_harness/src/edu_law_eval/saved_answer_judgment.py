"""Lineage-locked judge-only evaluation of immutable full-answer artifacts."""

from __future__ import annotations

import hashlib
import json
import os
import stat
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from edu_law_rag.providers.chat import (
    ChatMessage,
    DeepSeekOpenAIChatClient,
    JsonChatProvider,
    ProviderRequestError,
    ProviderResponseCode,
    ProviderResponseError,
)
from edu_law_rag.retrieval.contracts import Evidence
from edu_law_rag.workflow.contracts import WorkflowResponseAdapter
from edu_law_rag.workflow.runtime import bookrag_sources

from edu_law_eval.answer_comparison import VARIANT_ROUTES, summarize_answer_comparison
from edu_law_eval.answer_judge import AnswerJudge, JudgeInput, JudgeResult
from edu_law_eval.benchmark_paths import resolve_recorded_path
from edu_law_eval.development_quality_check import (
    JUDGE_CONTEXT_POLICY,
    load_candidate_cases,
    make_candidate_judge_input,
)
from edu_law_eval.judge_provider import judge_config_manifest, make_deepseek_judge_settings
from edu_law_eval.retrieval_comparison import GROUNDED_TYPES, _manifest, _write_json

_MAX_ATTEMPTS = 2
_OUTPUT_FILES = (
    "manifest.json",
    "manifest.json.tmp",
    "groups.jsonl",
    "judge-attempts.jsonl",
    "cases.jsonl",
    "cases.jsonl.tmp",
    "report.json",
    "report.json.tmp",
)


def _safe_artifact_file(path: Path, directory: Path, *, required: bool = False) -> None:
    if path.is_symlink() or path.resolve().parent != directory:
        raise ValueError("Artifact file is an unsafe path alias")
    if path.exists():
        metadata = path.stat()
        if (
            not stat.S_ISREG(metadata.st_mode)
            or metadata.st_nlink != 1
            or getattr(metadata, "st_file_attributes", 0)
            & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)
        ):
            raise ValueError("Artifact file must be regular and have no links")
    elif required:
        raise ValueError("Required artifact file is missing")


def _safe_outputs(output: Path) -> None:
    for name in _OUTPUT_FILES:
        _safe_artifact_file(output / name, output)


def _hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _repository_file(root: Path, relative: str) -> Path:
    path = resolve_recorded_path(root, relative).resolve()
    if not path.is_relative_to(root) or not path.is_file() or path.name.startswith(".env"):
        raise ValueError("Artifact references an invalid repository input")
    return path


def _read_journal(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    values = [
        json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()
    ]
    if not all(isinstance(value, dict) for value in values):
        raise ValueError("Journal records must be JSON objects")
    return values


def _append(path: Path, record: dict[str, Any]) -> None:
    _safe_artifact_file(path, path.parent)
    with path.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(record, ensure_ascii=False) + "\n")
        stream.flush()
        os.fsync(stream.fileno())


class _JournaledProvider:
    """Save bounded judge attempts, without credentials or provider exception text."""

    def __init__(self, provider: JsonChatProvider, journal: Path) -> None:
        self._provider = provider
        self._journal = journal
        self.identity = ""
        self.model = provider.model
        self.replay_only = False
        self._receipts: dict[str, list[dict[str, Any]]] = {}
        self._positions: dict[str, int] = {}
        self._starts: dict[str, int] = {}

    @property
    def attempt_count(self) -> int:
        return sum(self._starts.values())

    def restore(self, identities: set[str]) -> None:
        """Replay durable receipts; an unknown in-flight request consumes its attempt."""
        starts: dict[tuple[str, int], dict[str, Any]] = {}
        finishes: dict[tuple[str, int], dict[str, Any]] = {}
        for record in _read_journal(self._journal):
            identity, attempt = record.get("groupIdentity"), record.get("attemptId")
            if (
                identity not in identities
                or type(attempt) is not int
                or not 1 <= attempt <= _MAX_ATTEMPTS
            ):
                raise ValueError("Invalid judge-attempt identity or budget")
            key = (identity, attempt)
            if record.get("event") == "START":
                if key in starts or attempt != self._starts.get(identity, 0) + 1:
                    raise ValueError("Duplicate or nonsequential judge attempt")
                starts[key] = record
                self._starts[identity] = attempt
            elif record.get("event") == "FINISH":
                if key not in starts or key in finishes:
                    raise ValueError("Judge receipt has no unique start")
                status = record.get("status")
                if status == "RESPONSE":
                    if not isinstance(record.get("responseText"), str):
                        raise ValueError("Judge response receipt is malformed")
                elif status == "PROVIDER_REQUEST_ERROR":
                    code = record.get("statusCode")
                    if code is not None and (type(code) is not int or not 100 <= code <= 599):
                        raise ValueError("Judge provider status receipt is malformed")
                elif status == "PROVIDER_RESPONSE_ERROR":
                    code = record.get("code")
                    if not isinstance(code, str):
                        raise ValueError("Judge provider response-code receipt is malformed")
                    ProviderResponseCode(code)
                elif status != "INTERRUPTED":
                    raise ValueError("Unknown judge receipt status")
                finishes[key] = record
            else:
                raise ValueError("Unknown judge-attempt event")
        for key in starts:
            if key not in finishes:
                identity, attempt = key
                receipt = {
                    "event": "FINISH",
                    "groupIdentity": identity,
                    "attemptId": attempt,
                    "status": "INTERRUPTED",
                    "finishedAtUtc": datetime.now(UTC).isoformat(),
                }
                _append(self._journal, receipt)
                finishes[key] = receipt
            self._receipts.setdefault(key[0], []).append(finishes[key])

    @staticmethod
    def _replay(record: dict[str, Any]) -> str:
        if record["status"] == "RESPONSE":
            return str(record["responseText"])
        if record["status"] == "PROVIDER_RESPONSE_ERROR":
            raise ProviderResponseError(
                "Saved judge provider response failure", code=ProviderResponseCode(record["code"])
            )
        raise ProviderRequestError(
            "Saved failed or interrupted judge attempt", status_code=record.get("statusCode")
        )

    def complete_json(self, messages: Sequence[ChatMessage]) -> str:
        position = self._positions.get(self.identity, 0)
        receipts = self._receipts.get(self.identity, [])
        if position < len(receipts):
            self._positions[self.identity] = position + 1
            return self._replay(receipts[position])
        if self.replay_only:
            raise ValueError("Cached judge result has no sufficient durable receipts")
        attempt = self._starts.get(self.identity, 0) + 1
        if attempt > _MAX_ATTEMPTS:
            raise ValueError("Judge input has exhausted its durable attempt budget")
        _append(
            self._journal,
            {
                "event": "START",
                "groupIdentity": self.identity,
                "attemptId": attempt,
                "startedAtUtc": datetime.now(UTC).isoformat(),
            },
        )
        self._starts[self.identity] = attempt
        record: dict[str, Any] = {
            "event": "FINISH",
            "groupIdentity": self.identity,
            "attemptId": attempt,
        }
        try:
            response = self._provider.complete_json(messages)
        except ProviderRequestError as exc:
            record.update(status="PROVIDER_REQUEST_ERROR", statusCode=exc.status_code)
            _append(self._journal, record)
            raise
        except ProviderResponseError as exc:
            record.update(status="PROVIDER_RESPONSE_ERROR", code=exc.code.value)
            _append(self._journal, record)
            raise
        record.update(status="RESPONSE", responseText=response)
        _append(self._journal, record)
        return response


def run_saved_answer_judgment(
    *,
    repository_root: Path,
    source_dir: Path,
    output_dir: Path,
    env_path: Path | None = None,
) -> dict[str, Any]:
    """Rejudge all distinct inputs once; never construct the Qwen workflow."""
    root = repository_root.resolve()
    source = source_dir.resolve()
    output = output_dir.resolve()
    if (
        not source.is_relative_to(root / "tmp")
        or not source.is_dir()
        or not output.is_relative_to(root / "tmp")
        or output.is_relative_to(source)
        or source.is_relative_to(output)
    ):
        raise ValueError("Distinct source/output artifact directories must stay under tmp/")
    if output.exists() and (
        not output.is_dir() or not (output / "manifest.json").exists() and any(output.iterdir())
    ):
        raise ValueError("Existing artifact directory lacks its checkpoint manifest")
    _safe_outputs(output)
    for name in ("manifest.json", "cases.jsonl"):
        _safe_artifact_file(source / name, source, required=True)
    parent = json.loads((source / "manifest.json").read_text(encoding="utf-8"))
    if parent.get("evaluation") != "FULL_ANSWER_COMMON_GUARDS_V1":
        raise ValueError("Source must be a full-answer common-guards comparison")
    if set(parent.get("variants", ())) != set(VARIANT_ROUTES):
        raise ValueError("Source variants do not match the three answer conditions")
    frozen: dict[str, str] = {}
    candidates = []
    explicit_candidate = (_repository_file(root, parent["candidatePath"])
                          if parent.get("candidatePath") else None)
    for relative, expected in parent["inputHashes"].items():
        path = _repository_file(root, relative)
        if (path == explicit_candidate
            or explicit_candidate is None and path.is_relative_to(root / "data/benchmarks")):
            candidates.append(path)
        if path.is_relative_to(root / "packages/eval_harness/src"):
            continue
        if _hash(path) != expected:
            raise ValueError(f"Frozen source input differs: {relative}")
        frozen[relative] = expected
    if len(candidates) != 1:
        raise ValueError("Source must identify exactly one candidate dataset")
    candidate = candidates[0]
    cases = load_candidate_cases(candidate)
    if (
        not cases
        or any(case["caseType"] not in (GROUNDED_TYPES | (
            {"CLARIFICATION", "INSUFFICIENT_EVIDENCE"} if parent.get("includeNonGrounded")
            else set())) for case in cases)
        or [case["caseId"] for case in cases] != parent["caseIds"]
    ):
        raise ValueError("Source candidate cases differ from the frozen manifest")
    by_case = {case["caseId"]: case for case in cases}
    current_hashes = _manifest(root, candidate, cases, include_hybrid=True,
        include_non_grounded=bool(parent.get("includeNonGrounded")))["inputHashes"]
    current_frozen = {
        relative: value
        for relative, value in current_hashes.items()
        if not (root / relative).resolve().is_relative_to(root / "packages/eval_harness/src")
    }
    if current_frozen != frozen:
        raise ValueError("Frozen runtime input set differs from source manifest")
    originals = _read_journal(source / "cases.jsonl")
    allowed = {(case["caseId"], variant) for case in cases for variant in VARIANT_ROUTES}
    keys = [(record["caseId"], record["variant"]) for record in originals]
    if len(keys) != len(allowed) or set(keys) != allowed:
        raise ValueError("Source answer pairs are incomplete, duplicate or unknown")
    inputs: list[JudgeInput] = []
    for record in originals:
        case = by_case[record["caseId"]]
        response = WorkflowResponseAdapter.validate_python(record["workflowResponse"])
        evidence = tuple(Evidence.model_validate(item) for item in record["finalContext"])
        item = make_candidate_judge_input(case=case, response=response, evidence=evidence)
        if (
            record["question"] != case["question"]
            or record["actualResponseType"] != response.type
            or record["expectedBehavior"] != item.expected_behavior.value
            or record["judgeContextPolicy"] != JUDGE_CONTEXT_POLICY
            or record["judgeContextEvidenceIds"]
            != [entry.evidence_id for entry in item.retrieved_evidence]
        ):
            raise ValueError("Saved answer or judge-context boundary differs")
        original_score = JudgeResult.model_validate(record["judgeScore"])
        if original_score.case_id != item.case_id or original_score.stage != item.stage:
            raise ValueError("Saved judge metadata differs")
        inputs.append(item)
    if env_path is not None:
        configured = env_path.resolve()
        if not configured.is_relative_to(root) or not configured.is_file():
            raise ValueError("Environment configuration must be a repository file")
        load_dotenv(configured, override=False)
    settings = make_deepseek_judge_settings(os.environ)
    judge_config = judge_config_manifest(settings).model_dump(mode="json", by_alias=True)
    if judge_config != parent["judge"]:
        raise ValueError("Judge model, prompt or settings differ from source run")
    sources = bookrag_sources(root)
    provider = DeepSeekOpenAIChatClient(settings)
    try:
        output.mkdir(parents=True, exist_ok=True)
        recorded_provider = _JournaledProvider(provider, output / "judge-attempts.jsonl")
        judge = AnswerJudge(recorded_provider, sources)
        identities = [judge.input_identity(item) for item in inputs]
        distinct: dict[str, JudgeInput] = {}
        for identity, item in zip(identities, inputs, strict=True):
            distinct.setdefault(identity, item)
        manifest = {
            "evaluation": "SAVED_ANSWER_CONSISTENT_INPUT_JUDGE_V1",
            "sourceDirectory": str(source.relative_to(root)),
            "sourceArtifactHashes": {
                name: _hash(source / name) for name in ("manifest.json", "cases.jsonl")
            },
            "candidatePath": candidate.relative_to(root).as_posix(),
            "originalInputHashes": parent["inputHashes"],
            "frozenInputHashes": frozen,
            "evaluatorInputHashes": {
                str(path.relative_to(root)): _hash(path)
                for path in sorted((root / "packages/eval_harness/src").rglob("*.py"))
            },
            "judge": judge_config,
            "caseIds": parent["caseIds"],
            "variants": list(VARIANT_ROUTES),
            "inputIdentities": identities,
            "policy": {
                "identity": "Exact system/user judge prompt with canonical citation metadata",
                "scoring": "One bounded evaluation per distinct input, all conditions included",
                "context": JUDGE_CONTEXT_POLICY,
                "workflowCalls": 0,
                "maxAttemptsPerInput": _MAX_ATTEMPTS,
                "recovery": "Replay durable receipts; interrupted requests consume attempt budget",
                "candidateStatus": "CANDIDATE_UNREVIEWED_DEVELOPMENT_ONLY",
            },
        }
        manifest_path = output / "manifest.json"
        if manifest_path.exists():
            if json.loads(manifest_path.read_text(encoding="utf-8")) != manifest:
                raise ValueError("Judge checkpoint lineage/inputs differ; use a new directory")
        else:
            _safe_outputs(output)
            _write_json(manifest_path, manifest)
        recorded_provider.restore(set(distinct))
        groups_path = output / "groups.jsonl"
        saved_groups = _read_journal(groups_path)
        scores: dict[str, JudgeResult] = {}
        for group in saved_groups:
            identity = group["inputIdentity"]
            if identity not in distinct or identity in scores:
                raise ValueError("Checkpoint group identity is unknown or duplicated")
            score = JudgeResult.model_validate(group["judgeScore"])
            representative = distinct[identity]
            if score.case_id != representative.case_id or score.stage != representative.stage:
                raise ValueError("Checkpoint group metadata differs")
            recorded_provider.identity = identity
            recorded_provider.replay_only = True
            try:
                replayed = judge.evaluate(representative)
            finally:
                recorded_provider.replay_only = False
            if replayed != score:
                raise ValueError("Checkpoint judge score differs from its durable receipts")
            scores[identity] = score

        def write_report() -> dict[str, Any]:
            _safe_outputs(output)
            records = [
                {
                    **original,
                    "judgeScore": scores[identity]
                    .model_copy(update={"case_id": item.case_id, "stage": item.stage})
                    .model_dump(mode="json", by_alias=True),
                }
                for original, item, identity in zip(originals, inputs, identities, strict=True)
                if identity in scores
            ]
            temporary = output / "cases.jsonl.tmp"
            temporary.write_text(
                "".join(json.dumps(record, ensure_ascii=False) + "\n" for record in records),
                encoding="utf-8",
            )
            temporary.replace(output / "cases.jsonl")
            report = {
                "manifest": manifest,
                "sourceArtifactHashes": manifest["sourceArtifactHashes"],
                "uniqueJudgeInputs": len(distinct),
                "completedJudgeInputs": len(scores),
                "completedRecords": len(records),
                "groups": [
                    {
                        "inputIdentity": identity,
                        "judgeScore": score.model_dump(mode="json", by_alias=True),
                        "recordCount": identities.count(identity),
                    }
                    for identity, score in scores.items()
                ],
                "variants": summarize_answer_comparison(records, len(cases)),
                "workflowCalls": 0,
                "judgeAttemptCount": recorded_provider.attempt_count,
            }
            _write_json(output / "report.json", report)
            return report

        for identity, item in distinct.items():
            if identity in scores:
                continue
            recorded_provider.identity = identity
            score = judge.evaluate(item)
            _append(
                groups_path,
                {
                    "inputIdentity": identity,
                    "judgeScore": score.model_dump(mode="json", by_alias=True),
                },
            )
            scores[identity] = score
            write_report()
            print(f"Judge inputs {len(scores)}/{len(distinct)}: {score.status}", flush=True)
        return write_report()
    finally:
        provider.close()


__all__ = ["run_saved_answer_judgment"]
