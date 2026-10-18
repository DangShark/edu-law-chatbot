"""Frozen independent coverage feasibility; diagnostic labels never enter prompts."""

from __future__ import annotations

import csv
import json
import math
import os
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from edu_law_rag.providers.chat import ChatMessage, ProviderRequestError, ProviderResponseError
from edu_law_rag.providers.workflow import AsyncJsonChatProvider
from edu_law_rag.retrieval.coverage_verification import (
    CoverageDecisionError,
    CoverageEvidence,
    CoverageRequest,
    RequirementCoverageVerifier,
)

from edu_law_eval.coverage_dataset import load_coverage_dataset as load_coverage_dataset
from edu_law_eval.saved_contexts import sha256
from edu_law_eval.saved_requirement_support import RecordedProvider


class _ObservedProvider:
    """Retain the current raw decision for diagnostics, including invalid refs."""

    def __init__(self, recorded: RecordedProvider) -> None:
        self.recorded = recorded
        self.content: str | None = None

    @property
    def model(self) -> str:
        return self.recorded.model

    async def complete_json(self, messages: Sequence[ChatMessage]) -> str:
        self.content = None
        self.content = await self.recorded.complete_json(messages)
        return self.content


def _wilson(success: int, count: int) -> list[float] | None:
    if not count:
        return None
    p, z = success / count, 1.959963984540054
    center = (p + z * z / (2 * count)) / (1 + z * z / count)
    half = z * math.sqrt(p * (1 - p) / count + z * z / (4 * count * count)) / (1 + z * z / count)
    return [max(0, center - half), min(1, center + half)]


def calibration_gate(records: list[dict[str, Any]]) -> dict[str, Any]:
    if len({r["caseId"] for r in records}) != len(records):
        raise ValueError("Duplicate calibration outcomes")
    positives = [r for r in records if r["expectedSupported"]]
    negatives = [r for r in records if not r["expectedSupported"]]
    false_supported = sum(
        r.get("rawPredictedSupported", r["predictedSupported"]) is True for r in negatives
    )
    true_supported = sum(
        r["predictedSupported"] is True and r["status"] == "READY" and r["proofComplete"]
        for r in positives
    )
    errors = sum(r["status"] != "READY" for r in records)
    return {
        "passed": len(records) == 48
        and len(positives) == len(negatives) == 24
        and errors == false_supported == 0
        and true_supported >= 22,
        "completed": len(records),
        "positiveCount": len(positives),
        "negativeCount": len(negatives),
        "errorCount": errors,
        "falseSupported": false_supported,
        "correctSupportedWithCompleteProof": true_supported,
        "falseSupportRate": false_supported / len(negatives) if negatives else None,
        "supportedSensitivity": true_supported / len(positives) if positives else None,
        "falseSupportWilson95CI": _wilson(false_supported, len(negatives)),
        "sensitivityWilson95CI": _wilson(true_supported, len(positives)),
        "limits": "Correlated12families; Wilson intervals descriptive, not held-out certification",
    }


