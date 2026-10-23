"""T159 E1: version leakage of saved receipts and accuracy of the version resolver (ADR-0111).

0 LLM. Reads saved rows only; nothing is re-run. Each receipt is scored with the pure metrics
of :mod:`version_leakage`; rows of one label that come from several files are merged by case,
a later file replacing an earlier row (T157 re-ran pilot-057 after its gold revision).

Usage: ``uv run python -m edu_law_eval.t159_version_leakage --output tmp/t159/e1-v1``.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from statistics import fmean
from typing import Any

from edu_law_rag.workflow.contracts import QuestionContext
from edu_law_rag.workflow.version_plan import resolve_version_plan

from edu_law_eval.benchmark_paths import GOLD_360_V1, T140_SPLIT_V1
from edu_law_eval.version_leakage import (
    ScopeGroup,
    applicable_documents,
    first_unique,
    leakage,
    resolution_outcome,
    scope_group,
    subquery_purity,
    unit_document,
)

DATASET = Path(GOLD_360_V1)
SPLIT = Path(T140_SPLIT_V1)
T158_FREEZE = Path("tmp/t158/run-v2/freeze.json")


class RowKind(StrEnum):
    ANSWER = "ANSWER"  # workflow answer row: finalContext + citations
    RETRIEVAL = "RETRIEVAL"  # retrieval row: ordered evidenceIds
    OFFICIAL = "OFFICIAL"  # official BookRAG row: ordered nodeIds + per-subquery iterations


@dataclass(frozen=True)
class Source:
    label: str
    path: Path
    method: str
    kind: RowKind


SOURCES = (
    Source("ADAPTIVE_BEST", Path("tmp/t151/dev-v1/run/cases.jsonl"),
           "ADAPTIVE_V4_PLAN_SOLVE_V1_THINK1024", RowKind.ANSWER),
    Source("ADAPTIVE_BEST", Path("tmp/t151/heldout-v1/run/cases.jsonl"),
           "ADAPTIVE_V4_PLAN_SOLVE_V1_THINK1024", RowKind.ANSWER),
    Source("ADAPTIVE_BEST", Path("tmp/t157/live-v1/answers/cases.jsonl"),
           "ADAPTIVE_V4_PLAN_SOLVE_V1_THINK1024", RowKind.ANSWER),
    Source("ADAPTIVE_MAP_REDUCE_V1", Path("tmp/t157/live-v1/answers/cases.jsonl"),
           "ADAPTIVE_V4_MAP_REDUCE_V1", RowKind.ANSWER),
    Source("BOOKRAG_FORCED_PAPER_V1", Path("tmp/t157/live-v1/retrieval.jsonl"),
           "BOOKRAG_PAPER_V1", RowKind.RETRIEVAL),
    Source("BOOKRAG_FORCED_BOOKINDEX_V3", Path("tmp/t157/live-v1/retrieval.jsonl"),
           "BOOKINDEX_V3", RowKind.RETRIEVAL),
    Source("ADAPTIVE_T141", Path("tmp/t141/retrieval300-v1/adaptive_t141.jsonl"),
           "ADAPTIVE_T141", RowKind.RETRIEVAL),
    Source("BASELINE_B2_HYBRID", Path("tmp/t141/retrieval300-v1/natives.jsonl"),
           "B2_HYBRID", RowKind.RETRIEVAL),
    Source("BASELINE_B3_GRAPH", Path("tmp/t141/retrieval300-v1/natives.jsonl"),
           "B3_GRAPH", RowKind.RETRIEVAL),
    Source("BASELINE_BOOKRAG_PAPER_STYLE", Path("tmp/t141/retrieval300-v1/bookrag.jsonl"),
           "BOOKRAG_NATIVE", RowKind.RETRIEVAL),
    Source("OFFICIAL_GV2", Path("tmp/t158/run-v2/OFFICIAL_GV2/cases.jsonl"),
           "OFFICIAL_GV2", RowKind.OFFICIAL),
    Source("OFFICIAL_LRG_PARTIAL", Path("tmp/t158/run-v2/OFFICIAL_LRG/cases.jsonl"),
           "OFFICIAL_LRG", RowKind.OFFICIAL),
)


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _rows(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text("utf-8").splitlines() if line.strip()]


def _documents(unit_ids: Iterable[str]) -> list[str]:
    return [unit_document(unit_id) for unit_id in unit_ids]


def row_units(row: Mapping[str, Any], kind: RowKind) -> dict[str, Any]:
    """Unit document lists of one saved row: top 5, whole context, citations, subqueries."""
    citations: list[str] | None = None
    subqueries: list[tuple[str, list[str]]] = []
    if kind is RowKind.ANSWER:
        context = [str(unit["nodeId"]) for unit in row.get("finalContext") or ()]
        response = row.get("workflowResponse") or {}
        citations = [str(item["documentId"]) for item in response.get("citations") or ()]
    elif kind is RowKind.RETRIEVAL:
        # T141 paper-style BookRAG rows store the visible nodes of their context instead.
        ids = row.get("evidenceIds") or row.get("visibleNodeIds") or ()
        context = [str(unit) for unit in ids]
    else:
        context = [str(unit) for unit in row.get("nodeIds") or ()]
        iterations = (row.get("trace") or {}).get("iterations") or ()
        subqueries = [(str(step["subQuery"]), _documents(step["nodeIds"])) for step in iterations]
    unique = tuple(dict.fromkeys(context))
    return {
        "top5": _documents(first_unique(unique)),
        "context": _documents(unique),
        "citations": citations,
        "subqueries": subqueries,
    }


def score_row(case: Mapping[str, Any], row: Mapping[str, Any], kind: RowKind
              ) -> dict[str, Any] | None:
    applicability = applicable_documents(case)
    if applicability is None:
        return None
    units = row_units(row, kind)
    allowed = applicability.documents
    purity = [value for query, documents in units["subqueries"]
              if (value := subquery_purity(query, documents)) is not None]
    top5 = leakage(units["top5"], allowed)
    return {
        "caseId": case["caseId"],
        "group": scope_group(case).value,
        "vlrAt5": top5,
        "leakyAt5": None if top5 is None else top5 > 0,
        "vlrContext": leakage(units["context"], allowed),
        "vlrCitation": (None if units["citations"] is None
                        else leakage(units["citations"], allowed)),
        "subqueryPurity": purity,
    }


def _mean(values: Iterable[float | bool | None]) -> float | None:
    present = [float(value) for value in values if value is not None]
    return round(fmean(present), 4) if present else None


def summarize(scored: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    purity = [value for item in scored for value in item["subqueryPurity"]]
    return {
        "cases": len(scored),
        "vlrAt5": _mean(item["vlrAt5"] for item in scored),
        "leakyCaseShareAt5": _mean(item["leakyAt5"] for item in scored),
        "vlrContext": _mean(item["vlrContext"] for item in scored),
        "vlrCitation": _mean(item["vlrCitation"] for item in scored),
        "citationCases": sum(item["vlrCitation"] is not None for item in scored),
        "subqueryPurity": _mean(purity),
        "subqueries": len(purity),
    }


def by_group(scored: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    groups: dict[str, list[Mapping[str, Any]]] = defaultdict(list)
    for item in scored:
        groups[item["group"]].append(item)
    return {"ALL": summarize(scored),
            **{group.value: summarize(groups[group.value]) for group in ScopeGroup
               if groups[group.value]}}


def resolver_accuracy(cases: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """ARA of ``R`` on every scorable case, with the empty caller context runs use."""
    outcomes: dict[str, Counter[str]] = defaultdict(Counter)
    mismatches: list[dict[str, Any]] = []
    for case in cases:
        applicability = applicable_documents(case)
        if applicability is None:
            continue
        plan = resolve_version_plan(case["question"], QuestionContext())
        outcome = resolution_outcome(plan, applicability.documents)
        group = scope_group(case).value
        outcomes["ALL"][outcome.value] += 1
        outcomes[group][outcome.value] += 1
        if outcome.value != "EXACT":
            mismatches.append({"caseId": case["caseId"], "group": group, "outcome": outcome.value,
                               "resolved": list(plan.documents), "mode": plan.mode.value,
                               "expected": list(applicability.documents)})
    return {"outcomes": {key: dict(value) for key, value in outcomes.items()},
            "mismatches": mismatches}


def cohort_audit(cases: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """COHORT_ONLY cases whose gold evidence spans several regulations (listed, not fixed)."""
    flagged = []
    for case in cases:
        applicability = applicable_documents(case)
        if (scope_group(case) is ScopeGroup.COHORT_ONLY and applicability is not None
                and len(applicability.documents) > 1):
            flagged.append({"caseId": case["caseId"],
                            "cohortYear": case["applicability"]["cohortYear"],
                            "goldDocuments": list(applicability.documents)})
    return flagged


def run(root: Path) -> dict[str, Any]:
    cases = json.loads((root / DATASET).read_text("utf-8"))
    by_id = {case["caseId"]: case for case in cases}
    split = json.loads((root / SPLIT).read_text("utf-8"))
    dev = set(split["devCaseIds"])
    sample = set(json.loads((root / T158_FREEZE).read_text("utf-8"))["sample"])
    inventory: list[dict[str, Any]] = []
    rows_by_label: dict[str, dict[str, tuple[dict[str, Any], RowKind]]] = defaultdict(dict)
    for source in SOURCES:
        path = root / source.path
        rows = [row for row in _rows(path)
                if (row.get("method") or row.get("arm")) == source.method]
        replaced = 0
        for row in rows:
            replaced += row["caseId"] in rows_by_label[source.label]
            rows_by_label[source.label][row["caseId"]] = (row, source.kind)
        inventory.append({"label": source.label, "path": source.path.as_posix(),
                          "sha256": _sha(path), "method": source.method,
                          "kind": source.kind.value, "rows": len(rows), "replaced": replaced})
    labels: dict[str, Any] = {}
    for label, label_rows in rows_by_label.items():
        scored = [result for case_id, (row, kind) in sorted(label_rows.items())
                  if case_id in by_id and (result := score_row(by_id[case_id], row, kind))]
        labels[label] = {
            "all": by_group(scored),
            "dev": by_group([item for item in scored if item["caseId"] in dev]),
            "t158Sample": by_group([item for item in scored if item["caseId"] in sample]),
            "unknownCaseIds": sorted(case_id for case_id in label_rows if case_id not in by_id),
        }
    return {
        "schema": "edu-law-t159-e1-version-leakage/1.0",
        "dataset": {"path": DATASET.as_posix(), "sha256": _sha(root / DATASET)},
        "split": {"path": SPLIT.as_posix(), "sha256": _sha(root / SPLIT)},
        "t158SampleSize": len(sample),
        "inventory": inventory,
        "labels": labels,
        "resolver": resolver_accuracy(cases),
        "cohortAudit": cohort_audit(cases),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="T159 E1: rò rỉ phiên bản trên receipt đã lưu")
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = run(args.root)
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), "utf-8")
    print((args.output / "report.json").as_posix())


if __name__ == "__main__":
    main()
