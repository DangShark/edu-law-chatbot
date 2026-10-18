"""Frozen requirements/support ablation; gold enters only canonical scoring."""

from __future__ import annotations

import csv
import hashlib
import json
import os
from collections import Counter
from collections.abc import Sequence
from dataclasses import asdict
from pathlib import Path
from typing import Any

from edu_law_rag.providers.chat import ChatMessage, ProviderRequestError, ProviderResponseError
from edu_law_rag.providers.output_schema import current_output_schema
from edu_law_rag.providers.remote import RemoteHostRequestError
from edu_law_rag.providers.telemetry import capture_workflow_telemetry
from edu_law_rag.providers.workflow import AsyncJsonChatProvider
from edu_law_rag.retrieval.requirement_support import RequirementPlanner, SupportSelector
from edu_law_rag.retrieval.span_support import SpanRequirementPlanner, SpanSupportSelector
from edu_law_rag.workflow.contracts import QuestionContext
from edu_law_rag.workflow.question_scope import analyze_question
from edu_law_rag.workflow.runtime import bookrag_sources

from edu_law_eval.retrieval_comparison import visible_context
from edu_law_eval.retrieval_scoring import (
    METRIC_PROTOCOL_VERSION,
    score_retrieval_case,
    summarize_retrieval,
)
from edu_law_eval.saved_contexts import METHODS, sha256, verified_saved_contexts
from edu_law_eval.saved_cross_encoder import paired_delta
from edu_law_eval.saved_facet_selection import fresh_gate


def _write(path: Path, value: Any) -> None:
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")
    temp.replace(path)


def _read(path: Path) -> list[dict[str, Any]]:
    return (
        [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
        if path.exists()
        else []
    )


class RecordedProvider:
    """Exact-input replay, including failed calls; never an implicit paid retry."""

    def __init__(
        self, provider: AsyncJsonChatProvider, path: Path, *, role: str, settings: dict[str, Any]
    ) -> None:
        self.provider, self.path, self.role, self.settings = provider, path, role, settings
        receipts = _read(path)
        self.cache = {r["inputKey"]: r for r in receipts if r["state"] == "FINISH"}
        if {r["inputKey"] for r in receipts if r["state"] == "START"} - set(self.cache):
            raise ValueError("Unfinished provider receipt; do not silently repeat")

    @property
    def model(self) -> str:
        return self.provider.model

    def _append(self, receipt: dict[str, Any]) -> None:
        with self.path.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(receipt, ensure_ascii=False) + "\n")
            stream.flush()
            os.fsync(stream.fileno())

    async def complete_json(self, messages: Sequence[ChatMessage]) -> str:
        identity = {
            "role": self.role,
            "model": self.model,
            "settings": self.settings,
            "schema": current_output_schema(),
            "messages": [m.model_dump() for m in messages],
        }
        key = hashlib.sha256(
            json.dumps(identity, ensure_ascii=False, sort_keys=True).encode()
        ).hexdigest()
        if key not in self.cache:
            self._append({"state": "START", "inputKey": key, "identity": identity})
            receipt: dict[str, Any] = {"state": "FINISH", "inputKey": key, "role": self.role}
            with capture_workflow_telemetry() as telemetry:
                try:
                    receipt["content"] = await self.provider.complete_json(messages)
                    receipt["error"] = None
                except (ProviderRequestError, ProviderResponseError) as exc:
                    receipt["error"] = "PROVIDER_ERROR"
                    receipt["errorType"] = type(exc).__name__
                    receipt["hostCode"] = (
                        exc.host_code if isinstance(exc, RemoteHostRequestError) else None
                    )
                    receipt["responseCode"] = (
                        exc.code.value if isinstance(exc, ProviderResponseError) else None
                    )
                    receipt["statusCode"] = (
                        exc.status_code if isinstance(exc, ProviderRequestError) else None
                    )
            receipt["telemetry"] = [asdict(c) for c in telemetry.provider_calls]
            self._append(receipt)
            self.cache[key] = receipt
        receipt = self.cache[key]
        if receipt["error"]:
            raise ProviderResponseError("Recorded provider call failed")
        return str(receipt["content"])


