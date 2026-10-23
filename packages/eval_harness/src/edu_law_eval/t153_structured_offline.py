"""T153 offline measurement of STRUCTURED_V1 on the BookRAG branch (ADR-0107, 0 LLM calls).

The production BookRAG-only retrieval runs with the planner replayed from saved logs, and
the structure operators are applied to its evidence in the harness (they are not wired
into the engine before the T151 held-out run). G1 uses the T152 pilot (with a parity
check against the live pilot rows); G2 uses the gold-300 dev grounded cases.
"""

from __future__ import annotations

import argparse
import asyncio
import json
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from edu_law_rag.retrieval.bookrag.operators import ranking_bundle_path
from edu_law_rag.retrieval.bookrag.structure import StructureContext, apply_structure
from edu_law_rag.retrieval.contracts import Evidence
from edu_law_rag.retrieval.rule_graph.release import load_rule_graph
from edu_law_rag.retrieval.rule_graph.tree import TreeIndex
from edu_law_rag.workflow.contracts import QuestionContext
from edu_law_rag.workflow.routing import RouterProfile
from edu_law_rag.workflow.runtime import WorkflowRuntime, build_workflow_runtime

from edu_law_eval.development_quality_check import evidence_requirement_groups
from edu_law_eval.offline_branch_eval import (
    METRICS,
    SavedPlanClient,
    _attribute,
    development_cases,
    load_saved_plans,
    offline_providers,
    summarize,
)
from edu_law_eval.retrieval_comparison import visible_context
from edu_law_eval.retrieval_scoring import score_retrieval_case
from edu_law_eval.t143_graph_v2_gate import PLAN_LOGS, T141_PROFILE
from edu_law_eval.t145_adaptive_dev import RANKING_ENV, SPLIT
from edu_law_eval.t152_stress_pilot import by_category, load_pilot

RULE_GRAPH = Path("data/indexes/legal-rule-graph-v1-20261018")
PILOT_ROWS = Path("tmp/t152/pilot-v1/rows.jsonl")
EXTRA_PLAN_LOGS = (Path("tmp/t145/dev-v1/adaptive_v4-budget/attempts.jsonl"),
                   Path("tmp/t151/dev-v1/run-budget/attempts.jsonl"),
                   Path("tmp/t152/pilot-v1/budget/attempts.jsonl"))
BASE, STRUCTURED = "BOOKRAG", "BOOKRAG_STRUCTURED_V1"
# ADR-0107 gates, fixed before measurement.
G1_GAIN, G1_STRUCTURE_RECALL = 0.10, 0.67
G2_RANK_TOLERANCE, G2_FCR_TOLERANCE = 0.005, 0.006


def _score(case: Mapping[str, Any], evidence: Sequence[Evidence],
           runtime: WorkflowRuntime) -> dict[str, float]:
    score = score_retrieval_case(evidence_requirement_groups(case),
                                 visible_context(tuple(evidence), runtime.sources))
    return {m: getattr(score, _attribute(m)) for m in METRICS}


