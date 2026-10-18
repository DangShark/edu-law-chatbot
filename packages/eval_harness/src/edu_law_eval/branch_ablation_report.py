"""Saved-only branch contribution diagnostics, with uncertainty and full denominators."""

import hashlib
import json
from collections import Counter
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from edu_law_eval.baseline_comparison import _digest, _write_new
from edu_law_eval.branch_ablation import VARIANTS
from edu_law_eval.branch_ablation_protocol import branch_layout, validate_branch_protocol
from edu_law_eval.branch_ablation_runner import (
    BATCH_DIRS,
    saved_lines,
    validate_branch_judge,
    validate_branch_run,
)
from edu_law_eval.development_quality_check import evidence_requirement_groups
from edu_law_eval.diagnostic_budget import append_receipt
from edu_law_eval.retrieval_comparison import GROUNDED_TYPES
from edu_law_eval.retrieval_scoring import FinalContextUnit, score_retrieval_case
from edu_law_eval.v6_report import summarize_conditions


def summarize_branch_results(
    cases: Sequence[Mapping[str, Any]], records: Sequence[Mapping[str, Any]],
    judgments: Sequence[Mapping[str, Any]],
) -> dict[str, Any]:
    case_ids = {case["caseId"] for case in cases}
    if len(case_ids) != len(cases) or any(
        row["caseId"] not in case_ids or row["method"] not in VARIANTS
        for row in (*records, *judgments)
    ):
        raise ValueError("Unknown or duplicate branch case/variant")
    report = summarize_conditions(cases, records, judgments, VARIANTS, "A_ADAPTIVE")
    by_pair = {(row["caseId"], row["method"]): row for row in records}
    scores = {(row["caseId"], row["method"]): row["result"] for row in judgments
              if row["stage"] == "POST_VERIFIER"}

    def strict(case_id: str, method: str) -> int | None:
        row = by_pair.get((case_id, method), {})
        no_answer = row.get("status") == "COMPLETE" and (
            row.get("postVerifier", {}).get("response", {}).get("type") != "ANSWER")
        value = scores.get((case_id, method), {}).get("strictSuccess", 0 if no_answer else None)
        return None if value is None else int(value)

    counts = dict.fromkeys(("bothCorrect", "hybridOnlyCorrect", "hierarchyOnlyCorrect",
                           "bothWrong", "unknown", "adaptiveMissedOpportunity",
                           "oracleStrictCount"), 0)
    diagnostic_rows = []
    for case in cases:
        if case["caseType"] not in GROUNDED_TYPES:
            continue
        case_id = case["caseId"]
        h, t, a = (strict(case_id, method) for method in VARIANTS[1:])
        if h is None or t is None:
            counts["unknown"] += 1
        else:
            bucket = ("bothCorrect" if h and t else "hybridOnlyCorrect" if h else
                      "hierarchyOnlyCorrect" if t else "bothWrong")
            counts[bucket] += 1
            counts["oracleStrictCount"] += int(bool(h or t))
            counts["adaptiveMissedOpportunity"] += int(bool(h or t) and a == 0)
        adaptive = by_pair.get((case_id, "A_ADAPTIVE"), {})
        response = adaptive.get("postVerifier", {}).get("response", {})
        trace = response.get("trace") or {}
        route = response.get("route")
        chosen = h if route == "HYBRID_RAG" else t if route == "HIERARCHICAL_RAG" else None
        diagnostic_rows.append({
            "caseId": case_id, "hybridStrict": h, "hierarchyStrict": t, "adaptiveStrict": a,
            "initialRoute": trace.get("initialRoute"), "finalRoute": route,
            "selectedWinningBranchButFailed": None if a is None or chosen is None else
            a == 0 and chosen == 1,
            "selectedLosingBranchWithAlternative": None if a is None or chosen is None
            or h is None or t is None else a == 0 and chosen == 0 and (h == 1 or t == 1),
        })
    report["contribution"] = counts
    report["caseDiagnostics"] = diagnostic_rows
    report["adaptiveDiagnosticUnknown"] = sum(row["adaptiveStrict"] is None
                                               for row in diagnostic_rows)
    report["behaviorQualification"] = "TYPE_AGREEMENT_ONLY_NOT_SEMANTIC_CORRECTNESS"
    report["routerQualification"] = (
        "POST_HOC_BRANCH_OUTCOMES_NOT_CAUSAL_ROUTER_LABELS; fresh analysis/generation may vary")
    report["oracleQualification"] = (
        "POST_HOC_DEVELOPMENT_CEILING_NOT_A_RUNTIME_POLICY; incomplete when unknown>0")
    report["behaviorTypeAgreement"] = {
        method: dict(Counter(
            "MATCH" if by_pair.get((case["caseId"], method), {}).get("postVerifier", {}).get(
                "response", {}).get("type") == (
                    "CLARIFICATION" if case["caseType"] == "CLARIFICATION" else "ABSTENTION")
            else "MISMATCH_OR_NOT_RUN"
            for case in cases if case["caseType"] not in GROUNDED_TYPES
        )) for method in VARIANTS
    }
    return report


