"""Single initial generation and verifier on the twelve frozen literal contexts."""

from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path
from time import time
from typing import Any

from edu_law_rag.providers.chat import ProviderRequestError, ProviderResponseError
from edu_law_rag.providers.query_factory import QueryProviders
from edu_law_rag.providers.telemetry import capture_workflow_telemetry
from edu_law_rag.providers.workflow import AsyncChatAdapter
from edu_law_rag.retrieval.contracts import Evidence
from edu_law_rag.workflow.contracts import QuestionContext
from edu_law_rag.workflow.grounded import GroundedGenerator, QuestionPart
from edu_law_rag.workflow.runtime import bookrag_sources
from edu_law_rag.workflow.verification import CitationVerifier

from edu_law_eval.baseline_comparison import _digest, _write_new
from edu_law_eval.common_answer_judgment import prepare_common_judge_inputs
from edu_law_eval.diagnostic_budget import (
    append_receipt,
    wrap_diagnostic_providers,
)
from edu_law_eval.v6_development import V6Budget, validate_v6_development
from edu_law_eval.v6_receipt import PROTOCOL_DIR
from edu_law_eval.v6_sources import SOURCE_FILE


async def run_v6_fixed(root: Path, output: Path, providers: QueryProviders,
                       *, confirm_live_api: bool) -> dict[str, Any]:
    if not confirm_live_api:
        raise ValueError("Explicit live opt-in required")
    validate_v6_development(root)
    if not output.resolve().is_relative_to(root / "tmp") or output.exists():
        raise ValueError("Fixed output must be new under repository tmp")
    packet = json.loads((root / SOURCE_FILE).read_text(encoding="utf8"))
    if packet["reviewStatus"] != "SOURCE_REVIEWED":
        raise ValueError("Fixed source review incomplete")
    reservation = root / PROTOCOL_DIR / "v6-fixed-reservation.json"
    started = time()
    _write_new(reservation, {"sourceSha256": _digest(root / SOURCE_FILE),
        "output": str(output), "startedEpoch": started, "resumeAllowed": False})
    budget = V6Budget(output, "FIXED_EVIDENCE")
    wrapped = wrap_diagnostic_providers(providers, budget)
    provider = AsyncChatAdapter(wrapped.deep)
    sources = bookrag_sources(root)
    sample = json.loads((root / PROTOCOL_DIR / "sample/sample.json").read_text(encoding="utf8"))
    gold = {case["caseId"]: case for case in sample}
    _write_new(output / "manifest.json", {"sourceSha256": _digest(root / SOURCE_FILE),
        "startedEpoch": started, "deadlineEpoch": started + 28800,
        "maxQwenCalls": 72, "maxJudgeCalls": 24, "expectedRows": 12})
    rows = []
    for case in packet["cases"]:
        row: dict[str, Any] = {"caseId": case["caseId"], "status": "NOT_RUN"}
        validate_v6_development(root)
        if budget.stop_reason is None:
            budget.begin(case["caseId"], "FIXED_EVIDENCE")
            evidence = tuple(Evidence.model_validate(item) for item in case["evidence"])
            parts = tuple(QuestionPart.model_validate(item) for item in case["questionParts"])
            documents = tuple(case["requiredDocumentIds"])
            with capture_workflow_telemetry() as telemetry:
                try:
                    draft = await GroundedGenerator(provider, sources,
                        server_owned_document_coverage=True).generate(case["question"],
                        QuestionContext(), evidence, question_parts=parts,
                        required_document_ids=documents)
                    row["draft"] = draft.model_dump(mode="json", by_alias=True)
                    verdict = await CitationVerifier(provider, sources).verify(case["question"],
                        QuestionContext(), evidence, draft, question_parts=parts,
                        required_document_ids=documents)
                    row["verification"] = verdict.model_dump(mode="json", by_alias=True)
                    row["status"] = "COMPLETE"
                except (ProviderRequestError, ProviderResponseError) as error:
                    row.update(status="ERROR", exceptionType=type(error).__name__)
                except Exception as error:
                    budget.stop_reason = "UNEXPECTED_FIXED_FAILURE"
                    row.update(status="ERROR", exceptionType=type(error).__name__)
            row["telemetry"] = asdict(telemetry)
            row["physicalCalls"] = budget.workflow_calls
            budget.end()
            fake_record = {"preVerifier": {"draft": row.get("draft"),
                "context": case["evidence"]}, "finalContext": case["evidence"],
                "postVerifier": {"response": {"type": "ERROR", "requestId": "fixed",
                    "code": "PROVIDER_OUTPUT_ERROR", "message": "Diagnostic initial draft"}}}
            item = prepare_common_judge_inputs(fake_record, gold[case["caseId"]])[0]
            append_receipt(output / "judge-inputs.jsonl", {"caseId": case["caseId"],
                "method": "FIXED_EVIDENCE", "stage": item.stage.value,
                "input": item.model_dump(mode="json", by_alias=True)})
        append_receipt(output / "cases.jsonl", row)
        rows.append(row)
        print(f"fixed12 {case['caseId']}: {row['status']} calls={budget.calls}", flush=True)
    report = {"status": "INCOMPLETE" if budget.stop_reason else "COMPLETE_WITH_OUTCOMES",
        "stopReason": budget.stop_reason, "physicalCalls": budget.calls,
        "plannedRows": 12, "qualityAcceptance": "NOT_ESTABLISHED"}
    _write_new(output / "report.json", report)
    return report
