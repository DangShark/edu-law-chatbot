"""Read-only canonical validation of saved three-method retrieval contexts."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from edu_law_rag.retrieval.contracts import Evidence
from edu_law_rag.workflow.runtime import hierarchical_rag_sources

from edu_law_eval.development_quality_check import evidence_requirement_groups
from edu_law_eval.retrieval_comparison import GROUNDED_TYPES, visible_context
from edu_law_eval.retrieval_scoring import (
    EvidenceRequirementGroup,
    FinalContextUnit,
    score_retrieval_case,
)

METHODS = ("HIERARCHICAL_RAG_ONLY", "ADAPTIVE", "HYBRID_ONLY")


@dataclass(frozen=True)
class SavedContext:
    record: dict[str, Any]
    evidence: tuple[Evidence, ...]
    units: tuple[FinalContextUnit, ...]
    groups: tuple[EvidenceRequirementGroup, ...]


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verified_saved_contexts(root: Path, candidates: Path, source: Path) -> tuple[SavedContext, ...]:
    root, candidates, source = root.resolve(), candidates.resolve(), source.resolve()
    if not candidates.is_relative_to(root) or not source.is_relative_to(root / "tmp"):
        raise ValueError("Saved inputs must stay in repository; source under tmp")
    manifest = json.loads((source / "manifest.json").read_text(encoding="utf-8"))
    for name, expected in manifest["inputHashes"].items():
        relative = name.replace("\\", "/")
        path = (root / relative).resolve()
        if (relative.startswith(("data/", "configs/retrieval/")) or path == candidates) and (
            not path.is_relative_to(root) or sha256(path) != expected
        ):
            raise ValueError("Frozen corpus/config inputs differ")
    raw_cases = json.loads(candidates.read_text(encoding="utf-8"))
    if len({case["caseId"] for case in raw_cases}) != len(raw_cases):
        raise ValueError("Duplicate candidate IDs")
    cases = {
        case["caseId"]: case
        for case in raw_cases
        if case["caseType"] in GROUNDED_TYPES
    }
    latest = {
        (record["caseId"], record["variant"]): record
        for line in (source / "cases.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip() and (record := json.loads(line))
    }
    if set(latest) != {(key, method) for key in cases for method in METHODS}:
        raise ValueError("Saved source needs every grounded case and all three methods")
    sources = hierarchical_rag_sources(root)
    output = []
    for (case_id, _), record in latest.items():
        case = cases[case_id]
        if record["status"] != "READY" or record["question"] != case["question"]:
            raise ValueError("Saved source status/question differs")
        evidence = tuple(Evidence.model_validate(item) for item in record["evidence"])
        units = visible_context(evidence, sources)
        groups = tuple(evidence_requirement_groups(case))
        score = score_retrieval_case(groups, units).model_dump(mode="json", by_alias=True)
        if (
            score != record["score"]
            or [u.model_dump(mode="json", by_alias=True) for u in units] != record["scoringContext"]
        ):
            raise ValueError("Saved canonical context/score differs")
        if sum(len(e.text.encode()) for e in evidence) != record["textBytes"]:
            raise ValueError("Saved text budget differs")
        output.append(SavedContext(record, evidence, units, groups))
    return tuple(output)
