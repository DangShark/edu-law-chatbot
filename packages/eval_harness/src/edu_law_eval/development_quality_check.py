"""Reproducible live quality check over stratified unreviewed gold candidates."""

from __future__ import annotations

import asyncio
import hashlib
import json
import os
import random
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from datetime import UTC, datetime
from pathlib import Path
from statistics import mean, median
from time import perf_counter
from typing import Any
from uuid import uuid4

from dotenv import load_dotenv
from edu_law_rag.providers.chat import DeepSeekOpenAIChatClient
from edu_law_rag.retrieval.contracts import Evidence
from edu_law_rag.workflow.contracts import (
    AnswerResponse,
    QuestionContext,
    Route,
    WorkflowResponseAdapter,
)
from edu_law_rag.workflow.evidence_selection import ReasoningMode
from edu_law_rag.workflow.runtime import build_workflow_runtime, hierarchical_rag_sources

from edu_law_eval.answer_judge import (
    AnswerJudge,
    AnswerStage,
    JudgeCitation,
    JudgeEvidence,
    JudgeInput,
    JudgeResult,
    summarize_answer_scores,
)
from edu_law_eval.contracts import Behavior
from edu_law_eval.judge_provider import judge_config_manifest, make_deepseek_judge_settings
from edu_law_eval.retrieval_scoring import (
    CoveredExcerpt,
    EvidenceOption,
    EvidenceRequirementGroup,
    FinalContextUnit,
    RetrievalCaseScore,
    score_retrieval_case,
    summarize_retrieval,
)

DEFAULT_SAMPLE_SEED = 20_260_925
JUDGE_CONTEXT_POLICY = "FINAL_TOP5_PLUS_ALL_CITED_EVIDENCE"
DEFAULT_ALLOCATION: dict[str, int] = {
    "DIRECT": 12,
    "SYNTHESIS_COMPARISON": 12,
    "SCENARIO_CALCULATION": 12,
    "CLARIFICATION": 2,
    "INSUFFICIENT_EVIDENCE": 2,
}
_GROUNDED_TYPES = frozenset({"DIRECT", "SYNTHESIS_COMPARISON", "SCENARIO_CALCULATION"})
_EXPECTED_RESPONSE_TYPE = {
    Behavior.GROUNDED_ANSWER: "ANSWER",
    Behavior.CLARIFICATION: "CLARIFICATION",
    Behavior.ABSTENTION: "ABSTENTION",
    Behavior.GENERAL_ANSWER: "GENERAL_ANSWER",
}


def _sha256_bytes(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def _sha256_file(path: Path) -> str:
    return _sha256_bytes(path.read_bytes())


def _json_bytes(value: object) -> bytes:
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def _load_json_object(path: Path) -> dict[str, Any]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError(f"expected a JSON object: {path.name}")
    return payload


def load_candidate_cases(path: Path) -> list[dict[str, Any]]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, list) or not all(isinstance(item, dict) for item in payload):
        raise ValueError("candidate dataset must be a JSON array of objects")
    if len({str(item.get("caseId")) for item in payload}) != len(payload):
        raise ValueError("candidate dataset contains duplicate case IDs")
    return payload


