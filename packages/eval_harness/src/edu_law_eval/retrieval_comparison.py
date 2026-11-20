"""Paired live retrieval evaluation at the production generator boundary."""

from __future__ import annotations

import hashlib
import json
import os
from collections import Counter
from pathlib import Path
from typing import Any

from edu_law_rag.retrieval.contracts import Evidence
from edu_law_rag.workflow.contracts import QuestionContext
from edu_law_rag.workflow.grounded import SourceLookup
from edu_law_rag.workflow.runtime import build_workflow_runtime

from edu_law_eval.development_quality_check import evidence_requirement_groups
from edu_law_eval.retrieval_scoring import (
    METRIC_PROTOCOL_VERSION,
    CoveredExcerpt,
    FinalContextUnit,
    RetrievalCaseScore,
    excerpt_is_visible,
    score_retrieval_case,
    summarize_retrieval,
    visible_excerpts,
)

GROUNDED_TYPES = {"DIRECT", "SYNTHESIS_COMPARISON", "SCENARIO_CALCULATION"}
VARIANTS = ("HIERARCHICAL_RAG_ONLY", "ADAPTIVE")


def visible_context(
    evidence: tuple[Evidence, ...],
    sources: SourceLookup,
) -> tuple[FinalContextUnit, ...]:
    """Credit child IDs only when their source excerpt is visible in selected text."""
    units = []
    for item in evidence:
        own = sources.resolve(item.node_id)
        if own.document_id != item.document_id:
            raise ValueError("Selected evidence document differs from canonical source")
        own_excerpt = CoveredExcerpt(
            node_id=item.node_id,
            excerpt=own.excerpt,
            source_fragments=own.source_fragments,
        )
        excerpts = tuple(
            CoveredExcerpt(
                node_id=node,
                excerpt=sources.resolve(node).excerpt,
                source_fragments=sources.resolve(node).source_fragments,
            )
            for node in item.covered_node_ids
        )
        visible = visible_excerpts(item.text, excerpts)
        units.append(
            FinalContextUnit(
                node_id=item.node_id,
                text=item.text,
                document_id=item.document_id,
                own_excerpt=own_excerpt,
                self_visible=excerpt_is_visible(item.text, own_excerpt),
                covered_excerpts=excerpts,
                covered_node_ids=tuple(excerpt.node_id for excerpt in visible),
            )
        )
    return tuple(units)


