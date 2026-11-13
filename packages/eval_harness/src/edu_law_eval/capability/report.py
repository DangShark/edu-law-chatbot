"""Aggregate capability-v1 case scores per capability (ADR-0119 metrics, ADR-0121 bank).

Overall (mean of citation, reasoning, conclusion) is the main number; strict and each
criterion are secondary; retrieval recall and router accuracy are reported beside them.
Paired comparisons put Adaptive against each baseline on the same cases: a cluster bootstrap
(a HIDDEN/EXPOSED pair moves together) with the frozen settings of ``paired_statistics`` and a
Bonferroni family equal to the number of baselines, plus McNemar's exact test on strict.
Per-capability comparisons are exploratory.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Callable, Iterable, Mapping, Sequence
from math import comb, sqrt
from typing import Any

from edu_law_eval.capability.dataset import CAPABILITIES
from edu_law_eval.capability.run_contract import SystemId
from edu_law_eval.paired_statistics import paired_method_comparison

Row = Mapping[str, Any]
EXPOSURE_CAPABILITIES = ("T3", "T4", "T5A", "T5B", "T5C", "T7", "T8")
CRITERIA = ("citation", "reasoning", "conclusion")


def wilson(k: int, n: int, z: float = 1.959963984540054) -> list[float] | None:
    if n == 0:
        return None
    p = k / n
    denominator = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denominator
    half = z * sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denominator
    return [max(0.0, centre - half), min(1.0, centre + half)]


def mcnemar_exact(left_only: int, right_only: int) -> float | None:
    n = left_only + right_only
    if n == 0:
        return None
    tail: float = sum(comb(n, i) for i in range(min(left_only, right_only) + 1)) / 2 ** n
    return min(1.0, 2 * tail)


def _mean(values: Iterable[float | None]) -> float | None:
    kept = [v for v in values if v is not None]
    return sum(kept) / len(kept) if kept else None


def _rate(values: Iterable[bool | int | None]) -> dict[str, Any]:
    known = [bool(v) for v in values if v is not None]
    k = sum(known)
    return {"k": k, "n": len(known), "rate": k / len(known) if known else None,
            "ci95": wilson(k, len(known))}


def summarize(rows: Sequence[Row]) -> dict[str, Any]:
    grounded = [r for r in rows if r["capability"] != "T9"]
    return {
        "n": len(rows),
        "judgeFailed": sum(1 for r in rows if r["judgeStatus"] == "EVALUATION_FAILED"),
        "responseTypes": dict(sorted(Counter(r["responseType"] for r in rows).items())),
        "overall": _mean(r["overall"] for r in rows),
        **{criterion: _mean(r[criterion] for r in rows) for criterion in CRITERIA},
        "strict": _rate(r["strict"] for r in rows),
        "evidence": {
            cutoff: {"recall": _mean(r["evidence"][cutoff]["recall"] for r in grounded),
                     "allFound": _rate(r["evidence"][cutoff]["allFound"] for r in grounded)}
            for cutoff in ("6KB", "12KB", "FINAL")},
        "contextBytes": {"mean": _mean(r["contextBytes"] for r in rows),
                         "max": max((r["contextBytes"] for r in rows), default=0),
                         "overBudget": sum(1 for r in rows if r["budgetExceeded"])},
    }


def _pairs(rows: Sequence[Row]) -> dict[str, Any]:
    groups: dict[str, dict[str, Row]] = defaultdict(dict)
    for row in rows:
        if row["pairId"]:
            groups[row["pairId"]][row["exposure"]] = row
    complete = [g for g in groups.values() if {"HIDDEN", "EXPOSED"} <= g.keys()]

    def delta(metric: Callable[[Row], float | None]) -> float | None:
        values = []
        for group in complete:
            exposed, hidden = metric(group["EXPOSED"]), metric(group["HIDDEN"])
            if exposed is not None and hidden is not None:
                values.append(exposed - hidden)
        return _mean(values)

    return {"pairs": len(complete),
            "overallExposedMinusHidden": delta(lambda r: r["overall"]),
            "evidenceRecallExposedMinusHidden": delta(lambda r: r["evidence"]["FINAL"]["recall"])}


def _router(rows: Sequence[Row]) -> dict[str, Any]:
    gold = [r for r in rows if r["expectedRoute"] is not None]
    return {
        "accuracy": _rate(r["routeCorrect"] for r in gold),
        "byCapability": {c: _rate(r["routeCorrect"] for r in gold if r["capability"] == c)["rate"]
                         for c in CAPABILITIES if any(r["capability"] == c for r in gold)},
        "confusion": dict(sorted(Counter(
            f"{r['expectedRoute']}->{r['route']}" for r in gold).items())),
        "routesWithoutGold": dict(sorted(Counter(
            f"{r['capability']}:{r['route']}" for r in rows
            if r["expectedRoute"] is None).items())),
    }


def system_report(rows: Sequence[Row]) -> dict[str, Any]:
    by_capability = {c: summarize([r for r in rows if r["capability"] == c])
                     for c in CAPABILITIES if any(r["capability"] == c for r in rows)}
    exposure_rows = [r for r in rows if r["capability"] in EXPOSURE_CAPABILITIES]
    report = {
        "overall": summarize(rows),
        "macroOverall": _mean(s["overall"] for s in by_capability.values()),
        "byCapability": by_capability,
        "byExposure": {v: summarize([r for r in exposure_rows if r["exposure"] == v])
                       for v in ("HIDDEN", "EXPOSED")},
        "hiddenExposedPairs": _pairs(rows),
    }
    if rows and rows[0]["system"] == SystemId.ADAPTIVE.value:
        report["router"] = _router(rows)
    return report


def _paired(rows: Sequence[Row], left: str, right: str, metric: Callable[[Row], float | None],
            contrasts: int) -> dict[str, Any]:
    values = [{"method": r["system"], "caseId": r["caseId"], "familyId": r["clusterId"],
               "value": metric(r)} for r in rows if r["system"] in (left, right)]
    return paired_method_comparison(values, left, right, primary_contrasts=contrasts)


def _mcnemar(rows: Sequence[Row], left: str, right: str) -> dict[str, Any]:
    by: dict[str, dict[str, Any]] = defaultdict(dict)
    for r in rows:
        by[r["caseId"]][r["system"]] = r["strict"]
    pairs = [(v[left], v[right]) for v in by.values()
             if v.get(left) is not None and v.get(right) is not None]
    left_only = sum(1 for a, b in pairs if a and not b)
    right_only = sum(1 for a, b in pairs if b and not a)
    return {"n": len(pairs), "leftOnly": left_only, "rightOnly": right_only,
            "pExact": mcnemar_exact(left_only, right_only)}


def _capability_delta(rows: Sequence[Row], left: str, right: str,
                      capability: str) -> float | None:
    def mean(system: str) -> float | None:
        return _mean(r["overall"] for r in rows
                     if r["system"] == system and r["capability"] == capability)
    a, b = mean(left), mean(right)
    return None if a is None or b is None else a - b


def comparisons(rows: Sequence[Row], left: str = SystemId.ADAPTIVE.value) -> dict[str, Any]:
    systems = sorted({r["system"] for r in rows} - {left})
    if not any(r["system"] == left for r in rows) or not systems:
        return {}
    contrasts = len(systems)
    grounded = [r for r in rows if r["capability"] != "T9"]
    return {right: {
        "overall": _paired(rows, left, right, lambda r: r["overall"], contrasts),
        "strictMcNemar": _mcnemar(rows, left, right),
        "evidenceRecallFinal": _paired(grounded, left, right,
                                       lambda r: r["evidence"]["FINAL"]["recall"], contrasts),
        "overallDeltaByCapabilityExploratory": {
            c: _capability_delta(rows, left, right, c)
            for c in CAPABILITIES if any(r["capability"] == c for r in rows)},
    } for right in systems}


def build_report(rows: Sequence[Row]) -> dict[str, Any]:
    return {
        "systems": {s: system_report([r for r in rows if r["system"] == s])
                    for s in sorted({r["system"] for r in rows})},
        "comparisons": comparisons(rows),
    }


def _fmt(value: float | None) -> str:
    return "–" if value is None else f"{value:.3f}"


def _table(report: Mapping[str, Any], title: str,
           cell: Callable[[Mapping[str, Any]], float | None],
           capabilities: Sequence[str] = CAPABILITIES) -> list[str]:
    systems = list(report["systems"])
    lines = ["", f"## {title}", "", "| Năng lực | " + " | ".join(systems) + " |",
             "|---|" + "---|" * len(systems)]
    for capability in capabilities:
        cells = []
        for s in systems:
            summary = report["systems"][s]["byCapability"].get(capability)
            cells.append(_fmt(cell(summary)) if summary else "–")
        lines.append(f"| {capability} | " + " | ".join(cells) + " |")
    lines.append("| Toàn bộ | " + " | ".join(
        _fmt(cell(report["systems"][s]["overall"])) for s in systems) + " |")
    return lines


def _criterion(name: str) -> Callable[[Mapping[str, Any]], float | None]:
    def cell(summary: Mapping[str, Any]) -> float | None:
        value: float | None = summary[name]
        return value
    return cell


def render_markdown(report: Mapping[str, Any]) -> str:
    lines = ["# capability-v1: kết quả chấm"]
    lines += _table(report, "Overall theo năng lực", lambda s: s["overall"])
    systems = list(report["systems"])
    lines.append("| Macro | " + " | ".join(
        _fmt(report["systems"][s]["macroOverall"]) for s in systems) + " |")
    for criterion in CRITERIA:
        lines += _table(report, f"{criterion.capitalize()} theo năng lực", _criterion(criterion))
    lines += _table(report, "Strict theo năng lực", lambda s: s["strict"]["rate"])
    lines += _table(report, "Recall căn cứ bắt buộc trong ngữ cảnh cuối",
                    lambda s: s["evidence"]["FINAL"]["recall"],
                    [c for c in CAPABILITIES if c != "T9"])
    if report["comparisons"]:
        lines += ["", "## Adaptive so với từng baseline (Overall)", "",
                  "| Baseline | Δ | CI95 | CI hiệu chỉnh | McNemar p (strict) |",
                  "|---|---|---|---|---|"]
        for name, comparison in report["comparisons"].items():
            overall = comparison["overall"]
            ci = overall["ci95"] or [None, None]
            adjusted = overall["ciAdjusted"] or [None, None]
            lines.append(
                f"| {name} | {_fmt(overall['delta'])} | [{_fmt(ci[0])}, {_fmt(ci[1])}] | "
                f"[{_fmt(adjusted[0])}, {_fmt(adjusted[1])}] | "
                f"{_fmt(comparison['strictMcNemar']['pExact'])} |")
    return "\n".join(lines) + "\n"
