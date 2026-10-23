"""Fresh metadata-only sample and immutable inputs for the approved T129 pilot."""

from __future__ import annotations

import random
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from edu_law_rag.retrieval.bookrag.bundle import load_bundle, read_json
from edu_law_rag.retrieval.bookrag.planner import parse_plan
from edu_law_rag.workflow.runtime import load_bookrag_config

from edu_law_eval.baseline_comparison import _digest, _inputs_unchanged, _write_new
from edu_law_eval.baseline_inventory import BaselinePaths, audit_baseline_inventory
from edu_law_eval.benchmark_paths import GOLD_360_V1
from edu_law_eval.branch_ablation_protocol import SAMPLE_SHA, authored_inputs

CONDITIONS = ("N_HYBRID", "T_OLD", "A_OLD", "T_NEW", "A_NEW")
POLICY = {
    "maxCalls": 1920,
    "judgeMaxCalls": 240,
    "workflowMaxCalls": 32,
    "maxSeconds": 28800,
    "seed": 20261015,
}
DIRECTORY = Path("tmp/t129/protocol-20261015")
SAMPLE = Path("tmp/t121a/protocol-20261014/bootstrap-common/sample/sample.json")
OLD_BUNDLE = Path("data/indexes/bookrag-aiteamvn-2048-v1")
NEW_BUNDLE = Path("data/indexes/bookrag-aiteamvn-2048-v1-full-reviewed-20261015")
PARENT_BUNDLE = Path("data/indexes/bookrag-aiteamvn-2048-v1-reviewed-20261015")
PROTOCOL = Path("docs/evaluation/t129-graph-impact-pilot-v1.md")


def build_pilot_plan(cases: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    if len({c["caseId"] for c in cases}) != len(cases):
        raise ValueError("Duplicate source case")
    rng = random.Random(POLICY["seed"])
    chosen = []
    for kind in ("DIRECT", "SYNTHESIS_COMPARISON", "SCENARIO_CALCULATION"):
        eligible = sorted(
            (dict(c) for c in cases if c["caseType"] == kind), key=lambda c: c["caseId"]
        )
        if len(eligible) < 4:
            raise ValueError("Insufficient metadata stratum")
        chosen.extend(rng.sample(eligible, 4))
    chosen.sort(key=lambda c: c["caseId"])
    releases = ["OLD", "NEW"]
    rng.shuffle(releases)
    slots: list[dict[str, Any]] = []
    for release in releases:
        ids = [c["caseId"] for c in chosen]
        rng.shuffle(ids)
        for case_id in ids:
            methods = [f"T_{release}", f"A_{release}"]
            if release == "NEW":
                methods.append("N_HYBRID")
            rng.shuffle(methods)
            slots.extend({"caseId": case_id, "method": m, "release": release} for m in methods)
    return {"cases": chosen, "slots": slots, "releaseBlocks": releases}


def extract_saved_plans(
    cases: Sequence[Mapping[str, Any]],
    journal: Sequence[Mapping[str, Any]],
) -> dict[str, Any]:
    questions = {c["caseId"]: c["question"] for c in cases}
    starts: dict[Any, Any] = {}
    result: dict[str, Any] = {}
    for row in journal:
        if row.get("event") == "START":
            starts[row["call"]] = row
            continue
        start = starts.get(row.get("call"), {})
        key = start.get("caseId")
        if (
            key not in questions
            or start.get("method") != "T_HIERARCHY"
            or start.get("role") != "planner"
            or row.get("status") != "RESPONSE"
        ):
            continue
        if not any(
            m.get("role") == "user" and m.get("content") == questions[key]
            for m in start["messages"]
        ):
            raise ValueError("Saved planner question binding differs")
        try:
            plan = parse_plan(row["responseText"])
        except ValueError:
            continue  # Invalid first response may have a recorded correction; never infer a plan.
        result[str(key)] = plan.model_dump()
    return result


def freeze_graph_impact(root: Path) -> dict[str, Any]:
    directory = root / DIRECTORY
    if directory.exists():
        raise ValueError("T129 freeze already exists; no replacement")
    if _digest(root / SAMPLE) != SAMPLE_SHA:
        raise ValueError("Development50 source differs")
    config = load_bookrag_config(root)
    if config.bundle_path != NEW_BUNDLE:
        raise ValueError("Default bundle is not the approved reviewed release")
    cases = read_json(root / SAMPLE)
    plan = build_pilot_plan(cases)
    paths = BaselinePaths.from_root(Path("D:/base_line_KLTN"))
    inventory = audit_baseline_inventory(paths, root / "data/processed/clean-tree-v1-1.json")
    extras = [
        root / p
        for p in (
            SAMPLE,
            PROTOCOL,
            Path("pyproject.toml"),
            Path("uv.lock"),
            Path(GOLD_360_V1),
            Path("data/processed/clean-tree-v1-1.json"),
        )
    ]
    for release in (OLD_BUNDLE, PARENT_BUNDLE, NEW_BUNDLE):
        load_bundle(root, config.model_copy(update={"bundle_path": release}))
        manifest = read_json(root / release / "manifest.json")
        extras.extend(root / release / p for p in ("manifest.json", *manifest["files"]))
        extras.extend(root / p for p in manifest["canonicalFiles"])
    extras.extend(
        [
            root / config.model_cache_path / "model-manifest.json",
            root / "data/indexes/standard-v1-3/manifest.json",
        ]
    )
    inputs = authored_inputs(root, tuple(extras))
    inputs.update({str(paths.root / p): h for p, h in inventory["fileHashes"].items()})
    directory.mkdir(parents=True)
    with (directory / "sample.json").open("x", encoding="utf-8") as stream:
        import json

        json.dump(plan["cases"], stream, ensure_ascii=False, indent=2)
    inputs[str(directory / "sample.json")] = _digest(directory / "sample.json")
    frozen = {
        "schemaVersion": "graph-impact-pilot-v1",
        "policy": POLICY,
        "conditions": list(CONDITIONS),
        "inputHashes": inputs,
        "authoredInputHashes": authored_inputs(root),
        "baselineRoot": str(paths.root),
        "slots": plan["slots"],
        "releaseBlocks": plan["releaseBlocks"],
        "heldOut": False,
        "judgeQualification": "PROVISIONAL_UNCALIBRATED",
    }
    _write_new(directory / "freeze.json", frozen)
    return validate_graph_impact(root)


def validate_graph_impact(root: Path) -> dict[str, Any]:
    frozen = read_json(root / DIRECTORY / "freeze.json")
    if (
        frozen["policy"] != POLICY
        or frozen["conditions"] != list(CONDITIONS)
        or not _inputs_unchanged(frozen)
        or frozen["authoredInputHashes"] != authored_inputs(root)
    ):
        raise ValueError("T129 policy/input/source drift")
    expected = build_pilot_plan(read_json(root / SAMPLE))
    if (
        frozen["slots"] != expected["slots"]
        or frozen["releaseBlocks"] != expected["releaseBlocks"]
        or read_json(root / DIRECTORY / "sample.json") != expected["cases"]
    ):
        raise ValueError("T129 sample/order drift")
    return dict(frozen)
