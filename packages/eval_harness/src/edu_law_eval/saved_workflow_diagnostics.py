"""Read-only accounting of saved workflows; never runs inference or changes scores."""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
from collections import Counter, defaultdict
from dataclasses import asdict
from hashlib import sha256
from pathlib import Path
from typing import TYPE_CHECKING, Any

from edu_law_eval.baseline_comparison import _digest, _write_new
from edu_law_eval.benchmark_paths import GOLD_360_V1
from edu_law_eval.branch_judge_audit import audit_judge_records
from edu_law_eval.common_answer_judgment import prepare_common_judge_inputs
from edu_law_eval.graph_impact_replay import saved_lines

if TYPE_CHECKING:
    from edu_law_rag.retrieval.contracts import Evidence
    from edu_law_rag.workflow.grounded import SourceLookup


class _RejectionCapture(logging.Handler):
    def __init__(self) -> None:
        super().__init__()
        self.rows: list[dict[str, Any]] = []

    def emit(self, record: logging.LogRecord) -> None:
        fields = record.__dict__
        if "validation_reason" in fields:
            self.rows.append({
                "category": fields["validation_category"],
                "reason": fields["validation_reason"],
                "fieldPaths": fields["field_paths"],
            })


async def replay_grounding_decision(
    payload: dict[str, Any], evidence: tuple[Evidence, ...], sources: SourceLookup,
    responses: list[str],
) -> dict[str, Any]:
    """Feed saved outputs through the actual resolve path, without a live provider.

    Serial offline use only: temporarily captures the owner's safe diagnostics.
    Admission proves contract validity, never missing-fact or legal correctness.
    """
    from edu_law_rag.providers.chat import ProviderResponseError
    from edu_law_rag.providers.telemetry import capture_workflow_telemetry, provider_stage
    from edu_law_rag.providers.workflow import FakeJsonChatProvider
    from edu_law_rag.workflow.clarification import ClarificationAgent, ClarificationDecision
    from edu_law_rag.workflow.contracts import QuestionContext

    if not 1 <= len(responses) <= 2 or not all(isinstance(r, str) for r in responses):
        raise ValueError("Replay needs one or two saved text responses")
    provider = FakeJsonChatProvider(model="SAVED_OFFLINE", responses=responses)
    agent = ClarificationAgent(provider, source_bound_release=True, sources=sources)
    context = QuestionContext.model_validate(payload["context"])
    pending = ClarificationDecision.model_validate(payload["pending"])
    capture = _RejectionCapture()
    logger = logging.getLogger("edu_law_rag.providers.diagnostics")
    old_propagate = logger.propagate
    logger.addHandler(capture)
    logger.propagate = False
    decision = None
    error_code = None
    try:
        with capture_workflow_telemetry() as telemetry, provider_stage("clarification_grounding"):
            try:
                decision = await agent.resolve(payload["question"], context, evidence, pending)
            except ProviderResponseError as error:
                error_code = error.code.value
    finally:
        logger.removeHandler(capture)
        logger.propagate = old_propagate
    return {
        "outcome": "ERROR" if error_code else "CONTRACT_VALID_NOT_SEMANTIC_CERTIFICATION",
        "errorCode": error_code,
        "decision": decision.model_dump(mode="json", by_alias=True) if decision else None,
        "rejections": capture.rows,
        "attempts": [asdict(a) for a in telemetry.output_attempts],
        "responsesConsumed": len(provider.calls),
    }


def _restore_grounding_evidence(
    raw: list[dict[str, Any]], shown: list[dict[str, Any]], sources: SourceLookup,
) -> tuple[Evidence, ...]:
    from edu_law_rag.retrieval.contracts import Evidence

    from edu_law_eval.common_evidence_presentation import CanonicalHeadingPresentation

    # Page expansion belongs to the actual presentation owner. Native chunks
    # may share a canonical node, so preserve occurrences rather than indexing IDs.
    evidence = CanonicalHeadingPresentation(sources)(tuple(Evidence.model_validate(e) for e in raw))
    if len(evidence) != len(shown) or any(
        e.node_id != item["nodeId"] or e.text != item["text"]
        or list(e.covered_node_ids) != item["coveredNodeIds"]
        for e, item in zip(evidence, shown, strict=True)
    ):
        raise ValueError("Saved presentation differs from actual payload")
    return evidence


