"""ADR-0100 gate for Graph v2 (T143F): dev-only, 0 LLM, saved planner responses.

Scores the forced BookRAG branch on the parent (T128) and the aligned bundle, the
T141 Hybrid branch, and an Adaptive simulation that sends multi-regulation
comparisons to BookRAG v2. The simulation's route rule is a deterministic proxy
for the proposed router V3 (question features only, never labels or case IDs);
it is not the LLM router, which is measured live only after this gate passes.
"""

from __future__ import annotations

import argparse
import asyncio
import json
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from edu_law_rag.retrieval.bookrag.bundle import DOCUMENT_IDS, BookRAGConfig
from edu_law_rag.retrieval.bookrag.profile import profile_question
from edu_law_rag.workflow.article_merge import EvidenceUnitProfile
from edu_law_rag.workflow.contracts import QuestionContext
from edu_law_rag.workflow.runtime import build_workflow_runtime, load_bookrag_config

from edu_law_eval.benchmark_paths import T140_SPLIT_V1
from edu_law_eval.development_quality_check import evidence_requirement_groups
from edu_law_eval.offline_branch_eval import (
    METRICS,
    SavedPlanClient,
    development_cases,
    load_saved_plans,
    offline_providers,
    summarize,
    top5_bytes,
)
from edu_law_eval.retrieval_comparison import visible_context
from edu_law_eval.retrieval_scoring import score_retrieval_case
from edu_law_eval.t140_dev_retrieval import METHODS as T140_METHODS

ALIGNED_BUNDLE = Path("data/indexes/bookrag-aiteamvn-2048-v2-aligned-20261017")
T141_PROFILE: dict[str, Any] = {
    **T140_METHODS["ADAPTIVE_T140"],
    "evidence_unit_profile": EvidenceUnitProfile.ARTICLE_MERGE_V1,
}
PLAN_LOGS = (
    Path("tmp/t140/dev-retrieval-v1/budget/attempts.jsonl"),
    Path("tmp/t138/retrieval100-20261016/live/budget/attempts.jsonl"),
    Path("tmp/t132c/development-20261015/attempts.jsonl"),
)
COMPARISON = "MULTI_REGULATION_COMPARISON"


def routes_to_hierarchy(question: str) -> bool:
    """Proxy rule: a comparison naming (or implying) at least two regulations."""
    profile = profile_question(question, set(DOCUMENT_IDS), resolve_document_aliases=True)
    return profile.comparison and len(profile.target_documents) >= 2


def no_loss(candidate: Mapping[str, float], reference: Mapping[str, float],
            fcr_tolerance: float = 0.0) -> bool:
    """R@5 and MRR@5 never below the reference; FCR within the user-approved tolerance."""
    return all(
        candidate[m] >= reference[m] - (fcr_tolerance if m == "finalContextRecall" else 0.0)
        - 1e-12 for m in METRICS
    )


def gate(summary: Mapping[str, Mapping[str, Mapping[str, float]]],
         fcr_tolerance: float = 0.0) -> dict[str, Any]:
    """ADR-0100 G2/G3 over ``summary[subset][variant][metric]`` (ALL and COMPARISON).

    ``fcr_tolerance`` is the ADR-0101 user decision (0.006 on dev); 0 is the original gate.
    """
    every, compared = summary["ALL"], summary[COMPARISON]
    g2_no_loss = no_loss(every["BOOKRAG_V2"], every["BOOKRAG_T128"], fcr_tolerance)
    g2_gain = compared["BOOKRAG_V2"]["recallAt5"] > compared["BOOKRAG_T128"]["recallAt5"]
    g3_no_loss = no_loss(every["ADAPTIVE_SIM_V2"], every["HYBRID_T141"], fcr_tolerance)
    g3_gain = any(
        compared["ADAPTIVE_SIM_V2"][m] > compared["HYBRID_T141"][m]
        for m in ("recallAt5", "mrrAt5")
    )
    return {
        "G2": {"noLossAll": g2_no_loss, "comparisonRecallGain": g2_gain,
               "pass": g2_no_loss and g2_gain},
        "G3": {"noLossAll": g3_no_loss, "comparisonGain": g3_gain,
               "pass": g3_no_loss and g3_gain},
        "decision": "PASS" if g2_no_loss and g2_gain and g3_no_loss and g3_gain else "FAIL",
        "fcrTolerance": fcr_tolerance,
    }


