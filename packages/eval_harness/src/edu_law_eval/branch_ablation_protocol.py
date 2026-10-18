"""Credential-free, exclusive protocol freeze for the approved branch diagnostic."""

from __future__ import annotations

import json
import random
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from edu_law_rag.workflow.runtime import load_bookrag_config

from edu_law_eval.baseline_comparison import _digest, _inputs_unchanged, _write_new
from edu_law_eval.baseline_inventory import BaselinePaths, audit_baseline_inventory
from edu_law_eval.branch_ablation import VARIANTS, ablation_pairs
from edu_law_eval.development_protocol import freeze_development_protocol
from edu_law_eval.development_quality_check import load_candidate_cases

PROTOCOL_DIR = "tmp/t121a/protocol-20261014"
PROTOCOL_DOC = "docs/evaluation/branch-contribution-protocol-v1.md"
APPROVAL = "docs/decisions/0087-branch-contribution-live-protocol.md"
SOURCE_ROOTS = tuple(f"packages/{p}/src" for p in (
    "rag_engine", "eval_harness", "query_api", "data_pipeline",
)) + ("apps/api",)
POLICY = {"smokeMaxCalls": 256, "developmentMaxCalls": 6400, "judgeMaxCalls": 720,
          "maxCallsPerWorkflow": 32, "maxSeconds": 28800}
SAMPLE_SHA = "3dc93dd7079490397c220c248deef137b78265c7ad3159d9094501523526d7fb"


@dataclass(frozen=True)
class BranchLayout:
    experiment: str
    protocol_dir: str
    protocol_doc: str
    approval: str
    output_root: str
    date: str

    @property
    def batch_dirs(self) -> dict[str, str]:
        return {batch: f"{self.output_root}/{batch.lower()}-{self.date}"
                for batch in ("SMOKE", "DEVELOPMENT")}

    @property
    def summary_path(self) -> str:
        return f"{self.output_root}/summary-{self.date}.json"


def branch_layout(experiment: str | None) -> BranchLayout:
    """Only approved identities, never caller-selected paths or renewed budgets."""
    if experiment is None:
        return BranchLayout("T121A", PROTOCOL_DIR, PROTOCOL_DOC, APPROVAL,
                            "tmp/t121a", "20261014")
    if experiment == "T132C":
        return BranchLayout("T132C", "tmp/t132c/protocol-20261015",
            "docs/evaluation/t132c-branch-contribution-v1.md",
            "docs/decisions/0094-current-data-branch-contribution-measurement.md",
            "tmp/t132c", "20261015")
    raise ValueError("Unknown branch experiment")


def branch_review_pairs(cases: Sequence[Mapping[str, Any]]) -> list[dict[str, str]]:
    ids = sorted(str(case["caseId"]) for case in cases)
    if len(ids) != 50 or len(set(ids)) != 50:
        raise ValueError("Source review requires the frozen development50")
    rng = random.Random(20261015)
    return [{"caseId": case_id, "method": method}
            for method in VARIANTS for case_id in rng.sample(ids, 6)]


def authored_inputs(root: Path, extra_files: tuple[Path, ...] = ()) -> dict[str, str]:
    root = root.resolve()
    for name in (*SOURCE_ROOTS, "configs"):
        directory = root / name
        if directory.is_symlink() or any(path.is_symlink() for path in directory.rglob("*")):
            raise ValueError("Symlinked authored source directory or file")
    files = [p for name in SOURCE_ROOTS for p in (root / name).rglob("*.py")]
    files.extend(p for p in (root / "configs").rglob("*") if p.suffix in {".json", ".yaml", ".yml"})
    files.extend(extra_files)
    result = {}
    for path in files:
        path = path if path.is_absolute() else root / path
        if (path.is_symlink() or not path.resolve().is_relative_to(root)
                or path.name.startswith(".env") or not path.is_file()):
            raise ValueError("Unsafe or missing authored freeze input")
        result[str(path.resolve())] = _digest(path)
    return dict(sorted(result.items()))


