"""T140S retrieval-only comparison on the 100 T138 questions (user decision 17/10/2026).

Methods: Adaptive T140 and the internal forced BookRAG branch (reused from
``tmp/t140/dev-retrieval-v1``), HybridRAG-only/GraphRAG-only native (reused from the
hashed T138 receipt, reproduced by the T140R parity gate), and BookRAG-only native from
``D:/base_line_KLTN/BookRAG`` (run here: native planner prompt with the common
Qwen3.5-4B planner role). No answer generation and no judge calls.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from collections.abc import Mapping, Sequence
from contextlib import ExitStack
from pathlib import Path
from time import monotonic
from typing import Any

from edu_law_rag.providers.chat import ProviderRequestError, ProviderResponseError
from edu_law_rag.providers.query_factory import build_query_providers
from edu_law_rag.retrieval.bookrag.encoder import load_encoder
from edu_law_rag.retrieval.contracts import Evidence
from edu_law_rag.retrieval.sources import SourceResolver
from edu_law_rag.workflow.runtime import load_bookrag_config
from pydantic import ValidationError

from edu_law_eval.baseline_comparison import validate_common_profile
from edu_law_eval.benchmark_paths import GOLD_360_V1
from edu_law_eval.bookrag_native import (
    EMBEDDING_DIR,
    QwenPlannerClient,
    open_native_bookrag,
    replay_saved_cases,
)
from edu_law_eval.development_quality_check import evidence_requirement_groups
from edu_law_eval.diagnostic_budget import DiagnosticStop, append_receipt, wrap_diagnostic_providers
from edu_law_eval.retrieval_benchmark import RetrievalBudget
from edu_law_eval.retrieval_comparison import visible_context
from edu_law_eval.retrieval_scoring import score_retrieval_case
from edu_law_eval.t140_dev_retrieval import (
    METRICS,
    T138_CASES,
    paired,
    saved_comparisons,
    summarize,
)

DATASET = Path(GOLD_360_V1)
T140_RETRIEVAL = Path("tmp/t140/dev-retrieval-v1/cases.jsonl")
NATIVE = "BOOKRAG_NATIVE"
NATIVE_FAMILY = "BOOKRAG_NATIVE_FAMILY_VIEW"
REUSED = ("ADAPTIVE_T140", "BOOKRAG_ONLY")
TABLE = ("ADAPTIVE_T140", "B2_HYBRID", "B3_GRAPH", NATIVE, NATIVE_FAMILY, "BOOKRAG_ONLY",
         "ADAPTIVE_T138")
PLAN_FAILURES = (ProviderRequestError, ProviderResponseError, ValidationError, ValueError)


def _jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text("utf8").splitlines() if line]


def score_units(case: Mapping[str, Any], units: Sequence[Evidence], sources: Any) -> dict[str, Any]:
    score = score_retrieval_case(evidence_requirement_groups(case), visible_context(
        tuple(units), sources))
    return score.model_dump(mode="json", by_alias=True)


def build_table(rows: Mapping[str, Mapping[str, Mapping[str, Any]]],
                ids: Sequence[str]) -> dict[str, Any]:
    """Summaries over the same 100 IDs (missing/ERROR count as 0) and paired deltas."""
    summary = {m: summarize(list(rows[m].values()), ids) for m in TABLE if m in rows}
    full = {m: {i: rows[m].get(i, {}) for i in ids} for m in rows}
    pairs = {
        f"ADAPTIVE_T140-{other}": {metric: paired(full["ADAPTIVE_T140"], full[other], ids, metric)
                                   for metric in METRICS}
        for other in ("B2_HYBRID", "B3_GRAPH", NATIVE)
        if other in rows and "ADAPTIVE_T140" in rows
    }
    return {"summary": summary, "pairedVsAdaptive": pairs}


def _top5(units: Sequence[Evidence]) -> int:
    return sum(len(unit.text.encode("utf-8")) for unit in units[:5])


def native_case(native: Any, client: QwenPlannerClient, budget: RetrievalBudget,
                case: Mapping[str, Any], sources: Any) -> tuple[dict[str, Any], dict[str, Any]]:
    """One BookRAG-native case: native planner (Qwen client) then native retriever."""
    case_id = str(case["caseId"])
    budget.begin(case_id, NATIVE)
    before, started = budget.calls, monotonic()
    try:
        plan = native.plan(client, str(case["question"]))
        error = None
    except DiagnosticStop:
        raise
    except PLAN_FAILURES as exc:
        plan, error = None, type(exc).__name__
    finally:
        budget.end()
    record: dict[str, Any] = {"caseId": case_id, "caseType": case["caseType"],
                              "status": "ERROR" if plan is None else "READY",
                              "errorCode": error, "plan": plan}
    family_record = dict(record)
    if plan is not None:
        result = native.retrieve(str(case["question"]), plan)
        nodes, families = native.node_units(result), native.family_units(result)
        record.update(score=score_units(case, nodes, sources),
                      visibleNodeIds=[u.node_id for u in nodes], top5Bytes=_top5(nodes),
                      contextBytes=result["contextBytes"],
                      plannerCategory=plan.get("category"))
        family_record.update(score=score_units(case, families, sources),
                             familyIds=[u.node_id for u in families],
                             top5Bytes=_top5(families))
    record.update(physicalCalls=budget.calls - before, elapsedMs=(monotonic() - started) * 1000)
    return record, family_record


def run(root: Path, output: Path, environment: Mapping[str, str],
        bookrag_root: Path) -> dict[str, Any]:
    root, output = root.resolve(), output.resolve()
    if not output.is_relative_to(root / "tmp") or output.exists():
        raise ValueError("Use a new output directory under repository tmp")
    profile = validate_common_profile(environment)
    saved_t138 = _jsonl(root / T138_CASES)
    ids = sorted({str(r["caseId"]) for r in saved_t138})
    by_id = {c["caseId"]: c for c in json.loads((root / DATASET).read_text("utf8"))}
    cases = [by_id[i] for i in ids]
    output.mkdir(parents=True)
    config = load_bookrag_config(root)
    encoder = load_encoder(root, config.model_cache_path)
    sources = SourceResolver(clean_tree_path=root / config.bundle_path / "citation-tree.json",
                             repository_root=root, aggregate_articles=True)
    clean_tree = root / "data/processed"

    def no_encode(text: str) -> Any:
        raise AssertionError("Replay must only use cached query vectors")

    with open_native_bookrag(bookrag_root, clean_tree, no_encode,
                             cache=EMBEDDING_DIR / "aiteamvn.npz") as replay_native:
        replay = replay_saved_cases(
            replay_native, bookrag_root / EMBEDDING_DIR / "three-model-comparison-final/cases")
    (output / "replay-gate.json").write_text(json.dumps(replay, indent=2) + "\n", "utf8")
    if replay["status"] != "PASS":
        raise ValueError("Native BookRAG replay gate failed; live run refused")

    budget = RetrievalBudget(output / "budget")
    rows: dict[str, dict[str, Mapping[str, Any]]] = {NATIVE: {}, NATIVE_FAMILY: {}}
    stop = None
    with ExitStack() as resources:
        providers = wrap_diagnostic_providers(
            resources.enter_context(build_query_providers(environment)), budget)
        client = QwenPlannerClient(providers.planner)
        native = resources.enter_context(open_native_bookrag(
            bookrag_root, clean_tree, lambda text: encoder.embed_query(text)))
        try:
            for case in cases:
                case_id = str(case["caseId"])
                record, family_record = native_case(native, client, budget, case, sources)
                append_receipt(output / "cases.jsonl", {"method": NATIVE, **record})
                append_receipt(output / "cases.jsonl", {"method": NATIVE_FAMILY, **family_record})
                rows[NATIVE][case_id], rows[NATIVE_FAMILY][case_id] = record, family_record
                score = record.get("score") or {}
                print(f"{NATIVE} {len(rows[NATIVE])}/{len(cases)} {case_id} {record['status']} "
                      f"R@5={score.get('recallAt5')} calls={budget.calls}", flush=True)
                if budget.stop_reason:
                    raise DiagnosticStop(budget.stop_reason)
        except (DiagnosticStop, OSError) as exc:
            stop = budget.stop_reason or f"{type(exc).__name__}: {exc}"

    for row in _jsonl(root / T140_RETRIEVAL):
        if row["method"] in REUSED and row["caseId"] in by_id:
            rows.setdefault(row["method"], {})[row["caseId"]] = row
    rows.update(saved_comparisons(saved_t138))
    table = build_table(rows, ids)
    summary = {
        "schemaVersion": "t140s-retrieval-compare-v1", "side": "DEV_ONLY_T138_100",
        "queryProfile": profile, "physicalCalls": budget.calls, "stopReason": stop,
        "judgeCalls": 0, "answerGeneration": False,
        "inputs": {str(p): hashlib.sha256((root / p).read_bytes()).hexdigest()
                   for p in (T138_CASES, T140_RETRIEVAL, DATASET)},
        "bookragNative": {
            "checkout": str(bookrag_root), "cache": str(EMBEDDING_DIR / "aiteamvn-2048.npz"),
            "plannerClient": "QWEN_PLANNER_ROLE_NATIVE_PROMPT", "plannerCalls": client.calls,
            "queryVectorsEncoded": native.store.encoded,
            "queryVectorsFromCache": native.store.cached_hits,
            "familyLimit": 24, "contextBytes": 36000, "replayGate": replay["status"],
        },
        **table,
    }
    (output / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False)
                                         + "\n", encoding="utf-8")
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--bookrag-root", type=Path, default=Path("D:/base_line_KLTN/BookRAG"))
    parser.add_argument("--confirm-live-api", action="store_true")
    args = parser.parse_args()
    if not args.confirm_live_api:
        raise SystemExit("Live run requires --confirm-live-api within the T140 envelope")
    from dotenv import load_dotenv

    root = Path.cwd().resolve()
    load_dotenv(root / ".env", override=False)  # Runtime only; credentials are never logged.
    summary = run(root, args.output_dir, dict(os.environ), args.bookrag_root)
    print(json.dumps({k: summary[k] for k in ("physicalCalls", "stopReason", "bookragNative")},
                     ensure_ascii=False))
    print(json.dumps(summary["summary"], ensure_ascii=False))


if __name__ == "__main__":
    main()
