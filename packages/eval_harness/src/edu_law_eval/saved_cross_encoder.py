"""Frozen, paired classifier ablation with durable receipts and no best-of retry."""

from __future__ import annotations

import csv
import json
import os
from collections import Counter
from pathlib import Path
from typing import Any

import numpy as np
from edu_law_rag.reranking.contracts import (
    MODEL,
    POLICY,
    REVISION,
    RerankServiceError,
    ScoreRequest,
    ScoreResponse,
)
from edu_law_rag.retrieval.cross_encoder import CrossEncoderReranker, PairScorer

from edu_law_eval.retrieval_scoring import (
    METRIC_PROTOCOL_VERSION,
    score_retrieval_case,
    summarize_retrieval,
)
from edu_law_eval.saved_contexts import METHODS, sha256, verified_saved_contexts


def _write(path: Path, value: Any) -> None:
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")
    temporary.replace(path)


def _append(path: Path, value: Any) -> None:
    with path.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(value, ensure_ascii=False) + "\n")
        stream.flush()
        os.fsync(stream.fileno())


class ReceiptScorer:
    def __init__(self, receipt: dict[str, Any]) -> None:
        self.receipt = receipt

    async def score(self, request: ScoreRequest) -> ScoreResponse:
        response = self.receipt["diagnostics"].get("response")
        if response is None:
            raise RerankServiceError("RECORDED_RERANK_FAILURE")
        return ScoreResponse.model_validate(response)


def paired_delta(deltas: list[float]) -> dict[str, Any]:
    values = np.asarray(deltas)
    rng = np.random.default_rng(20261007)
    means = rng.choice(values, size=(2000, len(values)), replace=True).mean(axis=1)
    return {
        "count": len(deltas),
        "meanDelta": float(values.mean()),
        "wins": sum(d > 0 for d in deltas),
        "losses": sum(d < 0 for d in deltas),
        "ties": sum(d == 0 for d in deltas),
        "bootstrap95CI": np.quantile(means, [0.025, 0.975]).tolist(),
        "bootstrapSeed": 20261007,
        "bootstrapSamples": 2000,
    }


