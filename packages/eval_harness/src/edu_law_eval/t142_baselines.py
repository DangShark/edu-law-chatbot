"""T142: re-evaluate the GraphRAG-only and BookRAG-only baselines fairly (0 LLM).

* ``graph-grid`` — dev split only: GraphRAG ``LOCAL_SEARCH_V2`` parameter grid through
  the same common scored context as T138/T141 (no LLM call is allowed).
* ``final`` — 268 grounded questions: the chosen GraphRAG configuration, BookRAG-only
  native re-scored on its native selection units with the saved Qwen plans, and the
  T141 rows of Adaptive/HybridRAG reused; tables for all / dev / held-out.

Plans and task records for these baselines live in ``D:/base_line_KLTN`` (user, 17/10).
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from edu_law_rag.retrieval.bookrag.encoder import load_encoder
from edu_law_rag.retrieval.sources import SourceResolver
from edu_law_rag.workflow.runtime import load_bookrag_config

from edu_law_eval.bookrag_native import open_native_bookrag
from edu_law_eval.development_quality_check import evidence_requirement_groups
from edu_law_eval.diagnostic_budget import append_receipt
from edu_law_eval.offline_branch_eval import summarize
from edu_law_eval.retrieval_benchmark import (
    RetrievalBudget,
    collect_retrieval,
    open_benchmark_suite,
)
from edu_law_eval.retrieval_scoring import FinalContextUnit, score_retrieval_case
from edu_law_eval.t140_dev_retrieval import METRICS, paired
from edu_law_eval.t140_retrieval_compare import score_units
from edu_law_eval.t141_retrieval300 import BASELINE_ROOT, grounded_cases, side_summary

T141 = Path("tmp/t141/retrieval300-v1")
BOOKRAG_PLANS = (Path("tmp/t140/retrieval-compare-v1/cases.jsonl"), T141 / "bookrag.jsonl")
GRAPH_GRID = tuple(
    {"retrieval_mode": "LOCAL_SEARCH_V2", "local_top_entities": k, "local_hop_decay": d}
    for k in (10, 20, 40, 80) for d in (0.0, 0.25, 0.5)
)
# G4 (LightRAG-style global relation matching + sharpened weights), entities/hop fixed
# to the v1 dev selection.
GRAPH_GRID_V2 = tuple(
    {"retrieval_mode": "LOCAL_SEARCH_V2", "local_top_entities": 40, "local_hop_decay": 0.25,
     "local_temperature": t, "local_relation_top_k": k, "local_relation_weight": w}
    for t in (0.05, 0.1) for k in (20, 40) for w in (0.5, 1.0)
)
GRAPH = "B3_GRAPH_LOCAL_V2"
BOOKRAG = "BOOKRAG_NATIVE_SELECTION"
TABLE = ("ADAPTIVE_T141", "B2_HYBRID", GRAPH, BOOKRAG, "B3_GRAPH_LEGACY", "BOOKRAG_NATIVE_NODE")


def _jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text("utf8").splitlines() if line]


def _top5(texts: Sequence[str]) -> int:
    return sum(len(text.encode("utf-8")) for text in texts[:5])


async def score_graph(root: Path, output: Path, environment: Mapping[str, str],
                      cases: Sequence[Mapping[str, Any]],
                      options: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    """GraphRAG through the T138 common scored context; any LLM call is fatal."""
    budget = RetrievalBudget(output / f"budget-{len(list(output.glob('budget-*')))}")
    suite_freeze = {"baselineRoot": str(BASELINE_ROOT),
                    "activeBundle": load_bookrag_config(root).bundle_path.as_posix()}
    rows: dict[str, dict[str, Any]] = {}
    with open_benchmark_suite(root, output, suite_freeze, environment, budget,
                              graph_options=options) as suite:
        for case in cases:
            budget.begin(str(case["caseId"]), "B3_GRAPH")
            record = await collect_retrieval(suite, "B3_GRAPH", case["question"], case["caseId"])
            budget.end()
            units = [FinalContextUnit.model_validate(u) for u in record["metricContext"]]
            rows[str(case["caseId"])] = {
                "caseId": case["caseId"], "caseType": case["caseType"], "status": record["status"],
                "score": None if record["status"] == "ERROR" else score_retrieval_case(
                    evidence_requirement_groups(case), units).model_dump(mode="json",
                                                                         by_alias=True),
                "top5Bytes": _top5([u["text"] for u in record["metricContext"]]),
            }
    if budget.calls:
        raise ValueError("GraphRAG baseline unexpectedly called the LLM")
    return rows


def select_graph(summaries: Mapping[str, Mapping[str, float]]) -> str:
    """Highest dev objective; ties go to fewer entities then smaller hop decay."""
    return max(summaries, key=lambda k: (round(summaries[k]["objective"], 6),
                                         -json.loads(k)["local_top_entities"],
                                         -json.loads(k)["local_hop_decay"]))


def run_graph_grid(root: Path, output: Path, environment: Mapping[str, str],
                   grid: Sequence[Mapping[str, Any]] = GRAPH_GRID) -> dict[str, Any]:
    root, output = root.resolve(), output.resolve()
    if not output.is_relative_to(root / "tmp") or output.exists():
        raise ValueError("Use a new output directory under repository tmp")
    output.mkdir(parents=True)
    cases, sides = grounded_cases(root)
    dev = [c for c in cases if sides[c["caseId"]] == "dev"]
    summaries: dict[str, dict[str, float]] = {}
    for options in grid:
        key = json.dumps(options, sort_keys=True)
        rows = asyncio.run(score_graph(root, output, environment, dev, options))
        flat = [{m: (r["score"] or {}).get(m) for m in METRICS} for r in rows.values()]
        summaries[key] = summarize(flat)
        summaries[key]["top5Bytes"] = sum(r["top5Bytes"] for r in rows.values()) / len(rows)
        append_receipt(output / "grid.jsonl", {"options": options, **summaries[key]})
        print(key, {k: round(v, 4) for k, v in summaries[key].items()}, flush=True)
    selected = select_graph(summaries)
    report = {"schemaVersion": "t142-graph-grid-v1", "side": "DEV_ONLY", "cases": len(dev),
              "llmCalls": 0, "summary": summaries, "selected": json.loads(selected)}
    (output / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


def score_bookrag(root: Path, cases: Sequence[Mapping[str, Any]],
                  bookrag_root: Path) -> dict[str, dict[str, dict[str, Any]]]:
    """Re-score BookRAG-only native on its selection units with the saved Qwen plans."""
    plans: dict[str, dict[str, Any] | None] = {}
    for path in BOOKRAG_PLANS:
        for row in _jsonl(root / path):
            if row["method"] == "BOOKRAG_NATIVE":
                plans[row["caseId"]] = row.get("plan")
    config = load_bookrag_config(root)
    encoder = load_encoder(root, config.model_cache_path)
    sources = SourceResolver(clean_tree_path=root / config.bundle_path / "citation-tree.json",
                             repository_root=root, aggregate_articles=True)
    rows: dict[str, dict[str, dict[str, Any]]] = {BOOKRAG: {}, "BOOKRAG_NATIVE_NODE": {}}
    with open_native_bookrag(bookrag_root, root / "data/processed",
                             lambda text: encoder.embed_query(text)) as native:
        for case in cases:
            case_id = str(case["caseId"])
            if case_id not in plans:
                raise ValueError(f"No saved BookRAG plan for {case_id}")
            plan = plans[case_id]
            base = {"caseId": case_id, "caseType": case["caseType"]}
            if plan is None:  # The saved native planner call failed: kept as ERROR.
                for method in rows:
                    rows[method][case_id] = {**base, "status": "ERROR", "score": None}
                continue
            result = native.retrieve(str(case["question"]), plan)
            for method, units in ((BOOKRAG, native.selection_units(result)),
                                  ("BOOKRAG_NATIVE_NODE", native.node_units(result))):
                rows[method][case_id] = {**base, "status": "READY",
                                         "score": score_units(case, units, sources),
                                         "top5Bytes": _top5([u.text for u in units])}
    return rows


def run_final(root: Path, output: Path, environment: Mapping[str, str], grid: Path,
              bookrag_root: Path) -> dict[str, Any]:
    root, output = root.resolve(), output.resolve()
    if not output.is_relative_to(root / "tmp") or output.exists():
        raise ValueError("Use a new output directory under repository tmp")
    output.mkdir(parents=True)
    selected = json.loads((root / grid / "report.json").read_text("utf8"))["selected"]
    cases, sides = grounded_cases(root)
    rows: dict[str, dict[str, Any]] = {}
    rows[GRAPH] = asyncio.run(score_graph(root, output, environment, cases, selected))
    rows.update(score_bookrag(root, cases, bookrag_root))
    for method, path in (("ADAPTIVE_T141", "adaptive_t141.jsonl"),):
        rows[method] = {r["caseId"]: r for r in _jsonl(root / T141 / path)}
    natives = _jsonl(root / T141 / "natives.jsonl")
    rows["B2_HYBRID"] = {r["caseId"]: r for r in natives if r["method"] == "B2_HYBRID"}
    rows["B3_GRAPH_LEGACY"] = {r["caseId"]: r for r in natives if r["method"] == "B3_GRAPH"}
    for method in (GRAPH, BOOKRAG):
        for row in rows[method].values():
            append_receipt(output / "cases.jsonl", {"method": method, **row})
    ids = {"all": sorted(sides), "dev": sorted(i for i, s in sides.items() if s == "dev"),
           "heldout": sorted(i for i, s in sides.items() if s == "heldout")}
    full = {m: {i: rows[m].get(i, {}) for i in ids["all"]} for m in rows}
    report = {
        "schemaVersion": "t142-baselines-v1", "llmCalls": 0, "graphOptions": selected,
        "bookragView": "native selection units (selected family + ancestors it inserted)",
        "summary": {side: {m: side_summary(rows[m], side_ids) for m in TABLE}
                    for side, side_ids in ids.items()},
        "pairedAdaptiveT141": {side: {other: {metric: paired(
            full["ADAPTIVE_T141"], full[other], side_ids, metric) for metric in METRICS}
            for other in ("B2_HYBRID", GRAPH, BOOKRAG)} for side, side_ids in ids.items()},
    }
    (output / "summary.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n",
                                         encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("graph-grid", "graph-grid-v2", "final"))
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--grid", type=Path, default=Path("tmp/t142/graph-grid-dev-v1"))
    parser.add_argument("--bookrag-root", type=Path, default=BASELINE_ROOT / "BookRAG")
    args = parser.parse_args()
    from dotenv import load_dotenv

    root = Path.cwd().resolve()
    load_dotenv(root / ".env", override=False)  # Provider config only; no LLM call is made.
    if args.mode in ("graph-grid", "graph-grid-v2"):
        report = run_graph_grid(root, args.output_dir, dict(os.environ),
                                GRAPH_GRID if args.mode == "graph-grid" else GRAPH_GRID_V2)
        print(json.dumps(report["selected"]))
        return
    final = run_final(root, args.output_dir, dict(os.environ), args.grid, args.bookrag_root)
    print(json.dumps(final["summary"], ensure_ascii=False))


if __name__ == "__main__":
    main()
