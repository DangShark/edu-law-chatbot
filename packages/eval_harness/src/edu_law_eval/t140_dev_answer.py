"""T140 live answer measurement on the development split (ADR-0098).

Compares Adaptive answer profiles under the same T140 retrieval profiles, using
the existing candidate answer runner and DeepSeek judge. Held-out cases are
refused; native answer baselines are a separate task (T140G).
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
from collections.abc import Mapping, Sequence
from contextlib import ExitStack
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from edu_law_rag.providers.chat import ChatMessage, DeepSeekOpenAIChatClient
from edu_law_rag.providers.query_factory import build_query_providers
from edu_law_rag.workflow.grounded import GroundedAnswerProfile
from edu_law_rag.workflow.runtime import build_workflow_runtime

from edu_law_eval.answer_judge import AnswerJudge
from edu_law_eval.baseline_comparison import validate_common_profile
from edu_law_eval.benchmark_paths import T140_SPLIT_V1
from edu_law_eval.development_quality_check import run_candidate_answer_case
from edu_law_eval.diagnostic_budget import (
    DiagnosticBudget,
    DiagnosticStop,
    append_receipt,
    wrap_diagnostic_providers,
)
from edu_law_eval.judge_provider import judge_config_manifest, make_deepseek_judge_settings
from edu_law_eval.offline_branch_eval import development_cases
from edu_law_eval.retrieval_comparison import GROUNDED_TYPES
from edu_law_eval.t140_dev_retrieval import METHODS as RETRIEVAL_METHODS

QWEN_CAP, CASE_CAP, JUDGE_CAP = 3000, 20, 600
METHODS = {
    "ADAPTIVE_T140_ANSWER_V2": GroundedAnswerProfile.COMPACT_V2,
    "ADAPTIVE_T140_ANSWER_LEGACY": GroundedAnswerProfile.LEGACY,
}


class AnswerBudget(DiagnosticBudget):
    def __init__(self, directory: Path, prior_calls: int = 0) -> None:
        super().__init__(directory, "DEVELOPMENT", prior_calls=prior_calls)
        self.cap, self.workflow_limit = QWEN_CAP, CASE_CAP


@dataclass(frozen=True)
class ResumeState:
    """Completed rows and spent calls of an interrupted run, carried into one envelope.

    Rows already written are never re-run. A workflow interrupted before its row
    was written has no result and runs again; its orphan calls stay counted.
    The judge count is the conservative upper bound of one call per saved row.
    """

    source: Path
    rows: tuple[dict[str, Any], ...]
    qwen_calls: int
    judge_calls: int
    hashes: dict[str, str]

    @property
    def completed(self) -> set[tuple[str, str]]:
        return {(str(r["method"]), str(r["caseId"])) for r in self.rows}


def load_resume(directory: Path) -> ResumeState:
    directory = directory.resolve()
    cases, journal = directory / "cases.jsonl", directory / "budget" / "attempts.jsonl"
    if (directory / "summary.json").exists():
        raise ValueError("Run already has a summary; nothing to resume")
    if not cases.is_file() or not journal.is_file():
        raise ValueError("Resume source lacks cases.jsonl or budget/attempts.jsonl")
    rows = tuple(json.loads(line) for line in cases.read_text("utf8").splitlines() if line)
    starts = [json.loads(line) for line in journal.read_text("utf8").splitlines() if line]
    calls = max((int(e["call"]) for e in starts if e.get("event") == "START"), default=0)
    if len({(r["method"], r["caseId"]) for r in rows}) != len(rows):
        raise ValueError("Resume source contains duplicate method/case rows")
    return ResumeState(directory, rows, calls, len(rows), {
        name: hashlib.sha256(path.read_bytes()).hexdigest()
        for name, path in (("cases.jsonl", cases), ("attempts.jsonl", journal))})


class CountedJudgeProvider:
    """Hard cap on judge provider calls; counts every structural attempt."""

    def __init__(self, provider: DeepSeekOpenAIChatClient, cap: int = JUDGE_CAP) -> None:
        self._provider, self._cap, self.calls = provider, cap, 0

    @property
    def model(self) -> str:
        return self._provider.model

    def complete_json(self, messages: Sequence[ChatMessage]) -> str:
        if self.calls >= self._cap:
            raise DiagnosticStop("JUDGE_CAP")
        self.calls += 1
        return self._provider.complete_json(messages)


def _strict(row: Mapping[str, Any]) -> int:
    score = row.get("judgeScore") or {}
    values = [score.get(k) for k in ("citationScore", "reasoningScore", "conclusionScore")]
    return int(all(v == 1 for v in values))


def _overall(row: Mapping[str, Any]) -> float:
    """Overall answer score (user 05/11/2026): the mean of the three 0/1 judge axes; a missing
    or failed judgment scores 0 on every axis, the same convention as ``_strict``."""
    score = row.get("judgeScore") or {}
    return sum(float(score.get(k) or 0)
               for k in ("citationScore", "reasoningScore", "conclusionScore")) / 3


def summarize(rows: Sequence[Mapping[str, Any]], n: int) -> dict[str, Any]:
    """Strict/answer scores over grounded rows; behavior match over behavior rows."""
    keys = ("citationScore", "reasoningScore", "conclusionScore")
    behavior = [r for r in rows if r.get("expectedBehavior") not in (None, "GROUNDED_ANSWER")]
    rows = [r for r in rows if r.get("expectedBehavior") in (None, "GROUNDED_ANSWER")]
    return {
        "n": n, "completed": len(rows),
        "behaviorCases": len(behavior),
        "behaviorMatched": sum(bool(r.get("behaviorMatched")) for r in behavior),
        "strictAnswerSuccess": sum(_strict(r) for r in rows) / n,
        **{k: sum(((r.get("judgeScore") or {}).get(k) or 0) for r in rows) / n for k in keys},
        "responseTypes": {t: sum(r["actualResponseType"] == t for r in rows)
                          for t in {r["actualResponseType"] for r in rows}},
    }


async def run(root: Path, output: Path, environment: Mapping[str, str], split: Path,
              methods: Sequence[str], resume: ResumeState | None = None) -> dict[str, Any]:
    root, output = root.resolve(), output.resolve()
    if not output.is_relative_to(root / "tmp") or output.exists():
        raise ValueError("Use a new output directory under repository tmp")
    if resume is not None and not resume.source.is_relative_to(root / "tmp"):
        raise ValueError("Resume source must stay under repository tmp")
    profile = validate_common_profile(environment)
    cases = development_cases(root, split, include_behavior=True)
    output.mkdir(parents=True)
    prior_qwen = resume.qwen_calls if resume else 0
    prior_judge = resume.judge_calls if resume else 0
    budget = AnswerBudget(output / "budget", prior_calls=prior_qwen)
    judge_settings = make_deepseek_judge_settings(environment)
    judge_provider = CountedJudgeProvider(DeepSeekOpenAIChatClient(judge_settings),
                                          cap=JUDGE_CAP - prior_judge)
    retrieval_profiles = {k: v for k, v in RETRIEVAL_METHODS["ADAPTIVE_T140"].items()
                          if k != "hierarchical_rag_only"}
    rows: dict[str, list[dict[str, Any]]] = {}
    for prior in resume.rows if resume else ():
        rows.setdefault(str(prior["method"]), []).append(prior)
    completed = resume.completed if resume else set()
    stop = None
    with ExitStack() as resources:
        providers = wrap_diagnostic_providers(
            resources.enter_context(build_query_providers(environment)), budget)
        try:
            for method in methods:
                runtime = build_workflow_runtime(
                    root, environment, providers=providers,
                    grounded_answer_profile=METHODS[method], **retrieval_profiles,
                )
                judge = AnswerJudge(judge_provider, runtime.sources)
                try:
                    for case in cases:
                        if (method, str(case["caseId"])) in completed:
                            continue
                        budget.begin(str(case["caseId"]), method)
                        try:
                            row = await run_candidate_answer_case(
                                runtime=runtime, judge=judge, case=case)
                        finally:
                            budget.end()
                        row = {"method": method, **row}
                        append_receipt(output / "cases.jsonl", row)
                        rows.setdefault(method, []).append(row)
                        print(f"{method} {len(rows[method])}/{len(cases)} {case['caseId']} "
                              f"{row['actualResponseType']} strict={_strict(row)} "
                              f"qwen={budget.calls} judge={prior_judge + judge_provider.calls}",
                              flush=True)
                        if budget.stop_reason:
                            raise DiagnosticStop(budget.stop_reason)
                finally:
                    runtime.close()
        except (DiagnosticStop, ValueError, OSError) as exc:
            stop = budget.stop_reason or f"{type(exc).__name__}: {exc}"
    summary = {
        "schemaVersion": "t140-dev-answer-v1", "side": "DEV_ONLY", "queryProfile": profile,
        "judge": judge_config_manifest(judge_settings).model_dump(mode="json", by_alias=True),
        "qwenCalls": budget.calls, "judgeCalls": prior_judge + judge_provider.calls,
        "judgeCallsCarriedUpperBound": prior_judge, "stopReason": stop,
        "resumedFrom": None if resume is None else {
            "directory": resume.source.relative_to(root).as_posix(),
            "qwenCalls": resume.qwen_calls, "rows": len(resume.rows), "sha256": resume.hashes},
        "summary": {m: summarize(r, sum(c["caseType"] in GROUNDED_TYPES for c in cases))
                    for m, r in rows.items()},
    }
    (output / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n",
                                         encoding="utf-8")
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--split", type=Path, default=Path(T140_SPLIT_V1))
    parser.add_argument("--method", action="append", choices=tuple(METHODS), required=True)
    parser.add_argument("--resume-from", type=Path,
                        help="Continue an interrupted run in the same call envelope")
    parser.add_argument("--confirm-live-api", action="store_true")
    args = parser.parse_args()
    if not args.confirm_live_api:
        raise SystemExit("Live run requires --confirm-live-api within the T140 envelope")
    from dotenv import load_dotenv

    root = Path.cwd().resolve()
    resume = None if args.resume_from is None else load_resume(args.resume_from)
    load_dotenv(root / ".env", override=False)  # Runtime only; credentials are never logged.
    summary = asyncio.run(run(root, args.output_dir, dict(os.environ), args.split, args.method,
                              resume))
    print(json.dumps({k: summary[k] for k in ("qwenCalls", "judgeCalls", "stopReason")}))
    print(json.dumps(summary["summary"], ensure_ascii=False))


if __name__ == "__main__":
    main()