async def run_saved_cross_encoder(
    *,
    repository_root: Path,
    candidate_path: Path,
    source_dir: Path,
    output_dir: Path,
    scorer: PairScorer,
) -> dict[str, Any]:
    root, source, output = repository_root.resolve(), source_dir.resolve(), output_dir.resolve()
    if (
        not output.is_relative_to(root / "tmp")
        or output.is_relative_to(source)
        or source.is_relative_to(output)
    ):
        raise ValueError("Output must stay under tmp and not overlap source")
    contexts = verified_saved_contexts(root, candidate_path, source)
    if not contexts:
        raise ValueError("Saved experiment needs grounded contexts")
    code = [Path(__file__), Path(__file__).with_name("saved_contexts.py")]
    for package in ("rag_engine", "eval_harness"):
        code.extend((root / f"packages/{package}/src").rglob("*.py"))
    deployment = root / "apps/modal_reranker/main.py"
    if deployment.exists():
        code.append(deployment)
    code = list(set(code))
    manifest = {
        "protocol": METRIC_PROTOCOL_VERSION,
        "model": MODEL,
        "revision": REVISION,
        "policy": POLICY,
        "precision": "float32",
        "inputHashes": {
            str(p): sha256(p)
            for p in (candidate_path, source / "manifest.json", source / "cases.jsonl")
        },
        "codeHashes": {str(p): sha256(p) for p in sorted(code)},
        "gate": "Adaptive delta>0; Book delta>=0; no per-case full coverage loss; no failures",
        "limitations": [
            "DEVELOPMENT_NOT_HELD_OUT",
            "NO_ANSWER_EVALUATION",
            "WINDOW_MAX_LENGTH_BIAS",
        ],
    }
    output.mkdir(parents=True, exist_ok=True)
    manifest_path = output / "manifest.json"
    if manifest_path.exists():
        if json.loads(manifest_path.read_text(encoding="utf-8")) != manifest:
            raise ValueError("Checkpoint inputs/code differ; use new output")
    elif any(output.iterdir()):
        raise ValueError("Output exists without frozen manifest")
    else:
        _write(manifest_path, manifest)
    path = output / "provider-receipts.jsonl"
    receipts = (
        [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
        if path.exists()
        else []
    )
    cache = {r["inputKey"]: r for r in receipts if r["state"] == "FINISH"}
    if {r["inputKey"] for r in receipts if r["state"] == "START"} - set(cache):
        raise ValueError("Unfinished provider receipt; do not silently repeat")
    reranker = CrossEncoderReranker(scorer)
    records = []
    scores_by_mode: dict[tuple[str, str], list[Any]] = {}
    for item in contexts:
        request = reranker.request(item.record["question"], item.evidence)
        key = reranker.input_key(request)
        if key not in cache:
            _append(path, {"state": "START", "inputKey": key})
            result = await reranker.rerank(item.record["question"], item.evidence)
            receipt = {"state": "FINISH", "inputKey": key, "diagnostics": result.diagnostics}
            _append(path, receipt)
            cache[key] = receipt
        result = await CrossEncoderReranker(ReceiptScorer(cache[key])).rerank(
            item.record["question"], item.evidence
        )
        if {e.node_id: e.model_dump() for e in result.evidence} != {
            e.node_id: e.model_dump() for e in item.evidence
        }:
            raise ValueError("Reranking changed evidence")
        by_id = {u.node_id: u for u in item.units}
        for mode, evidence in (
            ("ORIGINAL", item.evidence),
            ("VIETNAMESE_RERANKER", result.evidence),
        ):
            units = tuple(by_id[e.node_id] for e in evidence)
            score = score_retrieval_case(item.groups, units)
            if score.final_context_recall != item.record["score"]["finalContextRecall"]:
                raise ValueError("Reordering changed full-context coverage")
            record = {
                "caseId": item.record["caseId"],
                "variant": item.record["variant"],
                "mode": mode,
                "inputKey": key,
                "rerankStatus": result.diagnostics["status"],
                "diagnostics": result.diagnostics,
                "finalRoute": item.record["finalRoute"],
                "textBytes": item.record["textBytes"],
                "evidence": [e.model_dump(mode="json", by_alias=True) for e in evidence],
                "scoringContext": [u.model_dump(mode="json", by_alias=True) for u in units],
                "score": score.model_dump(mode="json", by_alias=True),
            }
            records.append(record)
            scores_by_mode.setdefault((mode, item.record["variant"]), []).append(score)
        print(
            f"saved rerank {len(records) // 2}/{len(contexts)} {item.record['caseId']} "
            f"{item.record['variant']} {result.diagnostics['status']} unique={len(cache)}",
            flush=True,
        )
    variants = {
        mode: {
            method: summarize_retrieval(scores_by_mode[(mode, method)]).model_dump(
                mode="json", by_alias=True
            )
            for method in METHODS
        }
        for mode in ("ORIGINAL", "VIETNAMESE_RERANKER")
    }
    by_key = {(r["caseId"], r["variant"], r["mode"]): r for r in records}
    paired = {}
    for method in METHODS:
        pairs = [
            (r, by_key[(r["caseId"], method, "ORIGINAL")])
            for r in records
            if r["variant"] == method and r["mode"] == "VIETNAMESE_RERANKER"
        ]
        paired[method] = {
            metric: paired_delta([r["score"][metric] - old["score"][metric] for r, old in pairs])
            for metric in ("recallAt5", "mrrAt5", "finalContextRecall")
        }
    failures = sum(r["diagnostics"]["status"] != "APPLIED" for r in cache.values())
    gate = (
        paired["ADAPTIVE"]["recallAt5"]["meanDelta"] > 0
        and paired["HIERARCHICAL_RAG_ONLY"]["recallAt5"]["meanDelta"] >= 0
        and failures == 0
    )
    responses = [
        r["diagnostics"]["response"] for r in cache.values() if "response" in r["diagnostics"]
    ]
    report = {
        "status": "COMPLETE",
        "manifest": manifest,
        "variants": variants,
        "paired": paired,
        "uniqueModelInputs": len(cache),
        "physicalFailureCount": failures,
        "statusCounts": dict(Counter(r["diagnostics"]["status"] for r in cache.values())),
        "inputTokens": sum(r["inputTokens"] for r in responses),
        "windowCount": sum(len(s["windows"]) for r in responses for s in r["scores"]),
        "multiWindowUnits": sum(len(s["windows"]) > 1 for r in responses for s in r["scores"]),
        "medianHostSeconds": float(np.median([r["elapsedSeconds"] for r in responses]))
        if responses
        else None,
        "peakVramBytes": max((r["peakVramBytes"] for r in responses), default=0),
        "freshGate": {
            "passed": gate,
            "decision": "RUN_FRESH" if gate else "NEGATIVE_SAVED_KEEP_DISABLED",
        },
    }
    (output / "cases.jsonl").write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records), encoding="utf-8"
    )
    _write(output / "report.json", report)
    with (output / "comparison.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["mode", "variant", "recallAt5", "mrrAt5", "finalContextRecall"])
        for mode, methods in variants.items():
            for method, summary in methods.items():
                writer.writerow(
                    [
                        mode,
                        method,
                        *[summary[m] for m in ("recallAt5", "mrrAt5", "finalContextRecall")],
                    ]
                )
    return report