async def run_coverage_calibration(
    *,
    repository_root: Path,
    dataset_path: Path,
    output_dir: Path,
    provider: AsyncJsonChatProvider,
    provider_settings: dict[str, Any],
) -> dict[str, Any]:
    root, source, output = repository_root.resolve(), dataset_path.resolve(), output_dir.resolve()
    if not output.is_relative_to(root / "tmp") or source.is_relative_to(output):
        raise ValueError("Output must stay under tmp, without overlapping input")
    data = load_coverage_dataset(root, source)
    frozen = {source, root / "pyproject.toml", root / "apps/modal_qwen/main.py"}
    frozen.update(root.glob("apps/modal_qwen/*.ps1"))
    for package in ("rag_engine", "eval_harness"):
        frozen.update((root / f"packages/{package}/src").rglob("*.py"))
    for s in data.sources.values():
        frozen.update((root / s.markdown_path, root / s.canonical_path))
    manifest = {
        "protocol": data.protocol,
        "model": provider.model,
        "providerSettings": provider_settings,
        "inputHashes": {str(p.relative_to(root)): sha256(p) for p in sorted(frozen)},
        "gate": "48 completed;0 false-supported/24negative;>=22correct/24positive;0errors",
        "reviewStatus": data.review_status,
    }
    output.mkdir(parents=True, exist_ok=True)
    path = output / "manifest.json"
    if path.exists():
        if json.loads(path.read_text(encoding="utf-8")) != manifest:
            raise ValueError("Calibration freeze differs; use new output")
    elif any(output.iterdir()):
        raise ValueError("Nonempty output without manifest")
    else:
        path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
        (output / "input-dataset.json").write_bytes(source.read_bytes())
    receipts = output / "provider-receipts.jsonl"
    recorded = RecordedProvider(provider, receipts, role="coverage", settings=provider_settings)
    observed = _ObservedProvider(recorded)
    verifier = RequirementCoverageVerifier(observed)
    journal = output / "cases.jsonl"
    records = (
        [json.loads(line) for line in journal.read_text(encoding="utf-8").splitlines()]
        if journal.exists()
        else []
    )
    expected = [c.case_id for c in data.cases]
    if [r["caseId"] for r in records] != expected[: len(records)]:
        raise ValueError("Calibration checkpoint is not exact unique prefix")
    for case in data.cases[len(records) :]:
        request = CoverageRequest(
            question=case.question,
            requirement=case.requirement,
            document_ids=tuple(case.document_ids),
            evidence=tuple(
                CoverageEvidence(
                    document_id=data.units[i].document_id,
                    path=(data.units[i].article,),
                    text=data.units[i].text,
                )
                for i in case.source_ids
            ),
        )
        row: dict[str, Any] = {
            "caseId": case.case_id,
            "familyId": case.family_id,
            "expectedSupported": case.expected_supported,
            "status": "READY",
            "predictedSupported": None,
            "proofComplete": False,
        }
        try:
            result = await verifier.verify(request)
            row["predictedSupported"] = result.status == "SUPPORTED"
            row["decision"] = result.decision.model_dump()
            row["resolvedQuotes"] = result.resolved_quotes
            chosen = {case.source_ids[int(i[1:]) - 1] for i in result.proof_evidence_ids}
            row["proofSourceIds"] = sorted(chosen)
            row["proofComplete"] = set(case.required_source_ids) <= chosen
        except (ProviderRequestError, ProviderResponseError) as exc:
            row["status"] = (
                "INVALID_DECISION" if isinstance(exc, CoverageDecisionError) else "PROVIDER_ERROR"
            )
            row["errorType"] = type(exc).__name__
        row["rawPredictedSupported"] = None
        if observed.content is not None:
            try:
                raw = json.loads(observed.content)
                row["rawPredictedSupported"] = (
                    isinstance(raw, dict) and raw.get("status") == "SUPPORTED"
                )
            except json.JSONDecodeError:
                pass
        with journal.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")
            stream.flush()
            os.fsync(stream.fileno())
        records.append(row)
        print(f"Coverage {len(records)}/48: {row['status']}", flush=True)
    finished = [
        json.loads(line)
        for line in receipts.read_text(encoding="utf-8").splitlines()
        if json.loads(line)["state"] == "FINISH"
    ]
    gate = calibration_gate(records)
    report = {
        "status": "COMPLETE",
        "manifest": manifest,
        "gate": gate,
        "modelCalls": len(finished),
        "tokenUsage": [m for r in finished for m in r["telemetry"]],
        "falseSupportCases": [
            r["caseId"]
            for r in records
            if not r["expectedSupported"] and r["rawPredictedSupported"]
        ],
        "missedSupportCases": [
            r["caseId"]
            for r in records
            if r["expectedSupported"] and not (r["predictedSupported"] and r["proofComplete"])
        ],
        "downstream": "ELIGIBLE_FOR_DEVELOPMENT_ONLY"
        if gate["passed"]
        else "SKIPPED_BY_VERIFIER_GATE",
    }
    (output / "report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    with (output / "comparison.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(
            stream,
            fieldnames=[
                "caseId",
                "expectedSupported",
                "status",
                "predictedSupported",
                "proofComplete",
            ],
        )
        writer.writeheader()
        for row in records:
            writer.writerow({k: row[k] for k in writer.fieldnames})
    return report