def summarize_raw_branch_retrieval(
    cases: Sequence[Mapping[str, Any]], records: Sequence[Mapping[str, Any]],
) -> dict[str, Any]:
    """Rescore stored raw snapshots, never replace gated metrics or absent inputs."""
    by_id = {case["caseId"]: case for case in cases}
    raw = []
    for row in records:
        item = dict(row)
        item.pop("retrievalScore", None)
        case = by_id[row["caseId"]]
        if case["caseType"] in GROUNDED_TYPES and "rawMetricContext" in row:
            score = score_retrieval_case(
                evidence_requirement_groups(case),
                [FinalContextUnit.model_validate(unit) for unit in row["rawMetricContext"]],
                evaluate_precision=True,
            )
            item["retrievalScore"] = score.model_dump(mode="json", by_alias=True)
        raw.append(item)
    return summarize_conditions(cases, raw, [], VARIANTS, "A_ADAPTIVE")


def branch_review_packet(
    record: Mapping[str, Any], case: Mapping[str, Any], audit_id: str,
) -> dict[str, Any]:
    response = record.get("postVerifier", {}).get("response", {})
    return {"auditId": audit_id, "question": case["question"],
        "referenceAnswer": case.get("referenceAnswer"),
        "requiredClaims": case.get("requiredClaims", []), "goldEvidence": case.get("evidence", []),
        "sources": record.get("rawMetricContext"),
        "pre": record.get("preVerifier", {}).get("draft"),
        "post": {key: value for key, value in response.items()
                 if key not in {"route", "trace", "requestId"}},
        "reviewQualification": "USER_DELEGATED_AI_METHOD_NAME_BLIND_NOT_DOUBLE_BLIND"}


