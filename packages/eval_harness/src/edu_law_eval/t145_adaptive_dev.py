"""T145 live development runs (ADR-0102): router choice and BookRAG-branch answers.

Modes: ``freeze`` hashes the inputs (0 calls); ``retrieval`` (T145F) runs router V3 and V4
on the dev grounded cases; ``answers`` (T145G) runs the five BookRAG answer arms on the
cases V4 routed to BookRAG, with router/clarification/planner responses memoized so every
arm sees the same retrieval; ``end2end`` (T145H) runs V3 and V4 with the chosen arm on all
dev cases. Qwen (EmpirioLabs) serves every workflow role; the judge is the pinned official
DeepSeek client. Held-out cases are refused by ``development_cases``.
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
from collections import Counter
from collections.abc import Mapping, Sequence
from contextlib import ExitStack
from dataclasses import replace
from pathlib import Path
from typing import Any, cast

from edu_law_rag.providers.chat import ChatMessage, DeepSeekOpenAIChatClient
from edu_law_rag.providers.output_schema import current_output_schema
from edu_law_rag.providers.query_factory import (
    QueryChatClient,
    QueryProviders,
    build_query_providers,
)
from edu_law_rag.workflow.answer_augmentation import BookRAGAnswerProfile
from edu_law_rag.workflow.contracts import Route
from edu_law_rag.workflow.grounded import GroundedAnswerProfile
from edu_law_rag.workflow.routing import RouterProfile
from edu_law_rag.workflow.runtime import build_workflow_runtime

from edu_law_eval.answer_judge import AnswerJudge
from edu_law_eval.baseline_comparison import validate_common_profile
from edu_law_eval.benchmark_paths import GOLD_360_V1, T140_SPLIT_V1
from edu_law_eval.development_quality_check import run_candidate_answer_case
from edu_law_eval.diagnostic_budget import (
    DiagnosticBudget,
    DiagnosticStop,
    append_receipt,
    wrap_diagnostic_providers,
)
from edu_law_eval.judge_provider import judge_config_manifest, make_deepseek_judge_settings
from edu_law_eval.offline_branch_eval import METRICS, development_cases, summarize
from edu_law_eval.retrieval_benchmark import RetrievalBudget
from edu_law_eval.retrieval_comparison import GROUNDED_TYPES
from edu_law_eval.t140_dev_answer import CountedJudgeProvider, _strict
from edu_law_eval.t140_dev_answer import summarize as summarize_answers
from edu_law_eval.t140_dev_retrieval import collect
from edu_law_eval.t143_graph_v2_gate import T141_PROFILE, no_loss

SPLIT = Path(T140_SPLIT_V1)
ROUTERS = (RouterProfile.V3, RouterProfile.V4)
ARMS = (BookRAGAnswerProfile.LEGACY, BookRAGAnswerProfile.GRAPH_CONTEXT_V1,
        BookRAGAnswerProfile.PLAN_SOLVE_V1, BookRAGAnswerProfile.FEW_SHOT_V1,
        BookRAGAnswerProfile.FULL_V1)
HYBRID_ROWS = Path("tmp/t144/bookrag-ranking-grid-dev-v1/rows.jsonl")
FCR_TOLERANCE = 0.006  # ADR-0101 user decision
# User-approved envelope (17/10/2026): ≤ 3.700 Qwen and ≤ 800 DeepSeek across F–H.
RETRIEVAL_CAP_PER_ROUTER, ANSWER_QWEN_CAP, ANSWER_JUDGE_CAP = 300, 1800, 500
END2END_QWEN_CAP, END2END_JUDGE_CAP, ANSWER_CASE_CAP = 1300, 300, 20
RANKING_ENV = {"ADAPTIVE_BOOKRAG_RANKING_PROFILE": "GRAPH_PRIOR_V1"}
FROZEN = (
    SPLIT, Path(GOLD_360_V1),
    Path("configs/retrieval/bookrag-ranking-v1.yaml"),
    Path("configs/retrieval/family-hybrid-v1.yaml"),
    Path("configs/retrieval/article-merge-v1.yaml"),
    Path("configs/retrieval/bookrag-v1.yaml"),
    Path("data/indexes/bookrag-aiteamvn-2048-v2-aligned-20261017/manifest.json"),
    *(Path("packages/rag_engine/src/edu_law_rag") / name for name in (
        "workflow/routing.py", "workflow/engine.py", "workflow/grounded.py",
        "workflow/answer_augmentation.py", "workflow/runtime.py", "workflow/verification.py",
        "retrieval/bookrag/operators.py", "retrieval/bookrag/bundle.py")),
)


class CappedRetrievalBudget(RetrievalBudget):
    def __init__(self, directory: Path) -> None:
        super().__init__(directory)
        self.cap = RETRIEVAL_CAP_PER_ROUTER


class CappedAnswerBudget(DiagnosticBudget):
    def __init__(self, directory: Path, cap: int) -> None:
        super().__init__(directory, "DEVELOPMENT")
        self.cap, self.workflow_limit = cap, ANSWER_CASE_CAP


class MemoClient:
    """Replays an identical request (messages + output schema) instead of calling again.

    Used only for the router/clarification/planner roles so all answer arms share one
    retrieval; generation and verification roles are never memoized.
    """

    def __init__(self, client: Any) -> None:
        self._client, self.hits = client, 0
        self._memo: dict[str, str] = {}

    @property
    def model(self) -> str:
        return str(self._client.model)

    def complete_json(self, messages: Sequence[ChatMessage]) -> str:
        key = hashlib.sha256(json.dumps(
            [[m.role, m.content] for m in messages] + [current_output_schema()],
            ensure_ascii=False, sort_keys=True, default=str).encode()).hexdigest()
        if key in self._memo:
            self.hits += 1
            return str(self._memo[key])
        content = str(self._client.complete_json(messages))
        self._memo[key] = content
        return content


def memoize_retrieval_roles(providers: QueryProviders) -> QueryProviders:
    # The workflow uses only ``model``/``complete_json`` of a client (as offline replays do).
    return replace(providers, decision=cast(QueryChatClient, MemoClient(providers.decision)),
                   planner=cast(QueryChatClient, MemoClient(providers.planner)))


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def freeze(root: Path, output: Path) -> dict[str, Any]:
    output = output.resolve()
    if not output.is_relative_to(root / "tmp"):
        raise ValueError("Freeze must stay under repository tmp")
    payload = {"schemaVersion": "t145-freeze-v1",
               "hashes": {p.as_posix(): _sha(root / p) for p in FROZEN}}
    output.mkdir(parents=True, exist_ok=True)
    (output / "freeze.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return payload


def check_freeze(root: Path, output: Path) -> None:
    frozen = json.loads((output / "freeze.json").read_text(encoding="utf-8"))
    drift = [p for p, h in frozen["hashes"].items() if _sha(root / p) != h]
    if drift:
        raise ValueError(f"Frozen inputs changed: {drift}")


def preflight(environment: Mapping[str, str]) -> dict[str, Any]:
    """Configuration only (no network): Qwen common profile and pinned DeepSeek judge."""
    profile = validate_common_profile(environment)
    judge = judge_config_manifest(make_deepseek_judge_settings(environment))
    return {"query": profile, "judge": judge.model_dump(mode="json", by_alias=True)}


def _hybrid_rows(root: Path) -> dict[str, dict[str, Any]]:
    rows = (json.loads(line) for line in (root / HYBRID_ROWS).read_text("utf-8").splitlines())
    return {row["caseId"]: row for row in rows if row["variant"] == "HYBRID_T141"}


def _flat(record: Mapping[str, Any]) -> dict[str, Any]:
    score = record.get("score") or {}
    return {"caseId": record["caseId"], **{m: score.get(m, 0.0) or 0.0 for m in METRICS}}


def retrieval_summary(records: Sequence[Mapping[str, Any]],
                      hybrid: Mapping[str, Mapping[str, Any]]) -> dict[str, Any]:
    """Router retrieval vs Hybrid T141 on the same cases, with the ADR-0101 FCR tolerance."""
    routed = Counter((r["caseType"], r["initialRoute"]) for r in records)
    mine = summarize([_flat(r) for r in records])
    reference = summarize([hybrid[r["caseId"]] for r in records])
    return {
        "cases": len(records), "metrics": mine, "hybridT141": reference,
        "noLossVsHybrid": no_loss(mine, reference, FCR_TOLERANCE),
        "bookragShare": sum(r["initialRoute"] == "HIERARCHICAL_RAG" for r in records)
        / max(1, len(records)),
        "routesByType": {f"{k[0]}:{k[1]}": v for k, v in sorted(routed.items())},
        "statusCounts": dict(Counter(r["status"] for r in records)),
    }


def run_retrieval(root: Path, output: Path, environment: Mapping[str, str]) -> dict[str, Any]:
    check_freeze(root, output)
    cases = development_cases(root, root / SPLIT)
    hybrid = _hybrid_rows(root)
    env = {**environment, **RANKING_ENV}
    report: dict[str, Any] = {"schemaVersion": "t145f-retrieval-v1", "side": "DEV_ONLY"}
    for router in ROUTERS:
        name = f"ADAPTIVE_{router.value}"
        budget = CappedRetrievalBudget(output / f"{name.lower()}-budget")
        records: list[dict[str, Any]] = []
        stop = None
        with ExitStack() as resources:
            providers = wrap_diagnostic_providers(
                resources.enter_context(build_query_providers(env)), budget)
            try:
                records = asyncio.run(collect(
                    providers, root, env, name, cases, budget, output / f"{name.lower()}.jsonl",
                    options={**T141_PROFILE, "router_profile": router}))
            except (DiagnosticStop, OSError) as exc:
                stop = budget.stop_reason or f"{type(exc).__name__}: {exc}"
                sink = output / f"{name.lower()}.jsonl"
                records = [json.loads(x) for x in sink.read_text("utf-8").splitlines()] \
                    if sink.exists() else []
        report[name] = {"qwenCalls": budget.calls, "stop": stop,
                        **retrieval_summary(records, hybrid)}
    (output / "retrieval-summary.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return report


def _answer_cases(root: Path, routed_from: Path | None, behavior: bool) -> list[dict[str, Any]]:
    cases = development_cases(root, root / SPLIT, include_behavior=behavior)
    if routed_from is None:
        return cases
    routed = {json.loads(x)["caseId"] for x in routed_from.read_text("utf-8").splitlines()
              if json.loads(x)["initialRoute"] == "HIERARCHICAL_RAG"}
    return [c for c in cases if c["caseId"] in routed]


async def _answer_rows(
    root: Path, output: Path, environment: Mapping[str, str], providers: QueryProviders,
    judge_provider: CountedJudgeProvider, budget: DiagnosticBudget,
    label: str, cases: Sequence[Mapping[str, Any]], *, router: RouterProfile,
    arm: BookRAGAnswerProfile, force_bookrag: bool,
    runtime_options: Mapping[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """``runtime_options`` adds evaluation-only runtime parameters (ADR-0111 E3 ablations)."""
    runtime = build_workflow_runtime(
        root, environment, providers=providers, router_profile=router,
        grounded_answer_profile=GroundedAnswerProfile.COMPACT_V2, bookrag_answer_profile=arm,
        **{k: v for k, v in T141_PROFILE.items() if k != "router_profile"},
        **(runtime_options or {}))
    judge = AnswerJudge(judge_provider, runtime.sources)
    rows = []
    try:
        for case in cases:
            budget.begin(str(case["caseId"]), label)
            try:
                row = await run_candidate_answer_case(
                    runtime=runtime, judge=judge, case=case,
                    retrieval_route=Route.HIERARCHICAL_RAG if force_bookrag else None)
            finally:
                budget.end()
            row = {"method": label, **row}
            append_receipt(output / "cases.jsonl", row)
            rows.append(row)
            print(f"{label} {len(rows)}/{len(cases)} {case['caseId']} "
                  f"{row['actualResponseType']} strict={_strict(row)} qwen={budget.calls} "
                  f"judge={judge_provider.calls}", flush=True)
            if budget.stop_reason:
                raise DiagnosticStop(budget.stop_reason)
    finally:
        runtime.close()
    return rows


def run_answers(root: Path, output: Path, environment: Mapping[str, str], *,
                end2end: bool, arm: BookRAGAnswerProfile | None = None) -> dict[str, Any]:
    check_freeze(root, output)
    env = {**environment, **RANKING_ENV}
    if end2end:
        if arm is None:
            raise ValueError("End-to-end needs the arm chosen by T145G")
        plan = [(f"ADAPTIVE_{r.value}_{arm.value}", r, arm, False) for r in ROUTERS]
        cases = _answer_cases(root, None, behavior=True)
        qwen_cap, judge_cap = END2END_QWEN_CAP, END2END_JUDGE_CAP
    else:
        routed = output / "adaptive_v4.jsonl"
        if not routed.exists():
            raise ValueError("T145G needs the T145F V4 routing receipt in the same directory")
        plan = [(f"BOOKRAG_{a.value}", RouterProfile.V4, a, True) for a in ARMS]
        cases = _answer_cases(root, routed, behavior=False)
        qwen_cap, judge_cap = ANSWER_QWEN_CAP, ANSWER_JUDGE_CAP
    stage = "end2end" if end2end else "answers"
    (output / stage).mkdir(parents=True, exist_ok=False)
    budget = CappedAnswerBudget(output / f"{stage}-budget", qwen_cap)
    judge_settings = make_deepseek_judge_settings(environment)
    judge_provider = CountedJudgeProvider(DeepSeekOpenAIChatClient(judge_settings), cap=judge_cap)
    rows: dict[str, list[dict[str, Any]]] = {}
    stop = None
    with ExitStack() as resources:
        providers = memoize_retrieval_roles(wrap_diagnostic_providers(
            resources.enter_context(build_query_providers(env)), budget))
        try:
            for label, router, chosen, force in plan:
                rows[label] = asyncio.run(_answer_rows(
                    root, output / stage, env, providers, judge_provider, budget, label,
                    cases, router=router, arm=chosen, force_bookrag=force))
        except (DiagnosticStop, ValueError, OSError) as exc:
            stop = budget.stop_reason or f"{type(exc).__name__}: {exc}"
    grounded = sum(c["caseType"] in GROUNDED_TYPES for c in cases)
    summary = {
        "schemaVersion": f"t145-{stage}-v1", "side": "DEV_ONLY",
        "judge": judge_config_manifest(judge_settings).model_dump(mode="json", by_alias=True),
        "qwenCalls": budget.calls, "judgeCalls": judge_provider.calls, "stopReason": stop,
        "memoHits": {"decision": getattr(providers.decision, "hits", 0),
                     "planner": getattr(providers.planner, "hits", 0)},
        "cases": len(cases), "groundedCases": grounded,
        "summary": {label: summarize_answers(r, grounded) for label, r in rows.items()},
    }
    (output / f"{stage}-summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("freeze", "preflight", "retrieval", "answers",
                                         "end2end"))
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--arm", choices=[a.value for a in ARMS])
    parser.add_argument("--confirm-live-api", action="store_true")
    args = parser.parse_args()
    root = Path.cwd().resolve()
    output = args.output_dir.resolve()
    if args.mode == "freeze":
        print(json.dumps(freeze(root, output), indent=1)[:400])
        return
    from dotenv import load_dotenv

    load_dotenv(root / ".env", override=False)  # Runtime only; credentials are never logged.
    environment = dict(os.environ)
    if args.mode == "preflight":
        print(json.dumps(preflight(environment), indent=1, ensure_ascii=False))
        return
    if not args.confirm_live_api:
        raise SystemExit("Live T145 runs require --confirm-live-api (user-approved envelope)")
    preflight(environment)
    if args.mode == "retrieval":
        report = run_retrieval(root, output, environment)
        print(json.dumps({k: {x: v[x] for x in ("qwenCalls", "stop", "metrics", "hybridT141",
                                                  "noLossVsHybrid", "bookragShare")}
                          for k, v in report.items() if k.startswith("ADAPTIVE_")}, indent=1))
        return
    arm = BookRAGAnswerProfile(args.arm) if args.arm else None
    summary = run_answers(root, output, environment, end2end=args.mode == "end2end", arm=arm)
    print(json.dumps({k: summary[k] for k in ("qwenCalls", "judgeCalls", "stopReason",
                                              "memoHits")}, indent=1))
    print(json.dumps(summary["summary"], indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
