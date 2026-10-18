"""Offline diagnostic orchestration over canonical saved contexts."""

import json
from pathlib import Path
from typing import Any

from edu_law_eval.retrieval_oracle import oracle_top_five
from edu_law_eval.saved_contexts import METHODS, sha256, verified_saved_contexts


def run_oracle_diagnostic(
    *,
    repository_root: Path,
    candidate_path: Path,
    source_dir: Path,
    output_dir: Path,
    max_subsets: int = 5000,
) -> dict[str, Any]:
    root, output, source = repository_root.resolve(), output_dir.resolve(), source_dir.resolve()
    if (
        not output.is_relative_to(root / "tmp")
        or output.is_relative_to(source)
        or source.is_relative_to(output)
    ):
        raise ValueError("Output must stay under tmp and not overlap source")
    contexts = verified_saved_contexts(root, candidate_path, source)
    records = []
    for item in contexts:
        records.append(
            {
                "caseId": item.record["caseId"],
                "variant": item.record["variant"],
                **oracle_top_five(item.groups, item.units, max_subsets=max_subsets),
            }
        )
        print(
            f"oracle {len(records)}/{len(contexts)} "
            f"{item.record['caseId']} {item.record['variant']}",
            flush=True,
        )
    summary = {}
    for method in METHODS:
        selected = [r for r in records if r["variant"] == method]
        summary[method] = {
            "count": len(selected),
            "exactCount": sum(r["exact"] for r in selected),
            "originalRecallAt5": sum(r["originalRecallAt5"] for r in selected) / len(selected),
            "meanLowerRecallAt5": sum(r["lowerRecallAt5"] for r in selected) / len(selected),
            "meanUpperRecallAt5": sum(r["upperRecallAt5"] for r in selected) / len(selected),
        }
    report = {
        "status": "COMPLETE",
        "variants": summary,
        "maxSubsets": max_subsets,
        "inputHashes": {
            str(p): sha256(p)
            for p in (candidate_path, source / "manifest.json", source / "cases.jsonl")
        },
        "limitations": [
            "OFFLINE_GOLD_DIAGNOSTIC",
            "SUBSETS_PRESERVE_SOURCE_ORDER",
            "BOUNDS_WHEN_SEARCH_LIMIT_REACHED",
            "DEVELOPMENT_NOT_HELD_OUT",
        ],
    }
    output.mkdir(parents=True, exist_ok=True)
    (output / "cases.jsonl").write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records), encoding="utf-8"
    )
    (output / "report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return report
