"""T152 pilot: retrieval of Hybrid, BookRAG and Adaptive V4 on the BookRAG stress set (ADR-0106).

The pilot cases (``bookrag-stress-pilot-v1``) were written from the Tree before any system
saw them; their categories and hash live in the manifest. ``run`` scores, per case,
``HYBRID_T141`` (hybrid-only, no LLM), ``BOOKRAG`` (BookRAG-only, Qwen planner) and
``ADAPTIVE_V4`` (router V4), with router/clarification/planner responses memoized so the
V4 run reuses the BookRAG plan. No judge is called; answers are not generated.
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from contextlib import ExitStack
from pathlib import Path
from typing import Any

from edu_law_rag.providers.query_factory import build_query_providers
from edu_law_rag.workflow.contracts import QuestionContext
from edu_law_rag.workflow.routing import RouterProfile
from edu_law_rag.workflow.runtime import WorkflowRuntime, build_workflow_runtime

from edu_law_eval.benchmark_paths import STRESS_PILOT_V1, STRESS_PILOT_V1_MANIFEST
from edu_law_eval.development_quality_check import evidence_requirement_groups
from edu_law_eval.diagnostic_budget import DiagnosticStop, wrap_diagnostic_providers
from edu_law_eval.offline_branch_eval import METRICS, _attribute, summarize
from edu_law_eval.retrieval_comparison import visible_context
from edu_law_eval.retrieval_scoring import score_retrieval_case
from edu_law_eval.t143_graph_v2_gate import T141_PROFILE
from edu_law_eval.t145_adaptive_dev import (
    FROZEN as T145_FROZEN,
)
from edu_law_eval.t145_adaptive_dev import (
    RANKING_ENV,
    CappedAnswerBudget,
    memoize_retrieval_roles,
    preflight,
)

DATASET = Path(STRESS_PILOT_V1)
MANIFEST = Path(STRESS_PILOT_V1_MANIFEST)
CATEGORIES = ("STRUCTURE", "CHANGE", "REFERENCE", "AGGREGATE", "MULTIHOP")
# BOOKRAG runs before ADAPTIVE_V4 so a V4 case routed to BookRAG replays the memoized plan.
METHODS: tuple[tuple[str, dict[str, bool]], ...] = (
    ("HYBRID_T141", {"hybrid_only": True}), ("BOOKRAG", {"bookrag_only": True}),
    ("ADAPTIVE_V4", {}))
QWEN_CAP = 50  # User-approved pilot envelope (19/10/2026): ≤ 50 Qwen, 0 judge.
FROZEN = (*T145_FROZEN, DATASET, MANIFEST)


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_pilot(root: Path) -> tuple[list[dict[str, Any]], dict[str, str]]:
    """Pilot cases and their categories; refuses a dataset that drifted from the manifest."""
    manifest = json.loads((root / MANIFEST).read_text("utf-8"))
    if _sha(root / DATASET) != manifest["datasetSha256"]:
        raise ValueError("Stress pilot dataset differs from its manifest hash")
    cases: list[dict[str, Any]] = json.loads((root / DATASET).read_text("utf-8"))
    categories = {cid: str(entry["category"]) for cid, entry in manifest["cases"].items()}
    if {c["caseId"] for c in cases} != set(categories) or not set(
            categories.values()) <= set(CATEGORIES):
        raise ValueError("Stress pilot manifest and dataset disagree on cases or categories")
    return cases, categories


def freeze(root: Path, output: Path) -> dict[str, Any]:
    if not output.is_relative_to(root / "tmp") or output.exists():
        raise ValueError("Use a new output directory under repository tmp")
    load_pilot(root)
    output.mkdir(parents=True)
    payload = {"schemaVersion": "t152-pilot-freeze-v1",
               "hashes": {p.as_posix(): _sha(root / p) for p in FROZEN}}
    (output / "freeze.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return payload


def check_freeze(root: Path, output: Path) -> None:
    frozen = json.loads((output / "freeze.json").read_text("utf-8"))
    drift = [p for p, digest in frozen["hashes"].items() if _sha(root / p) != digest]
    if drift:
        raise ValueError(f"Inputs changed since the T152 freeze: {drift}")


def by_category(rows: Sequence[Mapping[str, Any]],
                categories: Mapping[str, str]) -> dict[str, dict[str, dict[str, float]]]:
    """Mean metrics per method, overall and per stress category."""
    grouped: dict[str, dict[str, list[Mapping[str, Any]]]] = defaultdict(
        lambda: defaultdict(list))
    for row in rows:
        grouped[str(row["method"])]["ALL"].append(row)
        grouped[str(row["method"])][categories[str(row["caseId"])]].append(row)
    return {method: {group: {"n": float(len(items)), **summarize(items)}
                     for group, items in sorted(groups.items())}
            for method, groups in grouped.items()}


async def _score(runtime: WorkflowRuntime, budget: CappedAnswerBudget,
                 cases: Sequence[Mapping[str, Any]], sink: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for case in cases:
        for method, flags in METHODS:
            budget.begin(str(case["caseId"]), method)
            before = budget.calls
            try:
                result = await runtime.workflow.retrieve(
                    str(case["question"]), QuestionContext(),
                    request_id=f"t152-{case['caseId']}-{method}", **flags)
            finally:
                budget.end()
            units = visible_context(result.evidence, runtime.sources)
            score = score_retrieval_case(evidence_requirement_groups(case), units)
            trace = result.trace
            row = {"caseId": case["caseId"], "method": method, "status": result.status,
                   "initialRoute": trace.initial_route.value if trace.initial_route else None,
                   "evidenceIds": [e.node_id for e in result.evidence[:5]],
                   "physicalCalls": budget.calls - before,
                   **{m: getattr(score, _attribute(m)) for m in METRICS}}
            sink.parent.mkdir(parents=True, exist_ok=True)
            with sink.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(row, ensure_ascii=False) + "\n")
            rows.append(row)
            print(f"{case['caseId']} {method} {result.status} R@5={row['recallAt5']:.2f} "
                  f"FCR={row['finalContextRecall']:.2f} qwen={budget.calls}", flush=True)
            if budget.stop_reason:
                raise DiagnosticStop(budget.stop_reason)
    return rows


def run(root: Path, output: Path, environment: Mapping[str, str]) -> dict[str, Any]:
    check_freeze(root, output)
    cases, categories = load_pilot(root)
    env = {**environment, **RANKING_ENV}
    budget = CappedAnswerBudget(output / "budget", QWEN_CAP)
    rows: list[dict[str, Any]] = []
    stop = None
    sink = output / "rows.jsonl"
    with ExitStack() as resources:
        providers = memoize_retrieval_roles(wrap_diagnostic_providers(
            resources.enter_context(build_query_providers(env)), budget))
        runtime = build_workflow_runtime(
            root, env, providers=providers, router_profile=RouterProfile.V4,
            **{k: v for k, v in T141_PROFILE.items() if k != "router_profile"})
        resources.callback(runtime.close)
        try:
            rows = asyncio.run(_score(runtime, budget, cases, sink))
        except (DiagnosticStop, ValueError, OSError) as exc:
            stop = budget.stop_reason or f"{type(exc).__name__}: {exc}"
            rows = [json.loads(x) for x in sink.read_text("utf-8").splitlines()] \
                if sink.exists() else []
    v4 = [r for r in rows if r["method"] == "ADAPTIVE_V4"]
    summary = {
        "schemaVersion": "t152-pilot-v1", "side": "DEV_ONLY", "judgeCalls": 0,
        "qwenCalls": budget.calls, "stopReason": stop, "cases": len(cases),
        "metrics": by_category(rows, categories),
        "v4Routes": dict(Counter(f"{categories[r['caseId']]}:{r['initialRoute']}" for r in v4)),
        "statusCounts": dict(Counter(f"{r['method']}:{r['status']}" for r in rows)),
    }
    (output / "summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("freeze", "preflight", "run"))
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--confirm-live-api", action="store_true")
    args = parser.parse_args()
    root = Path.cwd().resolve()
    output = args.output_dir.resolve()
    if args.mode == "freeze":
        print(json.dumps(freeze(root, output), indent=1)[:400])
        return
    from dotenv import load_dotenv

    load_dotenv(root / ".env", override=False)  # Runtime only; credentials are never logged.
    environment = dict(os.environ)
    if args.mode == "preflight":
        print(json.dumps(preflight(environment)["query"], indent=1, ensure_ascii=False))
        return
    if not args.confirm_live_api:
        raise SystemExit("Live T152 pilot requires --confirm-live-api (user-approved envelope)")
    report = run(root, output, environment)
    print(json.dumps({k: report[k] for k in ("qwenCalls", "stopReason", "v4Routes")},
                     ensure_ascii=False))
    print(json.dumps(report["metrics"], indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