def summarize_records(
    records: list[dict[str, Any]],
    expected: int,
    *,
    include_hybrid: bool = False,
    include_router_only: bool = False,
) -> dict[str, Any]:
    summaries: dict[str, Any] = {}
    variants = (
        (*VARIANTS, "HYBRID_ONLY")
        if include_hybrid or any(record["variant"] == "HYBRID_ONLY" for record in records)
        else VARIANTS
    )
    if include_router_only or any(record["variant"] == "ROUTER_ONLY" for record in records):
        variants = (*variants, "ROUTER_ONLY")
    for variant in variants:
        selected = [record for record in records if record["variant"] == variant]
        scored = [record for record in selected if record["score"] is not None]
        errors = [record["caseId"] for record in selected if record["status"] == "ERROR"]
        summary = summarize_retrieval(
            [RetrievalCaseScore.model_validate(record["score"]) for record in scored]
        ).model_dump(mode="json", by_alias=True)
        summary.update(
            {
                "expectedCaseCount": expected,
                "completedCaseCount": len(selected),
                "errorCaseIds": errors,
                "runStatus": "COMPLETE"
                if len(selected) == expected and not errors
                else "INCOMPLETE",
                "statusCounts": dict(Counter(record["status"] for record in selected)),
                "initialRouteCounts": dict(Counter(record["initialRoute"] for record in selected)),
                "finalRouteCounts": dict(Counter(record["finalRoute"] for record in selected)),
                "escalationCount": sum(bool(record["escalationReason"]) for record in selected),
                "providerCallCount": sum(
                    record["trace"]["providerCallCount"] for record in selected
                ),
                "providerTotalTokens": sum(
                    record["trace"].get("providerTotalTokens") or 0 for record in selected
                ),
                "tokenUsageComplete": all(
                    not record["trace"]["providerCallCount"]
                    or record["trace"].get("providerTotalTokens") is not None
                    for record in selected
                ),
                "maxPromptTokens": max(
                    (record["trace"].get("providerMaxPromptTokens") or 0 for record in selected),
                    default=0,
                ),
                "meanContextBytes": (
                    sum(record["textBytes"] for record in selected) / len(selected)
                    if selected
                    else None
                ),
            }
        )
        summaries[variant] = summary
    paired: dict[str, Any] = {}
    by_key = {(record["caseId"], record["variant"]): record for record in records}
    for metric in ("recallAt5", "mrrAt5", "finalContextRecall"):
        differences = []
        for case_id in dict.fromkeys(record["caseId"] for record in records):
            pair = [by_key.get((case_id, variant)) for variant in VARIANTS]
            if all(record and record["score"] is not None for record in pair):
                left, right = pair
                assert left is not None and right is not None
                differences.append(right["score"][metric] - left["score"][metric])
        paired[metric] = {
            "pairedCaseCount": len(differences),
            "adaptiveMinusHierarchicalRag": sum(differences) / len(differences)
            if differences
            else None,
            "adaptiveWins": sum(delta > 0 for delta in differences),
            "hierarchicalRagWins": sum(delta < 0 for delta in differences),
            "ties": sum(delta == 0 for delta in differences),
        }
    result: dict[str, Any] = {"variants": summaries, "paired": paired}
    if "ROUTER_ONLY" in variants:
        router_pairs = {}
        for control in ("ADAPTIVE", "HIERARCHICAL_RAG_ONLY", "HYBRID_ONLY"):
            deltas = [
                record["score"]["finalContextRecall"]
                - by_key[(record["caseId"], control)]["score"]["finalContextRecall"]
                for record in records
                if record["variant"] == "ROUTER_ONLY"
                and record["score"] is not None
                and (record["caseId"], control) in by_key
                and by_key[(record["caseId"], control)]["score"] is not None
            ]
            router_pairs[control] = {
                "pairedCaseCount": len(deltas),
                "routerOnlyMinusControl": sum(deltas) / len(deltas) if deltas else None,
                "routerWins": sum(delta > 0 for delta in deltas),
                "controlWins": sum(delta < 0 for delta in deltas),
                "ties": sum(delta == 0 for delta in deltas),
            }
        result["routerDiagnostic"] = router_pairs
    if "HYBRID_ONLY" in variants:
        against_hybrid = {}
        for variant in VARIANTS:
            metrics = {}
            for metric in ("recallAt5", "mrrAt5", "finalContextRecall"):
                differences = []
                for case_id in dict.fromkeys(record["caseId"] for record in records):
                    hybrid = by_key.get((case_id, "HYBRID_ONLY"))
                    actual = by_key.get((case_id, variant))
                    if (
                        hybrid
                        and actual
                        and hybrid["score"] is not None
                        and actual["score"] is not None
                    ):
                        differences.append(actual["score"][metric] - hybrid["score"][metric])
                metrics[metric] = {
                    "pairedCaseCount": len(differences),
                    "variantMinusHybrid": sum(differences) / len(differences)
                    if differences
                    else None,
                    "variantWins": sum(delta > 0 for delta in differences),
                    "hybridWins": sum(delta < 0 for delta in differences),
                    "ties": sum(delta == 0 for delta in differences),
                }
            against_hybrid[variant] = metrics
        result["pairedAgainstHybrid"] = against_hybrid
    return result


def _write_json(path: Path, value: Any) -> None:
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")
    temporary.replace(path)


