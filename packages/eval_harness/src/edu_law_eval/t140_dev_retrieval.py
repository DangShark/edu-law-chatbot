"""T140 live retrieval measurement on the development split (ADR-0098).

Runs the actual router/clarification/planner with Qwen through the bounded
retrieval budget; native baselines are read from the saved, hashed T138 run for
the overlapping cases because their runtime is unchanged and deterministic.
Held-out cases are refused. No answer generation or judge is called.
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
from collections.abc import Mapping, Sequence
from contextlib import ExitStack
from pathlib import Path
from time import monotonic
from typing import Any

import numpy as np
from edu_law_rag.providers.query_factory import QueryProviders, build_query_providers
from edu_law_rag.retrieval.contracts import Evidence
from edu_law_rag.retrieval.family_hybrid import HybridProfile
from edu_law_rag.retrieval.hierarchical_rag.selection import HierarchyOrder
from edu_law_rag.workflow.clarification import ClarificationProfile
from edu_law_rag.workflow.contracts import QuestionContext
from edu_law_rag.workflow.routing import RouterProfile
from edu_law_rag.workflow.runtime import build_workflow_runtime

from edu_law_eval.baseline_comparison import validate_common_profile
from edu_law_eval.benchmark_paths import T140_SPLIT_V1
from edu_law_eval.development_quality_check import evidence_requirement_groups
from edu_law_eval.diagnostic_budget import DiagnosticStop, append_receipt, wrap_diagnostic_providers
from edu_law_eval.offline_branch_eval import development_cases
from edu_law_eval.retrieval_benchmark import RetrievalBudget
from edu_law_eval.retrieval_comparison import visible_context
from edu_law_eval.retrieval_scoring import score_retrieval_case

METRICS = ("recallAt5", "mrrAt5", "finalContextRecall")
T138_CASES = Path("tmp/t138/retrieval100-20261016/live/cases.jsonl")
# Thesis baselines are HybridRAG-only, GraphRAG-only and HierarchicalRAG-only (user, 16/10/2026);
# HierarchicalRAG-only runs live below. B1_DENSE (standard_RAG) is not a T140 comparison method.
SAVED_COMPARISONS = {"B2_HYBRID": "B2_HYBRID", "B3_GRAPH": "B3_GRAPH", "ADAPTIVE": "ADAPTIVE_T138"}
METHODS: dict[str, dict[str, Any]] = {
    "ADAPTIVE_T140": {
        "clarification_profile": ClarificationProfile.APPLICABILITY_V1,
        "hybrid_profile": HybridProfile.FAMILY_V1,
        "router_profile": RouterProfile.V2,
        "hierarchy_order": HierarchyOrder.LEGACY,
    },
    "ADAPTIVE_T140_ROUTER_LEGACY": {
        "clarification_profile": ClarificationProfile.APPLICABILITY_V1,
        "hybrid_profile": HybridProfile.FAMILY_V1,
        "router_profile": RouterProfile.LEGACY,
        "hierarchy_order": HierarchyOrder.LEGACY,
    },
    "HIERARCHICAL_RAG_ONLY": {
        "hierarchy_order": HierarchyOrder.LEGACY,
        "hierarchical_rag_only": True,
    },
}


def _score(case: Mapping[str, Any], evidence: Any, sources: Any) -> dict[str, Any]:
    score = score_retrieval_case(evidence_requirement_groups(case),
                                 visible_context(evidence, sources))
    return score.model_dump(mode="json", by_alias=True)


async def collect(
    providers: QueryProviders, root: Path, environment: Mapping[str, str],
    method: str, cases: Sequence[Mapping[str, Any]], budget: RetrievalBudget, sink: Path,
    options: Mapping[str, Any] | None = None,
) -> list[dict[str, Any]]:
    options = dict(METHODS[method] if options is None else options)
    hierarchical_rag_only = bool(options.pop("hierarchical_rag_only", False))
    runtime = build_workflow_runtime(root, environment, providers=providers, **options)
    records = []
    try:
        for case in cases:
            budget.begin(str(case["caseId"]), method)
            before, started = budget.calls, monotonic()
            result = await runtime.workflow.retrieve(
                str(case["question"]),
                QuestionContext(),
                request_id=f"t140-{case['caseId']}-{method}",
                hierarchical_rag_only=hierarchical_rag_only,
            )
            budget.end()
            # Gold crosses the retrieval boundary only here.
            gated = (None if result.status == "ERROR"
                     else _score(case, result.evidence, runtime.sources))
            raw = None
            pre_gate = result.diagnostics.get("retrievedBeforeClarification")
            if pre_gate:
                raw = _score(case, tuple(Evidence.model_validate(e) for e in pre_gate),
                             runtime.sources)
            trace = result.trace
            record = {
                "caseId": case["caseId"], "caseType": case["caseType"], "method": method,
                "status": result.status, "errorCode": result.error_code,
                "initialRoute": trace.initial_route.value if trace.initial_route else None,
                "routeReason": (trace.route_decision.reason.value
                                if trace.route_decision else None),
                "fallbackCause": (trace.route_decision.fallback_cause
                                  if trace.route_decision else None),
                "escalation": trace.retrieval_escalation_reason,
                "clarification": result.diagnostics.get("clarification"),
                "score": gated, "rawPreGateScore": raw,
                "evidenceIds": [e.node_id for e in result.evidence],
                "top5Bytes": sum(len(e.text.encode("utf-8")) for e in result.evidence[:5]),
                "contextBytes": sum(len(e.text.encode("utf-8")) for e in result.evidence),
                "physicalCalls": budget.calls - before,
                "elapsedMs": (monotonic() - started) * 1000,
            }
            append_receipt(sink, record)
            records.append(record)
            print(f"{method} {len(records)}/{len(cases)} {case['caseId']} {result.status} "
                  f"route={record['initialRoute']} calls={budget.calls}", flush=True)
            if budget.stop_reason:
                raise DiagnosticStop(budget.stop_reason)
    finally:
        runtime.close()
    return records


def saved_comparisons(
        saved: Sequence[Mapping[str, Any]]) -> dict[str, dict[str, Mapping[str, Any]]]:
    """Saved T138 rows for the thesis baselines only, keyed by T140 method name."""
    rows: dict[str, dict[str, Mapping[str, Any]]] = {}
    for record in saved:
        name = SAVED_COMPARISONS.get(str(record["method"]))
        if name is not None:
            rows.setdefault(name, {})[str(record["caseId"])] = record
    return rows


def summarize(records: Sequence[Mapping[str, Any]], ids: Sequence[str]) -> dict[str, Any]:
    by_id = {r["caseId"]: r for r in records}
    rows = [by_id.get(i) for i in ids]
    stats: dict[str, Any] = {"n": len(ids), "notRun": sum(r is None for r in rows)}
    for metric in METRICS:
        total = sum(((r or {}).get("score") or {}).get(metric) or 0 for r in rows)
        stats[metric] = total / len(ids)
    stats["statusCounts"] = {}
    for row in rows:
        if row is not None:
            stats["statusCounts"][row["status"]] = stats["statusCounts"].get(row["status"], 0) + 1
    return stats


def paired(a: Mapping[str, Mapping[str, Any]], b: Mapping[str, Mapping[str, Any]],
           ids: Sequence[str], metric: str, seed: int = 20261016) -> dict[str, Any]:
    delta = np.array([((a[i].get("score") or {}).get(metric) or 0)
                      - ((b[i].get("score") or {}).get(metric) or 0) for i in ids])
    rng = np.random.default_rng(seed)
    boot = delta[rng.integers(0, len(ids), size=(10000, len(ids)))].mean(axis=1)
    return {"delta": float(delta.mean()), "ci95": np.quantile(boot, [.025, .975]).tolist(),
            "wins": int((delta > 0).sum()), "losses": int((delta < 0).sum()),
            "ties": int((delta == 0).sum())}


async def run(root: Path, output: Path, environment: Mapping[str, str],
              split: Path, methods: Sequence[str]) -> dict[str, Any]:
    root, output = root.resolve(), output.resolve()
    if not output.is_relative_to(root / "tmp") or output.exists():
        raise ValueError("Use a new output directory under repository tmp")
    profile = validate_common_profile(environment)
    cases = development_cases(root, split)
    output.mkdir(parents=True)
    budget = RetrievalBudget(output / "budget")
    sink = output / "cases.jsonl"
    records: list[dict[str, Any]] = []
    stop = None
    with ExitStack() as resources:
        providers = wrap_diagnostic_providers(
            resources.enter_context(build_query_providers(environment)), budget)
        try:
            for method in methods:
                records += await collect(providers, root, environment, method, cases,
                                         budget, sink)
        except (DiagnosticStop, ValueError, OSError) as exc:
            stop = budget.stop_reason or f"{type(exc).__name__}: {exc}"
    saved = [json.loads(line) for line in (root / T138_CASES).read_text("utf8").splitlines()]
    t138_ids = sorted({r["caseId"] for r in saved})
    dev_ids = [str(c["caseId"]) for c in cases]
    by_method: dict[str, dict[str, Mapping[str, Any]]] = {}
    for record in records:
        by_method.setdefault(record["method"], {})[record["caseId"]] = record
    for name, rows in saved_comparisons(saved).items():
        by_method.setdefault(name, {}).update(rows)
    summary = {
        "schemaVersion": "t140-dev-retrieval-v1", "side": "DEV_ONLY", "queryProfile": profile,
        "methodsRun": list(methods), "physicalCalls": budget.calls, "stopReason": stop,
        "t138CasesSha256": hashlib.sha256((root / T138_CASES).read_bytes()).hexdigest(),
        "dev125": {m: summarize(list(r.values()), dev_ids)
                   for m, r in by_method.items() if m in METHODS},
        "t138Overlap100": {m: summarize(list(r.values()), t138_ids) for m, r in by_method.items()},
        "pairedVsB2": {
            m: {metric: paired(by_method[m], by_method["B2_HYBRID"], t138_ids, metric)
                for metric in METRICS}
            for m in methods if m in by_method and len(by_method[m]) >= len(t138_ids)
            and all(i in by_method[m] for i in t138_ids)
        },
    }
    (output / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n",
                                         encoding="utf-8")
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--split", type=Path, default=Path(T140_SPLIT_V1))
    parser.add_argument("--method", action="append", choices=tuple(METHODS), required=True)
    parser.add_argument("--confirm-live-api", action="store_true")
    args = parser.parse_args()
    if not args.confirm_live_api:
        raise SystemExit("Live run requires --confirm-live-api within the T140 envelope")
    from dotenv import load_dotenv

    root = Path.cwd().resolve()
    load_dotenv(root / ".env", override=False)  # Runtime only; credentials are never logged.
    summary = asyncio.run(run(root, args.output_dir, dict(os.environ), args.split, args.method))
    print(json.dumps({k: summary[k] for k in ("physicalCalls", "stopReason")}))
    print(json.dumps(summary["t138Overlap100"], ensure_ascii=False))


if __name__ == "__main__":
    main()