def validate_branch_protocol(root: Path, *, experiment: str | None = None) -> dict[str, Any]:
    root = root.resolve()
    layout = branch_layout(experiment)
    directory = root / layout.protocol_dir
    if directory.is_symlink() or not directory.resolve().is_relative_to(root / "tmp"):
        raise ValueError("Unsafe branch protocol directory")
    manifest: dict[str, Any] = json.loads(
        (directory / "freeze.json").read_text(encoding="utf-8"))
    if manifest.get("policy") != POLICY or manifest.get("variants") != list(VARIANTS):
        raise ValueError("Branch policy/variant drift")
    if not _inputs_unchanged(manifest):
        raise ValueError("Branch input drift")
    authored = authored_inputs(root)
    if authored != manifest["authoredInputHashes"]:
        raise ValueError("Branch authored file-set drift")
    required = (
        layout.approval, layout.protocol_doc, "pyproject.toml", "uv.lock",
        "tmp/consolidation/t113d-final-20261014/verification.json",
        "data/benchmarks/gold-300-candidates-v1.json", "data/processed/clean-tree-v1-1.json",
        f"{layout.protocol_dir}/bootstrap-common/protocol-manifest.json",
        f"{layout.protocol_dir}/bootstrap-common/protocol.md",
        f"{layout.protocol_dir}/bootstrap-common/sample/sample.json",
    )
    if manifest.get("approval") != layout.approval or manifest.get("schemaVersion") != (
        "branch-ablation-freeze-v1"
    ) or any(path not in manifest["inputHashes"] for path in (
        *authored, *(str((root / name).resolve()) for name in required),
    )):
        raise ValueError("Mandatory branch source/approval inputs missing")
    if any(manifest["inputHashes"][path].lower() != value.lower()
           for path, value in authored.items()):
        raise ValueError("Branch source hash ownership differs")
    sample = directory / "bootstrap-common/sample/sample.json"
    cases = load_candidate_cases(sample)
    if _digest(sample) != SAMPLE_SHA or len(cases) != 50:
        raise ValueError("Branch sample differs from approved development50")
    if manifest["smokePairs"] != ablation_pairs(cases, smoke=True) or (
        manifest["developmentPairs"] != ablation_pairs(cases)
    ):
        raise ValueError("Branch pair/order drift")
    if experiment == "T132C":
        config = load_bookrag_config(root)
        bundle = "data/indexes/bookrag-aiteamvn-2048-v1-full-reviewed-20261015"
        expected_sha = "4373e982c300143847841d761094d8c2feb6a0cd53d38e40545c1c328ef124e5"
        if (manifest.get("experiment") != experiment
                or manifest.get("answerWorkflowProfile") != "LEGACY"
                or manifest.get("sourceReviewPairs") != branch_review_pairs(cases)
                or config.bundle_path.as_posix() != bundle
                or _digest(root / bundle / "manifest.json") != expected_sha):
            raise ValueError("Current branch data/profile/review drift")
    return manifest


def freeze_branch_protocol(root: Path, *, experiment: str | None = None) -> dict[str, Any]:
    root = root.resolve()
    layout = branch_layout(experiment)
    directory = root / layout.protocol_dir
    if (directory / "freeze.json").exists():
        raise ValueError("Branch freeze exists; do not replace it")
    receipt_path = root / "tmp/consolidation/t113d-final-20261014/verification.json"
    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    if receipt["status"] != "VERIFIED_OFFLINE" or (
        _digest(root / receipt["authoredSnapshot"]["path"]) != receipt["authoredSnapshot"]["sha256"]
    ):
        raise ValueError("D4 snapshot/receipt not verified")
    directory.mkdir(parents=True, exist_ok=True)
    bootstrap = directory / "bootstrap-common"
    freeze_development_protocol(
        repository_root=root, candidate_path=root / "data/benchmarks/gold-300-candidates-v1.json",
        protocol_path=root / layout.protocol_doc, output_dir=bootstrap, size=50, seed=20261008,
    )
    previous = json.loads((root / "tmp/t117/v6-development-execution-20261014.json").read_text(
        encoding="utf-8"))
    paths = BaselinePaths.from_root(Path(previous["baselineRoot"]))
    inventory = audit_baseline_inventory(paths, root / "data/processed/clean-tree-v1-1.json")
    config = load_bookrag_config(root)
    bundle_path = root / config.bundle_path
    bundle = json.loads((bundle_path / "manifest.json").read_text(encoding="utf-8"))
    extras = [root / p for p in (layout.protocol_doc, layout.approval, "pyproject.toml", "uv.lock",
              "data/benchmarks/gold-300-candidates-v1.json", "data/processed/clean-tree-v1-1.json")]
    extras.extend([receipt_path, root / receipt["authoredSnapshot"]["path"],
                   root / config.model_cache_path / "model-manifest.json"])
    extras.extend(bootstrap.rglob("*.*"))
    extras.extend(bundle_path / p for p in (*bundle["files"], "manifest.json"))
    extras.extend(root / p for p in bundle["canonicalFiles"])
    inputs = authored_inputs(root, tuple(extras))
    inputs.update({str(paths.root / name): value
                   for name, value in inventory["fileHashes"].items()})
    cases = load_candidate_cases(bootstrap / "sample/sample.json")
    additional = {"experiment": experiment, "answerWorkflowProfile": "LEGACY",
                  "sourceReviewPairs": branch_review_pairs(cases)} if experiment else {}
    _write_new(directory / "freeze.json", {
        "schemaVersion": "branch-ablation-freeze-v1", "approval": layout.approval,
        "policy": POLICY, "variants": list(VARIANTS), "baselineRoot": str(paths.root),
        "authoredInputHashes": authored_inputs(root), "inputHashes": inputs,
        "smokePairs": ablation_pairs(cases, smoke=True), "developmentPairs": ablation_pairs(cases),
        "scope": "DEVELOPMENT_REUSED", "judgeQualification": "PROVISIONAL_UNCALIBRATED",
        **additional,
    })
    return validate_branch_protocol(root, **({"experiment": experiment} if experiment else {}))
