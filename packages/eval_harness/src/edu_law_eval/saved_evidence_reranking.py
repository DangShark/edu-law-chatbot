"""Paired rerank ablations over frozen contexts; never reroute or change evidence."""

from __future__ import annotations

import csv
import hashlib
import json
import os
from collections import Counter
from dataclasses import asdict
from pathlib import Path
from typing import Any

from edu_law_rag.providers.telemetry import capture_workflow_telemetry
from edu_law_rag.providers.workflow import AsyncJsonChatProvider
from edu_law_rag.retrieval.contracts import Evidence
from edu_law_rag.retrieval.evidence_reranking import (
    EvidenceReranker,
    RerankMode,
    RerankResult,
    reorder_evidence,
)
from edu_law_rag.workflow.runtime import bookrag_sources

from edu_law_eval.development_quality_check import evidence_requirement_groups
from edu_law_eval.retrieval_comparison import GROUNDED_TYPES, visible_context
from edu_law_eval.retrieval_scoring import (
    METRIC_PROTOCOL_VERSION,
    RetrievalCaseScore,
    score_retrieval_case,
    summarize_retrieval,
)


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _write(path: Path, value: Any) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")


def _append(path: Path, value: Any) -> None:
    with path.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(value, ensure_ascii=False) + "\n")
        stream.flush()
        os.fsync(stream.fileno())


