"""Paired replay of production family selection with an exact baseline gate."""

from __future__ import annotations

import csv
import json
from collections import Counter
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from edu_law_rag.providers.chat import ChatMessage
from edu_law_rag.retrieval.bookrag.bundle import load_bundle
from edu_law_rag.retrieval.bookrag.operators import PaperStyleRetriever
from edu_law_rag.retrieval.bookrag.planner import QueryPlanner
from edu_law_rag.retrieval.bookrag.retriever import BookRAGRetriever
from edu_law_rag.retrieval.bookrag.selection import SelectionPolicy
from edu_law_rag.retrieval.bookrag.vectors import EmbeddingStore
from edu_law_rag.workflow.contracts import QuestionContext
from edu_law_rag.workflow.question_scope import analyze_question
from edu_law_rag.workflow.runtime import bookrag_sources, load_bookrag_config

from edu_law_eval.retrieval_comparison import visible_context
from edu_law_eval.retrieval_scoring import (
    METRIC_PROTOCOL_VERSION,
    score_retrieval_case,
    summarize_retrieval,
)
from edu_law_eval.saved_contexts import METHODS, sha256, verified_saved_contexts
from edu_law_eval.saved_cross_encoder import paired_delta


class _NoProvider:
    model = "OFFLINE_NO_PROVIDER"

    async def complete_json(self, messages: Sequence[ChatMessage]) -> str:
        raise AssertionError("Saved selection must not call a provider")


def audit_reconstruction(expected: list[Any], actual: list[Any]) -> None:
    if expected != actual:
        raise ValueError("FUSED reconstruction must be exact, including order, text and groups")


def fresh_gate(adaptive_delta: float, book_delta: float, full_losses: int) -> bool:
    return adaptive_delta > 0 and book_delta >= 0 and full_losses == 0