def diagnose_grounding_bottleneck(root: Path, source: Path, output: Path) -> dict[str, Any]:
    """Hash-bound full guard replay of a saved LEGACY run; no inference or score edits."""
    from edu_law_rag.workflow.runtime import bookrag_sources, load_bookrag_config

    if (output.exists() or not output.resolve().is_relative_to((root / "tmp").resolve())
            or not source.resolve().is_relative_to((root / "tmp").resolve())):
        raise ValueError("Use saved input and a new output under repository tmp")
    bundle = root / load_bookrag_config(root).bundle_path
    files = [source / "cases.jsonl", source / "attempts.jsonl", bundle / "manifest.json",
             bundle / "citation-tree.json", root / "configs/retrieval/bookrag-v1.yaml",
             Path(__file__),
             root / "packages/eval_harness/src/edu_law_eval/common_evidence_presentation.py"]
    files += [root / f"packages/rag_engine/src/edu_law_rag/workflow/{name}.py" for name in
              ("clarification", "clarification_grounding", "source_witness", "structured")]
    hashes = {str(p.relative_to(root)): _digest(p) for p in files}
    records, journal = [saved_lines(p) for p in files[:2]]
    # Raw scores are not stored in every ledger format. Missing means unknown,
    # never zero coverage; the accounting owner still verifies physical lineage.
    prepared = [r | {"rawRetrievalScore": r.get("rawRetrievalScore", {}),
                     "retrievalScore": r.get("retrievalScore", {})} for r in records]
    inventory = audit_saved_workflows(prepared, journal)
    starts = {r["call"]: r for r in journal if r["event"] == "START"}
    finishes = {r["call"]: r for r in journal if r["event"] == "FINISH"}
    sources = bookrag_sources(root)
    observations = []
    for record, row in zip(records, inventory["cases"], strict=True):
        item = row | {"replay": None}
        calls = [a["call"] for a in row["groundingAttempts"]]
        if calls:
            first = starts[calls[0]]
            payload, _ = json.JSONDecoder().raw_decode(first["messages"][1]["content"])
            evidence = _restore_grounding_evidence(
                record["rawSelectedContext"], payload["evidence"], sources,
            )
            replay = asyncio.run(replay_grounding_decision(
                payload, evidence, sources, [finishes[c]["responseText"] for c in calls],
            ))
            original = [a for a in row["outputAttempts"]
                        if a["stage"] == "clarification_grounding"]
            fields = ("schemaSha256", "inputSha256", "responseSha256", "errorCode")
            replay_fields = ("schema_sha256", "input_sha256", "response_sha256", "error_code")
            matches = len(original) == len(replay["attempts"]) and all(
                all(before.get(key) == after[new_key]
                    for key, new_key in zip(fields, replay_fields, strict=True))
                for before, after in zip(original, replay["attempts"], strict=True)
            )
            replay["exactOriginalReplay"] = matches
            replay["savedCalls"] = calls
            replay["questionSha256"] = sha256(payload["question"].encode("utf-8")).hexdigest()
            item["replay"] = replay
        observations.append(item)
    errors = [r for r in observations if r["responseType"] == "ERROR"]
    grounding_errors = [r for r in errors if r["failures"][-1]["stage"]
                        == "clarification_grounding"]
    from edu_law_eval.retrieval_comparison import GROUNDED_TYPES

    grounded_keys = {(r["caseId"], r["method"]) for r in records
                     if r["caseType"] in GROUNDED_TYPES}
    summary = {
        "status": "OFFLINE_REPLAY_NOT_SEMANTIC_CERTIFICATION", "providerCalls": 0,
        "workflowCount": len(records), "workflowErrors": len(errors),
        "groundingErrors": len(grounding_errors),
        "groundingErrorMethods": dict(Counter(r["method"] for r in grounding_errors)),
        "terminalRejections": dict(Counter(
            r["replay"]["rejections"][-1]["reason"]
            if r["replay"]["rejections"] else "UNKNOWN" for r in grounding_errors)),
        "groundingWorkflows": sum(r["replay"] is not None for r in observations),
        "groundingAttempts": sum(len(r["groundingAttempts"]) for r in observations),
        "replayMismatches": [r["caseId"] + "/" + r["method"] for r in observations
                             if r["replay"] and not r["replay"]["exactOriginalReplay"]],
        "noDraftTypes": dict(Counter(r["responseType"] for r in observations
                                    if not r["hasDraft"])),
        "groundedNoDraftTypes": dict(Counter(
            r["responseType"] for r in observations
            if not r["hasDraft"] and (r["caseId"], r["method"]) in grounded_keys)),
        "inputHashes": hashes,
    }
    if any(_digest(root / p) != h for p, h in hashes.items()):
        raise ValueError("Saved input drift")
    output.mkdir(parents=True)
    _write_new(output / "workflow-ledger.json", {"cases": observations})
    _write_new(output / "summary.json", summary)
    _write_new(output / "seal.json", {p.name: _digest(p) for p in output.iterdir()})
    return summary