def _manifest(
    root: Path,
    candidate_path: Path,
    cases: list[dict[str, Any]],
    *,
    include_hybrid: bool = False,
    include_router_only: bool = False,
    include_non_grounded: bool = False,
    include_support_counterfactual: bool = False,
) -> dict[str, Any]:
    paths = {candidate_path}
    for pattern in (
        "configs/retrieval/*.yaml",
        "data/indexes/standard-v1-3/manifest.json",
        "data/indexes/hierarchical-rag-aiteamvn-2048-v1/*",
        "packages/rag_engine/src/**/*.py",
        "packages/eval_harness/src/**/*.py",
    ):
        paths.update(root.glob(pattern))
    return {
        "protocol": METRIC_PROTOCOL_VERSION,
        "variants": [
            *VARIANTS,
            *(("HYBRID_ONLY",) if include_hybrid else ()),
            *(("ROUTER_ONLY",) if include_router_only else ()),
        ],
        "context": {},
        "contextBudgetBytes": 36000,
        "evidenceRerankMode": os.environ.get("HIERARCHICAL_RAG_EVIDENCE_RERANK_MODE", "DISABLED"),
        "hierarchicalRagSelectionPolicy": os.environ.get(
            "HIERARCHICAL_RAG_SELECTION_POLICY", "FUSED"
        ),
        "hierarchicalRagSupportMode": os.environ.get("HIERARCHICAL_RAG_SUPPORT_MODE", "DISABLED"),
        "supportOutputTokenBudget": os.environ.get("REMOTE_LLM_SUPPORT_MAX_TOKENS", "4096"),
        "crossEncoderReranker": os.environ.get("RETRIEVAL_RERANKER", "DISABLED"),
        "rerankOutputTokenBudget": os.environ.get("REMOTE_LLM_RERANK_MAX_TOKENS", "2048"),
        "provider": "QWEN_REMOTE",
        "model": "Qwen/Qwen3.5-4B",
        "inputHashes": {
            str(path.relative_to(root)): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted(paths)
            if path.is_file()
        },
        "includeNonGrounded": include_non_grounded,
        "includeSupportCounterfactual": include_support_counterfactual,
        "caseIds": [
            case["caseId"]
            for case in cases
            if include_non_grounded or case["caseType"] in GROUNDED_TYPES
        ],
        "nonGroundedCaseIds": [
            case["caseId"] for case in cases if case["caseType"] not in GROUNDED_TYPES
        ],
        "excludedCaseIds": [
            case["caseId"]
            for case in cases
            if not include_non_grounded and case["caseType"] not in GROUNDED_TYPES
        ],
        "policy": {
            "HIERARCHICAL_RAG_ONLY": (
                "Bypass clarification/router; configured HierarchicalRAG planner and selection"
            ),
            "ADAPTIVE": "Production clarification/router/selection/escalation; before generation",
            "HYBRID_ONLY": "Bypass clarification/router/escalation; production Hybrid selection",
            "ROUTER_ONLY": "Diagnostic bypass clarification only; real router/selection/escalation",
            "scoring": "Labels used only after retrieval; missed routes remain in denominator",
        },
        "limitations": [
            "CANDIDATE_UNREVIEWED",
            "No answer quality or legal correctness evaluation",
            "Precision incomplete without exhaustive relevance labels",
        ],
    }


