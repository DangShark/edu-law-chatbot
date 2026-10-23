"""T149 re-score of every retrieval method on the main benchmark (T146 dataset, user-chosen).

A retrieval score depends only on the case's evidence requirement groups and the visible
context, so only cases whose groups changed between the archived dataset and the current
one can move. Every other saved row is reused unchanged. Changed cases are replayed
offline (0 LLM) and must reproduce the saved evidence and, scored on the previous
dataset, the saved scores before they are scored on the current dataset.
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
from edu_law_rag.workflow.contracts import QuestionContext
from edu_law_rag.workflow.routing import RouterProfile
from edu_law_rag.workflow.runtime import build_workflow_runtime, load_bookrag_config

from edu_law_eval.benchmark_paths import T140_SPLIT_V1
from edu_law_eval.bookrag_native import open_native_bookrag
from edu_law_eval.development_quality_check import evidence_requirement_groups
from edu_law_eval.evaluation_split import load_split
from edu_law_eval.offline_branch_eval import (
    DATASET,
    METRICS,
    SavedPlanClient,
    load_saved_plans,
    offline_providers,
)
from edu_law_eval.retrieval_comparison import visible_context
from edu_law_eval.retrieval_scoring import score_retrieval_case
from edu_law_eval.t140_retrieval_compare import NATIVE, NATIVE_FAMILY, score_units
from edu_law_eval.t141_retrieval300 import BASELINE_ROOT, BOOKRAG_100, NATIVES, run_natives
from edu_law_eval.t143_graph_v2_gate import T141_PROFILE
from edu_law_eval.t145_adaptive_dev import RANKING_ENV
from edu_law_eval.t147_heldout import PREVIOUS_DATASET, baseline_rows

SPLIT = Path(T140_SPLIT_V1)
T141_DIR = Path("tmp/t141/retrieval300-v1")
V4_DEV = Path("tmp/t145/dev-v1/adaptive_v4.jsonl")
V4_DEV_PLANS = Path("tmp/t145/dev-v1/adaptive_v4-budget/attempts.jsonl")
V4_HELDOUT = Path("tmp/t147/heldout-v1/retrieval-v4.jsonl")
V4_HELDOUT_FREEZE = Path("tmp/t147/heldout-v1/freeze.json")
METHODS = ("ADAPTIVE_V4", "ADAPTIVE_T141", "B2_HYBRID", "B3_GRAPH", NATIVE, NATIVE_FAMILY)


def _jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x]


def _groups(case: Mapping[str, Any]) -> str | None:
    try:
        return repr(evidence_requirement_groups(case))
    except ValueError:  # behavior cases carry no usable evidence groups
        return None


def changed_case_ids(previous: Sequence[Mapping[str, Any]],
                     current: Sequence[Mapping[str, Any]]) -> list[str]:
    """Cases whose scoring evidence groups differ between two dataset revisions."""
    before = {str(c["caseId"]): _groups(c) for c in previous}
    return sorted(str(c["caseId"]) for c in current
                  if before.get(str(c["caseId"])) != _groups(c))


def flat(record: Mapping[str, Any]) -> dict[str, Any]:
    score = record.get("score") or {}
    return {"caseId": record["caseId"], "caseType": record.get("caseType"),
            "status": record.get("status"),
            **{m: float(score.get(m) or 0.0) for m in METRICS}}


def _scores(score: Any) -> dict[str, float]:
    return {"recallAt5": score.recall_at_5 or 0.0, "mrrAt5": score.mrr_at_5 or 0.0,
            "finalContextRecall": score.final_context_recall or 0.0}


def _same(left: Mapping[str, Any], right: Mapping[str, Any]) -> bool:
    return all(abs(float(left[m]) - float(right[m])) <= 1e-9 for m in METRICS)


def summarize(rows: Mapping[str, Mapping[str, Any]], ids: Sequence[str]) -> dict[str, Any]:
    """Mean over ``ids``; a missing row or an unscored status counts as zero."""
    stats: dict[str, Any] = {"n": len(ids), "missing": sum(i not in rows for i in ids)}
    for metric in METRICS:
        stats[metric] = sum(float(rows.get(i, {}).get(metric, 0.0)) for i in ids) / len(ids)
    return stats


async def _replay_v4(root: Path, cases: Sequence[Mapping[str, Any]],
                     saved: Mapping[str, Mapping[str, Any]]) -> dict[str, Any]:
    """Adaptive V4 dev rows: same branch as the saved route, saved planner responses."""
    plans = SavedPlanClient(load_saved_plans([root / V4_DEV_PLANS]))
    runtime = build_workflow_runtime(root, dict(RANKING_ENV), providers=offline_providers(plans),
                                     **{**T141_PROFILE, "router_profile": RouterProfile.V4})
    evidence = {}
    try:
        for case in cases:
            hierarchy = saved[case["caseId"]]["initialRoute"] == "HIERARCHICAL_RAG"
            result = await runtime.workflow.retrieve(
                str(case["question"]), QuestionContext(),
                request_id=f"t149-replay-{case['caseId']}",
                bookrag_only=hierarchy, hybrid_only=not hierarchy)
            evidence[case["caseId"]] = result.evidence
        return {"evidence": evidence, "sources": runtime.sources}
    finally:
        runtime.close()


def rescore_v4(root: Path, previous: Mapping[str, Mapping[str, Any]],
               current: Mapping[str, Mapping[str, Any]], case_ids: Sequence[str],
               ) -> dict[str, dict[str, Any]]:
    saved = {r["caseId"]: r for r in _jsonl(root / V4_DEV)}
    ids = [i for i in case_ids if i in saved]
    replay = asyncio.run(_replay_v4(root, [current[i] for i in ids], saved))
    rows, mismatched = {}, []
    for case_id in ids:
        evidence = replay["evidence"][case_id]
        units = visible_context(evidence, replay["sources"])
        groups = evidence_requirement_groups(previous[case_id])
        before = _scores(score_retrieval_case(groups, units))
        if [e.node_id for e in evidence] != saved[case_id]["evidenceIds"] or not _same(
                before, flat(saved[case_id])):
            mismatched.append(case_id)
        rows[case_id] = {**flat(saved[case_id]), **_scores(score_retrieval_case(
            evidence_requirement_groups(current[case_id]), units))}
    if mismatched:
        raise ValueError(f"Adaptive V4 replay does not reproduce saved rows: {mismatched}")
    return rows


def rescore_bookrag(root: Path, previous: Mapping[str, Mapping[str, Any]],
                    current: Mapping[str, Mapping[str, Any]], case_ids: Sequence[str],
                    saved: Mapping[str, Mapping[str, Mapping[str, Any]]], bookrag_root: Path,
                    ) -> dict[str, dict[str, dict[str, Any]]]:
    """BookRAG native (node and family views) from the saved native plan, 0 LLM."""
    config = load_bookrag_config(root)
    encoder = load_encoder(root, config.model_cache_path)
    sources = SourceResolver(clean_tree_path=root / config.bundle_path / "citation-tree.json",
                             repository_root=root, aggregate_articles=True)
    rows: dict[str, dict[str, dict[str, Any]]] = {NATIVE: {}, NATIVE_FAMILY: {}}
    mismatched = []
    with open_native_bookrag(bookrag_root, root / "data/processed",
                             lambda text: encoder.embed_query(text)) as native:
        for case_id in case_ids:
            node_row, family_row = saved[NATIVE][case_id], saved[NATIVE_FAMILY][case_id]
            if node_row.get("plan") is None:  # planner error: unscored, unchanged
                rows[NATIVE][case_id], rows[NATIVE_FAMILY][case_id] = (
                    flat(node_row), flat(family_row))
                continue
            result = native.retrieve(str(current[case_id]["question"]), node_row["plan"])
            for method, units, ids_key in (
                    (NATIVE, native.node_units(result), "visibleNodeIds"),
                    (NATIVE_FAMILY, native.family_units(result), "familyIds")):
                row = saved[method][case_id]
                before = score_units(previous[case_id], units, sources)
                if ([u.node_id for u in units] != row.get(ids_key, row.get("visibleNodeIds"))
                        or not _same(flat({"caseId": case_id, "score": before}), flat(row))):
                    mismatched.append(f"{method}:{case_id}")
                rows[method][case_id] = flat(
                    {**row, "score": score_units(current[case_id], units, sources)})
    if mismatched:
        raise ValueError(f"BookRAG native replay does not reproduce saved rows: {mismatched}")
    return rows


def rescore_natives(root: Path, output: Path, environment: Mapping[str, str],
                    current: Mapping[str, Mapping[str, Any]], case_ids: Sequence[str],
                    saved: Mapping[str, Mapping[str, Mapping[str, Any]]],
                    ) -> dict[str, dict[str, dict[str, Any]]]:
    """B2/B3 re-run (deterministic, guarded against LLM calls); evidence must match."""
    # The suite only instantiates the provider the T141 natives run used; any call is fatal.
    suite_env = {**environment, "WORKFLOW_LLM_PROVIDER": "EMPIRIOLABS"}
    rerun = asyncio.run(run_natives(root, output, suite_env, [current[i] for i in case_ids]))
    mismatched = [f"{m}:{i}" for m in NATIVES for i in case_ids
                  if rerun[m][i]["evidenceIds"] != saved[m][i]["evidenceIds"]]
    if mismatched:
        raise ValueError(f"Native re-run does not reproduce saved evidence: {mismatched}")
    return {m: {i: flat(rerun[m][i]) for i in case_ids} for m in NATIVES}


def saved_rows(root: Path) -> dict[str, dict[str, dict[str, Any]]]:
    """Saved per-case rows of every method, as recorded (previous dataset except V4 held-out)."""
    rows: dict[str, dict[str, dict[str, Any]]] = {m: {} for m in METHODS}
    for record in _jsonl(root / T141_DIR / "adaptive_t141.jsonl"):
        rows["ADAPTIVE_T141"][record["caseId"]] = record
    for record in _jsonl(root / T141_DIR / "natives.jsonl"):
        rows[record["method"]][record["caseId"]] = record
    for path in (root / BOOKRAG_100, root / T141_DIR / "bookrag.jsonl"):
        for record in _jsonl(path):
            rows[record["method"]].setdefault(record["caseId"], record)
    for path in (root / V4_DEV, root / V4_HELDOUT):
        for record in _jsonl(path):
            rows["ADAPTIVE_V4"][record["caseId"]] = record
    return rows


def run(root: Path, output: Path, environment: Mapping[str, str],
        bookrag_root: Path) -> dict[str, Any]:
    root, output = root.resolve(), output.resolve()
    if not output.is_relative_to(root / "tmp") or output.exists():
        raise ValueError("Use a new output directory under repository tmp")
    output.mkdir(parents=True)
    split = load_split(root / SPLIT, root / DATASET)
    previous_cases = json.loads((root / PREVIOUS_DATASET).read_text(encoding="utf-8"))
    current_cases = json.loads((root / DATASET).read_text(encoding="utf-8"))
    previous = {c["caseId"]: c for c in previous_cases}
    current = {c["caseId"]: c for c in current_cases}
    heldout_dataset = json.loads((root / V4_HELDOUT_FREEZE).read_text("utf-8"))["dataset"]
    sides = {"dev": [i for i in split["devCaseIds"] if _groups(current[i]) is not None],
             "heldout": [i for i in split["heldOutCaseIds"] if _groups(current[i]) is not None]}
    sides["all"] = sides["dev"] + sides["heldout"]
    changed = [i for i in changed_case_ids(previous_cases, current_cases) if i in sides["all"]]
    dev_changed = [i for i in changed if i in sides["dev"]]
    raw = saved_rows(root)
    rows = {m: {i: flat(r) for i, r in raw[m].items()} for m in METHODS}
    before = {m: {side: summarize(rows[m], ids) for side, ids in sides.items()} for m in METHODS}
    rescored: dict[str, dict[str, dict[str, Any]]] = {
        "ADAPTIVE_V4": rescore_v4(root, previous, current, dev_changed),
        "ADAPTIVE_T141": {r["caseId"]: r for r in baseline_rows(root, changed)},
        **rescore_natives(root, output, environment, current, changed, raw),
        **rescore_bookrag(root, previous, current, changed, raw, bookrag_root),
    }
    for method, updates in rescored.items():
        for case_id, row in updates.items():
            rows[method][case_id] = {**rows[method].get(case_id, {}), **row}
    with (output / "rows.jsonl").open("w", encoding="utf-8") as sink:
        for method in METHODS:
            for case_id in sides["all"]:
                sink.write(json.dumps({"method": method, **rows[method].get(case_id, {
                    "caseId": case_id}), "rescored": case_id in rescored[method]},
                    ensure_ascii=False) + "\n")
    report = {
        "schemaVersion": "t149-benchmark-rescore-v1", "llmCalls": 0,
        "dataset": {"current": split["sourceSha256"],
                    "v4HeldoutScoredOn": heldout_dataset.get("dataset")},
        "changedCaseIds": changed,
        "rescored": {m: sorted(u) for m, u in rescored.items()},
        "savedSummaryAsRecorded": before,
        "summary": {m: {side: summarize(rows[m], ids) for side, ids in sides.items()}
                    for m in METHODS},
        "v4BookRAGShare": {side: sum(raw["ADAPTIVE_V4"][i].get("initialRoute")
                                     == "HIERARCHICAL_RAG" for i in ids) / len(ids)
                           for side, ids in sides.items()},
    }
    (output / "summary.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n",
                                         encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="T149: chấm lại retrieval trên benchmark chính")
    parser.add_argument("--output-dir", type=Path, default=Path("tmp/t149/benchmark-rescore-v1"))
    parser.add_argument("--bookrag-root", type=Path, default=BASELINE_ROOT / "BookRAG")
    args = parser.parse_args()
    from dotenv import load_dotenv

    load_dotenv(Path.cwd() / ".env", override=False)  # Runtime only; credentials are never logged.
    report = run(Path.cwd(), args.output_dir, dict(os.environ), args.bookrag_root)
    print(json.dumps(report["summary"], indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
