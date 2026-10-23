"""T157J E0: BookIndex v3 retrieval replayed offline on dev (ADR-0109, 0 LLM calls).

Router and planner responses are replayed from journals of earlier live runs, keyed by the
exact messages and output schema. Planner v3 and Select_by_Section need new calls, so every
BookIndex arm uses the recorded v1 planner (category, subqueries, entities); intent-driven
operators therefore only see what the v1 plan carries. A case without a recorded response
is reported and excluded from every arm. Only dev cases are read; held-out is never touched.

Arms (BookRAG forced unless marked Adaptive). Every arm merges planner rankings with the
measured GRAPH_PRIOR_V1 weights, so arms differ only in how BookIndex ranks (E0 v1 compared
BookIndex with subquery weight 1 against the baseline's 0; fixed in v2):
- BOOKRAG_PAPER_V1: the measured branch (GRAPH_PRIOR_V1 graph-pool on Graph v2).
- BOOKINDEX_V3_{FULL,NO_SELECTOR,NO_GRAPH,NO_TEXT}: ADR-0109 Skyline and the paper's Table 7
  variants; BOOKINDEX_V3_TEXT_FIRST_POOL: text head, graph/Selector-found families appended.
- ADAPTIVE_V4_*: router V4 replayed. They are paired among themselves, because forced BookRAG
  arms only replay cases that an earlier run sent to BookRAG.
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
from collections import defaultdict
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from edu_law_rag.retrieval.bookrag.bookindex_operators import BookIndexAblation, BookIndexFusion
from edu_law_rag.workflow.contracts import QuestionContext
from edu_law_rag.workflow.routing import RouterProfile
from edu_law_rag.workflow.runtime import WorkflowRuntime, build_workflow_runtime

from edu_law_eval.benchmark_paths import STRESS_V2_MANIFEST
from edu_law_eval.offline_branch_eval import DATASET, development_cases, summarize
from edu_law_eval.t143_graph_v2_gate import T141_PROFILE
from edu_law_eval.t145_adaptive_dev import RANKING_ENV, SPLIT
from edu_law_eval.t152_stress_pilot import MANIFEST as PILOT_MANIFEST
from edu_law_eval.t153_g3_offline import JOURNALS, load_responses, replay_providers
from edu_law_eval.t153_structured_offline import RULE_GRAPH
from edu_law_eval.t153_structured_offline import _score as score_case

STRESS_MANIFESTS = (PILOT_MANIFEST, Path(STRESS_V2_MANIFEST))
PAPER, FULL = "BOOKRAG_PAPER_V1", "BOOKINDEX_V3_FULL"
TEXT_FIRST, ADAPTIVE_PAPER = "BOOKINDEX_V3_TEXT_FIRST_POOL", "ADAPTIVE_V4_PAPER_V1"
SKY, POOL = BookIndexFusion.SKYLINE, BookIndexFusion.TEXT_FIRST_POOL
# arm -> (ablation, fusion); the PAPER_V1 arms are not BookIndex arms.
BOOKINDEX_ARMS: dict[str, tuple[BookIndexAblation, BookIndexFusion]] = {
    **{f"BOOKINDEX_V3_{a.value}": (a, SKY) for a in BookIndexAblation},
    TEXT_FIRST: (BookIndexAblation.FULL, POOL),
    "ADAPTIVE_V4_BOOKINDEX_V3": (BookIndexAblation.FULL, SKY),
    "ADAPTIVE_V4_BOOKINDEX_V3_TEXT_FIRST_POOL": (BookIndexAblation.FULL, POOL),
}
BOOKINDEX_ENV = {**RANKING_ENV, "ADAPTIVE_BOOKRAG_PROFILE": "BOOKINDEX_V3",
                 "ADAPTIVE_RULE_GRAPH_BUNDLE": RULE_GRAPH.as_posix()}
FROZEN = (DATASET, SPLIT, RULE_GRAPH / "manifest.json", *STRESS_MANIFESTS)


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def stress_categories(root: Path) -> dict[str, str]:
    categories: dict[str, str] = {}
    for manifest in STRESS_MANIFESTS:
        for case_id, entry in json.loads((root / manifest).read_text("utf-8"))["cases"].items():
            categories[case_id] = str(entry["category"])
    return categories


def group_of(case: Mapping[str, Any], categories: Mapping[str, str]) -> str:
    case_id = str(case["caseId"])
    return f"STRESS_{categories[case_id]}" if case_id in categories else str(case["caseType"])


def _runtime(root: Path, responses: Mapping[str, str], arm: str) -> WorkflowRuntime:
    bookindex = arm in BOOKINDEX_ARMS
    ablation, fusion = BOOKINDEX_ARMS.get(arm, (BookIndexAblation.FULL, SKY))
    profile = {k: v for k, v in T141_PROFILE.items() if k != "router_profile"}
    return build_workflow_runtime(
        root, BOOKINDEX_ENV if bookindex else RANKING_ENV, providers=replay_providers(responses),
        router_profile=RouterProfile.V4, bookindex_ablation=ablation, bookindex_fusion=fusion,
        bookindex_legacy_planner=bookindex, **profile)


def origin_share(diagnostics: Mapping[str, Any], top: Sequence[str]) -> float | None:
    """Share of the top-5 units brought in by a structural operator rather than text."""
    book = diagnostics.get("bookIndex")
    if book is None or not top:
        return None
    origins = {**book.get("familyOrigins", {}), **diagnostics.get("bookIndexRelations", {})}
    structural = sum(1 for node in top if origins.get(node, "TEXT") != "TEXT")
    return structural / len(top)


async def score_arm(root: Path, responses: Mapping[str, str], arm: str,
                    cases: Sequence[Mapping[str, Any]],
                    categories: Mapping[str, str]) -> list[dict[str, Any]]:
    runtime = _runtime(root, responses, arm)
    forced = not arm.startswith("ADAPTIVE")
    rows: list[dict[str, Any]] = []
    try:
        for case in cases:
            row: dict[str, Any] = {"caseId": case["caseId"], "method": arm,
                                   "group": group_of(case, categories)}
            try:
                result = await runtime.workflow.retrieve(
                    str(case["question"]), QuestionContext(),
                    request_id=f"t157e0-{case['caseId']}", bookrag_only=forced)
            except RuntimeError:
                rows.append({**row, "replayMissing": True})
                continue
            top = [e.node_id for e in result.evidence[:5]]
            trace = result.trace
            rows.append({**row, "replayMissing": False, "status": result.status,
                         "route": trace.initial_route.value if trace.initial_route else None,
                         "evidenceIds": top,
                         "structuralTop5Share": origin_share(result.diagnostics, top),
                         **score_case(case, result.evidence, runtime)})
    finally:
        runtime.close()
    return rows


def _summaries(rows: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    groups: dict[str, list[Mapping[str, Any]]] = defaultdict(list)
    for row in rows:
        groups[str(row["group"])].append(row)
        groups["STRESS" if str(row["group"]).startswith("STRESS") else "GOLD300"].append(row)
        groups["ALL"].append(row)
    report: dict[str, Any] = {}
    for name, items in sorted(groups.items()):
        shares = [float(r["structuralTop5Share"]) for r in items
                  if r.get("structuralTop5Share") is not None]
        report[name] = {"cases": len(items), **summarize(items),
                        **({"structuralTop5Share": sum(shares) / len(shares)} if shares else {})}
    return report


async def run(root: Path, output: Path, arms: Sequence[str]) -> dict[str, Any]:
    if not output.is_relative_to(root / "tmp") or output.exists():
        raise ValueError("Use a new output directory under repository tmp")
    responses = load_responses([root / j for j in JOURNALS if (root / j).exists()])
    categories = stress_categories(root)
    cases = development_cases(root, root / SPLIT)
    output.mkdir(parents=True)
    rows = {arm: await score_arm(root, responses, arm, cases, categories) for arm in arms}
    (output / "rows.jsonl").write_text("".join(
        json.dumps(r, ensure_ascii=False) + "\n" for arm_rows in rows.values() for r in arm_rows),
        encoding="utf-8")
    report: dict[str, Any] = {
        "schemaVersion": "t157-e0-offline-v2", "decision": "ADR-0109", "llmCalls": 0,
        "recordedResponses": len(responses), "devCases": len(cases),
        "hashes": {path.as_posix(): _sha(root / path) for path in FROZEN},
        "pairing": {}, "arms": {},
    }
    for family in ("FORCED", "ADAPTIVE"):
        members = {arm: arm_rows for arm, arm_rows in rows.items()
                   if arm.startswith("ADAPTIVE") == (family == "ADAPTIVE")}
        if not members:
            continue
        available = set.intersection(*({r["caseId"] for r in arm_rows if not r["replayMissing"]}
                                       for arm_rows in members.values()))
        report["pairing"][family] = {
            "pairedCases": len(available),
            "replayMissing": sorted({str(c["caseId"]) for c in cases} - available)}
        paired = {arm: [r for r in arm_rows if r["caseId"] in available]
                  for arm, arm_rows in members.items()}
        report["arms"].update({arm: _summaries(arm_rows) for arm, arm_rows in paired.items()})
        base = paired.get(PAPER) or paired.get(ADAPTIVE_PAPER)
        for arm, arm_rows in paired.items():
            if base is not None:
                report["arms"][arm]["top5ChangedVsPaper"] = sum(
                    a["evidenceIds"] != b["evidenceIds"]
                    for a, b in zip(base, arm_rows, strict=True))
    (output / "summary.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n",
                                         encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--arms", nargs="+",
                        default=[PAPER, *BOOKINDEX_ARMS, ADAPTIVE_PAPER])
    args = parser.parse_args()
    report = asyncio.run(run(Path.cwd().resolve(), args.output_dir.resolve(), args.arms))
    print(json.dumps({"recordedResponses": report["recordedResponses"],
                      "pairing": {k: v["pairedCases"] for k, v in report["pairing"].items()}}))
    for arm, groups in report["arms"].items():
        for name in ("ALL", "GOLD300", "STRESS"):
            if name in groups:
                g = groups[name]
                print(f"{arm:28s} {name:8s} n={g['cases']:3d} R@5={g['recallAt5']:.4f} "
                      f"MRR={g['mrrAt5']:.4f} FCR={g['finalContextRecall']:.4f} "
                      f"struct={g.get('structuralTop5Share', float('nan')):.2f}")


if __name__ == "__main__":
    main()
