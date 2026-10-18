"""Checkpointed full-answer comparison with common guards and independent judging."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from edu_law_rag.providers.chat import DeepSeekOpenAIChatClient
from edu_law_rag.workflow.contracts import Route
from edu_law_rag.workflow.runtime import build_workflow_runtime

from edu_law_eval.answer_judge import AnswerJudge, JudgeInput, JudgeResult, JudgeStatus
from edu_law_eval.development_quality_check import (
    evidence_requirement_groups,
    load_candidate_cases,
    run_candidate_answer_case,
    summarize_candidate_answers,
)
from edu_law_eval.judge_provider import judge_config_manifest, make_deepseek_judge_settings
from edu_law_eval.retrieval_comparison import GROUNDED_TYPES, _manifest, _write_json

VARIANT_ROUTES = {
    "BOOKRAG_ONLY": Route.HIERARCHICAL_RAG,
    "ADAPTIVE": None,
    "HYBRID_ONLY": Route.HYBRID_RAG,
}


class _DeferredJudge(AnswerJudge):
    def evaluate(self, item: JudgeInput) -> JudgeResult:
        return JudgeResult(case_id=item.case_id, stage=item.stage,
                           status=JudgeStatus.EVALUATION_FAILED, error_type="DEFERRED_JUDGING")


def summarize_answer_comparison(
    records: list[dict[str, Any]],
    expected: int,
) -> dict[str, Any]:
    variants = {}
    for variant in VARIANT_ROUTES:
        selected = [record for record in records if record["variant"] == variant]
        aggregate = summarize_candidate_answers(selected, expected=expected)
        aggregate["runStatus"] = (
            "COMPLETE"
            if len(selected) == expected
            and not aggregate["diagnostics"]["workflowErrorCaseIds"]
            and not aggregate["diagnostics"]["judgeFailureCaseIds"]
            else "INCOMPLETE"
        )
        variants[variant] = aggregate
    return variants


async def run_answer_comparison(
    *,
    repository_root: Path,
    candidate_path: Path,
    output_dir: Path,
    env_path: Path | None = None,
    include_non_grounded: bool = False,
    defer_judging: bool = False,
) -> dict[str, Any]:
    root = repository_root.resolve()
    output = output_dir.resolve()
    if not output.is_relative_to(root / "tmp"):
        raise ValueError("Answer artifacts must stay under repository tmp/")
    candidate = candidate_path.resolve()
    if not candidate.is_relative_to(root) or not candidate.is_file():
        raise ValueError("Candidate dataset must be an existing repository file")
    cases = load_candidate_cases(candidate)
    allowed_types = GROUNDED_TYPES | ({"CLARIFICATION", "INSUFFICIENT_EVIDENCE"}
                                      if include_non_grounded else set())
    if not cases or any(case["caseType"] not in allowed_types for case in cases):
        raise ValueError("Full answer comparison requires only grounded cases")
    if any(not evidence_requirement_groups(case) for case in cases
           if case["caseType"] in GROUNDED_TYPES):
        raise ValueError("Grounded cases require evidence requirement groups")
    if env_path is not None:
        configured_env = env_path.resolve()
        if not configured_env.is_relative_to(root) or not configured_env.is_file():
            raise ValueError("Environment configuration must be a repository file")
        load_dotenv(configured_env, override=False)
    if os.environ.get("WORKFLOW_LLM_PROVIDER") != "QWEN_REMOTE":
        raise ValueError("Set WORKFLOW_LLM_PROVIDER=QWEN_REMOTE")
    settings = make_deepseek_judge_settings(os.environ)
    manifest = _manifest(root, candidate, cases, include_hybrid=True,
                         include_non_grounded=include_non_grounded)
    manifest.update(
        {
            "evaluation": "FULL_ANSWER_COMMON_GUARDS_V1",
            "candidatePath": candidate.relative_to(root).as_posix(),
            "deferJudging": defer_judging,
            "querySettings": {
                "outputTokenBudgets": {
                    role: int(os.environ.get(f"REMOTE_LLM_{role}_MAX_TOKENS", str(default)))
                    for role, default in (("DECISION", 1024), ("FAST", 8192), ("DEEP", 16384),
                                          ("PLANNER", 1024), ("RERANK", 2048), ("SUPPORT", 4096))
                },
                "deepThinking": os.environ.get("REMOTE_LLM_DEEP_THINKING", "0"),
                "timeoutSeconds": float(os.environ.get("REMOTE_LLM_TIMEOUT_SECONDS", "240")),
            },
            "judge": judge_config_manifest(settings).model_dump(mode="json", by_alias=True),
            "policy": {
                "branches": (
                    "Fixed grounded retrieval only; "
                    "common clarification/domain/generation/verifier"
                ),
                "escalation": "Production Adaptive only; disabled for forced Hybrid",
                "gold": "Gold/reference supplied to judge only, never chatbot",
                "status": "CANDIDATE_UNREVIEWED_DEVELOPMENT_ONLY",
            },
            "limitations": ["Automated judge, not human-reviewed legal accuracy"],
        }
    )
    output.mkdir(parents=True, exist_ok=True)
    manifest_path = output / "manifest.json"
    if manifest_path.exists():
        if json.loads(manifest_path.read_text(encoding="utf-8")) != manifest:
            raise ValueError("Checkpoint inputs/code differ; use a new output directory")
    else:
        _write_json(manifest_path, manifest)
    journal = output / "cases.jsonl"
    records = (
        [
            json.loads(line)
            for line in journal.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        if journal.exists()
        else []
    )
    latest = {(record["caseId"], record["variant"]): record for record in records}
    allowed = {(case["caseId"], variant) for case in cases for variant in VARIANT_ROUTES}
    if not set(latest) <= allowed:
        raise ValueError("Checkpoint contains unknown case/variant")
    runtime = build_workflow_runtime(root, os.environ)
    provider = DeepSeekOpenAIChatClient(settings)
    judge = (_DeferredJudge if defer_judging else AnswerJudge)(provider, runtime.sources)
    try:
        for case in cases:
            for variant, route in VARIANT_ROUTES.items():
                key = (case["caseId"], variant)
                if key in latest:
                    continue
                result = await run_candidate_answer_case(
                    runtime=runtime,
                    judge=judge,
                    case=case,
                    retrieval_route=route,
                )
                result["variant"] = variant
                with journal.open("a", encoding="utf-8") as stream:
                    stream.write(json.dumps(result, ensure_ascii=False) + "\n")
                    stream.flush()
                    os.fsync(stream.fileno())
                latest[key] = result
                report = {
                    "manifest": manifest,
                    "attemptCount": len(latest),
                    "variants": summarize_answer_comparison(list(latest.values()), len(cases)),
                }
                _write_json(output / "report.json", report)
                print(
                    f"{len(latest)}/{len(allowed)} {key[0]} {variant} "
                    f"{result['actualResponseType']} judge={result['judgeScore']['status']}",
                    flush=True,
                )
        report = {
            "manifest": manifest,
            "attemptCount": len(latest),
            "variants": summarize_answer_comparison(list(latest.values()), len(cases)),
        }
        _write_json(output / "report.json", report)
        return report
    finally:
        provider.close()
        runtime.close()
