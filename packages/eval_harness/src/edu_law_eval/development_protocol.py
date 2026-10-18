"""Offline development protocol lock, not human approval or a model evaluation."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from edu_law_eval import retrieval_scoring
from edu_law_eval.answer_judge import JUDGE_PROMPT_SHA256
from edu_law_eval.answer_sample import freeze_answer_sample
from edu_law_eval.common_baseline_workflow import COMMON_WORKFLOW_PROFILE
from edu_law_eval.development_quality_check import load_candidate_cases
from edu_law_eval.judge_provider import JUDGE_MAX_TOKENS, JUDGE_MODEL

_GROUNDED_TYPES = frozenset({"DIRECT", "SYNTHESIS_COMPARISON", "SCENARIO_CALCULATION"})
_METHODS = ("B1_DENSE", "B2_HYBRID", "B3_GRAPH", "ADAPTIVE")


def _encoded(value: Mapping[str, Any]) -> bytes:
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8")


def _preserve_or_create(path: Path, content: bytes) -> None:
    if path.exists():
        if not path.is_file() or path.read_bytes() != content:
            raise ValueError("Frozen protocol inputs differ; use a new output directory")
        return
    with path.open("xb") as stream:
        stream.write(content)


def freeze_development_protocol(
    *,
    repository_root: Path,
    candidate_path: Path,
    protocol_path: Path,
    output_dir: Path,
    size: int = 50,
    seed: int = 20261008,
) -> dict[str, Any]:
    """Reuse metadata-only sampling and pin eligible sets before inspecting outcomes.

    The lock is reproducibility evidence, not final protocol approval. It does not
    read environment variables, credentials, answer results or model providers.
    """
    root = repository_root.resolve()
    source, protocol, output = (
        candidate_path.resolve(),
        protocol_path.resolve(),
        output_dir.resolve(),
    )
    if not output.is_relative_to(root / "tmp") or output == root / "tmp":
        raise ValueError("Protocol artifacts must be a run directory under repository tmp/")
    if not source.is_relative_to(root) or source.suffix != ".json" or not source.is_file():
        raise ValueError("Candidate source must be a repository JSON file")
    if not protocol.is_relative_to(root) or protocol.suffix != ".md" or not protocol.is_file():
        raise ValueError("Protocol input must be a repository Markdown document")
    if output.exists():
        allowed = {"sample", "protocol.md", "protocol-manifest.json"}
        if not output.is_dir() or any(path.name not in allowed for path in output.iterdir()):
            raise ValueError("Protocol directory contains unexpected files/results")
        sample_dir = output / "sample"
        if sample_dir.exists() and (
            not sample_dir.is_dir()
            or any(
                path.name not in {"sample.json", "sample-manifest.json"}
                for path in sample_dir.iterdir()
            )
        ):
            raise ValueError("Sample directory contains unexpected files/results")
    sample_manifest = freeze_answer_sample(
        repository_root=root,
        candidate_path=source,
        output_dir=output / "sample",
        size=size,
        seed=seed,
    )
    cases = load_candidate_cases(output / "sample/sample.json")
    grounded = [case["caseId"] for case in cases if case["caseType"] in _GROUNDED_TYPES]
    non_grounded = [case["caseId"] for case in cases if case["caseType"] not in _GROUNDED_TYPES]
    protocol_bytes = protocol.read_bytes()
    scorer_file = Path(retrieval_scoring.__file__)
    manifest: dict[str, Any] = {
        "schemaVersion": "development-protocol-lock-v1",
        "status": "DEVELOPMENT_PROTOCOL_PENDING_REVIEW",
        "heldOut": False,
        "humanReviewed": False,
        "sourcePath": source.relative_to(root).as_posix(),
        "sourceSha256": sample_manifest["sourceSha256"],
        "sampleSha256": sample_manifest["sampleSha256"],
        "protocolPath": protocol.relative_to(root).as_posix(),
        "protocolSha256": hashlib.sha256(protocol_bytes).hexdigest(),
        "seed": seed,
        "allocation": sample_manifest["allocation"],
        "coverage": sample_manifest["coverage"],
        "caseIds": sample_manifest["caseIds"],
        "familyIds": [case["questionFamilyId"] for case in cases],
        "caseMetadata": [
            {key: case[key] for key in ("caseId", "questionFamilyId", "caseType")} for case in cases
        ],
        "groundedEligibleIds": grounded,
        "nonGroundedIds": non_grounded,
        "denominators": {
            "allCases": len(cases),
            "grounded": len(grounded),
            "nonGrounded": len(non_grounded),
        },
        "methods": list(_METHODS),
        "optionalAblation": "HIERARCHY_ONLY",
        "scorerVersion": retrieval_scoring.METRIC_PROTOCOL_VERSION,
        "scorerSha256": hashlib.sha256(scorer_file.read_bytes()).hexdigest(),
        "judgePromptSha256": JUDGE_PROMPT_SHA256,
        "answerStage": "POST_VERIFIER",
        "secondaryAnswerStage": "PRE_VERIFIER",
        "queryProfile": {
            "provider": "EMPIRIOLABS",
            "model": "qwen3-5-4b",
            "revision": None,
            "temperature": 0,
            "thinking": False,
            "webSearch": False,
            "timeoutSeconds": 240,
            "maxTokens": {
                "decision": 1024,
                "fast": 8192,
                "deep": 16384,
                "planner": 1024,
                "rerank": 2048,
                "support": 4096,
            },
            "transportRetries": 0,
            "contextBytes": 36000,
            "profileStatus": "PLANNED_COMMON_CONDITION_NOT_ENV_VERIFICATION",
        },
        "judgeProfile": {
            "provider": "DEEPSEEK_API",
            "model": JUDGE_MODEL,
            "revision": None,
            "temperature": 0,
            "maxTokens": JUDGE_MAX_TOKENS,
        },
        "unitAuditStatus": "PENDING_T115",
        "commonWorkflowProfile": dict(COMMON_WORKFLOW_PROFILE),
        "exposureLedger": {
            "sourceExposure": "CONSERVATIVE_ENTIRE_SOURCE_DEVELOPMENT",
            "knownUse": "T95-T104 and earlier development; not independent test",
        },
        "failurePolicy": "Keep all method/case pairs and grounded workflow errors; "
        "judge failures mean INCOMPLETE, not model failures or dropped cases",
    }
    encoded = _encoded(manifest)
    # Check all existing artifacts before writing any new protocol artifact.
    for path, content in (
        (output / "protocol.md", protocol_bytes),
        (output / "protocol-manifest.json", encoded),
    ):
        if path.exists() and (not path.is_file() or path.read_bytes() != content):
            raise ValueError("Frozen protocol inputs differ; use a new output directory")
    _preserve_or_create(output / "protocol.md", protocol_bytes)
    _preserve_or_create(output / "protocol-manifest.json", encoded)
    return manifest


def validate_run_pairs(
    manifest: Mapping[str, Any],
    pairs: Sequence[tuple[str, str]],
) -> None:
    """Failures still need a row: missing, duplicate and unexpected pairs are errors."""
    expected = {(method, case) for method in manifest["methods"] for case in manifest["caseIds"]}
    if len(pairs) != len(set(pairs)) or set(pairs) != expected:
        raise ValueError("Run pairs do not match the frozen method/case Cartesian product")
