"""T141 retrieval comparison on the 268 grounded questions of gold-300 (ADR-0099).

Methods: Adaptive T141 (T140 profiles + ARTICLE_MERGE_V1), Adaptive T140, and the
thesis baselines HybridRAG-only / GraphRAG-only native (common scored context,
0 LLM) and BookRAG-only native (native planner prompt, Qwen planner role).
Results already produced with the same configuration are reused. Every table is
reported for all cases and for the dev / held-out sides of the T140 split. No
answer generation and no judge calls. ``freeze`` must run before ``run``.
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
from typing import Any

from edu_law_rag.providers.query_factory import build_query_providers
from edu_law_rag.retrieval.bookrag.encoder import load_encoder
from edu_law_rag.retrieval.sources import SourceResolver
from edu_law_rag.workflow.article_merge import EvidenceUnitProfile
from edu_law_rag.workflow.contracts import QuestionContext
from edu_law_rag.workflow.runtime import build_workflow_runtime, load_bookrag_config

from edu_law_eval.baseline_comparison import validate_common_profile
from edu_law_eval.benchmark_paths import GOLD_360_V1, T140_SPLIT_V1
from edu_law_eval.bookrag_native import QwenPlannerClient, open_native_bookrag
from edu_law_eval.development_quality_check import evidence_requirement_groups
from edu_law_eval.diagnostic_budget import DiagnosticStop, append_receipt, wrap_diagnostic_providers
from edu_law_eval.evaluation_split import load_split
from edu_law_eval.offline_branch_eval import offline_providers
from edu_law_eval.retrieval_benchmark import (
    RetrievalBudget,
    collect_retrieval,
    open_benchmark_suite,
)
from edu_law_eval.retrieval_comparison import GROUNDED_TYPES
from edu_law_eval.retrieval_scoring import FinalContextUnit, score_retrieval_case
from edu_law_eval.t140_dev_retrieval import METHODS as T140_METHODS
from edu_law_eval.t140_dev_retrieval import METRICS, T138_CASES, collect, paired, summarize
from edu_law_eval.t140_retrieval_compare import NATIVE, NATIVE_FAMILY, native_case

DATASET = Path(GOLD_360_V1)
SPLIT = Path(T140_SPLIT_V1)
T140_DEV = Path("tmp/t140/dev-retrieval-v1/cases.jsonl")
BOOKRAG_100 = Path("tmp/t140/retrieval-compare-v1/cases.jsonl")
BASELINE_ROOT = Path("D:/base_line_KLTN")
NATIVES = ("B2_HYBRID", "B3_GRAPH")
ADAPTIVE: dict[str, dict[str, Any]] = {
    "ADAPTIVE_T141": {**T140_METHODS["ADAPTIVE_T140"],
                      "evidence_unit_profile": EvidenceUnitProfile.ARTICLE_MERGE_V1},
    "ADAPTIVE_T140": dict(T140_METHODS["ADAPTIVE_T140"]),
}
TABLE = ("ADAPTIVE_T141", "ADAPTIVE_T140", "B2_HYBRID", "B3_GRAPH", NATIVE, NATIVE_FAMILY)
FROZEN = (
    DATASET, SPLIT, T140_DEV, BOOKRAG_100, T138_CASES,
    Path("configs/retrieval/article-merge-v1.yaml"),
    Path("configs/retrieval/family-hybrid-v1.yaml"),
    Path("configs/retrieval/bookrag-v1.yaml"),
    *(Path("packages/rag_engine/src/edu_law_rag") / name for name in (
        "workflow/engine.py", "workflow/article_merge.py", "workflow/runtime.py",
        "workflow/routing.py", "workflow/clarification.py",
        "workflow/clarification_grounding.py", "workflow/question_scope.py",
        "workflow/hybrid_context.py", "retrieval/family_hybrid.py", "retrieval/sources.py",
        "retrieval/bookrag/vectors.py", "retrieval/bookrag/retriever.py")),
    *(Path("packages/eval_harness/src/edu_law_eval") / name for name in (
        "t141_retrieval300.py", "t140_dev_retrieval.py", "t140_retrieval_compare.py",
        "bookrag_native.py", "retrieval_benchmark.py", "native_baselines.py")),
)


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text("utf8").splitlines() if line]


def grounded_cases(root: Path) -> tuple[list[dict[str, Any]], dict[str, str]]:
    split = load_split(root / SPLIT, root / DATASET)
    dev = set(split["devCaseIds"])
    cases = [c for c in json.loads((root / DATASET).read_text("utf8"))
             if c["caseType"] in GROUNDED_TYPES]
    return cases, {c["caseId"]: "dev" if c["caseId"] in dev else "heldout" for c in cases}


def freeze(root: Path, output: Path) -> dict[str, Any]:
    root, output = root.resolve(), output.resolve()
    if not output.is_relative_to(root / "tmp") or output.exists():
        raise ValueError("Use a new output directory under repository tmp")
    cases, sides = grounded_cases(root)
    payload = {
        "schemaVersion": "t141-retrieval300-freeze-v1",
        "cases": len(cases), "dev": sum(v == "dev" for v in sides.values()),
        "heldout": sum(v == "heldout" for v in sides.values()),
        "methods": {k: {o: str(v) for o, v in opts.items()} for k, opts in ADAPTIVE.items()},
        "hashes": {p.as_posix(): _sha(root / p) for p in FROZEN},
    }
    output.mkdir(parents=True)
    (output / "freeze.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return payload


def check_freeze(root: Path, output: Path) -> dict[str, Any]:
    payload: dict[str, Any] = json.loads((output / "freeze.json").read_text("utf8"))
    drift = [p for p, h in payload["hashes"].items() if _sha(root / p) != h]
    if drift:
        raise ValueError(f"Frozen inputs changed: {drift}")
    return payload


def _top5(units: Sequence[Mapping[str, Any]]) -> int:
    return sum(len(str(u["text"]).encode("utf-8")) for u in units[:5])


async def run_natives(root: Path, output: Path, environment: Mapping[str, str],
                      cases: Sequence[Mapping[str, Any]]) -> dict[str, dict[str, Any]]:
    """B2/B3 through the T138 common scored context; any LLM call is fatal."""
    budget = RetrievalBudget(output / "natives-budget")
    config = load_bookrag_config(root)
    suite_freeze = {"baselineRoot": str(BASELINE_ROOT),
                    "activeBundle": config.bundle_path.as_posix()}
    rows: dict[str, dict[str, Any]] = {m: {} for m in NATIVES}
    with open_benchmark_suite(root, output, suite_freeze, environment, budget) as suite:
        for case in cases:
            for method in NATIVES:
                budget.begin(str(case["caseId"]), method)
                record = await collect_retrieval(suite, method, case["question"], case["caseId"])
                budget.end()
                if budget.calls:
                    raise ValueError("Native baseline unexpectedly called the LLM")
                units = [FinalContextUnit.model_validate(u) for u in record["metricContext"]]
                row = {"caseId": case["caseId"], "caseType": case["caseType"],
                       "method": method, "status": record["status"],
                       "score": None if record["status"] == "ERROR" else score_retrieval_case(
                           evidence_requirement_groups(case), units,
                       ).model_dump(mode="json", by_alias=True),
                       "top5Bytes": _top5(record["metricContext"]),
                       "evidenceIds": [u["nodeId"] for u in record["metricContext"]]}
                append_receipt(output / "natives.jsonl", row)
                rows[method][str(case["caseId"])] = row
    return rows


def native_parity(rows: Mapping[str, Mapping[str, Any]], root: Path) -> dict[str, Any]:
    """Re-run natives must equal the hashed T138 scores on the 100 shared questions."""
    saved = [r for r in _jsonl(root / T138_CASES) if r["method"] in NATIVES]
    result: dict[str, Any] = {}
    for method in NATIVES:
        same = [r for r in saved if r["method"] == method and r["caseId"] in rows[method]]
        equal = sum(all((rows[method][r["caseId"]]["score"] or {}).get(m)
                        == (r["score"] or {}).get(m) for m in METRICS) for r in same)
        result[method] = {"shared": len(same), "equalScores": equal}
    return result


def run_bookrag(root: Path, output: Path, environment: Mapping[str, str],
                cases: Sequence[Mapping[str, Any]],
                bookrag_root: Path) -> tuple[dict[str, dict[str, Any]], int]:
    rows: dict[str, dict[str, Any]] = {NATIVE: {}, NATIVE_FAMILY: {}}
    config = load_bookrag_config(root)
    encoder = load_encoder(root, config.model_cache_path)
    sources = SourceResolver(clean_tree_path=root / config.bundle_path / "citation-tree.json",
                             repository_root=root, aggregate_articles=True)
    budget = RetrievalBudget(output / "bookrag-budget")
    with ExitStack() as resources:
        providers = wrap_diagnostic_providers(
            resources.enter_context(build_query_providers(environment)), budget)
        client = QwenPlannerClient(providers.planner)
        native = resources.enter_context(open_native_bookrag(
            bookrag_root, root / "data/processed", lambda text: encoder.embed_query(text)))
        for row in _jsonl(root / BOOKRAG_100):
            if row["method"] == NATIVE and row.get("visibleNodeIds"):
                texts = [str(native.records[n]["source_text"]) for n in row["visibleNodeIds"]]
                row["top5Bytes"] = sum(len(t.encode("utf-8")) for t in texts[:5])
            rows[row["method"]][row["caseId"]] = {**row, "reused": True}
        for case in cases:
            case_id = str(case["caseId"])
            if case_id in rows[NATIVE]:
                continue
            record, family = native_case(native, client, budget, case, sources)
            append_receipt(output / "bookrag.jsonl", {"method": NATIVE, **record})
            append_receipt(output / "bookrag.jsonl", {"method": NATIVE_FAMILY, **family})
            rows[NATIVE][case_id], rows[NATIVE_FAMILY][case_id] = record, family
            print(f"{NATIVE} {case_id} {record['status']} calls={budget.calls}", flush=True)
            if budget.stop_reason:
                raise DiagnosticStop(budget.stop_reason)
    return rows, budget.calls


def reuse_t140_dev(root: Path, cases: Sequence[Mapping[str, Any]]) -> dict[str, dict[str, Any]]:
    """Saved live T140 dev rows; top-5 bytes from an exact offline replay (0 LLM)."""
    saved = {r["caseId"]: r for r in _jsonl(root / T140_DEV) if r["method"] == "ADAPTIVE_T140"}
    runtime = build_workflow_runtime(root, {}, providers=offline_providers(),
                                     **ADAPTIVE["ADAPTIVE_T140"])
    rows: dict[str, dict[str, Any]] = {}
    try:
        for case in cases:
            row = saved.get(case["caseId"])
            if row is None:
                continue
            result = asyncio.run(runtime.workflow.retrieve(
                str(case["question"]), QuestionContext(),
                request_id=f"t141-replay-{case['caseId']}", hybrid_only=True))
            same = [e.node_id for e in result.evidence] == row["evidenceIds"]
            rows[case["caseId"]] = {**row, "reused": True, "replayMatches": same,
                                    "top5Bytes": sum(len(e.text.encode("utf-8"))
                                                     for e in result.evidence[:5])
                                    if same else None}
    finally:
        runtime.close()
    return rows


def side_summary(rows: Mapping[str, Mapping[str, Any]], ids: Sequence[str]) -> dict[str, Any]:
    stats = summarize([rows[i] for i in ids if i in rows], ids)
    sizes = [rows[i]["top5Bytes"] for i in ids if i in rows and rows[i].get("top5Bytes")]
    stats["top5Bytes"] = sum(sizes) / len(sizes) if sizes else None
    return stats


def build_report(rows: Mapping[str, Mapping[str, Mapping[str, Any]]],
                 sides: Mapping[str, str]) -> dict[str, Any]:
    ids = {"all": sorted(sides), "dev": sorted(i for i, s in sides.items() if s == "dev"),
           "heldout": sorted(i for i, s in sides.items() if s == "heldout")}
    summary = {side: {m: side_summary(rows[m], side_ids) for m in TABLE if m in rows}
               for side, side_ids in ids.items()}
    full = {m: {i: rows[m].get(i, {}) for i in ids["all"]} for m in rows}
    pairs = {
        side: {other: {metric: paired(full["ADAPTIVE_T141"], full[other], side_ids, metric)
                       for metric in METRICS}
               for other in TABLE[1:] if other in rows}
        for side, side_ids in ids.items() if "ADAPTIVE_T141" in rows
    }
    by_type: dict[str, Any] = {}
    for case_type in sorted({str(r.get("caseType")) for r in rows["ADAPTIVE_T141"].values()}):
        type_ids = [i for i in ids["all"]
                    if rows["ADAPTIVE_T141"].get(i, {}).get("caseType") == case_type]
        by_type[case_type] = {m: side_summary(rows[m], type_ids) for m in TABLE if m in rows}
    return {"summary": summary, "pairedT141": pairs, "byCaseType": by_type}


def run(root: Path, output: Path, environment: Mapping[str, str],
        bookrag_root: Path) -> dict[str, Any]:
    root, output = root.resolve(), output.resolve()
    frozen = check_freeze(root, output)
    profile = validate_common_profile(environment)
    cases, sides = grounded_cases(root)
    rows: dict[str, dict[str, Any]] = {}
    stops: dict[str, str | None] = {}
    calls: dict[str, int] = {}
    natives = asyncio.run(run_natives(root, output, environment, cases))
    rows.update(natives)
    parity = native_parity(natives, root)
    try:
        bookrag, calls[NATIVE] = run_bookrag(root, output, environment, cases, bookrag_root)
        rows.update(bookrag)
        stops[NATIVE] = None
    except DiagnosticStop as exc:
        stops[NATIVE] = str(exc)
    t140 = reuse_t140_dev(root, [c for c in cases if sides[c["caseId"]] == "dev"])
    plan = (("ADAPTIVE_T140", [c for c in cases if c["caseId"] not in t140]),
            ("ADAPTIVE_T141", list(cases)))
    rows["ADAPTIVE_T140"] = dict(t140)
    for method, method_cases in plan:
        budget = RetrievalBudget(output / f"{method.lower()}-budget")
        rows.setdefault(method, {})
        with ExitStack() as resources:
            providers = wrap_diagnostic_providers(
                resources.enter_context(build_query_providers(environment)), budget)
            try:
                records = asyncio.run(collect(providers, root, environment, method,
                                              method_cases, budget,
                                              output / f"{method.lower()}.jsonl",
                                              options=ADAPTIVE[method]))
                stops[method] = None
            except (DiagnosticStop, OSError) as exc:
                records = [r for r in _jsonl(output / f"{method.lower()}.jsonl")
                           ] if (output / f"{method.lower()}.jsonl").exists() else []
                stops[method] = budget.stop_reason or f"{type(exc).__name__}: {exc}"
        rows[method].update({r["caseId"]: r for r in records})
        calls[method] = budget.calls
    report = {
        "schemaVersion": "t141-retrieval300-v1", "freezeSha256": _sha(output / "freeze.json"),
        "frozenCases": frozen["cases"], "queryProfile": profile,
        "qwenCalls": calls, "totalQwenCalls": sum(calls.values()), "stops": stops,
        "judgeCalls": 0, "answerGeneration": False, "nativeParityWithT138": parity,
        "t140DevReplayMatches": sum(bool(r.get("replayMatches")) for r in t140.values()),
        "behaviorCasesExcluded": "11 CLARIFICATION + 21 INSUFFICIENT_EVIDENCE have no gold "
                                 "evidence groups, so retrieval metrics do not apply",
        **build_report(rows, sides),
    }
    (output / "summary.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n",
                                         encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("freeze", "run"))
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--bookrag-root", type=Path, default=BASELINE_ROOT / "BookRAG")
    parser.add_argument("--confirm-live-api", action="store_true")
    args = parser.parse_args()
    root = Path.cwd().resolve()
    if args.mode == "freeze":
        print(json.dumps(freeze(root, args.output_dir), indent=2)[:600])
        return
    if not args.confirm_live_api:
        raise SystemExit("Live run requires --confirm-live-api within the T141 envelope")
    from dotenv import load_dotenv

    load_dotenv(root / ".env", override=False)  # Runtime only; credentials are never logged.
    report = run(root, args.output_dir, dict(os.environ), args.bookrag_root)
    print(json.dumps({k: report[k] for k in ("qwenCalls", "totalQwenCalls", "stops",
                                             "nativeParityWithT138", "t140DevReplayMatches")}))
    print(json.dumps(report["summary"], ensure_ascii=False))


if __name__ == "__main__":
    main()
