"""Exclusive T136 freeze: inherited fixed controls, three profiles, no inference."""

from __future__ import annotations

import itertools
import json
import random
from pathlib import Path
from typing import Any, TypedDict

from edu_law_rag.workflow.runtime import load_bookrag_config

from edu_law_eval.baseline_comparison import _digest, _inputs_unchanged, _write_new
from edu_law_eval.benchmark_paths import GOLD_360_V1
from edu_law_eval.branch_ablation_protocol import authored_inputs
from edu_law_eval.question_bound_protocol import ROLE_BUDGETS, build_fixed_control_contexts

PROFILES = ("LEGACY", "SOURCE_REFERENCE_V1", "TYPED_CLARIFICATION_V1")
PROTOCOL = "docs/evaluation/t136-typed-clarification-controls-v1.md"
APPROVAL = "docs/decisions/0096-typed-clarification-controls-envelope.md"
PACKET = "tmp/t136/preparation-20261015/source-packet.json"
PACKET_SHA = "a654bbf00e3a6f361f2f1ba1624da1fc05b5d8506f6cb0855daccaa88b31f8db"
RESERVATION = "tmp/t136/approved-live-reservation.json"
POLICY = {
    "maxCalls": 4608,
    "workflowCalls": 32,
    "seconds": 28800,
    "slots": 144,
    "judgeCalls": 0,
    "temperature": 0,
    "thinking": False,
    "webSearch": False,
    "contextBytes": 36000,
    "auditSeconds": 900,
    "promotionAllowed": False,
}


class WorkflowOptions(TypedDict):
    server_owned_document_coverage: bool
    source_bound_clarification_release: bool
    source_reference_clarification: bool
    typed_clarification: bool


def workflow_options(profile: str) -> WorkflowOptions:
    if profile not in PROFILES:
        raise ValueError("Unknown T136 profile")
    return {"server_owned_document_coverage": True, "source_bound_clarification_release": True,
            "source_reference_clarification": profile != "LEGACY",
            "typed_clarification": profile == "TYPED_CLARIFICATION_V1"}


def ordered_slots(cases: list[dict[str, Any]]) -> list[dict[str, Any]]:
    if (
        len(cases) != 24
        or len({c["caseId"] for c in cases}) != 24
        or any(not isinstance(c["caseId"], str) or not c["caseId"].strip() for c in cases)
    ):
        raise ValueError("Exactly24 unique controls required")
    rng = random.Random(20261015)
    frames = [(c["caseId"], fmt) for c in cases for fmt in ("NATIVE", "FAMILY")]
    rng.shuffle(frames)
    orders = list(itertools.permutations(PROFILES)) * 8
    rng.shuffle(orders)
    return [
        {"slotIndex": i * 3 + j + 1, "caseId": case, "format": fmt, "profile": profile}
        for i, ((case, fmt), order) in enumerate(zip(frames, orders, strict=True))
        for j, profile in enumerate(order)
    ]


def _manifest(root: Path) -> dict[str, Any]:
    packet = root / PACKET
    if _digest(packet) != PACKET_SHA:
        raise ValueError("Prepared controls changed")
    recipe_path = root / "docs/evaluation/t130c-controls-v1.json"
    recipe = json.loads(recipe_path.read_text(encoding="utf-8"))
    cases, review, native = build_fixed_control_contexts(root, recipe)
    # The builder has tuple-valued visible spans; compare persisted JSON values,
    # not Python container types. No source text, label, or order is changed.
    review = json.loads(json.dumps(review, ensure_ascii=False))
    prepared = json.loads(packet.read_text(encoding="utf-8"))
    if cases != prepared["cases"] or review != prepared["sourceReview"]:
        raise ValueError("Inherited controls/source review drift")
    bundle = root / load_bookrag_config(root).bundle_path
    if bundle.name != "bookrag-aiteamvn-2048-v1-full-reviewed-20261015":
        raise ValueError("T128 bundle required")
    extras = [
        packet,
        recipe_path,
        *(
            root / name
            for name in (
                PROTOCOL,
                APPROVAL,
                "docs/specs/t135-typed-clarification-wire-v1.md",
                GOLD_360_V1.as_posix(),
                "data/processed/clean-tree-v1-1.json",
                "pyproject.toml",
                "uv.lock",
            )
        ),
    ]
    extras.extend((root / "data/main_data/canonical").glob("*.pdf"))
    extras.extend(p for p in bundle.rglob("*") if p.is_file())
    # Baseline chunks live outside the repository; read-only input, explicitly hashed.
    inputs = authored_inputs(root, tuple(extras))
    inputs[str(native.resolve())] = _digest(native)
    return {
        "schemaVersion": "t136-typed-controls-freeze-v1",
        "experiment": "T136",
        "approval": APPROVAL,
        "policy": POLICY,
        "profiles": list(PROFILES),
        "profileOptions": {p: workflow_options(p) for p in PROFILES},
        "cases": cases,
        "slots": ordered_slots(cases),
        "sourceReview": review,
        "inputHashes": inputs,
        "authoredHashes": authored_inputs(root),
        "roleBudgets": ROLE_BUDGETS,
        "timeoutSeconds": 240,
        "reasoningMode": "DEEP",
        "provider": "EMPIRIOLABS",
        "model": "qwen3-5-4b",
        "heldOut": False,
        "reviewStatus": "USER_DELEGATED_AI",
        "seed": 20261015,
        "caveats": [
            "improve22-b: course B versus grade B ambiguity; no superiority claim",
            "gpa-missing-input: numeric slots outside targeted wire class; retained",
        ],
    }


def prepare_freeze(root: Path, path: Path) -> dict[str, Any]:
    root, path = root.resolve(), path.resolve()
    if not path.is_relative_to(root / "tmp/t136") or path.exists():
        raise ValueError("New T136 freeze path required")
    manifest = _manifest(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    _write_new(path, manifest)
    return manifest


def validate_freeze(root: Path, path: Path) -> dict[str, Any]:
    if path.is_symlink() or not path.resolve().is_relative_to(root.resolve() / "tmp/t136"):
        raise ValueError("Unsafe T136 freeze path")
    manifest: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    if manifest != _manifest(root.resolve()) or not _inputs_unchanged(manifest):
        raise ValueError("T136 identity/order/source/policy drift")
    return manifest