def audit_saved_workflows(
    records: list[dict[str, Any]], journal: list[dict[str, Any]]
) -> dict[str, Any]:
    keys = [(r["caseId"], r["method"]) for r in records]
    if len(keys) != len(set(keys)):
        raise ValueError("Duplicate workflow identity")
    starts = [r for r in journal if r["event"] == "START"]
    finishes = [r for r in journal if r["event"] == "FINISH"]
    finish = {r["call"]: r for r in finishes}
    if (
        len(starts) != len(finishes)
        or len(finish) != len(finishes)
        or len({r["call"] for r in starts}) != len(starts)
        or {r["call"] for r in starts} != set(finish)
    ):
        raise ValueError("Physical call lineage differs")
    grouped: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for r in starts:
        grouped[(r["caseId"], r["method"])].append(r)
    if set(grouped) - set(keys):
        raise ValueError("Unbound physical call lineage")
    inventory = []
    for line, r in enumerate(records, 1):
        response = r["postVerifier"]["response"]
        trace = response.get("trace") or {}
        physical = grouped[(r["caseId"], r["method"])]
        stages = trace.get("providerCalls", [])
        if len(stages) != len(physical) or r["physicalCalls"] != len(physical):
            raise ValueError("Physical call/stage count differs")
        grounding = []
        for call, stage in zip(physical, stages, strict=True):
            if stage["stage"] != "clarification_grounding":
                continue
            text = finish[call["call"]].get("responseText")
            try:
                payload = json.loads(text) if isinstance(text, str) else None
                syntax_valid = isinstance(text, str)
            except ValueError:
                syntax_valid = False
            grounding.append({"call": call["call"], "syntaxValid": syntax_valid,
                              "objectRoot": syntax_valid and isinstance(payload, dict)})
        inventory.append(
            {
                "caseId": r["caseId"],
                "method": r["method"],
                "caseLine": line,
                "responseType": response["type"],
                "route": trace.get("initialRoute"),
                "hasDraft": r["preVerifier"]["draft"] is not None,
                "rawContextRecall": r["rawRetrievalScore"].get("finalContextRecall"),
                "finalContextRecall": r["retrievalScore"].get("finalContextRecall"),
                "outputAttempts": trace.get("outputAttempts", []),
                "failures": trace.get("failures", []),
                "verificationAudit": r.get("verificationAudit"),
                "groundingAttempts": grounding,
                "physicalCalls": [c["call"] for c in physical],
            }
        )
    return {
        "workflowCount": len(records),
        "physicalCallCount": len(starts),
        "responseTypes": dict(Counter(r["responseType"] for r in inventory)),
        "cases": inventory,
    }


