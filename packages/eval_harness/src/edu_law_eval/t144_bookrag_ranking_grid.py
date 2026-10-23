"""ADR-0101 dev grid for BookRAG GRAPH_PRIOR_V1 (T144D): 0 LLM, saved planner responses.

The grid and the selection rule are fixed here before any run. Selection uses the
T140 dev split only; the ADR-0100 gate is then evaluated on the selected settings and
the graph's own contribution is reported against the same settings with β = λ = 0.
Because selection and gate share dev, a pass still needs a held-out decision by the user.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import re
from collections.abc import Mapping, Sequence
from itertools import product
from pathlib import Path
from typing import Any

from edu_law_rag.retrieval.bookrag.bundle import BookRAGConfig
from edu_law_rag.retrieval.bookrag.operators import BookRAGRankingProfile, RankingSettings
from edu_law_rag.workflow.runtime import build_workflow_runtime, load_bookrag_config

from edu_law_eval.benchmark_paths import T140_SPLIT_V1
from edu_law_eval.offline_branch_eval import (
    METRICS,
    SavedPlanClient,
    development_cases,
    load_saved_plans,
    offline_providers,
    summarize,
)
from edu_law_eval.t143_graph_v2_gate import (
    ALIGNED_BUNDLE,
    COMPARISON,
    PLAN_LOGS,
    T141_PROFILE,
    _score_branch,
    gate,
    no_loss,
    routes_to_hierarchy,
)

GRAPH_WEIGHTS = (0.0, 0.25)
SUBQUERY_WEIGHTS = (1.0, 0.5, 0.25, 0.0)
CORRESPONDENCE_WEIGHTS = (0.0, 0.5, 1.0)
T143_ROWS = Path("tmp/t143/graph-v2-gate-dev-v1/rows.jsonl")
# ADR-0101 D2 (user approved 17/10/2026): graph widens the pool; fixed before running.
POOL_GRAPH_WEIGHTS = (0.0, 0.25)
POOL_SUBQUERY_WEIGHTS = (0.25, 0.0)
POOL_CORRESPONDENCE_WEIGHTS = (0.0, 0.5)
D2_FCR_TOLERANCE = 0.006  # = 2 dev cases' worth of final-context recall (user decision)
V1_REPORT = Path("tmp/t144/bookrag-ranking-grid-dev-v1/report.json")


def grid() -> list[RankingSettings]:
    return [
        RankingSettings(profile=BookRAGRankingProfile.GRAPH_PRIOR_V1, graph_weight=beta,
                        subquery_weight=subquery, correspondence_weight=link)
        for beta, subquery, link in product(GRAPH_WEIGHTS, SUBQUERY_WEIGHTS,
                                            CORRESPONDENCE_WEIGHTS)
    ]


def pool_grid() -> list[RankingSettings]:
    return [
        RankingSettings(profile=BookRAGRankingProfile.GRAPH_PRIOR_V1, graph_weight=beta,
                        subquery_weight=subquery, correspondence_weight=link, graph_pool=True)
        for beta, subquery, link in product(POOL_GRAPH_WEIGHTS, POOL_SUBQUERY_WEIGHTS,
                                            POOL_CORRESPONDENCE_WEIGHTS)
    ]


def name(settings: RankingSettings) -> str:
    return (f"PRIOR_b{settings.graph_weight:g}_s{settings.subquery_weight:g}"
            f"_l{settings.correspondence_weight:g}" + ("_pool" if settings.graph_pool else ""))


def adaptive(bookrag: Mapping[str, Any], hybrid: Mapping[str, Any],
             routed: Mapping[str, bool]) -> dict[str, Any]:
    return {case: (bookrag if routed[case] else hybrid)[case] for case in routed}


def select(summaries: Mapping[str, Mapping[str, Mapping[str, float]]],
           fcr_tolerance: float = 0.0) -> str | None:
    """Feasible: no dev metric below legacy BookRAG v2, Adaptive no metric below Hybrid T141.

    Objective: mean(R@5, MRR@5) of BookRAG on multi-regulation comparisons; ties go to the
    simplest settings (smaller β, larger subquery weight, smaller λ) by the name order below.
    """
    legacy, hybrid = summaries["BOOKRAG_LEGACY"]["ALL"], summaries["HYBRID_T141"]["ALL"]
    feasible = [
        key for key in summaries if key.startswith("PRIOR_")
        and no_loss(summaries[key]["ALL"], legacy, fcr_tolerance)
        and no_loss(summaries["SIM_" + key]["ALL"], hybrid, fcr_tolerance)
    ]
    if not feasible:
        return None

    def objective(key: str) -> float:
        compared = summaries[key][COMPARISON]
        return round((compared["recallAt5"] + compared["mrrAt5"]) / 2, 6)

    def simplicity(key: str) -> tuple[float, float, float, float]:
        beta, subquery, link = (float(v) for v in re.findall(r"_[bsl]([0-9.]+)", key))
        return beta, -subquery, link, float(key.endswith("_pool"))

    return max(feasible, key=lambda key: (objective(key), tuple(-v for v in simplicity(key))))


def _subsets(
    cases: Sequence[Mapping[str, Any]], routed: Mapping[str, bool],
) -> dict[str, list[str]]:
    return {"ALL": [str(c["caseId"]) for c in cases],
            COMPARISON: [case for case, chosen in routed.items() if chosen]}


async def run(root: Path, split: Path, output: Path) -> dict[str, Any]:
    root, output = root.resolve(), output.resolve()
    if not output.is_relative_to(root / "tmp") or output.exists():
        raise ValueError("Use a new output directory under repository tmp")
    plans = load_saved_plans([root / log for log in PLAN_LOGS])
    cases = [c for c in development_cases(root, split) if str(c["question"]) in plans]
    routed = {str(c["caseId"]): routes_to_hierarchy(str(c["question"])) for c in cases}
    subsets = _subsets(cases, routed)
    config = BookRAGConfig.model_validate(
        load_bookrag_config(root).model_copy(update={"bundle_path": ALIGNED_BUNDLE}).model_dump())
    runtime = build_workflow_runtime(root, {}, providers=offline_providers(SavedPlanClient(plans)),
                                     bookrag_config=config, **T141_PROFILE)
    variants: dict[str, dict[str, Any]] = {}
    try:
        assert runtime.bookrag is not None
        operators = runtime.bookrag.operators
        variants["HYBRID_T141"] = await _score_branch(runtime, cases, bookrag=False)
        variants["BOOKRAG_LEGACY"] = await _score_branch(runtime, cases, bookrag=True)
        for settings in grid():
            operators.ranking = settings
            rows = await _score_branch(runtime, cases, bookrag=True)
            variants[name(settings)] = rows
            variants["SIM_" + name(settings)] = adaptive(rows, variants["HYBRID_T141"], routed)
            print(name(settings), summarize(list(rows.values())), flush=True)
    finally:
        runtime.close()
    summaries = {key: {subset: summarize([rows[i] for i in ids]) for subset, ids in subsets.items()}
                 for key, rows in variants.items()}
    saved = [json.loads(line) for line in (root / T143_ROWS).read_text("utf-8").splitlines()]
    parity = all(variants["BOOKRAG_LEGACY"][row["caseId"]]["evidenceIds"] == row["evidenceIds"]
                 for row in saved if row["variant"] == "BOOKRAG_V2")
    selected = select(summaries)
    report: dict[str, Any] = {
        "schemaVersion": "t144-bookrag-ranking-grid-v1", "split": split.as_posix(),
        "side": "DEV_ONLY", "llmCalls": 0, "caseCount": len(cases),
        "subsetSizes": {k: len(v) for k, v in subsets.items()},
        "legacyParityWithT143": parity, "selected": selected,
        "gateBaseline": "BOOKRAG_T128 slot = legacy skyline on Graph v2 (>= T128 on dev)",
        "grid": {"graphWeights": GRAPH_WEIGHTS, "subqueryWeights": SUBQUERY_WEIGHTS,
                 "correspondenceWeights": CORRESPONDENCE_WEIGHTS},
        "summary": summaries,
    }
    if selected is not None:
        base = selected.split("_")
        no_graph = "_".join([base[0], "b0", base[2], "l0"])
        report["graphContribution"] = {
            "selected": selected, "sameSettingsWithoutGraph": no_graph,
            "bookragAll": {m: summaries[selected]["ALL"][m] - summaries[no_graph]["ALL"][m]
                           for m in METRICS},
            "bookragComparison": {
                m: summaries[selected][COMPARISON][m] - summaries[no_graph][COMPARISON][m]
                for m in METRICS},
        }
        report["gate"] = gate({
            subset: {"BOOKRAG_T128": summaries["BOOKRAG_LEGACY"][subset],
                     "BOOKRAG_V2": summaries[selected][subset],
                     "HYBRID_T141": summaries["HYBRID_T141"][subset],
                     "ADAPTIVE_SIM_V2": summaries["SIM_" + selected][subset]}
            for subset in ("ALL", COMPARISON)
        })
    output.mkdir(parents=True)
    (output / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    with (output / "rows.jsonl").open("w", encoding="utf-8") as handle:
        for key, rows in variants.items():
            if not key.startswith("SIM_"):
                for row in rows.values():
                    handle.write(json.dumps({"variant": key, **row}) + "\n")
    return report


def _no_graph(key: str) -> str:
    """The same settings with every graph use removed: β = 0, λ = 0, no graph pool."""
    subquery = re.findall(r"_s([0-9.]+)", key)[0]
    return f"PRIOR_b0_s{subquery}_l0"


async def run_pool(root: Path, split: Path, output: Path) -> dict[str, Any]:
    """ADR-0101 D2: score the 8 graph-pool settings, then select over all 32 with tolerance."""
    root, output = root.resolve(), output.resolve()
    if not output.is_relative_to(root / "tmp") or output.exists():
        raise ValueError("Use a new output directory under repository tmp")
    previous = json.loads((root / V1_REPORT).read_text(encoding="utf-8"))
    summaries: dict[str, Any] = dict(previous["summary"])
    v1_rows = (root / V1_REPORT).parent / "rows.jsonl"
    hybrid = {row["caseId"]: row for row in map(json.loads, v1_rows.read_text("utf-8").splitlines())
              if row["variant"] == "HYBRID_T141"}
    plans = load_saved_plans([root / log for log in PLAN_LOGS])
    cases = [c for c in development_cases(root, split) if str(c["question"]) in plans]
    routed = {str(c["caseId"]): routes_to_hierarchy(str(c["question"])) for c in cases}
    subsets = _subsets(cases, routed)
    if set(hybrid) != set(routed):
        raise ValueError("Saved T144D rows do not cover the same dev cases")
    config = BookRAGConfig.model_validate(
        load_bookrag_config(root).model_copy(update={"bundle_path": ALIGNED_BUNDLE}).model_dump())
    runtime = build_workflow_runtime(root, {}, providers=offline_providers(SavedPlanClient(plans)),
                                     bookrag_config=config, **T141_PROFILE)
    variants: dict[str, dict[str, Any]] = {}
    try:
        assert runtime.bookrag is not None
        for settings in pool_grid():
            runtime.bookrag.operators.ranking = settings
            rows = await _score_branch(runtime, cases, bookrag=True)
            variants[name(settings)] = rows
            variants["SIM_" + name(settings)] = adaptive(rows, hybrid, routed)
            print(name(settings), summarize(list(rows.values())), flush=True)
    finally:
        runtime.close()
    for key, rows in variants.items():
        summaries[key] = {subset: summarize([rows[i] for i in ids])
                          for subset, ids in subsets.items()}
    selected = select(summaries, D2_FCR_TOLERANCE)
    report: dict[str, Any] = {
        "schemaVersion": "t144-bookrag-ranking-grid-v2-pool", "split": split.as_posix(),
        "side": "DEV_ONLY", "llmCalls": 0, "caseCount": len(cases),
        "subsetSizes": {k: len(v) for k, v in subsets.items()},
        "fcrTolerance": D2_FCR_TOLERANCE,
        "toleranceDecision": "User decision 17/10/2026 after seeing T144D (ADR-0101 addendum)",
        "previousReport": V1_REPORT.as_posix(), "candidates": sorted(
            k for k in summaries if k.startswith("PRIOR_")),
        "selected": selected, "summary": summaries,
    }
    if selected is not None:
        no_graph = _no_graph(selected)
        report["graphContribution"] = {
            "selected": selected, "sameSettingsWithoutGraph": no_graph,
            **{subset: {m: summaries[selected][subset][m] - summaries[no_graph][subset][m]
                        for m in METRICS} for subset in ("ALL", COMPARISON)},
        }
        report["gate"] = gate({
            subset: {"BOOKRAG_T128": summaries["BOOKRAG_LEGACY"][subset],
                     "BOOKRAG_V2": summaries[selected][subset],
                     "HYBRID_T141": summaries["HYBRID_T141"][subset],
                     "ADAPTIVE_SIM_V2": summaries["SIM_" + selected][subset]}
            for subset in ("ALL", COMPARISON)
        }, D2_FCR_TOLERANCE)
    output.mkdir(parents=True)
    (output / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    with (output / "rows.jsonl").open("w", encoding="utf-8") as handle:
        for key, rows in variants.items():
            if not key.startswith("SIM_"):
                for row in rows.values():
                    handle.write(json.dumps({"variant": key, **row}) + "\n")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split", type=Path, default=Path(T140_SPLIT_V1))
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--mode", choices=("grid", "pool"), default="grid")
    args = parser.parse_args()
    runner = run_pool if args.mode == "pool" else run
    report = asyncio.run(runner(Path.cwd(), args.split, args.output_dir))
    print(json.dumps({k: report.get(k) for k in ("legacyParityWithT143", "selected",
                                                  "graphContribution", "gate")}, indent=1))


if __name__ == "__main__":
    main()