def _sample_coverage(cases: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    return {
        "caseTypes": dict(Counter(str(case["caseType"]) for case in cases)),
        "questionStyles": dict(Counter(str(case["coverage"]["questionStyle"]) for case in cases)),
        "sourceForms": dict(
            Counter(str(form) for case in cases for form in case["coverage"].get("sourceForms", ()))
        ),
        "sourceScopes": dict(Counter(str(case["coverage"]["sourceScope"]) for case in cases)),
        "regulationYears": dict(
            Counter(
                str(year)
                for case in cases
                for year in case["applicability"].get("requestedRegulationYears", ())
            )
        ),
        "uniqueQuestionFamilyCount": len({str(case["questionFamilyId"]) for case in cases}),
    }


def _meets_sample_constraints(
    cases: Sequence[Mapping[str, Any]], allocation: Mapping[str, int] = DEFAULT_ALLOCATION
) -> bool:
    coverage = _sample_coverage(cases)
    return (
        len(cases) == sum(allocation.values())
        and coverage["uniqueQuestionFamilyCount"] == len(cases)
        and set(coverage["questionStyles"]) >= {"NATURAL", "FORMAL", "ABBREVIATED"}
        and set(coverage["sourceForms"]) >= {"PROSE", "TABLE", "FORMULA", "EXCEPTION"}
        and set(coverage["regulationYears"]) >= {"2010", "2014", "2022"}
        and coverage["sourceScopes"].get("MULTI_DOCUMENT", 0) >= 8
    )


def select_stratified_sample(
    cases: Sequence[dict[str, Any]], *, seed: int = DEFAULT_SAMPLE_SEED,
    allocation: Mapping[str, int] = DEFAULT_ALLOCATION,
) -> tuple[list[dict[str, Any]], int]:
    if not allocation or any(type(n) is not int or n < 1 for n in allocation.values()):
        raise ValueError("sample allocation must contain positive integer counts")
    grouped = {
        case_type: [case for case in cases if case.get("caseType") == case_type]
        for case_type in allocation
    }
    for case_type, required_count in allocation.items():
        if len(grouped[case_type]) < required_count:
            raise ValueError(f"not enough {case_type} cases for the requested sample")
    if any(case.get("candidateStatus") != "CANDIDATE_UNREVIEWED" for case in cases):
        raise ValueError("development sampler expects unreviewed candidates only")

    rng = random.Random(seed)
    for attempt in range(1, 10_001):
        selected = [
            case
            for case_type, count in allocation.items()
            for case in rng.sample(grouped[case_type], count)
        ]
        if _meets_sample_constraints(selected, allocation):
            return sorted(selected, key=lambda item: str(item["caseId"])), attempt
    raise ValueError("could not produce a stratified sample satisfying coverage constraints")


def _expected_behavior(case: Mapping[str, Any]) -> Behavior:
    case_type = str(case["caseType"])
    if case_type in _GROUNDED_TYPES:
        return Behavior.GROUNDED_ANSWER
    if case_type == "CLARIFICATION":
        return Behavior.CLARIFICATION
    if case_type == "INSUFFICIENT_EVIDENCE":
        return Behavior.ABSTENTION
    if case_type == "OUT_OF_SCOPE":
        # Benchmark v2 (ADR-0114): the GENERAL_LLM branch declines gently.
        return Behavior.GENERAL_ANSWER
    raise ValueError(f"unsupported candidate case type: {case_type}")


def _evidence_by_id(case: Mapping[str, Any]) -> dict[str, Mapping[str, Any]]:
    evidence = case.get("evidence", ())
    return {str(item["evidenceId"]): item for item in evidence}


def evidence_requirement_groups(
    case: Mapping[str, Any],
) -> tuple[EvidenceRequirementGroup, ...]:
    evidence = _evidence_by_id(case)
    groups: list[EvidenceRequirementGroup] = []
    for claim in case.get("requiredClaims", ()):
        options: list[EvidenceOption] = []
        for option in claim.get("supportOptions", ()):
            node_ids = tuple(
                dict.fromkeys(
                    str(evidence[evidence_id]["nodeId"])
                    for evidence_id in option.get("allOfEvidenceIds", ())
                )
            )
            if node_ids:
                options.append(EvidenceOption(all_of=node_ids))
        if not options:
            raise ValueError(f"claim {claim.get('claimId')} has no usable support option")
        groups.append(EvidenceRequirementGroup(any_of=tuple(options)))
    return tuple(groups)


def _final_context(
    case: Mapping[str, Any], evidence: Sequence[Evidence]
) -> tuple[FinalContextUnit, ...]:
    gold = tuple(case.get("evidence", ()))
    return tuple(
        FinalContextUnit(
            node_id=item.node_id,
            text=item.text,
            covered_excerpts=tuple(
                CoveredExcerpt(node_id=str(entry["nodeId"]), excerpt=str(entry["quote"]))
                for entry in gold
                if str(entry["nodeId"]) in item.covered_node_ids
            ),
            covered_node_ids=item.covered_node_ids,
        )
        for item in evidence
    )


def _judge_evidence(evidence: Sequence[Evidence], response: object) -> tuple[JudgeEvidence, ...]:
    positions = set(range(min(5, len(evidence))))
    if isinstance(response, AnswerResponse):
        for citation in response.citations:
            if citation.evidence_id.startswith("E") and citation.evidence_id[1:].isdigit():
                position = int(citation.evidence_id[1:]) - 1
                if 0 <= position < len(evidence):
                    positions.add(position)
    return tuple(
        JudgeEvidence(
            evidence_id=f"E{position + 1}",
            node_id=item.node_id,
            document_id=item.document_id,
            text=item.text,
            covered_node_ids=item.covered_node_ids,
        )
        for position in sorted(positions)
        for item in (evidence[position],)
    )


def _gold_judge_evidence(case: Mapping[str, Any]) -> tuple[JudgeEvidence, ...]:
    return tuple(
        JudgeEvidence(
            evidence_id=str(item["evidenceId"]),
            node_id=str(item["nodeId"]),
            document_id=str(item["documentId"]),
            text=str(item["quote"]),
        )
        for item in case.get("evidence", ())
    )


def _judge_citations(response: object) -> tuple[JudgeCitation, ...]:
    if not isinstance(response, AnswerResponse):
        return ()
    return tuple(
        JudgeCitation(
            evidence_id=item.evidence_id,
            node_id=item.node_id,
            document_id=item.document_id,
            canonical_page=item.canonical_page,
        )
        for item in response.citations
    )


def _case_context(case: Mapping[str, Any]) -> dict[str, str]:
    facts = case.get("userContext", {}).get("providedFacts", ())
    return {"providedFacts": "\n".join(str(fact) for fact in facts)} if facts else {}


def make_candidate_judge_input(
    *, case: Mapping[str, Any], response: object, evidence: Sequence[Evidence]
) -> JudgeInput:
    """Build the same judge boundary for live and immutable saved answers."""
    return JudgeInput(
        case_id=str(case["caseId"]),
        stage=AnswerStage.POST_VERIFIER,
        expected_behavior=_expected_behavior(case),
        question=str(case["question"]),
        context=_case_context(case),
        reference_answer=(
            str(case["referenceAnswer"]) if case.get("referenceAnswer") is not None else None
        ),
        gold_evidence=_gold_judge_evidence(case),
        retrieved_evidence=_judge_evidence(evidence, response),
        answer=response.answer if isinstance(response, AnswerResponse) else None,
        citations=_judge_citations(response),
    )


async def run_candidate_answer_case(
    *,
    runtime: Any,
    judge: AnswerJudge,
    case: Mapping[str, Any],
    retrieval_route: Route | None = None,
    reasoning_mode: ReasoningMode | None = None,
    evidence_presentation: Callable[[tuple[Evidence, ...]], tuple[Evidence, ...]] | None = None,
) -> dict[str, Any]:
    """``evidence_presentation`` is the engine's evaluation-only boundary (context oracle)."""
    from edu_law_eval.retrieval_comparison import visible_context

    case_id = str(case["caseId"])
    started = perf_counter()
    run = await runtime.workflow.run(
        str(case["question"]),
        QuestionContext(),
        request_id=f"dev-{case_id}-{uuid4().hex[:8]}",
        **({"retrieval_route": retrieval_route} if retrieval_route is not None else {}),
        **({"reasoning_mode": reasoning_mode} if reasoning_mode is not None else {}),
        **({"evidence_presentation": evidence_presentation}
           if evidence_presentation is not None else {}),
    )
    latency_ms = (perf_counter() - started) * 1000
    response = run.response
    expected_behavior = _expected_behavior(case)
    expected_response_type = _EXPECTED_RESPONSE_TYPE[expected_behavior]
    # Older saved/fake runs predate diagnostics. New runs retain the actual
    # selected input even when generation or repair fails before a verifier audit.
    snapshots = getattr(run, "context_snapshots", ())
    final_evidence = (
        snapshots[-1].evidence if snapshots
        else run.audit.final_evidence if run.audit is not None else ()
    )

    groups = (
        evidence_requirement_groups(case) if expected_behavior is Behavior.GROUNDED_ANSWER else ()
    )
    retrieval_score = score_retrieval_case(
        groups,
        visible_context(tuple(final_evidence), runtime.sources),
        evaluate_precision=True,
    )
    judge_input = make_candidate_judge_input(case=case, response=response, evidence=final_evidence)
    judge_evidence = judge_input.retrieved_evidence
    judge_result = await asyncio.to_thread(
        judge.evaluate,
        judge_input,
    )
    return {
        "caseId": case_id,
        "caseType": case["caseType"],
        "candidateStatus": case["candidateStatus"],
        "question": case["question"],
        "expectedBehavior": expected_behavior.value,
        "expectedResponseType": expected_response_type,
        "actualResponseType": response.type,
        "behaviorMatched": response.type == expected_response_type,
        "latencyMs": round(latency_ms, 3),
        "workflowResponse": response.model_dump(mode="json", by_alias=True),
        "diagnosticsSchemaVersion": "workflow-diagnostics-v1",
        "contextSnapshots": [item.model_dump(mode="json", by_alias=True) for item in snapshots],
        "candidateEvidenceIds": (
            list(snapshots[-1].candidate_evidence_ids) if snapshots
            else list(run.audit.candidate_evidence_ids) if run.audit is not None else []
        ),
        "finalContext": [item.model_dump(mode="json", by_alias=True) for item in final_evidence],
        "judgeContextPolicy": JUDGE_CONTEXT_POLICY,
        "judgeContextEvidenceIds": [item.evidence_id for item in judge_evidence],
        "retrievalScore": retrieval_score.model_dump(mode="json", by_alias=True),
        "judgeScore": judge_result.model_dump(mode="json", by_alias=True),
        "verificationAudit": {
            "initialDraft": run.audit.initial_draft.model_dump(mode="json", by_alias=True),
            "firstResult": run.audit.first_result.model_dump(mode="json", by_alias=True),
            "repairedDraft": run.audit.repaired_draft.model_dump(mode="json", by_alias=True)
            if run.audit.repaired_draft
            else None,
            "finalResult": run.audit.final_result.model_dump(mode="json", by_alias=True)
            if run.audit.final_result
            else None,
        }
        if run.audit is not None
        else None,
    }


def _percentile_95(values: Sequence[float]) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    index = max(0, (95 * len(ordered) + 99) // 100 - 1)
    return ordered[min(index, len(ordered) - 1)]


def summarize_candidate_answers(
    results: Sequence[Mapping[str, Any]],
    *,
    expected: int = 40,
) -> dict[str, Any]:
    retrieval_scores = tuple(
        RetrievalCaseScore.model_validate(item["retrievalScore"]) for item in results
    )
    judge_scores = tuple(JudgeResult.model_validate(item["judgeScore"]) for item in results)
    retrieval = summarize_retrieval(retrieval_scores)
    answers = summarize_answer_scores(judge_scores, stage=AnswerStage.POST_VERIFIER)
    latencies = [float(item["latencyMs"]) for item in results]
    response_types = Counter(str(item["actualResponseType"]) for item in results)
    judge_statuses = Counter(score.status.value for score in judge_scores)
    route_counts: Counter[str] = Counter()
    token_totals: Counter[str] = Counter()
    for item in results:
        trace = item["workflowResponse"].get("trace", {})
        route = trace.get("routeDecision")
        if route:
            route_counts[str(route["route"])] += 1
        for key in (
            "providerCallCount",
            "providerPromptTokens",
            "providerCompletionTokens",
            "providerReasoningTokens",
            "providerTotalTokens",
        ):
            value = trace.get(key)
            if isinstance(value, int):
                token_totals[key] += value
    by_case_type: dict[str, object] = {}
    for case_type in DEFAULT_ALLOCATION:
        typed = tuple(item for item in results if item["caseType"] == case_type)
        typed_retrieval = tuple(
            RetrievalCaseScore.model_validate(item["retrievalScore"]) for item in typed
        )
        typed_judges = tuple(JudgeResult.model_validate(item["judgeScore"]) for item in typed)
        by_case_type[case_type] = {
            "caseCount": len(typed),
            "behaviorMatchedCount": sum(bool(item["behaviorMatched"]) for item in typed),
            "behaviorAccuracy": (
                sum(bool(item["behaviorMatched"]) for item in typed) / len(typed) if typed else None
            ),
            "retrieval": summarize_retrieval(typed_retrieval).model_dump(
                mode="json", by_alias=True
            ),
            "postVerifierAnswer": summarize_answer_scores(
                typed_judges, stage=AnswerStage.POST_VERIFIER
            ).model_dump(mode="json", by_alias=True),
        }

    diagnostics = {
        "behaviorMismatchCaseIds": [
            item["caseId"] for item in results if not item["behaviorMatched"]
        ],
        "workflowErrorCaseIds": [
            item["caseId"] for item in results if item["actualResponseType"] == "ERROR"
        ],
        "retrievalZeroCaseIds": [
            item["caseId"] for item in results if item["retrievalScore"]["recallAt5"] == 0
        ],
        "retrievalPartialCaseIds": [
            item["caseId"]
            for item in results
            if item["retrievalScore"]["recallAt5"] is not None
            and 0 < item["retrievalScore"]["recallAt5"] < 1
        ],
        "finalContextIncompleteCaseIds": [
            item["caseId"]
            for item in results
            if item["retrievalScore"]["finalContextRecall"] is not None
            and item["retrievalScore"]["finalContextRecall"] < 1
        ],
        "noAnswerCaseIds": [
            item["caseId"] for item in results if item["judgeScore"]["status"] == "NO_ANSWER"
        ],
        "strictAnswerFailureCaseIds": [
            item["caseId"]
            for item in results
            if all(
                item["judgeScore"][key] is not None
                for key in ("citationScore", "reasoningScore", "conclusionScore")
            )
            and (
                item["judgeScore"]["citationScore"]
                * item["judgeScore"]["reasoningScore"]
                * item["judgeScore"]["conclusionScore"]
                == 0
            )
        ],
        "judgeFailureCaseIds": [
            item["caseId"]
            for item in results
            if item["judgeScore"]["status"] == "EVALUATION_FAILED"
        ],
    }

    return {
        "expectedCaseCount": expected,
        "completedCaseCount": len(results),
        "behaviorDiagnostic": {
            "matchedCount": sum(bool(item["behaviorMatched"]) for item in results),
            "accuracy": (
                sum(bool(item["behaviorMatched"]) for item in results) / len(results)
                if results
                else None
            ),
            "actualResponseTypes": dict(response_types),
        },
        "retrieval": retrieval.model_dump(mode="json", by_alias=True),
        "postVerifierAnswer": answers.model_dump(mode="json", by_alias=True),
        "judgeStatuses": dict(judge_statuses),
        "routes": dict(route_counts),
        "latencyMs": {
            "mean": mean(latencies) if latencies else None,
            "median": median(latencies) if latencies else None,
            "p95": _percentile_95(latencies),
        },
        "providerUsage": dict(token_totals),
        "byCaseType": by_case_type,
        "diagnostics": diagnostics,
    }


def _write_summary(path: Path, report: Mapping[str, Any]) -> None:
    aggregate = report["aggregate"]
    retrieval = aggregate["retrieval"]
    answers = aggregate["postVerifierAnswer"]
    behavior = aggregate["behaviorDiagnostic"]
    lines = [
        "# Development quality check — 40 stratified candidates",
        "",
        "> This run uses `CANDIDATE_UNREVIEWED` records for a current-quality diagnostic. ",
        "> It is not a locked or final thesis benchmark.",
        "",
        f"- Seed: `{report['sample']['seed']}`",
        f"- Completed: `{aggregate['completedCaseCount']}/{aggregate['expectedCaseCount']}`",
        (
            "- Behavior match (diagnostic): "
            f"`{behavior['matchedCount']}/{aggregate['completedCaseCount']}`"
        ),
        f"- Recall@5: `{retrieval['recallAt5']}`",
        (
            f"- Final-context Recall: `{retrieval['finalContextRecall']}` "
            f"({retrieval['finalContextStatus']})"
        ),
        f"- MRR@5: `{retrieval['mrrAt5']}`",
        (
            f"- Context Precision@5: `{retrieval['contextPrecisionAt5']}` "
            f"({retrieval['precisionStatus']})"
        ),
        f"- Citation Accuracy: `{answers['citationAccuracy']}`",
        f"- Reasoning Accuracy: `{answers['reasoningAccuracy']}`",
        f"- Conclusion Accuracy: `{answers['conclusionAccuracy']}`",
        f"- Strict 3/3 Pass: `{answers['strictAnswerSuccess']}`",
        f"- Answer summary status: `{answers['status']}`",
        "",
        "## Breakdown by case type",
        "",
        (
            "| Case type | N | Behavior | Recall@5 | Final context | Citation | "
            "Reasoning | Conclusion | Strict 3/3 |"
        ),
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for case_type, values in aggregate["byCaseType"].items():
        typed_retrieval = values["retrieval"]
        typed_answers = values["postVerifierAnswer"]
        lines.append(
            f"| {case_type} | {values['caseCount']} | "
            f"{values['behaviorMatchedCount']}/{values['caseCount']} | "
            f"{typed_retrieval['recallAt5']} | {typed_retrieval['finalContextRecall']} | "
            f"{typed_answers['citationAccuracy']} | "
            f"{typed_answers['reasoningAccuracy']} | {typed_answers['conclusionAccuracy']} | "
            f"{typed_answers['strictAnswerSuccess']} |"
        )
    diagnostics = aggregate["diagnostics"]
    lines.extend(
        [
            "",
            "## Diagnostic case IDs",
            "",
            f"- Behavior mismatch: `{', '.join(diagnostics['behaviorMismatchCaseIds'])}`",
            f"- Workflow errors: `{', '.join(diagnostics['workflowErrorCaseIds'])}`",
            f"- Recall@5 = 0: `{', '.join(diagnostics['retrievalZeroCaseIds'])}`",
            f"- 0 < Recall@5 < 1: `{', '.join(diagnostics['retrievalPartialCaseIds'])}`",
            "- Final-context Recall < 1: "
            f"`{', '.join(diagnostics['finalContextIncompleteCaseIds'])}`",
            f"- No grounded answer: `{', '.join(diagnostics['noAnswerCaseIds'])}`",
            f"- Strict answer failures: `{', '.join(diagnostics['strictAnswerFailureCaseIds'])}`",
            f"- Judge failures: `{', '.join(diagnostics['judgeFailureCaseIds'])}`",
            "",
        ]
    )
    lines.extend(
        [
            "See `report.json` for aggregates and `case-results.jsonl` for every question,",
            "answer, citation, exact final context, retrieval score, judge score, and latency.",
        ]
    )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


async def run_development_quality_check(
    *,
    repository_root: Path,
    candidate_path: Path,
    output_dir: Path,
    env_path: Path,
    seed: int = DEFAULT_SAMPLE_SEED,
) -> dict[str, Any]:
    root = repository_root.resolve()
    output = output_dir.resolve()
    temp_root = (root / "tmp").resolve()
    if not output.is_relative_to(temp_root):
        raise ValueError("development quality-check output must stay under repository tmp/")
    source = candidate_path.resolve()
    environment_file = env_path.resolve()
    if not source.is_relative_to(root) or not source.is_file():
        raise ValueError("candidate dataset must be an existing repository file")
    if not environment_file.is_relative_to(root) or not environment_file.is_file():
        raise ValueError("env file must be an existing repository file")

    output.mkdir(parents=True, exist_ok=True)
    cases = load_candidate_cases(source)
    sample, selection_attempt = select_stratified_sample(cases, seed=seed)
    sample_path = output / "sample.json"
    sample_content = _json_bytes(sample)
    sample_path.write_bytes(sample_content)
    sample_manifest = {
        "schemaVersion": "development-quality-check-sample-v1",
        "status": "CANDIDATE_UNREVIEWED_DEVELOPMENT_ONLY",
        "seed": seed,
        "selectionAttempt": selection_attempt,
        "allocation": DEFAULT_ALLOCATION,
        "sourcePath": str(source.relative_to(root)).replace("\\", "/"),
        "sourceSha256": _sha256_file(source),
        "sampleSha256": _sha256_bytes(sample_content),
        "coverage": _sample_coverage(sample),
        "caseIds": [case["caseId"] for case in sample],
    }
    (output / "sample-manifest.json").write_bytes(_json_bytes(sample_manifest))

    results_path = output / "case-results.jsonl"
    completed: dict[str, dict[str, Any]] = {}
    if results_path.is_file():
        for line in results_path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                item = json.loads(line)
                completed[str(item["caseId"])] = item
    unknown = set(completed) - {str(case["caseId"]) for case in sample}
    if unknown:
        raise ValueError("existing checkpoint contains case IDs outside the current sample")

    load_dotenv(dotenv_path=environment_file, override=False)
    judge_settings = make_deepseek_judge_settings(os.environ)
    judge_manifest = judge_config_manifest(judge_settings)
    runtime = build_workflow_runtime(root, os.environ)
    judge_provider = DeepSeekOpenAIChatClient(judge_settings)
    judge = AnswerJudge(judge_provider, runtime.sources)
    try:
        for index, case in enumerate(sample, 1):
            case_id = str(case["caseId"])
            if case_id in completed:
                print(f"[{index}/40] resume {case_id}")
                continue
            print(f"[{index}/40] run {case_id} ({case['caseType']})", flush=True)
            result = await run_candidate_answer_case(runtime=runtime, judge=judge, case=case)
            with results_path.open("a", encoding="utf-8", newline="\n") as stream:
                stream.write(json.dumps(result, ensure_ascii=False) + "\n")
            completed[case_id] = result
            score = result["judgeScore"]
            print(
                f"[{index}/40] done {case_id}: response={result['actualResponseType']} "
                f"recall={result['retrievalScore']['recallAt5']} "
                f"judge={score['status']}",
                flush=True,
            )
    finally:
        judge_provider.close()
        runtime.close()

    ordered_results = [completed[str(case["caseId"])] for case in sample]
    report: dict[str, Any] = {
        "schemaVersion": "development-quality-check-report-v1",
        "createdAt": datetime.now(UTC).isoformat(),
        "status": "DEVELOPMENT_ONLY_CANDIDATES_UNREVIEWED",
        "sample": sample_manifest,
        "judge": judge_manifest.model_dump(mode="json", by_alias=True),
        "aggregate": summarize_candidate_answers(ordered_results),
        "caseResultPath": "case-results.jsonl",
    }
    (output / "report.json").write_bytes(_json_bytes(report))
    _write_summary(output / "summary.md", report)
    return report


async def retry_failed_development_judges(
    *,
    repository_root: Path,
    output_dir: Path,
    env_path: Path,
) -> dict[str, Any]:
    root = repository_root.resolve()
    output = output_dir.resolve()
    if not output.is_relative_to((root / "tmp").resolve()):
        raise ValueError("development quality-check output must stay under repository tmp/")
    environment_file = env_path.resolve()
    if not environment_file.is_relative_to(root) or not environment_file.is_file():
        raise ValueError("env file must be an existing repository file")

    sample = load_candidate_cases(output / "sample.json")
    sample_by_id = {str(case["caseId"]): case for case in sample}
    results_path = output / "case-results.jsonl"
    results = [
        json.loads(line)
        for line in results_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    failed = [item for item in results if item["judgeScore"]["status"] == "EVALUATION_FAILED"]
    if not failed:
        return _load_json_object(output / "report.json")

    load_dotenv(dotenv_path=environment_file, override=False)
    judge_settings = make_deepseek_judge_settings(os.environ)
    sources = hierarchical_rag_sources(root)
    provider = DeepSeekOpenAIChatClient(judge_settings)
    judge = AnswerJudge(provider, sources, max_attempts=3)
    retries: list[dict[str, str]] = []
    try:
        for index, result in enumerate(failed, 1):
            case_id = str(result["caseId"])
            case = sample_by_id[case_id]
            response = WorkflowResponseAdapter.validate_python(result["workflowResponse"])
            final_evidence = tuple(Evidence.model_validate(item) for item in result["finalContext"])
            print(f"[{index}/{len(failed)}] retry judge {case_id}", flush=True)
            retried = await asyncio.to_thread(
                judge.evaluate,
                JudgeInput(
                    case_id=case_id,
                    stage=AnswerStage.POST_VERIFIER,
                    expected_behavior=_expected_behavior(case),
                    question=str(case["question"]),
                    context=_case_context(case),
                    reference_answer=str(case["referenceAnswer"]),
                    gold_evidence=_gold_judge_evidence(case),
                    retrieved_evidence=_judge_evidence(final_evidence, response),
                    answer=response.answer if isinstance(response, AnswerResponse) else None,
                    citations=_judge_citations(response),
                ),
            )
            previous_status = str(result["judgeScore"]["status"])
            result["judgeScore"] = retried.model_dump(mode="json", by_alias=True)
            retries.append(
                {
                    "caseId": case_id,
                    "previousStatus": previous_status,
                    "newStatus": retried.status.value,
                }
            )
            print(f"[{index}/{len(failed)}] judge {case_id}: {retried.status.value}", flush=True)
    finally:
        provider.close()

    temporary = output / "case-results.retry.tmp"
    with temporary.open("w", encoding="utf-8", newline="\n") as stream:
        for result in results:
            stream.write(json.dumps(result, ensure_ascii=False) + "\n")
    temporary.replace(results_path)

    report_path = output / "report.json"
    report = _load_json_object(report_path)
    report["updatedAt"] = datetime.now(UTC).isoformat()
    report["judge"] = judge_config_manifest(judge_settings).model_dump(mode="json", by_alias=True)
    report["judgeRetry"] = {
        "maxAttemptsPerCase": 3,
        "retried": retries,
        "remainingFailureCount": sum(
            item["judgeScore"]["status"] == "EVALUATION_FAILED" for item in results
        ),
    }
    report["aggregate"] = summarize_candidate_answers(results)
    report_path.write_bytes(_json_bytes(report))
    _write_summary(output / "summary.md", report)
    return report


async def rejudge_development_answers(
    *,
    repository_root: Path,
    output_dir: Path,
    env_path: Path,
) -> dict[str, Any]:
    root = repository_root.resolve()
    output = output_dir.resolve()
    if not output.is_relative_to((root / "tmp").resolve()):
        raise ValueError("development quality-check output must stay under repository tmp/")
    environment_file = env_path.resolve()
    if not environment_file.is_relative_to(root) or not environment_file.is_file():
        raise ValueError("env file must be an existing repository file")

    sample = load_candidate_cases(output / "sample.json")
    sample_by_id = {str(case["caseId"]): case for case in sample}
    results_path = output / "case-results.jsonl"
    results = [
        json.loads(line)
        for line in results_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    eligible = [
        item
        for item in results
        if item["expectedBehavior"] == Behavior.GROUNDED_ANSWER.value
        and item["actualResponseType"] == "ANSWER"
    ]

    load_dotenv(dotenv_path=environment_file, override=False)
    judge_settings = make_deepseek_judge_settings(os.environ)
    sources = hierarchical_rag_sources(root)
    provider = DeepSeekOpenAIChatClient(judge_settings)
    judge = AnswerJudge(provider, sources, max_attempts=3)
    regraded: list[dict[str, object]] = []
    try:
        for index, result in enumerate(eligible, 1):
            case_id = str(result["caseId"])
            case = sample_by_id[case_id]
            response = WorkflowResponseAdapter.validate_python(result["workflowResponse"])
            if not isinstance(response, AnswerResponse):
                raise ValueError("eligible rejudge result must contain an answer response")
            final_evidence = tuple(Evidence.model_validate(item) for item in result["finalContext"])
            bounded = _judge_evidence(final_evidence, response)
            print(f"[{index}/{len(eligible)}] rejudge {case_id}", flush=True)
            score = await asyncio.to_thread(
                judge.evaluate,
                JudgeInput(
                    case_id=case_id,
                    stage=AnswerStage.POST_VERIFIER,
                    expected_behavior=Behavior.GROUNDED_ANSWER,
                    question=str(case["question"]),
                    context=_case_context(case),
                    reference_answer=str(case["referenceAnswer"]),
                    gold_evidence=_gold_judge_evidence(case),
                    retrieved_evidence=bounded,
                    answer=response.answer,
                    citations=_judge_citations(response),
                ),
            )
            result["judgeScore"] = score.model_dump(mode="json", by_alias=True)
            result["judgeContextPolicy"] = JUDGE_CONTEXT_POLICY
            result["judgeContextEvidenceIds"] = [item.evidence_id for item in bounded]
            regraded.append(
                {
                    "caseId": case_id,
                    "status": score.status.value,
                    "contextUnitCount": len(bounded),
                }
            )
            print(
                f"[{index}/{len(eligible)}] rejudge {case_id}: {score.status.value}",
                flush=True,
            )
    finally:
        provider.close()

    temporary = output / "case-results.rejudge.tmp"
    with temporary.open("w", encoding="utf-8", newline="\n") as stream:
        for result in results:
            stream.write(json.dumps(result, ensure_ascii=False) + "\n")
    temporary.replace(results_path)

    report_path = output / "report.json"
    report = _load_json_object(report_path)
    report["updatedAt"] = datetime.now(UTC).isoformat()
    report["judge"] = judge_config_manifest(judge_settings).model_dump(mode="json", by_alias=True)
    report["judgeContextPolicy"] = {
        "name": JUDGE_CONTEXT_POLICY,
        "description": "Final top-5 context plus every evidence unit cited by the answer.",
        "reason": "Preserve retrieval top-k and citation validation within judge input limit.",
    }
    report["judgeRegrade"] = {
        "maxAttemptsPerCase": 3,
        "regraded": regraded,
        "remainingFailureCount": sum(
            item["judgeScore"]["status"] == "EVALUATION_FAILED" for item in results
        ),
    }
    report["aggregate"] = summarize_candidate_answers(results)
    report_path.write_bytes(_json_bytes(report))
    _write_summary(output / "summary.md", report)
    return report


__all__ = [
    "DEFAULT_ALLOCATION",
    "DEFAULT_SAMPLE_SEED",
    "JUDGE_CONTEXT_POLICY",
    "evidence_requirement_groups",
    "load_candidate_cases",
    "make_candidate_judge_input",
    "rejudge_development_answers",
    "retry_failed_development_judges",
    "run_development_quality_check",
    "run_candidate_answer_case",
    "select_stratified_sample",
    "summarize_candidate_answers",
]