def write_branch_review_packets(root: Path, *, experiment: str) -> dict[str, Any]:
    """Freeze method-blind packets separately from bindings, without reading judge scores."""
    if experiment != "T132C":
        raise ValueError("Source review requires the approved current experiment")
    frozen = validate_branch_protocol(root, experiment=experiment)
    run = validate_branch_run(root, "DEVELOPMENT", experiment=experiment)
    if run["gate"] != "PASS_DIAGNOSTIC_ONLY":
        raise ValueError("Unsettled development cannot create complete review packets")
    layout = branch_layout(experiment)
    directory = root / layout.output_root / "source-audit-20261015"
    directory.mkdir(parents=True, exist_ok=False)
    sample = root / layout.protocol_dir / "bootstrap-common/sample/sample.json"
    cases = {case["caseId"]: case for case in json.loads(sample.read_text(encoding="utf-8"))}
    records = {(row["caseId"], row["method"]): row for row in
               saved_lines(root / layout.batch_dirs["DEVELOPMENT"] / "cases.jsonl")}
    freeze_sha = _digest(root / layout.protocol_dir / "freeze.json")
    selection = sorted(frozen["sourceReviewPairs"], key=lambda row: hashlib.sha256(
        f"{freeze_sha}:{row['caseId']}:{row['method']}".encode()).hexdigest())
    bindings = []
    for index, slot in enumerate(selection, 1):
        audit_id = f"blind-{index:03}"
        record = records[slot["caseId"], slot["method"]]
        packet = branch_review_packet(record, cases[slot["caseId"]], audit_id)
        append_receipt(directory / "packets.jsonl", packet)
        bindings.append(dict(slot) | {"auditId": audit_id, "packetSha256": hashlib.sha256(
            json.dumps(packet, ensure_ascii=False).encode()).hexdigest()})
    _write_new(directory / "bindings.json", {"freezeSha256": freeze_sha, "pairs": bindings})
    seal = {"freezeSha256": freeze_sha, "packetCount": len(bindings),
            "artifactHashes": {name: _digest(directory / name)
                               for name in ("packets.jsonl", "bindings.json")}}
    _write_new(directory / "packet-seal.json", seal)
    return seal


def write_branch_report(root: Path, *, experiment: str | None = None) -> dict[str, Any]:
    """No provider calls; an unrun development matrix remains explicitly unknown."""
    layout = branch_layout(experiment)
    options: dict[str, Any] = {"experiment": experiment} if experiment else {}
    dirs = BATCH_DIRS if experiment is None else layout.batch_dirs
    validate_branch_protocol(root, **options)
    sample = root / layout.protocol_dir / "bootstrap-common/sample/sample.json"
    cases = json.loads(sample.read_text(encoding="utf-8"))
    smoke = validate_branch_run(root, "SMOKE", **options)
    directory = root / dirs["DEVELOPMENT"]
    development = (validate_branch_run(root, "DEVELOPMENT", **options)
                   if directory.exists() else None)
    records = saved_lines(directory / "cases.jsonl") if development else []
    judge = (validate_branch_judge(root, **options)
             if (directory / "judge/settled.json").is_file() else None)
    judgments = saved_lines(directory / "judge/results.jsonl") if judge else []
    summary = summarize_branch_results(cases, records, judgments)
    summary.update({
        "measurementStatus": "COMPLETE_DIAGNOSTIC" if development and development["gate"] ==
        "PASS_DIAGNOSTIC_ONLY" and judge and judge["status"] == "COMPLETE"
        and all(row["strictPost"] is not None
                                      for row in summary["methods"].values()) else "INCOMPLETE",
        "smoke": smoke, "development": development or {"status": "NOT_RUN"},
        "judge": judge or {"status": "NOT_RUN_OR_UNSETTLED"},
        "freezeSha256": _digest(root / layout.protocol_dir / "freeze.json"),
        "qualityPromotion": False, "superiorityEstablished": False,
    })
    if experiment == "T132C":
        raw = summarize_raw_branch_retrieval(cases, records)
        summary["rawRetrieval"] = {"methods": raw["methods"], "paired": raw["paired"]["Recall@5"]}
        summary["primaryPaired"] = {"rawRecallAt5": raw["paired"]["Recall@5"],
                                    "strictPost": summary["paired"]["Strict"]}
        summary["primaryMetricDefinition"] = "RAW_SELECTED_RETRIEVAL_RECALL_AT_5_AND_STRICT_POST"
        summary["existingRetrievalSummaryDefinition"] = "AFTER_GATE_SECONDARY_NOT_PURE_RETRIEVER"
        if any(row["recallAt5"] is None for row in raw["methods"].values()):
            summary["measurementStatus"] = "INCOMPLETE"
    destination = root / layout.summary_path
    _write_new(destination, summary)
    return summary
