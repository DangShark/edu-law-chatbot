"""T158 offline report additions (0 LLM), kept out of the frozen run harness.

The official BookRAG context is far smaller than the context of our branch (one tree node per
unit, top-k 10 per sub-question), so whole-context recall alone favours the larger context.
``byte_matched`` cuts our saved context, in its own order, to the byte size of the official
context of the same case and scores both with the granularity-neutral quote recall.
"""

from __future__ import annotations

import argparse
import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from edu_law_eval.t158_official_bookrag import (
    ARMS,
    _mean,
    _rows,
    our_rows,
    quote_score,
    report,
    routed_cases,
)


def byte_matched_quote_recall(case: Mapping[str, Any], row: Mapping[str, Any] | None,
                              budget: int) -> float | None:
    """Quote recall of our saved context cut to ``budget`` UTF-8 bytes (whole units)."""
    if row is None or not row.get("finalContext"):
        return None
    kept: list[tuple[str, str]] = []
    used = 0
    for unit in row["finalContext"]:
        size = len(str(unit["text"]).encode("utf-8"))
        if kept and used + size > budget:
            break
        kept.append((str(unit["documentId"]), str(unit["text"])))
        used += size
    return quote_score(case, kept)["quoteContextRecall"]


def byte_matched(root: Path, output: Path) -> dict[str, Any]:
    cases = {c["caseId"]: c for c in routed_cases(root)[0]}
    ours = our_rows(root)
    result: dict[str, Any] = {}
    for arm in ARMS.values():
        sink = output / arm.name / "cases.jsonl"
        if arm.on_ours or not sink.exists():
            continue
        pairs: list[tuple[float, float]] = []
        for row in _rows(sink):
            score = row.get("score") or {"quoteContextRecall": 0.0, "contextBytes": 0}
            cut = byte_matched_quote_recall(cases[row["caseId"]], ours.get(row["caseId"]),
                                            int(score["contextBytes"]))
            if cut is not None:
                pairs.append((float(score["quoteContextRecall"]), cut))
        result[arm.name] = {"n": len(pairs), "official": _mean([a for a, _ in pairs]),
                            "oursCutToSameBytes": _mean([b for _, b in pairs])}
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    root, output = Path.cwd().resolve(), args.output_dir.resolve()
    full = report(root, output)
    full["byteMatchedQuoteContextRecall"] = byte_matched(root, output)
    (output / "report.json").write_text(json.dumps(full, indent=2, ensure_ascii=False) + "\n",
                                        encoding="utf-8")
    print(json.dumps(full["byteMatchedQuoteContextRecall"], ensure_ascii=False))


if __name__ == "__main__":
    main()
