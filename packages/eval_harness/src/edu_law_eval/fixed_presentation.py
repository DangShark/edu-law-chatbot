"""T118 single-hypothesis fixed-context experiment, default-off/no retrieval or judge."""

from __future__ import annotations

import argparse
import asyncio
import json
import os
from collections.abc import Mapping, Sequence
from dataclasses import asdict
from pathlib import Path
from typing import Any

from edu_law_rag.providers.chat import ProviderRequestError, ProviderResponseError
from edu_law_rag.providers.diagnostics import provider_failure_code
from edu_law_rag.providers.query_factory import QueryProviders, build_query_providers
from edu_law_rag.providers.telemetry import capture_workflow_telemetry, measure_stage
from edu_law_rag.providers.workflow import AsyncChatAdapter
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod
from edu_law_rag.workflow.clarification import ClarificationAgent, ClarificationDecision
from edu_law_rag.workflow.contracts import ContextSlot, QuestionContext
from edu_law_rag.workflow.grounded import GroundedGenerator, QuestionPart
from edu_law_rag.workflow.runtime import bookrag_sources
from edu_law_rag.workflow.verification import CitationVerifier

from edu_law_eval.baseline_comparison import _digest, _inputs_unchanged, _write_new
from edu_law_eval.diagnostic_budget import (
    DiagnosticBudget,
    append_receipt,
    wrap_diagnostic_providers,
)


