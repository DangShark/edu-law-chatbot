"""Exclusive T121B controls freeze using the existing fixed-context source builder."""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

from edu_law_eval.baseline_comparison import _inputs_unchanged, _write_new
from edu_law_eval.branch_ablation_protocol import authored_inputs
from edu_law_eval.question_bound_protocol import (
    POLICY,
    question_bound_pairs,
)
from edu_law_eval.question_bound_protocol import (
    _build_manifest as _build_fixed_manifest,
)

PROFILE = "SOURCE_REFERENCE_V1"
RECIPE = "docs/evaluation/t121b-controls-v1.json"
SPEC = "docs/specs/t121b-source-reference-profile-v1.md"
ADR = "docs/decisions/0090-source-reference-clarification-experiment.md"
RESERVATION = "tmp/t121b/approved-controls-reservation-20261014.json"


def source_reference_pairs(cases: list[dict[str, Any]]) -> list[dict[str, str]]:
    return [slot | {"profile": PROFILE if slot["profile"] != "LEGACY" else "LEGACY"}
            for slot in question_bound_pairs(cases)]


def _expanded_recipe(root: Path) -> tuple[dict[str, Any], Path]:
    recipe = json.loads((root / RECIPE).read_text(encoding="utf-8"))
    if recipe["profile"] != PROFILE or recipe["heldOut"] or recipe["reviewStatus"] != (
        "USER_DELEGATED_AI_SOURCE_REVIEWED"
    ):
        raise ValueError("Source-reference recipe is not source reviewed development data")
    base_path = root / recipe["baseRecipe"]
    if base_path.is_symlink() or not base_path.resolve().is_relative_to(root / "docs/evaluation"):
        raise ValueError("Unsafe base control recipe")
    base = copy.deepcopy(json.loads(base_path.read_text(encoding="utf-8")))
    inherited = recipe["inheritedCases"]
    fresh = recipe["counterfactuals"]
    if len(inherited) != 8 or len(set(inherited)) != 8 or len(fresh) != 4:
        raise ValueError("Exactly eight inherited and four new controls required")
    found: list[str] = []
    for pair in base["pairs"]:
        pair["controls"] = [c for c in pair["controls"] if c["caseId"] in inherited]
        found.extend(c["caseId"] for c in pair["controls"])
        pair["controls"].extend({k: v for k, v in c.items() if k != "pairId"}
                                for c in fresh if c["pairId"] == pair["pairId"])
    if set(found) != set(inherited) or len(found) != 8:
        raise ValueError("Inherited inventory differs")
    base["profile"] = PROFILE
    base["reviewScope"] = recipe["reviewScope"]
    return base, base_path


def _build_manifest(root: Path) -> dict[str, Any]:
    recipe, base_path = _expanded_recipe(root)
    return _build_fixed_manifest(
        root, recipe_path=RECIPE, spec_path=SPEC, adr_path=ADR, experimental_profile=PROFILE,
        schema_version="source-reference-freeze-v1", recipe_override=recipe,
        extra_files=(base_path,),
    )


def prepare_source_reference(root: Path, freeze: Path) -> dict[str, Any]:
    root, freeze = root.resolve(), freeze.resolve()
    if freeze.is_symlink() or not freeze.is_relative_to(root / "tmp") or freeze.exists():
        raise ValueError("New source-reference freeze under repository tmp required")
    manifest = _build_manifest(root)
    freeze.parent.mkdir(parents=True, exist_ok=True)
    _write_new(freeze, manifest)
    return manifest


def validate_source_reference(root: Path, freeze: Path) -> dict[str, Any]:
    root = root.resolve()
    if freeze.is_symlink() or not freeze.resolve().is_relative_to(root / "tmp"):
        raise ValueError("Unsafe source-reference freeze path")
    manifest: dict[str, Any] = json.loads(freeze.read_text(encoding="utf-8"))
    if manifest["schemaVersion"] != "source-reference-freeze-v1" or manifest["policy"] != POLICY:
        raise ValueError("Source-reference policy drift")
    if manifest["slots"] != source_reference_pairs(manifest["cases"]) or manifest["heldOut"]:
        raise ValueError("Source-reference pair/order/provenance drift")
    if not _inputs_unchanged(manifest) or authored_inputs(root) != manifest["authoredHashes"]:
        raise ValueError("Source-reference input drift")
    if manifest != json.loads(json.dumps(_build_manifest(root), ensure_ascii=False)):
        raise ValueError("Source-reference derived controls/source review drift")
    return manifest