async def _score_branch(
    runtime: Any, cases: Sequence[Mapping[str, Any]], *, bookrag: bool,
) -> dict[str, dict[str, Any]]:
    rows = {}
    for case in cases:
        result = await runtime.workflow.retrieve(
            str(case["question"]), QuestionContext(),
            request_id=f"t143-{case['caseId']}", bookrag_only=bookrag, hybrid_only=not bookrag,
        )
        units = visible_context(result.evidence, runtime.sources)
        score = score_retrieval_case(evidence_requirement_groups(case), units)
        rows[str(case["caseId"])] = {
            "caseId": case["caseId"], "caseType": case["caseType"], "status": result.status,
            "evidenceIds": [item.node_id for item in result.evidence],
            "top5Bytes": top5_bytes(result.evidence),
            "recallAt5": score.recall_at_5, "mrrAt5": score.mrr_at_5,
            "finalContextRecall": score.final_context_recall,
        }
    return rows


async def run(root: Path, split: Path, output: Path) -> dict[str, Any]:
    root, output = root.resolve(), output.resolve()
    if not output.is_relative_to(root / "tmp") or output.exists():
        raise ValueError("Use a new output directory under repository tmp")
    plans = load_saved_plans([root / log for log in PLAN_LOGS])
    cases = [c for c in development_cases(root, split) if str(c["question"]) in plans]
    parent = load_bookrag_config(root)
    variants: dict[str, dict[str, dict[str, Any]]] = {}
    for name, config in (("T128", parent),
                         ("V2", parent.model_copy(update={"bundle_path": ALIGNED_BUNDLE}))):
        runtime = build_workflow_runtime(
            root, {}, providers=offline_providers(SavedPlanClient(plans)),
            bookrag_config=BookRAGConfig.model_validate(config.model_dump()), **T141_PROFILE)
        try:
            variants[f"BOOKRAG_{name}"] = await _score_branch(runtime, cases, bookrag=True)
            if name == "T128":
                variants["HYBRID_T141"] = await _score_branch(runtime, cases, bookrag=False)
        finally:
            runtime.close()
    routed = {str(c["caseId"]): routes_to_hierarchy(str(c["question"])) for c in cases}
    variants["ADAPTIVE_SIM_V2"] = {
        case_id: variants["BOOKRAG_V2" if routed[case_id] else "HYBRID_T141"][case_id]
        for case_id in routed
    }
    subsets = {
        "ALL": list(routed),
        COMPARISON: [case_id for case_id, chosen in routed.items() if chosen],
        **{kind: [str(c["caseId"]) for c in cases if c["caseType"] == kind]
           for kind in sorted({str(c["caseType"]) for c in cases})},
    }
    summary = {
        subset: {name: summarize([rows[i] for i in ids]) for name, rows in variants.items()}
        for subset, ids in subsets.items() if ids
    }
    report = {
        "schemaVersion": "t143-graph-v2-gate-v1", "split": split.as_posix(), "side": "DEV_ONLY",
        "llmCalls": 0, "caseCount": len(cases), "alignedBundle": ALIGNED_BUNDLE.as_posix(),
        "routeRule": "comparison marker and >= 2 target regulations -> BookRAG v2 (proxy)",
        "subsetSizes": {k: len(v) for k, v in subsets.items()},
        "summary": summary, "gate": gate(summary),
    }
    output.mkdir(parents=True)
    (output / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    with (output / "rows.jsonl").open("w", encoding="utf-8") as handle:
        for name, rows in variants.items():
            for row in rows.values():
                handle.write(json.dumps({"variant": name, "routedToHierarchy":
                                         routed[str(row["caseId"])], **row}) + "\n")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split", type=Path, default=Path(T140_SPLIT_V1))
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    report = asyncio.run(run(Path.cwd(), args.split, args.output_dir))
    print(json.dumps({"gate": report["gate"], "subsetSizes": report["subsetSizes"],
                      "summary": report["summary"]}, indent=1))


if __name__ == "__main__":
    main()