async def run_retrieval_comparison(
    *,
    repository_root: Path,
    candidate_path: Path,
    output_dir: Path,
    retry_errors: bool = False,
    include_hybrid: bool = False,
    include_router_only: bool = False,
    include_non_grounded: bool = False,
    include_support_counterfactual: bool = False,
) -> dict[str, Any]:
    from edu_law_eval.support_confirmation import (
        fused_support_evidence,
        summarize_support_confirmation,
    )

    root = repository_root.resolve()
    output_dir = output_dir.resolve()
    if not output_dir.is_relative_to(root / "tmp"):
        raise ValueError("Generated retrieval artifacts must stay under repository tmp/")
    environment = dict(os.environ)
    if environment.get("WORKFLOW_LLM_PROVIDER") != "QWEN_REMOTE":
        raise ValueError("Set WORKFLOW_LLM_PROVIDER=QWEN_REMOTE for the Modal comparison")
    if include_support_counterfactual and (
        environment.get("HIERARCHICAL_RAG_SUPPORT_MODE")
        not in ("REQUIREMENT_SUPPORT", "SPAN_SUPPORT")
        or not include_hybrid
    ):
        raise ValueError(
            "Support counterfactual needs an enabled support mode and all three methods"
        )
    candidate_path = candidate_path.resolve()
    cases = json.loads(candidate_path.read_text(encoding="utf-8"))
    selected = [case for case in cases
                if include_non_grounded or case["caseType"] in GROUNDED_TYPES]
    if not selected or len({case["caseId"] for case in cases}) != len(cases):
        raise ValueError("Benchmark must contain unique case IDs and grounded cases")
    if any(not evidence_requirement_groups(case) for case in selected
           if case["caseType"] in GROUNDED_TYPES):
        raise ValueError("Every grounded case must have evidence requirement groups")
    manifest = _manifest(
        root,
        candidate_path,
        cases,
        include_hybrid=include_hybrid,
        include_router_only=include_router_only,
        include_non_grounded=include_non_grounded,
        include_support_counterfactual=include_support_counterfactual,
    )
    output_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = output_dir / "manifest.json"
    if manifest_path.exists():
        if json.loads(manifest_path.read_text(encoding="utf-8")) != manifest:
            raise ValueError("Checkpoint inputs/code differ; use a new output directory")
    else:
        _write_json(manifest_path, manifest)
    journal = output_dir / "cases.jsonl"
    attempts = (
        [
            json.loads(line)
            for line in journal.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        if journal.exists()
        else []
    )
    latest = {(record["caseId"], record["variant"]): record for record in attempts}
    runtime = build_workflow_runtime(root, environment)
    try:
        for case in selected:
            for variant in manifest["variants"]:
                key = (case["caseId"], variant)
                previous = latest.get(key)
                if previous and (previous["status"] != "ERROR" or not retry_errors):
                    continue
                attempt = 1 + sum(
                    (record["caseId"], record["variant"]) == key for record in attempts
                )
                result = await runtime.workflow.retrieve(
                    case["question"],
                    QuestionContext(),
                    request_id=f"t83-{case['caseId']}-{variant}-{attempt}",
                    hierarchical_rag_only=variant == "HIERARCHICAL_RAG_ONLY",
                    **({"hybrid_only": True} if variant == "HYBRID_ONLY" else {}),
                    **({"router_only": True} if variant == "ROUTER_ONLY" else {}),
                )
                units = visible_context(result.evidence, runtime.sources)
                score = (
                    None
                    if result.status == "ERROR" or case["caseType"] not in GROUNDED_TYPES
                    else score_retrieval_case(
                        evidence_requirement_groups(case),
                        units,
                        evaluate_precision=True,
                    ).model_dump(mode="json", by_alias=True)
                )
                trace = result.trace.model_dump(mode="json", by_alias=True)
                route = result.trace.route_decision
                record = {
                    "caseId": case["caseId"],
                    "caseType": case["caseType"],
                    "candidateStatus": case["candidateStatus"],
                    "question": case["question"],
                    "variant": variant,
                    "attempt": attempt,
                    "status": result.status,
                    "errorCode": result.error_code,
                    "trace": trace,
                    "initialRoute": result.trace.initial_route,
                    "finalRoute": route.route if route else None,
                    "escalationReason": result.trace.retrieval_escalation_reason,
                    "candidateIds": list(result.candidate_ids),
                    "missingDocumentIds": list(result.missing_document_ids),
                    "evidence": [
                        item.model_dump(mode="json", by_alias=True) for item in result.evidence
                    ],
                    "scoringContext": [
                        unit.model_dump(mode="json", by_alias=True) for unit in units
                    ],
                    "textBytes": sum(len(item.text.encode("utf-8")) for item in result.evidence),
                    "score": score,
                    "retrievalDiagnostics": result.diagnostics,
                }
                if include_support_counterfactual:
                    fused = fused_support_evidence(result.evidence, result.diagnostics)
                    fused_units = visible_context(fused, runtime.sources)
                    record["supportCounterfactual"] = {
                        "evidence": [e.model_dump(mode="json", by_alias=True) for e in fused],
                        "scoringContext": [u.model_dump(mode="json", by_alias=True)
                                           for u in fused_units],
                        "score": None if score is None else score_retrieval_case(
                            evidence_requirement_groups(case), fused_units, evaluate_precision=True
                        ).model_dump(mode="json", by_alias=True),
                    }
                with journal.open("a", encoding="utf-8") as stream:
                    stream.write(json.dumps(record, ensure_ascii=False) + "\n")
                    stream.flush()
                    os.fsync(stream.fileno())
                attempts.append(record)
                latest[key] = record
                report = {
                    "manifest": manifest,
                    "attemptCount": len(attempts),
                    **summarize_records(
                        list(latest.values()),
                        len(selected),
                        include_hybrid=include_hybrid,
                        include_router_only=include_router_only,
                    ),
                }
                _write_json(output_dir / "report.json", report)
                print(
                    f"{len(latest)}/{len(selected) * len(manifest['variants'])} {key[0]} {variant} "
                    f"{result.status} route={record['finalRoute']} "
                    f"recall={score['finalContextRecall'] if score else None}",
                    flush=True,
                )
        report = {
            "manifest": manifest,
            "attemptCount": len(attempts),
            **summarize_records(
                list(latest.values()),
                len(selected),
                include_hybrid=include_hybrid,
                include_router_only=include_router_only,
            ),
        }
        if include_support_counterfactual:
            report["supportConfirmation"] = summarize_support_confirmation(
                list(latest.values()), expected_grounded_count=sum(
                    c["caseType"] in GROUNDED_TYPES for c in selected
                ),
            )
        if any(hashlib.sha256((root / name).read_bytes()).hexdigest() != digest
               for name, digest in manifest["inputHashes"].items()):
            raise ValueError("Frozen inputs/code changed during run")
        _write_json(output_dir / "report.json", report)
        return report
    finally:
        runtime.close()
