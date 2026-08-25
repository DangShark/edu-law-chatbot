from __future__ import annotations

import hashlib
import json
from pathlib import Path

from edu_law_eval.hierarchical_pilot import PairedHierarchicalPilotReport

REPO_ROOT = Path(__file__).resolve().parents[3]


def _sha256(relative_path: str) -> str:
    return hashlib.sha256((REPO_ROOT / relative_path).read_bytes()).hexdigest()


def test_r2_lock_matches_reviewed_pilot_and_all_behavioral_inputs() -> None:
    lock = json.loads(
        (REPO_ROOT / "configs/retrieval/r2-lock-v1.json").read_text(
            encoding="utf-8"
        )
    )
    report = PairedHierarchicalPilotReport.model_validate_json(
        (REPO_ROOT / "data/reports/hierarchical-rag-pilot.json").read_text(
            encoding="utf-8"
        )
    )
    expected_paths = {
        "cleanTreeSha256": "data/processed/clean-tree.json",
        "developmentDataSha256": "data/benchmarks/development-v1.jsonl",
        "developmentManifestSha256": "data/benchmarks/development-v1.manifest.json",
        "standardConfigSha256": "configs/retrieval/standard-v1.yaml",
        "hierarchicalConfigSha256": "configs/retrieval/hierarchical-v1.yaml",
        "traversalConfigSha256": "configs/graph/traversal-v1.yaml",
        "treeExpansionConfigSha256": "configs/retrieval/tree-expansion-v1.yaml",
        "graphSha256": "data/processed/clean-graph.json",
        "mappingSha256": "data/processed/entity-tree-mapping.json",
        "indexManifestSha256": "data/indexes/standard-v1/manifest.json",
        "pilotReportSha256": "data/reports/hierarchical-rag-pilot.json",
        "pilotReviewSha256": "docs/status/r2-pilot-review.md",
    }

    assert lock["status"] == "LOCKED"
    assert lock["benchmarkPolicy"] == "TEST_ONLY_NO_TUNING_AFTER_R2"
    assert lock["resultSignatureSha256"] == report.result_signature_sha256
    assert lock["implementationSha256"] == report.implementation_sha256
    assert {
        name: _sha256(path) for name, path in expected_paths.items()
    } == lock["artifacts"]