def diagnose_saved_run(root: Path, output: Path) -> dict[str, Any]:
    """Inspect the consumed T129 reservation without importing a live provider factory."""
    from edu_law_rag.workflow.runtime import bookrag_sources

    if output.exists() or not output.resolve().is_relative_to((root / "tmp").resolve()):
        raise ValueError("Use a new diagnostic output below tmp")
    source = root / "tmp/t129/live-20261015"
    files = [
        source / p
        for p in (
            "cases.jsonl",
            "attempts.jsonl",
            "judge-inputs.jsonl",
            "judge/results.jsonl",
            "judge/attempts.jsonl",
            "judge/report.json",
        )
    ]
    files += [root / GOLD_360_V1]
    hashes = {str(p.relative_to(root)): _digest(p) for p in files}
    records, journal, entries, judgments, judge_journal = [saved_lines(p) for p in files[:5]]
    gold = {r["caseId"]: r for r in json.loads(files[-1].read_text(encoding="utf-8"))}
    inventory = audit_saved_workflows(records, journal)
    if inventory["workflowCount"] != 60 or len(entries) != 120:
        raise ValueError("Incomplete T129 inventory")
    sources = bookrag_sources(root)
    report = json.loads(files[5].read_text(encoding="utf-8"))
    lineage = audit_judge_records(entries, judgments, judge_journal, report, sources)
    actual = {(e["caseId"], e["method"], e["stage"]): e["input"] for e in entries}
    for r in records:
        for prepared in prepare_common_judge_inputs(r, gold[r["caseId"]]):
            if (
                prepared.model_dump(mode="json", by_alias=True)
                != actual[(r["caseId"], r["method"], prepared.stage.value)]
            ):
                raise ValueError("Saved judge input differs from shared preparation")
    payloads = [
        json.loads(r["messages"][1]["content"]) for r in judge_journal if r["event"] == "START"
    ]
    wire_fields = Counter(k for p in payloads for k in p)
    judge_audit = {
        "stages": len(entries),
        "lineage": lineage,
        "repreparedInputs": len(entries),
        "physicalCalls": report["physicalCalls"],
        "uniqueSemanticInputs": report["uniqueInputs"],
        "wireFieldCounts": dict(wire_fields),
        "qualification": report["qualification"],
        "requiredClaimsInSavedInputs": sum("requiredClaims" in e["input"] for e in entries),
        "referencesAndGoldMatch": True,
        "note": "LEGACY carries reference/gold, not explicit requiredClaims; no new field loss",
    }
    output.mkdir(parents=True)
    _write_new(output / "workflow-inventory.json", inventory)
    _write_new(output / "judge-input-audit.json", judge_audit)
    if any(_digest(root / p) != h for p, h in hashes.items()):
        raise ValueError("Saved input drift")
    result = {
        "status": "COMPLETE_OFFLINE_ACCOUNTING",
        "providerCalls": 0,
        "inputHashes": hashes,
        "workflowCount": len(records),
        "judgeStages": len(entries),
    }
    _write_new(output / "receipt.json", result)
    return result


def replay_grounding_contracts(root: Path, output: Path) -> dict[str, Any]:
    """Replay schema and source validators only; never infer semantic correctness."""
    from edu_law_rag.providers.diagnostics import OutputConstraintError
    from edu_law_rag.retrieval.contracts import Evidence
    from edu_law_rag.workflow.clarification_grounding import SourceBoundClarificationDecision
    from edu_law_rag.workflow.runtime import bookrag_sources
    from pydantic import ValidationError

    source = root / "tmp/t129/live-20261015"
    records = saved_lines(source / "cases.jsonl")
    journal = saved_lines(source / "attempts.jsonl")
    inventory = audit_saved_workflows(records, journal)
    starts = {r["call"]: r for r in journal if r["event"] == "START"}
    finishes = {r["call"]: r for r in journal if r["event"] == "FINISH"}
    sources = bookrag_sources(root)
    observations = []
    for r, row in zip(records, inventory["cases"], strict=True):
        raw_by_node = {e["nodeId"]: e for e in r["rawSelectedContext"]}
        for a in row["groundingAttempts"]:
            start, finish = starts[a["call"]], finishes[a["call"]]
            payload, _ = json.JSONDecoder().raw_decode(start["messages"][1]["content"])
            details: dict[str, Any] = {}
            try:
                decision = SourceBoundClarificationDecision.model_validate_json(
                    finish["responseText"]
                )
                evidence = tuple(
                    Evidence.model_validate(raw_by_node[e["nodeId"]] | {"text": e["text"]})
                    for e in payload["evidence"]
                )
                decision.validate_evidence(evidence, sources=sources)
                reason = "SCHEMA_AND_SOURCE_VALID_NOT_FULL_DOMAIN_OR_SEMANTIC_REPLAY"
            except ValidationError as error:
                reason = "SCHEMA_OR_MODEL_DOMAIN"
                details["validation"] = [
                    {"loc": list(e["loc"]), "type": e["type"], "message": e["msg"]}
                    for e in error.errors(include_input=False, include_url=False)
                ]
            except OutputConstraintError as error:
                reason = error.reason
                details["fieldPath"] = error.field_path
            observations.append(
                {
                    "caseId": r["caseId"],
                    "method": r["method"],
                    "responseType": row["responseType"],
                    "call": a["call"],
                    "reason": reason,
                    **details,
                }
            )
    result = {
        "providerCalls": 0,
        "attemptCount": len(observations),
        "reasonCounts": dict(Counter(o["reason"] for o in observations)),
        "observations": observations,
        "scope": "First schema/source failure only; not a full resolve or legal correctness replay",
    }
    _write_new(output, result)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(diagnose_saved_run(Path.cwd(), args.output), ensure_ascii=False))