def run_saved_facet_selection(
    *,
    repository_root: Path,
    candidate_path: Path,
    source_dir: Path,
    output_dir: Path,
) -> dict[str, Any]:
    root, source, output = repository_root.resolve(), source_dir.resolve(), output_dir.resolve()
    candidate_path = candidate_path.resolve()
    if (
        not output.is_relative_to(root / "tmp")
        or output.is_relative_to(source)
        or source.is_relative_to(output)
        or candidate_path.is_relative_to(output)
    ):
        raise ValueError("Output must stay under tmp without overlapping inputs")
    contexts = verified_saved_contexts(root, candidate_path, source)
    if not contexts:
        raise ValueError("Saved selection requires grounded contexts")
    config = load_bookrag_config(root)
    records, allowed, bundle = load_bundle(root, config)
    sources = bookrag_sources(root)
    operators = PaperStyleRetriever(
        records, allowed, bundle, EmbeddingStore(root / config.bundle_path / "vectors.npz")
    )
    retriever = BookRAGRetriever(
        operators, QueryPlanner(_NoProvider()), config.context_bytes, sources=sources
    )
    protected = json.loads((source / "manifest.json").read_text(encoding="utf-8"))["inputHashes"]
    frozen_paths = {candidate_path, source / "manifest.json", source / "cases.jsonl"}
    for package in ("rag_engine", "eval_harness"):
        frozen_paths.update((root / f"packages/{package}/src").rglob("*.py"))
    for name in protected:
        if name.replace("\\", "/").startswith(("data/", "configs/retrieval/")):
            path = (root / name).resolve()
            if not path.is_relative_to(root):
                raise ValueError("Invalid protected input path")
            frozen_paths.add(path)
    manifest: dict[str, Any] = {
        "protocol": METRIC_PROTOCOL_VERSION,
        "policy": "FACET_COVERAGE",
        "baseline": "FUSED_EXACT_RECONSTRUCTION",
        "contextBudgetBytes": config.context_bytes,
        "inputHashes": {str(p.relative_to(root)): sha256(p) for p in sorted(frozen_paths)},
        "gate": "Adaptive @5 delta>0; Book delta>=0; no full coverage loss; exact baseline",
        "limitations": ["DEVELOPMENT_NOT_HELD_OUT", "NO_ANSWER_EVALUATION", "RANK_COVERAGE_PROXY"],
    }
    output.mkdir(parents=True, exist_ok=True)
    path = output / "manifest.json"
    if path.exists():
        if json.loads(path.read_text(encoding="utf-8")) != manifest:
            raise ValueError("Checkpoint inputs/code differ; use a new output")
    elif any(output.iterdir()):
        raise ValueError("Output exists without frozen manifest")
    else:
        path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    # Reconstruct EVERY Book-routed baseline before looking at policy scores.
    inputs: dict[tuple[str, str], tuple[dict[str, Any], tuple[str, ...]]] = {}
    reconstructed = 0
    for item in contexts:
        old = item.record
        if old["finalRoute"] != "HIERARCHICAL_RAG":
            continue
        scope = analyze_question(
            old["question"], QuestionContext.model_validate(old["trace"]["normalizedContext"])
        ).document_ids
        diagnostics = old["retrievalDiagnostics"]
        result = operators.select_from_trace(
            old["question"],
            diagnostics["validatedPlan"],
            diagnostics["graphTrace"],
            context_bytes=config.context_bytes,
            document_ids=scope,
        )
        evidence = retriever.evidence_for_result(result)
        audit_reconstruction(
            old["evidence"], [e.model_dump(mode="json", by_alias=True) for e in evidence]
        )
        if (
            result["selectionTrace"]["selectedFamilies"]
            != diagnostics["selectionTrace"]["selectedFamilies"]
        ):
            raise ValueError("FUSED family selection is not exact")
        inputs[(old["caseId"], old["variant"])] = (diagnostics, scope)
        reconstructed += 1
    output_records = []
    summaries: dict[tuple[str, str], list[Any]] = {}
    for item in contexts:
        old = item.record
        for mode in ("FUSED", "FACET_COVERAGE"):
            evidence = item.evidence
            diagnostics = old["retrievalDiagnostics"]
            if mode == "FACET_COVERAGE" and old["finalRoute"] == "HIERARCHICAL_RAG":
                original, scope = inputs[(old["caseId"], old["variant"])]
                result = operators.select_from_trace(
                    old["question"],
                    original["validatedPlan"],
                    original["graphTrace"],
                    context_bytes=config.context_bytes,
                    document_ids=scope,
                    selection_policy=SelectionPolicy.FACET_COVERAGE,
                )
                evidence = retriever.evidence_for_result(result)
                diagnostics = result["selectionTrace"]
            units = visible_context(evidence, sources)
            score = score_retrieval_case(item.groups, units)
            text_bytes = sum(len(e.text.encode("utf-8")) for e in evidence)
            if text_bytes > config.context_bytes:
                raise ValueError("Evidence exceeds frozen budget")
            record = {
                "caseId": old["caseId"],
                "variant": old["variant"],
                "mode": mode,
                "finalRoute": old["finalRoute"],
                "textBytes": text_bytes,
                "evidence": [e.model_dump(mode="json", by_alias=True) for e in evidence],
                "scoringContext": [u.model_dump(mode="json", by_alias=True) for u in units],
                "score": score.model_dump(mode="json", by_alias=True),
                "diagnostics": diagnostics,
            }
            output_records.append(record)
            summaries.setdefault((mode, old["variant"]), []).append(score)
    variants = {
        mode: {
            method: summarize_retrieval(summaries[(mode, method)]).model_dump(
                mode="json", by_alias=True
            )
            for method in METHODS
        }
        for mode in ("FUSED", "FACET_COVERAGE")
    }
    lookup = {(r["caseId"], r["variant"], r["mode"]): r for r in output_records}
    paired = {}
    full_losses: list[dict[str, str]] = []
    for method in METHODS:
        pairs = [
            (r, lookup[(r["caseId"], method, "FUSED")])
            for r in output_records
            if r["variant"] == method and r["mode"] == "FACET_COVERAGE"
        ]
        paired[method] = {
            metric: paired_delta([r["score"][metric] - old["score"][metric] for r, old in pairs])
            for metric in ("recallAt5", "mrrAt5", "finalContextRecall")
        }
        full_losses.extend(
            {"caseId": r["caseId"], "variant": method}
            for r, old in pairs
            if r["score"]["finalContextRecall"] < old["score"]["finalContextRecall"]
        )
    report = {
        "status": "COMPLETE",
        "manifest": manifest,
        "recordCount": len(output_records),
        "exactReconstructionCount": reconstructed,
        "reconstructionErrorCount": 0,
        "variants": variants,
        "paired": paired,
        "fullContextLosses": full_losses,
        "freshGate": {
            "passed": fresh_gate(
                paired["ADAPTIVE"]["recallAt5"]["meanDelta"],
                paired["BOOKRAG_ONLY"]["recallAt5"]["meanDelta"],
                len(full_losses),
            )
        },
        "modelCalls": 0,
        "contextAudit": {
            mode: {
                method: {
                    "completeCoverageCases": sum(
                        r["score"]["finalContextRecall"] == 1
                        for r in output_records
                        if r["mode"] == mode and r["variant"] == method
                    ),
                    "meanTextBytes": sum(
                        r["textBytes"]
                        for r in output_records
                        if r["mode"] == mode and r["variant"] == method
                    )
                    / len(summaries[(mode, method)]),
                    "maxTextBytes": max(
                        r["textBytes"]
                        for r in output_records
                        if r["mode"] == mode and r["variant"] == method
                    ),
                }
                for method in METHODS
            }
            for mode in ("FUSED", "FACET_COVERAGE")
        },
        "policyCounts": dict(
            Counter(
                r["diagnostics"]["selectionPolicy"]
                for r in output_records
                if r["mode"] == "FACET_COVERAGE" and r["finalRoute"] == "HIERARCHICAL_RAG"
            )
        ),
    }
    # Refuse a result if inputs/code drifted during this offline calculation.
    if any(sha256(root / name) != expected for name, expected in manifest["inputHashes"].items()):
        raise ValueError("Frozen inputs/code changed during selection")
    (output / "cases.jsonl").write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in output_records), encoding="utf-8"
    )
    (output / "report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    with (output / "comparison.csv").open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.writer(stream)
        writer.writerow(["method", "mode", "n", "recallAt5", "mrrAt5", "finalContextRecall"])
        for mode, methods in variants.items():
            for method, summary in methods.items():
                writer.writerow(
                    [
                        method,
                        mode,
                        summary["evaluatedCaseCount"],
                        summary["recallAt5"],
                        summary["mrrAt5"],
                        summary["finalContextRecall"],
                    ]
                )
    return report