async def score_cases(runtime: WorkflowRuntime, context: StructureContext,
                      cases: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for case in cases:
        result = await runtime.workflow.retrieve(
            str(case["question"]), QuestionContext(),
            request_id=f"t153-{case['caseId']}", bookrag_only=True)
        base = tuple(result.evidence)
        structured = apply_structure(str(case["question"]), base, context)
        for method, evidence in ((BASE, base), (STRUCTURED, structured)):
            rows.append({"caseId": case["caseId"], "caseType": case.get("caseType"),
                         "method": method, "status": result.status,
                         "evidenceIds": [e.node_id for e in evidence[:5]],
                         **_score(case, evidence, runtime)})
    return rows


def gate_g1(metrics: Mapping[str, Mapping[str, Mapping[str, float]]]) -> dict[str, Any]:
    base, cand = metrics[BASE], metrics[STRUCTURED]
    groups = [g for g in base if g != "ALL"]
    checks = {
        "gain": cand["ALL"]["recallAt5"] >= base["ALL"]["recallAt5"] + G1_GAIN,
        "structureRecall": cand.get("STRUCTURE", {}).get("recallAt5", 0.0) >= G1_STRUCTURE_RECALL,
        "noGroupLower": all(cand[g]["recallAt5"] >= base[g]["recallAt5"]
                            and cand[g]["finalContextRecall"] >= base[g]["finalContextRecall"]
                            for g in groups),
    }
    return {"checks": checks, "pass": all(checks.values())}


def gate_g2(base: Mapping[str, float], cand: Mapping[str, float]) -> dict[str, Any]:
    checks = {
        "recallAt5": cand["recallAt5"] >= base["recallAt5"] - G2_RANK_TOLERANCE,
        "mrrAt5": cand["mrrAt5"] >= base["mrrAt5"] - G2_RANK_TOLERANCE,
        "finalContextRecall": (cand["finalContextRecall"]
                               >= base["finalContextRecall"] - G2_FCR_TOLERANCE),
    }
    return {"checks": checks, "pass": all(checks.values())}


def pilot_parity(rows: Sequence[Mapping[str, Any]], live: Sequence[Mapping[str, Any]]) -> int:
    """Cases whose replayed BookRAG top 5 differs from the live T152 pilot run."""
    saved = {r["caseId"]: r["evidenceIds"] for r in live if r["method"] == "BOOKRAG"}
    return sum(saved.get(r["caseId"]) != r["evidenceIds"] for r in rows if r["method"] == BASE)


async def run(root: Path, output: Path) -> dict[str, Any]:
    if not output.is_relative_to(root / "tmp") or output.exists():
        raise ValueError("Use a new output directory under repository tmp")
    plans = load_saved_plans([root / p for p in (*PLAN_LOGS, *EXTRA_PLAN_LOGS)
                              if (root / p).exists()])
    pilot, categories = load_pilot(root)
    dev = development_cases(root, root / SPLIT)
    missing = sorted(str(c["caseId"]) for c in (*pilot, *dev) if str(c["question"]) not in plans)
    runtime = build_workflow_runtime(
        root, dict(RANKING_ENV), providers=offline_providers(SavedPlanClient(plans)),
        router_profile=RouterProfile.V4,
        **{k: v for k, v in T141_PROFILE.items() if k != "router_profile"})
    try:
        context = StructureContext(
            TreeIndex.from_citation_tree(root / ranking_bundle_path(root) / "citation-tree.json"),
            runtime.sources, load_rule_graph(root / RULE_GRAPH))
        pilot_rows = await score_cases(runtime, context, [c for c in pilot
                                                          if c["caseId"] not in missing])
        dev_rows = await score_cases(runtime, context, [c for c in dev
                                                        if c["caseId"] not in missing])
    finally:
        runtime.close()
    output.mkdir(parents=True)
    for name, rows in (("pilot", pilot_rows), ("dev", dev_rows)):
        (output / f"{name}-rows.jsonl").write_text(
            "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    pilot_metrics = by_category(pilot_rows, categories)
    dev_metrics = {m: summarize([r for r in dev_rows if r["method"] == m])
                   for m in (BASE, STRUCTURED)}
    live = [json.loads(x) for x in (root / PILOT_ROWS).read_text("utf-8").splitlines()]
    summary = {
        "schemaVersion": "t153-offline-v1", "llmCalls": 0, "missingPlans": missing,
        "pilotParityMismatches": pilot_parity(pilot_rows, live),
        "pilot": pilot_metrics, "g1": gate_g1(pilot_metrics),
        "dev": {"cases": len(dev_rows) // 2, **dev_metrics},
        "g2": gate_g2(dev_metrics[BASE], dev_metrics[STRUCTURED]),
        "devChanged": sum(1 for b, s in zip(dev_rows[::2], dev_rows[1::2], strict=True)
                          if b["evidenceIds"] != s["evidenceIds"]),
    }
    (output / "summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    report = asyncio.run(run(Path.cwd().resolve(), args.output_dir.resolve()))
    print(json.dumps({k: report[k] for k in ("missingPlans", "pilotParityMismatches", "g1", "g2",
                                             "devChanged")}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
