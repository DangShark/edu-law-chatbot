"""Denominator-preserving descriptive summaries and predeclared paired contrasts."""

from collections import Counter
from collections.abc import Mapping, Sequence
from typing import Any

from edu_law_eval.paired_statistics import paired_method_comparison
from edu_law_eval.v6_sources import METHODS, TYPES


def summarize_development(cases: Sequence[Mapping[str, Any]],
                          records: Sequence[Mapping[str, Any]],
                          judgments: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    return summarize_conditions(cases, records, judgments, METHODS, "ADAPTIVE")


def summarize_conditions(
    cases: Sequence[Mapping[str, Any]], records: Sequence[Mapping[str, Any]],
    judgments: Sequence[Mapping[str, Any]], method_ids: Sequence[str], adaptive_id: str,
) -> dict[str, Any]:
    """Share denominator and stage semantics without disguising new method identities."""
    if len(set(method_ids)) != len(method_ids) or adaptive_id not in method_ids:
        raise ValueError("Invalid condition identities")
    by_pair = {(row["caseId"], row["method"]): row for row in records}
    scores = {(row["caseId"], row["method"], row["stage"]): row["result"] for row in judgments}
    if len(by_pair) != len(records) or len(scores) != len(judgments):
        raise ValueError("Duplicate measurement or judge stage")
    grounded = [case for case in cases if case["caseType"] in TYPES]
    methods: dict[str, Any] = {}
    metric_rows: dict[str, list[dict[str, Any]]] = {"Recall@5": [], "Strict": []}
    for method in method_ids:
        selected = [by_pair.get((case["caseId"], method), {}) for case in cases]
        summary: dict[str, Any] = {
            "plannedRows": len(cases), "groundedDenominator": len(grounded),
            "statuses": dict(Counter(row.get("status", "MISSING") for row in selected)),
            "responseTypes": dict(Counter(row.get("postVerifier", {}).get("response", {}).get(
                "type", "NOT_RUN") for row in selected)),
        }
        for metric in ("recallAt5", "mrrAt5", "finalContextRecall"):
            values = []
            for case in grounded:
                row = by_pair.get((case["caseId"], method), {})
                value = row.get("retrievalScore", {}).get(metric)
                values.append(value)
                if metric == "recallAt5":
                    metric_rows["Recall@5"].append({"method": method, "caseId": case["caseId"],
                        "familyId": case["questionFamilyId"], "value": value})
            summary[metric] = _mean_complete(values)
        for stage, label in (("PRE_VERIFIER", "Pre"), ("POST_VERIFIER", "Post")):
            axes: dict[str, list[float | None]] = {key: [] for key in
                ("citationScore", "reasoningScore", "conclusionScore", "strictSuccess")}
            for case in grounded:
                row = by_pair.get((case["caseId"], method), {})
                result = scores.get((case["caseId"], method, stage), {})
                no_answer = row.get("status") == "COMPLETE" and (
                    row.get("preVerifier", {}).get("draft") is None if label == "Pre" else
                    row.get("postVerifier", {}).get("response", {}).get("type") != "ANSWER")
                for axis in axes:
                    value = result.get(axis, 0 if no_answer else None)
                    axes[axis].append(value)
                    if label == "Post" and axis == "strictSuccess":
                        metric_rows["Strict"].append({"method": method, "caseId": case["caseId"],
                            "familyId": case["questionFamilyId"], "value": value})
            summary[f"strict{label}"] = _mean_complete(axes["strictSuccess"])
            summary[f"axes{label}"] = {key: _mean_complete(values) for key, values in axes.items()}
            summary[f"judgeMissing{label}"] = sum(v is None for v in axes["strictSuccess"])
        methods[method] = summary
    return {"methods": methods, "plannedRows": len(cases) * len(method_ids),
        "paired": {metric: {baseline: paired_method_comparison(rows, adaptive_id, baseline)
            for baseline in method_ids if baseline != adaptive_id}
                   for metric, rows in metric_rows.items()},
        "judgeQualification": "PROVISIONAL_UNCALIBRATED", "heldOut": False}


def _mean_complete(values: Sequence[float | None]) -> float | None:
    if not values or any(value is None for value in values):
        return None
    return sum(value for value in values if value is not None) / len(values)