async def run_saved_requirement_support(
    *,
    repository_root: Path,
    candidate_path: Path,
    source_dir: Path,
    output_dir: Path,
    planner_provider: AsyncJsonChatProvider,
    support_provider: AsyncJsonChatProvider,
    provider_settings: dict[str, Any],
    span_references: bool = False,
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
        raise ValueError("Support ablation needs grounded contexts")
    source_manifest = json.loads((source / "manifest.json").read_text(encoding="utf-8"))
    frozen = {candidate_path, source / "manifest.json", source / "cases.jsonl"}
    for name in source_manifest["inputHashes"]:
        if name.replace("\\", "/").startswith(("data/", "configs/retrieval/")):
            p = (root / name).resolve()
            if not p.is_relative_to(root):
                raise ValueError("Invalid protected path")
            frozen.add(p)
    for package in ("rag_engine", "eval_harness"):
        frozen.update((root / f"packages/{package}/src").rglob("*.py"))
    frozen.update(root.glob("apps/modal_qwen/*.ps1"))
    frozen.add(root / "apps/modal_qwen/main.py")
    manifest: dict[str, Any] = {
        "protocol": METRIC_PROTOCOL_VERSION,
        "policy": (
            "SPAN_SUPPORT_AND_PROOF_UNION_V2"
            if span_references
            else "REQUIREMENT_SUPPORT_AND_PROOF_UNION_V1"
        ),
        "providerSettings": provider_settings,
        "models": [planner_provider.model, support_provider.model],
        "inputHashes": {str(p.relative_to(root)): sha256(p) for p in sorted(frozen)},
        "gate": "Adaptive@5>0; Book>=0; zero full loss; zero errors; intact evidence",
        "limitations": [
            "DEVELOPMENT_NOT_HELD_OUT",
            "MODEL_SUPPORT_NOT_LEGAL_PROOF",
            "SAVED_RETRIEVAL_ROUTER_FIXED",
            "NEW_QUERIES_NOT_RETRIEVED",
            "NO_ANSWER_EVAL",
        ],
    }
    output.mkdir(parents=True, exist_ok=True)
    path = output / "manifest.json"
    if path.exists():
        if json.loads(path.read_text(encoding="utf-8")) != manifest:
            raise ValueError("Checkpoint inputs/code differ; use new output")
    elif any(output.iterdir()):
        raise ValueError("Output exists without manifest")
    else:
        _write(path, manifest)
    receipt_path = output / "provider-receipts.jsonl"
    planned = RecordedProvider(
        planner_provider, receipt_path, role="planner", settings=provider_settings["planner"]
    )
    supported = RecordedProvider(
        support_provider, receipt_path, role="support", settings=provider_settings["support"]
    )
    planner = (SpanRequirementPlanner if span_references else RequirementPlanner)(planned)
    selector = (SpanSupportSelector if span_references else SupportSelector)(supported)
    sources = bookrag_sources(root)
    records = []
    summaries: dict[tuple[str, str], list[Any]] = {}
    for position, item in enumerate(contexts, 1):
        old = item.record
        evidence, decision, status, plan_data = item.evidence, {}, "UNCHANGED_HYBRID", {}
        if old["finalRoute"] == "HIERARCHICAL_RAG":
            try:
                plan = await planner.plan(old["question"])
                plan_data = plan.model_dump(mode="json")
                scope = analyze_question(
                    old["question"],
                    QuestionContext.model_validate(
                        old.get("trace", {}).get("normalizedContext", {})
                    ),
                ).document_ids
                result = await selector.select(old["question"], plan, item.evidence, scope)
                evidence, decision, status = result.evidence, result.decision, result.status
            except (ProviderRequestError, ProviderResponseError):
                status = "PLANNER_ERROR"
        if {e.node_id: e.model_dump() for e in evidence} != {
            e.node_id: e.model_dump() for e in item.evidence
        }:
            raise ValueError("Support selection changed evidence units")
        proof_union_score = None
        if span_references and status == "APPLIED":
            proof_ids = {p["evidenceId"] for a in decision["assessments"] for p in a["proofs"]}
            proof_units = tuple(
                e for i, e in enumerate(item.evidence, 1) if f"E{i:03d}" in proof_ids
            )
            proof_union_score = score_retrieval_case(
                item.groups, visible_context(proof_units, sources)
            ).model_dump(mode="json", by_alias=True)
        for mode, units_evidence in (("FUSED", item.evidence), ("REQUIREMENT_SUPPORT", evidence)):
            units = visible_context(units_evidence, sources)
            score = score_retrieval_case(item.groups, units)
            if score.final_context_recall != old["score"]["finalContextRecall"]:
                raise ValueError("Support selection changed final-context recall")
            record = {
                "caseId": old["caseId"],
                "variant": old["variant"],
                "mode": mode,
                "finalRoute": old["finalRoute"],
                "textBytes": old["textBytes"],
                "supportStatus": status,
                "requirementPlan": plan_data,
                "decision": decision,
                "proofUnionScore": proof_union_score,
                "evidence": [e.model_dump(mode="json", by_alias=True) for e in units_evidence],
                "scoringContext": [u.model_dump(mode="json", by_alias=True) for u in units],
                "score": score.model_dump(mode="json", by_alias=True),
            }
            records.append(record)
            summaries.setdefault((mode, old["variant"]), []).append(score)
        print(
            f"support {position}/{len(contexts)} {old['caseId']} {old['variant']} {status}",
            flush=True,
        )
    variants = {
        mode: {
            method: summarize_retrieval(summaries[(mode, method)]).model_dump(
                mode="json", by_alias=True
            )
            for method in METHODS
        }
        for mode in ("FUSED", "REQUIREMENT_SUPPORT")
    }
    lookup = {(r["caseId"], r["variant"], r["mode"]): r for r in records}
    paired = {}
    for method in METHODS:
        pairs = [
            (r, lookup[(r["caseId"], method, "FUSED")])
            for r in records
            if r["mode"] == "REQUIREMENT_SUPPORT" and r["variant"] == method
        ]
        paired[method] = {
            metric: paired_delta([r["score"][metric] - old["score"][metric] for r, old in pairs])
            for metric in ("recallAt5", "mrrAt5", "finalContextRecall")
        }
    receipts = [r for r in _read(receipt_path) if r["state"] == "FINISH"]
    errors = sum(r["error"] is not None for r in receipts)
    statuses = Counter(r["supportStatus"] for r in records if r["mode"] == "REQUIREMENT_SUPPORT")
    full_losses = sum(
        r["score"]["finalContextRecall"]
        < lookup[(r["caseId"], r["variant"], "FUSED")]["score"]["finalContextRecall"]
        for r in records
        if r["mode"] == "REQUIREMENT_SUPPORT"
    )
    report = {
        "status": "COMPLETE",
        "manifest": manifest,
        "recordCount": len(records),
        "variants": variants,
        "paired": paired,
        "statusCounts": dict(statuses),
        "modelCalls": len(receipts),
        "physicalErrors": errors,
        "fullContextLossCount": full_losses,
        "plannerErrorContextCount": statuses["PLANNER_ERROR"],
        "invalidSupportContextCount": statuses["INVALID_SUPPORT"],
        "appliedProofUnionCompleteCount": sum(
            r["proofUnionScore"] is not None and r["proofUnionScore"]["finalContextRecall"] == 1
            for r in records
            if r["mode"] == "REQUIREMENT_SUPPORT"
        ),
        "appliedProofUnionIncompleteCount": sum(
            r["proofUnionScore"] is not None and r["proofUnionScore"]["finalContextRecall"] < 1
            for r in records
            if r["mode"] == "REQUIREMENT_SUPPORT"
        ),
        "inputTokens": sum(c["prompt_tokens"] or 0 for r in receipts for c in r["telemetry"]),
        "outputTokens": sum(c["completion_tokens"] or 0 for r in receipts for c in r["telemetry"]),
        "freshGate": {
            "passed": fresh_gate(
                paired["ADAPTIVE"]["recallAt5"]["meanDelta"],
                paired["BOOKRAG_ONLY"]["recallAt5"]["meanDelta"],
                full_losses,
            )
            and errors == 0
        },
    }
    if any(sha256(root / n) != h for n, h in manifest["inputHashes"].items()):
        raise ValueError("Frozen inputs/code changed during run")
    (output / "cases.jsonl").write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records), encoding="utf-8"
    )
    _write(output / "report.json", report)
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