def presentation_pairs(cases: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    if len(cases) != 8 or len({item["caseId"] for item in cases}) != 8 or (
        sum(item["stage"] == "GENERATION" for item in cases) != 6
        or sum(item["stage"] == "CLARIFICATION" for item in cases) != 2
    ):
        raise ValueError("Eight unique controls, six grounded and two clarification required")
    pairs = []
    for index, case in enumerate(cases):
        profiles = ("LEGACY_ORDER", "SOURCES_FIRST")
        for profile in profiles if index % 2 == 0 else reversed(profiles):
            pairs.append({"caseId": case["caseId"], "profile": profile,
                          "maxCalls": 6 if case["stage"] == "GENERATION" else 2})
    return pairs


def prepare_fixed_presentation(root: Path, recipe: Path, source: Path, freeze: Path) -> None:
    if not freeze.resolve().is_relative_to(root.resolve() / "tmp"):
        raise ValueError("Freeze must be under repository tmp")
    definition = json.loads(recipe.read_text(encoding="utf8"))
    for filename, key in (("cases.jsonl", "sourceCasesSha256"),
                          ("attempts.jsonl", "sourceAttemptsSha256")):
        if _digest(source / filename) != definition[key]:
            raise ValueError("Saved control identity differs")
    saved = {row["caseId"]: row for line in (source / "cases.jsonl").read_text(
        encoding="utf8").splitlines() if (row := json.loads(line))}
    attempts = [json.loads(line) for line in (source / "attempts.jsonl").read_text(
        encoding="utf8").splitlines()]
    sources, controls = bookrag_sources(root), []
    for case in definition["cases"]:
        item = dict(case)
        if "savedCaseId" in case:
            row = saved[case["savedCaseId"]]
            item["question"] = row["question"]
            if case["stage"] == "CLARIFICATION":
                review = row["clarificationReviews"][-1]
                item.update(context=review["context"], evidence=review["evidence"],
                            pending=review["pending"])
            else:
                generation_inputs = []
                for attempt in attempts:
                    if attempt["event"] == "START" and attempt["caseId"] == case["savedCaseId"]:
                        try:
                            data = json.loads(attempt["messages"][1]["content"])
                        except json.JSONDecodeError:
                            continue
                        if "repairFeedback" in data and "evidence" in data:
                            generation_inputs.append(data)
                data = generation_inputs[0]
                item.update(context=data["context"], evidence=row["audit"]["initial_evidence"],
                            questionParts=data["questionParts"],
                            requiredDocumentIds=data["requiredDocumentIds"])
        else:
            evidence = []
            for node in case["sourceNodeIds"]:
                metadata = sources.resolve(node)
                evidence.append(Evidence(
                    node_id=node, document_id=metadata.document_id, text=metadata.excerpt,
                    hierarchy_path=metadata.hierarchy_path,
                    page_start=metadata.canonical_page_start, page_end=metadata.canonical_page_end,
                    retrieval_methods=(RetrievalMethod.TREE,), score=1,
                ).model_dump(mode="json", by_alias=True))
            item["evidence"] = evidence
            if case["stage"] == "CLARIFICATION":
                item["pending"] = ClarificationDecision(
                    required=True, missing_slots=(ContextSlot(case["pendingSlot"]),),
                    question="Bạn đang học năm thứ mấy?",
                ).model_dump(mode="json", by_alias=True)
            else:
                item["questionParts"] = [{"questionId": "Q1", "question": case["question"]}]
                item["requiredDocumentIds"] = [case["context"]["documentId"]]
        QuestionContext.model_validate(item["context"])
        for evidence_item in item["evidence"]:
            Evidence.model_validate(evidence_item)
        controls.append(item)
    inputs = {str(path.resolve()): _digest(path) for path in (
        recipe, source / "cases.jsonl", source / "attempts.jsonl",
        root / "data/processed/clean-tree-v1-1.json",
        root / "data/indexes/bookrag-aiteamvn-2048-v1/citation-tree.json",
        root / "data/indexes/bookrag-aiteamvn-2048-v1/manifest.json",
        root / "docs/specs/t118-sources-first-presentation-v1.md",
        root / "docs/decisions/0084-sources-first-presentation-fixed-context.md",
        root / "pyproject.toml", root / "uv.lock",
    )}
    for package in (root / "packages/rag_engine/src", root / "packages/eval_harness/src"):
        inputs.update({str(path.resolve()): _digest(path) for path in package.rglob("*.py")})
    freeze.parent.mkdir(parents=True, exist_ok=True)
    _write_new(freeze, {"profile": "T118_SOURCES_FIRST_V1", "cases": controls,
        "pairs": presentation_pairs(controls), "inputHashes": inputs,
        "maxCalls": 80, "judgeCalls": 0, "temperature": 0, "thinking": False,
        "sourceContentInvariant": "EXACT_PARSE_EQUIVALENCE", "promotionAllowed": False,
        "reviewProvenance": definition["reviewProvenance"], "heldOut": False})


def validate_presentation_freeze(root: Path, freeze: Path) -> dict[str, Any]:
    if not freeze.resolve().is_relative_to(root.resolve() / "tmp"):
        raise ValueError("Freeze must be under repository tmp")
    manifest: dict[str, Any] = json.loads(freeze.read_text(encoding="utf8"))
    if manifest["profile"] != "T118_SOURCES_FIRST_V1" or manifest["maxCalls"] != 80 or (
        manifest["pairs"] != presentation_pairs(manifest["cases"])
    ):
        raise ValueError("Presentation contract differs")
    if any(not Path(path).is_relative_to(root.resolve()) for path in manifest["inputHashes"]):
        raise ValueError("Input outside repository")
    if not _inputs_unchanged(manifest):
        raise ValueError("INPUT_DRIFT")
    return manifest


async def run_fixed_presentation(
    root: Path, freeze: Path, output: Path, providers: QueryProviders,
) -> dict[str, Any]:
    manifest = validate_presentation_freeze(root, freeze)
    if not output.resolve().is_relative_to(root.resolve() / "tmp") or output.exists():
        raise ValueError("Use a new output directory under repository tmp")
    _write_new(freeze.with_suffix(".reservation.json"), {
        "freezeSha256": _digest(freeze), "output": str(output.resolve()), "resumeAllowed": False})
    budget = DiagnosticBudget(output, "PRESENTATION")
    wrapped = wrap_diagnostic_providers(providers, budget)
    sources = bookrag_sources(root)
    _write_new(output / "manifest.json", manifest | {"freezeSha256": _digest(freeze),
        "roleSettings": {role: {"model": getattr(providers, role).settings.model,
            "maxTokens": getattr(providers, role).settings.max_tokens,
            "timeoutSeconds": getattr(providers, role).settings.timeout_seconds,
            "thinking": getattr(providers, role).settings.enable_thinking}
            for role in ("decision", "fast", "deep")}})
    by_id = {case["caseId"]: case for case in manifest["cases"]}
    records = []
    for pair in manifest["pairs"]:
        case, row = by_id[pair["caseId"]], dict(pair) | {"status": "NOT_RUN"}
        if not _inputs_unchanged(manifest):
            budget.stop_reason = "INPUT_DRIFT"
        if budget.stop_reason is None:
            budget.begin(pair["caseId"], pair["profile"], max_calls=pair["maxCalls"])
            enabled = pair["profile"] == "SOURCES_FIRST"
            provider = AsyncChatAdapter(getattr(wrapped, case["role"]))
            evidence = tuple(Evidence.model_validate(item) for item in case["evidence"])
            context = QuestionContext.model_validate(case["context"])
            with capture_workflow_telemetry() as telemetry:
                try:
                    if case["stage"] == "CLARIFICATION":
                        with measure_stage("clarification_grounding"):
                            result = await ClarificationAgent(provider, source_bound_release=True,
                                sources=sources, sources_first_presentation=enabled).resolve(
                                case["question"], context, evidence,
                                ClarificationDecision.model_validate(case["pending"]))
                        row["decision"] = result.model_dump(mode="json", by_alias=True)
                    else:
                        parts = tuple(QuestionPart.model_validate(part)
                                      for part in case["questionParts"])
                        required_documents = tuple(str(value)
                                                   for value in case["requiredDocumentIds"])
                        with measure_stage("generation"):
                            draft = await GroundedGenerator(provider, sources,
                                server_owned_document_coverage=True,
                                sources_first_presentation=enabled).generate(
                                case["question"], context, evidence, question_parts=parts,
                                required_document_ids=required_documents)
                        row["draft"] = draft.model_dump(mode="json", by_alias=True)
                        with measure_stage("verification"):
                            verdict = await CitationVerifier(provider, sources,
                                sources_first_presentation=enabled).verify(
                                case["question"], context, evidence, draft, question_parts=parts,
                                required_document_ids=required_documents)
                        row["verification"] = verdict.model_dump(mode="json", by_alias=True)
                    row["status"] = "COMPLETE"
                except (ProviderRequestError, ProviderResponseError) as error:
                    row.update(status="ERROR", errorCode=provider_failure_code(error))
                except Exception as error:
                    budget.stop_reason = "UNEXPECTED_CONTROL_FAILURE"
                    row.update(status="ERROR", errorCode=budget.stop_reason,
                               exceptionType=type(error).__name__)
            row["telemetry"] = asdict(telemetry)
            row["physicalCalls"] = budget.workflow_calls
            budget.end()
        records.append(row)
        append_receipt(output / "cases.jsonl", row)
    if not _inputs_unchanged(manifest):
        budget.stop_reason = "INPUT_DRIFT"
    issues = [dict(caseId=row["caseId"], profile=row["profile"], status=row["status"])
              for row in records if row["status"] != "COMPLETE" or any(
                  attempt["error_code"] for attempt in row.get("telemetry", {}).get(
                      "output_attempts", []))]
    report = {"technicalStatus": "PASS" if not issues and not budget.stop_reason else "FAIL",
              "pairs": len(records), "physicalCalls": budget.calls, "judgeCalls": 0,
              "stopReason": budget.stop_reason, "issues": issues,
              "semanticDisposition": "PENDING_SOURCE_REVIEW", "promotionAllowed": False}
    _write_new(output / "report.json", report)
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--recipe", type=Path)
    parser.add_argument("--source-dir", type=Path)
    parser.add_argument("--freeze", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--confirm-max-80-live-calls", action="store_true")
    args = parser.parse_args()
    root, freeze = args.root.resolve(), args.freeze.resolve()
    if args.recipe and args.source_dir:
        prepare_fixed_presentation(root, args.recipe.resolve(), args.source_dir.resolve(), freeze)
        print("T118 freeze created: eight inputs/sixteen pairs; no provider calls.")
        return 0
    if not args.confirm_max_80_live_calls or args.output is None:
        parser.error("Live requires --output and --confirm-max-80-live-calls")
    validate_presentation_freeze(root, freeze)
    from dotenv import load_dotenv

    load_dotenv(root / ".env", override=False)
    if os.environ.get("WORKFLOW_LLM_PROVIDER") != "EMPIRIOLABS":
        raise ValueError("T118 requires EmpirioLabs, no fallback")
    with build_query_providers(os.environ) as providers:
        report = asyncio.run(run_fixed_presentation(root, freeze, args.output.resolve(), providers))
    print(json.dumps(report, ensure_ascii=False))
    return 0 if report["technicalStatus"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