def _read(path: Path) -> list[dict[str, Any]]:
    return (
        [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
        if path.exists()
        else []
    )


async def run_saved_evidence_reranking(
    *,
    repository_root: Path,
    candidate_path: Path,
    source_dir: Path,
    output_dir: Path,
    provider: AsyncJsonChatProvider,
    max_new_inputs: int | None = None,
) -> dict[str, Any]:
    root, source, output = repository_root.resolve(), source_dir.resolve(), output_dir.resolve()
    if max_new_inputs is not None and max_new_inputs < 1:
        raise ValueError("max_new_inputs must be positive")
    if not output.is_relative_to(root / "tmp"):
        raise ValueError("Reranking output must stay under repository tmp/")
    if output.is_relative_to(source) or source.is_relative_to(output):
        raise ValueError("Reranking output must not overlap saved source")
    manifest_source = source / "manifest.json"
    journal_source = source / "cases.jsonl"
    saved_manifest = json.loads(manifest_source.read_text(encoding="utf-8"))
    for name, expected in saved_manifest["inputHashes"].items():
        normalized = name.replace("\\", "/")
        if normalized.startswith(("data/", "configs/retrieval/")):
            path = (root / normalized).resolve()
            if not path.is_relative_to(root) or _sha(path) != expected:
                raise ValueError("Frozen corpus/config inputs differ")
    code_paths = [
        Path(__file__),
        Path(__file__).parents[3]
        / "rag_engine/src/edu_law_rag"
        / "retrieval/evidence_reranking.py",
    ]
    manifest: dict[str, Any] = {
        "protocol": METRIC_PROTOCOL_VERSION,
        "model": provider.model,
        "policy": "Question-only; Hierarchy-only; reorder intact units; no retry by score",
        "inputHashes": {str(p): _sha(p) for p in [candidate_path, manifest_source, journal_source]},
        "codeHashes": {p.name: _sha(p) for p in code_paths},
        "rerankOutputTokenBudget": 2048,
        "limitations": ["DEVELOPMENT_NOT_HELD_OUT", "NO_ANSWER_EVALUATION"],
    }
    output.mkdir(parents=True, exist_ok=True)
    manifest_path = output / "manifest.json"
    if manifest_path.exists():
        if json.loads(manifest_path.read_text(encoding="utf-8")) != manifest:
            raise ValueError("Checkpoint inputs/code differ; use a new output directory")
    elif any(output.iterdir()):
        raise ValueError("Output exists without its frozen manifest")
    else:
        _write(manifest_path, manifest)
    cases = {
        c["caseId"]: c
        for c in json.loads(candidate_path.read_text(encoding="utf-8"))
        if c["caseType"] in GROUNDED_TYPES
    }
    latest = {(r["caseId"], r["variant"]): r for r in _read(journal_source)}
    expected = {(c, v) for c in cases for v in ("BOOKRAG_ONLY", "ADAPTIVE", "HYBRID_ONLY")}
    if set(latest) != expected:
        raise ValueError("Saved source does not contain every grounded case and all three methods")
    sources = bookrag_sources(root)
    prepared = []
    for (case_id, _), record in latest.items():
        case = cases[case_id]
        if record["status"] != "READY" or record["question"] != case["question"]:
            raise ValueError("Saved source status/question differs")
        evidence = tuple(Evidence.model_validate(item) for item in record["evidence"])
        units = visible_context(evidence, sources)
        original_score = score_retrieval_case(
            evidence_requirement_groups(case), units, evaluate_precision=True
        ).model_dump(mode="json", by_alias=True)
        if [u.model_dump(mode="json", by_alias=True) for u in units] != record[
            "scoringContext"
        ] or original_score != record["score"]:
            raise ValueError("Saved canonical scoring context/score differs")
        if sum(len(e.text.encode()) for e in evidence) != record["textBytes"]:
            raise ValueError("Saved text budget differs")
        prepared.append((record, evidence, units))
    receipts_path = output / "provider-receipts.jsonl"
    receipts = _read(receipts_path)
    cache: dict[str, dict[str, Any]] = {
        r["inputKey"]: r for r in receipts if r["state"] == "FINISH"
    }
    pending = {r["inputKey"] for r in receipts if r["state"] == "START"} - set(cache)
    # An interrupted call is not silently repeated or treated as a free attempt.
    if pending:
        raise ValueError("Unfinished provider receipt; preserve this run and use a new output")
    reranker = EvidenceReranker(provider)
    records = []
    new_inputs = 0
    for record, evidence, original_units in prepared:
        hierarchy = record["finalRoute"] == "HIERARCHICAL_RAG"
        result = RerankResult(evidence, evidence, "SKIPPED")
        input_key = None
        if hierarchy:
            messages = reranker.messages(record["question"], evidence)
            input_key = hashlib.sha256(
                json.dumps(
                    [m.model_dump() for m in messages], ensure_ascii=False, sort_keys=True
                ).encode()
            ).hexdigest()
            if input_key not in cache:
                _append(receipts_path, {"state": "START", "inputKey": input_key})
                with capture_workflow_telemetry() as telemetry:
                    result = await reranker.rerank(record["question"], evidence)
                receipt: dict[str, Any] = {
                    "state": "FINISH",
                    "inputKey": input_key,
                    "status": result.status,
                    "decision": result.decision,
                    "errorCode": result.error_code,
                    "rawOutput": result.raw_output,
                    "failureDetail": result.failure_detail,
                    "proofAudit": result.proof_audit,
                    "calls": [asdict(call) for call in telemetry.provider_calls],
                }
                _append(receipts_path, receipt)
                cache[input_key] = receipt
                new_inputs += 1
                if max_new_inputs is not None and new_inputs >= max_new_inputs:
                    checkpoint_report = {
                        "status": "IN_PROGRESS",
                        "uniqueModelInputs": len(cache),
                        "lastStatus": result.status,
                        "lastFailureDetail": result.failure_detail,
                    }
                    _write(output / "checkpoint-report.json", checkpoint_report)
                    return checkpoint_report
            receipt = cache[input_key]
            decision = receipt["decision"]
            result = RerankResult(
                reorder_evidence(evidence, decision, mode=RerankMode.RELEVANCE)
                if decision is not None
                else evidence,
                reorder_evidence(evidence, decision, mode=RerankMode.FACET_COVERAGE)
                if decision is not None
                else evidence,
                receipt["status"],
                decision,
                receipt["errorCode"],
            )
        for mode, reordered in (
            ("ORIGINAL", evidence),
            ("RELEVANCE", result.relevance_evidence),
            ("FACET_COVERAGE", result.coverage_evidence),
        ):
            if {e.node_id: e.model_dump() for e in reordered} != {
                e.node_id: e.model_dump() for e in evidence
            } or len(reordered) != len(evidence):
                raise ValueError("Reranking changed evidence units")
            units = original_units if mode == "ORIGINAL" else visible_context(reordered, sources)
            score = score_retrieval_case(
                evidence_requirement_groups(cases[record["caseId"]]), units, evaluate_precision=True
            )
            if score.final_context_recall != record["score"]["finalContextRecall"]:
                raise ValueError("Reordering lost full-context coverage")
            records.append(
                {
                    "caseId": record["caseId"],
                    "variant": record["variant"],
                    "mode": mode,
                    "finalRoute": record["finalRoute"],
                    "rerankStatus": result.status,
                    "inputKey": input_key,
                    "errorCode": result.error_code,
                    "textBytes": record["textBytes"],
                    "evidence": [e.model_dump(mode="json", by_alias=True) for e in reordered],
                    "scoringContext": [u.model_dump(mode="json", by_alias=True) for u in units],
                    "score": score.model_dump(mode="json", by_alias=True),
                }
            )
        print(
            f"{len(records) // 3}/{len(prepared)} {record['caseId']} {record['variant']} "
            f"rerank={result.status} uniqueInputs={len(cache)}",
            flush=True,
        )
    summaries: dict[str, Any] = {}
    paired: dict[str, Any] = {}
    for mode in ("ORIGINAL", "RELEVANCE", "FACET_COVERAGE"):
        summaries[mode], paired[mode] = {}, {}
        for variant in ("BOOKRAG_ONLY", "ADAPTIVE", "HYBRID_ONLY"):
            selected = [r for r in records if r["mode"] == mode and r["variant"] == variant]
            summaries[mode][variant] = summarize_retrieval(
                [RetrievalCaseScore.model_validate(r["score"]) for r in selected]
            ).model_dump(mode="json", by_alias=True)
            deltas = [
                r["score"]["recallAt5"] - latest[(r["caseId"], variant)]["score"]["recallAt5"]
                for r in selected
            ]
            paired[mode][variant] = {
                "wins": sum(d > 0 for d in deltas),
                "losses": sum(d < 0 for d in deltas),
                "ties": sum(d == 0 for d in deltas),
                "meanDeltaRecallAt5": sum(deltas) / len(deltas),
                "statusCounts": dict(Counter(r["rerankStatus"] for r in selected)),
            }
    report = {
        "protocol": METRIC_PROTOCOL_VERSION,
        "groundedCaseCount": len(cases),
        "recordCount": len(records),
        "uniqueModelInputs": len(cache),
        "uniqueInputStatusCounts": dict(Counter(r["status"] for r in cache.values())),
        "proofAuditTotals": {
            key: sum((r.get("proofAudit") or {}).get(key, 0) for r in cache.values())
            for key in (
                "rawProofCount",
                "validProofCount",
                "rejectedProofCount",
                "mergedDuplicateCount",
            )
        },
        "providerCalls": sum(len(r["calls"]) for r in cache.values()),
        "providerTotalTokens": sum(
            c["total_tokens"] or 0 for r in cache.values() for c in r["calls"]
        ),
        "tokenUsageComplete": all(
            c["total_tokens"] is not None for r in cache.values() for c in r["calls"]
        ),
        "contextPreservationFailures": 0,
        "variants": summaries,
        "paired": paired,
        "limitations": manifest["limitations"],
        "status": "COMPLETE",
    }
    if any(_sha(Path(p)) != digest for p, digest in manifest["inputHashes"].items()):
        raise ValueError("Protected inputs changed during ablation")
    (output / "cases.jsonl").write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records), encoding="utf-8"
    )
    with (output / "comparison.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        fields = [
            "caseId",
            "variant",
            "mode",
            "finalRoute",
            "rerankStatus",
            "errorCode",
            "textBytes",
            "recallAt5",
            "mrrAt5",
            "finalContextRecall",
            "finalContextUnitCount",
        ]
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        for r in records:
            writer.writerow({k: (r.get(k) if k in r else r["score"].get(k)) for k in fields})
    _write(output / "report.json", report)
    return report
