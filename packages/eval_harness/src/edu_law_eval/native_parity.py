"""Offline parity gate for the reconstructed native baseline dependency (T140R).

Re-runs the native HybridRAG/GraphRAG retrievers (0 LLM calls) on the questions
of a saved, hashed run and compares the returned candidates with the saved
``rawNativeCandidates``: same chunk IDs in the same order, scores within a
tolerance. The saved run is evidence, never modified.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

from edu_law_eval.native_baselines import NativeHit

PARITY_METHODS = ("B2_HYBRID", "B3_GRAPH")
SCORE_TOLERANCE = 1e-4
Retrieve = Callable[[str, str, int], Sequence[NativeHit]]


def compare_case(saved: Mapping[str, Any], hits: Sequence[NativeHit],
                 tolerance: float = SCORE_TOLERANCE) -> dict[str, Any]:
    expected = [(str(c["chunkId"]), float(c["score"])) for c in saved["rawNativeCandidates"]]
    actual = [(hit.chunk_id, hit.score) for hit in hits]
    deltas = [abs(a[1] - e[1]) for a, e in zip(actual, expected, strict=False)]
    same_order = [a[0] for a in actual] == [e[0] for e in expected]
    return {
        "caseId": saved["caseId"],
        "sameOrder": same_order,
        "sameTop5": [a[0] for a in actual[:5]] == [e[0] for e in expected[:5]],
        "maxScoreDelta": max(deltas, default=0.0),
        "pass": same_order and all(delta <= tolerance for delta in deltas),
    }


def compare_run(saved_rows: Sequence[Mapping[str, Any]], retrieve: Retrieve,
                methods: Sequence[str] = PARITY_METHODS,
                tolerance: float = SCORE_TOLERANCE) -> dict[str, Any]:
    report: dict[str, Any] = {}
    for method in methods:
        rows = [row for row in saved_rows if row["method"] == method and row["status"] == "READY"]
        cases = [
            compare_case(row, retrieve(method, str(row["question"]),
                                       len(row["rawNativeCandidates"])), tolerance)
            for row in rows
        ]
        report[method] = {
            "cases": len(cases),
            "pass": sum(case["pass"] for case in cases),
            "sameOrder": sum(case["sameOrder"] for case in cases),
            "sameTop5": sum(case["sameTop5"] for case in cases),
            "maxScoreDelta": max((case["maxScoreDelta"] for case in cases), default=0.0),
            "failures": [case for case in cases if not case["pass"]],
        }
    report["status"] = "PASS" if all(
        report[m]["cases"] and report[m]["pass"] == report[m]["cases"] for m in methods
    ) else "FAIL"
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--saved-cases", type=Path, required=True)
    parser.add_argument("--baseline-root", type=Path, default=Path("D:/base_line_KLTN"))
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    from edu_law_rag.retrieval.bookrag.encoder import load_encoder
    from edu_law_rag.workflow.runtime import load_bookrag_config

    from edu_law_eval.baseline_comparison import NativeEncoderBridge
    from edu_law_eval.baseline_inventory import BaselinePaths, audit_baseline_inventory
    from edu_law_eval.native_baselines import open_native_retrievers

    root = Path.cwd().resolve()
    output = args.output.resolve()
    if not output.is_relative_to(root / "tmp") or output.exists():
        raise SystemExit("Use a new output file under repository tmp")
    saved_bytes = args.saved_cases.read_bytes()
    rows = [json.loads(line) for line in saved_bytes.decode("utf-8").splitlines() if line]
    config = load_bookrag_config(root)
    paths = BaselinePaths.from_root(args.baseline_root)
    inventory = audit_baseline_inventory(paths, root / config.bundle_path / "citation-tree.json")
    encoder = NativeEncoderBridge(load_encoder(root, config.model_cache_path))
    with open_native_retrievers(paths, embedder=encoder, repository_root=root,
                                log_path=output.parent / "native-unused.jsonl") as suite:
        report = compare_run(rows, lambda m, q, k: suite.retrieve(m, q, top_k=k))
    payload = {
        "schemaVersion": "t140r-native-parity-v1",
        "savedCases": args.saved_cases.as_posix(),
        "savedCasesSha256": hashlib.sha256(saved_bytes).hexdigest(),
        "scoreTolerance": SCORE_TOLERANCE,
        "inventory": {k: inventory[k] for k in ("schemaVersion", "sharedLibrary",
                                                "nativeCollectionSha256", "fileHashes")},
        "llmCalls": 0,
        **report,
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", encoding="utf-8") as stream:
        json.dump(payload, stream, ensure_ascii=False, indent=2)
        stream.write("\n")
    print(json.dumps({m: {k: payload[m][k] for k in ("cases", "pass", "sameOrder", "sameTop5",
                                                     "maxScoreDelta")}
                      for m in PARITY_METHODS} | {"status": payload["status"]}))


if __name__ == "__main__":
    main()
