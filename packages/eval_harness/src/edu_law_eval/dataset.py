from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path

from pydantic import Field

from edu_law_eval.contracts import (
    EvaluationCase,
    EvaluationModel,
    EvaluationSplit,
    ExpectedRoute,
    ReviewStatus,
)
from edu_law_eval.leakage import normalize_question


class DatasetManifest(EvaluationModel):
    schema_version: str = "1.0"
    dataset_id: str = Field(min_length=1)
    version: str = Field(pattern=r"^\d+\.\d+\.\d+$")
    split: EvaluationSplit
    data_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    clean_tree_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    case_count: int = Field(ge=1)
    review_status: ReviewStatus
    route_counts: dict[str, int]
    behavior_counts: dict[str, int]


class ReviewedDataset(EvaluationModel):
    manifest: DatasetManifest
    cases: tuple[EvaluationCase, ...]


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while chunk := stream.read(1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


def _load_cases(path: Path) -> tuple[EvaluationCase, ...]:
    cases: list[EvaluationCase] = []
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            cases.append(EvaluationCase.model_validate_json(line))
        except ValueError as exc:
            raise ValueError(f"invalid evaluation case at line {line_number}") from exc
    return tuple(cases)


def _clean_tree_node_ids(clean_tree_path: Path) -> set[str]:
    payload = json.loads(clean_tree_path.read_text(encoding="utf-8"))
    if payload.get("status") != "PUBLISHED_CLEAN":
        raise ValueError("development data requires a PUBLISHED_CLEAN tree")
    return {
        node["nodeId"]
        for document in payload.get("documents", [])
        for node in document.get("nodes", [])
    }


def load_reviewed_dataset(
    *, data_path: Path, manifest_path: Path, clean_tree_path: Path
) -> ReviewedDataset:
    manifest = DatasetManifest.model_validate_json(manifest_path.read_text(encoding="utf-8"))
    if _sha256(data_path) != manifest.data_sha256:
        raise ValueError("development data SHA-256 does not match manifest")
    if _sha256(clean_tree_path) != manifest.clean_tree_sha256:
        raise ValueError("clean Tree SHA-256 does not match development manifest")
    cases = _load_cases(data_path)
    if len(cases) != manifest.case_count:
        raise ValueError("development case count does not match manifest")
    if any(case.split is not manifest.split for case in cases):
        raise ValueError("evaluation case split does not match manifest")
    if manifest.review_status is not ReviewStatus.REVIEWED or any(
        case.review_status is not ReviewStatus.REVIEWED for case in cases
    ):
        raise ValueError("development dataset must be fully reviewed")

    case_ids = [case.case_id for case in cases]
    questions = [normalize_question(case.question) for case in cases]
    if len(case_ids) != len(set(case_ids)):
        raise ValueError("development dataset contains duplicate case IDs")
    if len(questions) != len(set(questions)):
        raise ValueError("development dataset contains duplicate questions")

    known_nodes = _clean_tree_node_ids(clean_tree_path)
    referenced_nodes = {
        node_id
        for case in cases
        for node_id in (
            *case.required_evidence_node_ids,
            *case.acceptable_evidence_node_ids,
        )
    }
    unknown_nodes = sorted(referenced_nodes - known_nodes)
    if unknown_nodes:
        raise ValueError(f"development evidence references unknown nodes: {unknown_nodes}")

    route_counts = Counter(
        case.expected_route.value if case.expected_route is not None else "NONE" for case in cases
    )
    behavior_counts = Counter(case.behavior.value for case in cases)
    manifest_route_counts = Counter(
        {
            (ExpectedRoute(key).value if key != "NONE" else key): count
            for key, count in manifest.route_counts.items()
        }
    )
    if route_counts != manifest_route_counts:
        raise ValueError("route counts do not match development manifest")
    if dict(behavior_counts) != manifest.behavior_counts:
        raise ValueError("behavior counts do not match development manifest")
    return ReviewedDataset(manifest=manifest, cases=cases)


__all__ = ["DatasetManifest", "ReviewedDataset", "load_reviewed_dataset"]
