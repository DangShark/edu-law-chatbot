"""Opt-in, closed-reference group/unit F1; never changes official relevance labels.

This is a diagnostic harmonic mean of unit precision and requirement-group recall,
not conventional set F1. An unmatched unit is a reference miss, not a legal judgment.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from collections import Counter
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from edu_law_rag.retrieval.contracts import Evidence
from edu_law_rag.retrieval.sources import SourceResolver

from edu_law_eval.development_quality_check import evidence_requirement_groups
from edu_law_eval.retrieval_comparison import visible_context
from edu_law_eval.retrieval_scoring import (
    EvidenceRequirementGroup,
    FinalContextUnit,
    score_retrieval_case,
)

PROTOCOL = "gold-reference-group-unit-f1@5-v1"
METHOD = "ADAPTIVE_V4_PLAN_SOLVE_V1_THINK1024"
GROUNDED = {"DIRECT", "SYNTHESIS_COMPARISON", "SCENARIO_CALCULATION"}


def score_gold_reference_f1(
    groups: Sequence[EvidenceRequirementGroup], units: Sequence[FinalContextUnit],
) -> dict[str, Any]:
    """Fixed five slots, canonical visibility, existing all-of/any-of semantics."""
    labels: dict[str, bool] = {}
    for unit in units:
        if unit.node_id not in labels:
            single = score_retrieval_case(groups, (unit,))
            labels[unit.node_id] = single.context_precision_at_5 not in (None, 0)
    result = score_retrieval_case(groups, units, relevance_labels=labels)
    p, r = result.context_precision_at_5, result.recall_at_5
    f1 = None if p is None or r is None else (2 * p * r / (p + r) if p + r else 0.0)
    return {
        "goldReferencePrecisionAt5": p, "groupRecallAt5": r,
        "goldReferenceF1At5": f1, "mrrAt5": result.mrr_at_5,
        "finalContextRecall": result.final_context_recall,
        "metGroupCount": result.met_group_count, "requiredGroupCount": result.required_group_count,
        "unitCount": result.unit_count,
    }


def _hash(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _aggregate(rows: Sequence[dict[str, Any]]) -> dict[str, Any]:
    eligible = [r for r in rows if r["goldReferenceF1At5"] is not None]
    metrics = ("goldReferencePrecisionAt5", "groupRecallAt5", "goldReferenceF1At5")
    means = {m: sum(r[m] for r in eligible) / len(eligible) if eligible else None for m in metrics}
    p, r = means["goldReferencePrecisionAt5"], means["groupRecallAt5"]
    return {
        "cases": len(rows), "scoredCases": len(eligible),
        "notApplicableCases": len(rows)-len(eligible),
        **means,
        "harmonicOfMacroPrecisionRecall": (
            2*p*r/(p+r) if p is not None and r is not None and p+r else 0.0
        ),
        "f1Aggregation": "macro: mean of per-question F1, not harmonic of macro P/R",
    }


def rescore(
    root: Path, gold_path: Path, tree_path: Path, runs: Sequence[Path], output: Path,
) -> None:
    """Read saved contexts only; record archive drift and all input/output hashes."""
    if output.exists():
        raise ValueError("Output already exists; preserve the previous receipt")
    module_dir = Path(__file__).parent
    inputs = [gold_path, tree_path, Path(__file__),
              module_dir/"retrieval_scoring.py", module_dir/"retrieval_comparison.py",
              module_dir/"development_quality_check.py"]
    inputs.extend(p for run in runs for p in (run/"run/cases.jsonl", run/"freeze.json"))
    manifest = {str(p): _hash(p) for p in inputs}
    payload = json.loads(gold_path.read_text(encoding="utf-8"))
    gold = {c["caseId"]: c for c in payload}
    if len(gold) != len(payload):
        raise ValueError("Duplicate gold case ID")
    sources = SourceResolver(
        clean_tree_path=tree_path, repository_root=root, aggregate_articles=True,
    )
    rows: list[dict[str, Any]] = []
    freezes = []
    seen: set[str] = set()
    for run in runs:
        cases_path, freeze_path = run / "run/cases.jsonl", run / "freeze.json"
        freeze = json.loads(freeze_path.read_text(encoding="utf-8"))
        freezes.append({"run": str(run), "recordedGoldSha256": freeze["hashes"][
            "data/benchmarks/gold-300-candidates-v1.json"]})
        with cases_path.open(encoding="utf-8") as stream:
            for line in stream:
                row = json.loads(line)
                if row["method"] != METHOD:
                    continue
                case_id = row["caseId"]
                if case_id in seen:
                    raise ValueError(f"Duplicate saved case: {case_id}")
                seen.add(case_id)
                case = gold[case_id]
                if row["question"] != case["question"]:
                    raise ValueError(f"Question changed in archive: {case_id}")
                if row["caseType"] != case["caseType"]:
                    raise ValueError(f"Case type changed in archive: {case_id}")
                groups = evidence_requirement_groups(case) if case["caseType"] in GROUNDED else ()
                evidence = tuple(Evidence.model_validate(e) for e in row["finalContext"])
                units = visible_context(evidence, sources)
                score = score_gold_reference_f1(groups, units)
                old = row["retrievalScore"]
                rows.append({"run": run.name, "caseId": case_id, "caseType": case["caseType"],
                             "responseType": row["actualResponseType"], **score,
                             "savedRecallAt5": old["recallAt5"],
                             "recallDelta": (score["groupRecallAt5"] - old["recallAt5"]
                                             if groups else None)})
    eligible_ids = {c for c in seen if gold[c]["caseType"] in GROUNDED}
    if seen != {f"pilot-{i:03d}" for i in range(1, 301)} or len(eligible_ids) != 268:
        raise ValueError("Expected T151: 300 unique cases, 268 grounded, 32 behavior")
    drift = [x for x in rows if x["recallDelta"] is not None and abs(x["recallDelta"]) > 1e-9]
    summary = {
        "metricProtocol": PROTOCOL, "method": METHOD,
        "status": "COMPLETE_GOLD_REFERENCE_DIAGNOSTIC", "networkCalls": 0,
        "officialPrecisionStatus": "UNCHANGED_INCOMPLETE", "goldSource": str(gold_path),
        "goldSha256": manifest[str(gold_path)], "originalFreezes": freezes,
        "goldVersionMatchesOriginal": all(f["recordedGoldSha256"] == manifest[str(gold_path)]
                                          for f in freezes),
        "assumptions": ["P=gold-matching unique top5 units / 5; empty slots are misses",
                        "R=fully satisfied all-of/any-of gold requirement groups / all groups",
                        "F1=2PR/(P+R), group/unit harmonic diagnostic, not conventional set F1",
                        "Unmatched units are reference misses, not verified irrelevant passages",
                        "Behavior N/A; grounded empty/error contexts score zero",
                        "First duplicate unit wins"],
        "overall": _aggregate(rows),
        "byRun": {r.name: _aggregate([x for x in rows if x["run"] == r.name]) for r in runs},
        "byCaseType": {t: _aggregate([x for x in rows if x["caseType"] == t])
                       for t in sorted({x["caseType"] for x in rows})},
        "countsByRun": {r.name: dict(Counter(x["caseType"] for x in rows if x["run"] == r.name))
                        for r in runs},
        "recallDrift": drift,
        "inputHashes": manifest,
    }
    output.mkdir(parents=True)
    (output/"cases.jsonl").write_text(
        "".join(json.dumps(r, ensure_ascii=False)+"\n" for r in rows), encoding="utf-8")
    with (output/"cases.csv").open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    summary["outputHashes"] = {p.name: _hash(p) for p in output.iterdir() if p.is_file()}
    (output/"summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2)+"\n",
                                       encoding="utf-8")
    if any(_hash(p) != manifest[str(p)] for p in inputs):
        raise ValueError("Input drift during rescore")
    print(json.dumps({"overall": summary["overall"], "byRun": summary["byRun"],
                      "recallDriftCases": len(drift)}, ensure_ascii=False))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gold", type=Path, required=True)
    parser.add_argument("--tree", type=Path, required=True)
    parser.add_argument("--run", type=Path, action="append", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    rescore(Path.cwd(), args.gold, args.tree, args.run, args.output)


if __name__ == "__main__":
    main()
