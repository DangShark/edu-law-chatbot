"""T159 E4: router and BookRAG planner on two axes (ADR-0111 §4, §6; dev only).

Arms: ``DERIVED_V1`` (category from the router reason + version mode; the planner only
decomposes, and a direct single-regulation lookup skips it) and ``UNIFIED_V1`` (one router call
also returns the decomposition). Baseline: the saved dev rows of the best configuration (same
rows as E3). ``DERIVED_V1`` re-runs the cases whose baseline retrieval went to BookRAG (the
router prompt is unchanged, so its decision replays); ``UNIFIED_V1`` changes the router prompt
and re-runs every dev case.

Calls are counted as logical LLM calls per question (router + planner + generation,
verification and repair, replayed or live) by a counter outside the replay layer; the baseline
count is 1 router call, 1 planner call when its retrieval went to BookRAG, and the generation-side
calls of its trace. Definition and gate were written in tasks/todo.md (T159E) before any call.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from contextlib import ExitStack
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any, cast

from edu_law_rag.providers.chat import DeepSeekOpenAIChatClient
from edu_law_rag.providers.query_factory import (
    QueryChatClient,
    QueryProviders,
    build_query_providers,
)
from edu_law_rag.workflow.answer_augmentation import BookRAGAnswerProfile
from edu_law_rag.workflow.routing import RouterProfile, split_unified_plan

from edu_law_eval.diagnostic_budget import (
    DiagnosticBudget,
    DiagnosticStop,
    wrap_diagnostic_providers,
)
from edu_law_eval.judge_provider import judge_config_manifest, make_deepseek_judge_settings
from edu_law_eval.offline_branch_eval import DATASET, development_cases
from edu_law_eval.retrieval_comparison import GROUNDED_TYPES
from edu_law_eval.t140_dev_answer import CountedJudgeProvider, _strict
from edu_law_eval.t145_adaptive_dev import (
    RANKING_ENV,
    SPLIT,
    CappedAnswerBudget,
    _answer_rows,
    preflight,
)
from edu_law_eval.t150_rule_graph_dev import TARGET_TYPES
from edu_law_eval.t153_g3_offline import JOURNALS, load_responses
from edu_law_eval.t157_bookindex_live import replaying, routed_to_bookrag
from edu_law_eval.t157_bookindex_offline import STRESS_MANIFESTS, stress_categories
from edu_law_eval.t159_version_e3 import (
    BASE_ROWS,
    CASE_CALLS,
    EXTRA_JOURNALS,
    T151_SUMMARY,
    _rows,
    _sha,
    baseline_rows,
)

MAX_DROP, MIN_CALL_REDUCTION, MIN_ERROR_REDUCTION = 0.01, 0.20, 0.50
ROUTER_ERRORS = frozenset({"INVALID_JSON", "INVALID_SCHEMA"})
PRE_GENERATION_STAGES = frozenset({"routing", "retrieval_planning", "clarification"})
ROLES = ("decision", "planner", "fast", "deep", "rerank", "support")
SOURCES = Path("packages/rag_engine/src/edu_law_rag")
HARNESS = Path("packages/eval_harness/src/edu_law_eval")
FROZEN = (
    DATASET, SPLIT, *STRESS_MANIFESTS, *BASE_ROWS, T151_SUMMARY,
    *(SOURCES / name for name in (
        "workflow/plan_axes.py", "workflow/version_plan.py", "workflow/question_scope.py",
        "workflow/engine.py", "workflow/runtime.py", "workflow/routing.py",
        "workflow/grounded.py", "workflow/answer_augmentation.py", "retrieval/contracts.py",
        "retrieval/bookrag/planner.py", "retrieval/bookrag/retriever.py",
        "retrieval/bookrag/operators.py", "providers/query_factory.py",
        "providers/empiriolabs.py")),
    *(HARNESS / name for name in ("t159_router_planner_e4.py", "t159_version_e3.py",
                                  "t145_adaptive_dev.py")),
)


@dataclass(frozen=True)
class E4Arm:
    name: str
    all_cases: bool
    qwen_cap: int
    judge_cap: int
    env: Mapping[str, str] = field(default_factory=dict)


ARMS = {arm.name: arm for arm in (
    E4Arm("DERIVED_V1", all_cases=False, qwen_cap=500, judge_cap=150,
          env={"ADAPTIVE_PLAN_PROFILE": "DERIVED_V1"}),
    E4Arm("UNIFIED_V1", all_cases=True, qwen_cap=900, judge_cap=250,
          env={"ADAPTIVE_PLAN_PROFILE": "UNIFIED_V1"}),
)}


class CallCounter:
    """Counts every logical call of one role for the case the budget is running."""

    def __init__(self, client: Any, role: str, budget: DiagnosticBudget,
                 counts: dict[str, Counter[str]]) -> None:
        self._client, self._role, self._budget, self._counts = client, role, budget, counts

    def __getattr__(self, name: str) -> Any:
        return getattr(self._client, name)

    def complete_json(self, messages: Sequence[Any]) -> str:
        active = getattr(self._budget, "_active", None)
        self._counts[active[0] if active else "?"][self._role] += 1
        return str(self._client.complete_json(messages))


def counting(providers: QueryProviders, budget: DiagnosticBudget,
             counts: dict[str, Counter[str]]) -> QueryProviders:
    wrapped: dict[str, Any] = {role: cast(QueryChatClient, CallCounter(
        getattr(providers, role), role, budget, counts)) for role in ROLES}
    return replace(providers, **wrapped)


def baseline_calls(row: Mapping[str, Any]) -> int:
    """1 router + 1 planner when retrieval went to BookRAG + generation-side trace calls."""
    trace = (row.get("workflowResponse") or {}).get("trace") or {}
    generation = sum(call.get("stage") not in PRE_GENERATION_STAGES
                     for call in trace.get("providerCalls") or ())
    return 1 + int(routed_to_bookrag(row)) + generation


def plan_errors(row: Mapping[str, Any]) -> int:
    trace = (row.get("workflowResponse") or {}).get("trace") or {}
    router = (trace.get("routeDecision") or {}).get("fallbackCause") in ROUTER_ERRORS
    planner = any("planning" in str(f.get("stage") or "") for f in trace.get("failures") or ())
    return int(router) + int(planner)


def _route(row: Mapping[str, Any]) -> str | None:
    response = row.get("workflowResponse") or {}
    return response.get("route") or (response.get("trace") or {}).get("initialRoute")


def freeze(root: Path, output: Path, import_from: Path | None = None) -> dict[str, Any]:
    """``import_from`` copies every run file of an interrupted earlier freeze (hash recorded)."""
    if not output.is_relative_to(root / "tmp") or output.exists():
        raise ValueError("Use a new output directory under repository tmp")
    output.mkdir(parents=True)
    payload: dict[str, Any] = {
        "schemaVersion": "t159-e4-freeze-v1",
        "hashes": {p.as_posix(): _sha(root / p) for p in FROZEN},
        "arms": {n: {"qwenCap": a.qwen_cap, "judgeCap": a.judge_cap, "env": dict(a.env),
                     "allCases": a.all_cases} for n, a in ARMS.items()}}
    if import_from is not None:
        files: dict[str, str] = {}
        for origin in sorted(import_from.rglob("*")):
            relative = origin.relative_to(import_from)
            if not origin.is_file() or relative.as_posix() in ("freeze.json", "report.json"):
                continue
            target = output / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(origin.read_bytes())
            files[relative.as_posix()] = _sha(target)
        payload["imported"] = {"from": import_from.relative_to(root).as_posix(),
                               "freezeSha256": _sha(import_from / "freeze.json"), "files": files}
    (output / "freeze.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return payload


def check_freeze(root: Path, output: Path) -> None:
    frozen = json.loads((output / "freeze.json").read_text("utf-8"))
    drift = [p for p, digest in frozen["hashes"].items() if _sha(root / p) != digest]
    if drift:
        raise ValueError(f"Inputs changed since the T159 E4 freeze: {drift}")


def arm_cases(root: Path, arm: E4Arm) -> list[dict[str, Any]]:
    base = baseline_rows(root)
    return [case for case in development_cases(root, root / SPLIT, include_behavior=True)
            if case["caseId"] in base
            and (arm.all_cases or routed_to_bookrag(base[case["caseId"]]))]


def run_arm(root: Path, output: Path, environment: Mapping[str, str], name: str
            ) -> dict[str, Any]:
    check_freeze(root, output)
    arm = ARMS[name]
    settings = make_deepseek_judge_settings(environment)
    manifest = judge_config_manifest(settings).model_dump(mode="json", by_alias=True)
    if manifest != json.loads((root / T151_SUMMARY).read_text("utf-8"))["judge"]:
        raise ValueError("Judge configuration differs from the one that scored the baseline")
    sink = output / name
    sink.mkdir(parents=True, exist_ok=True)
    done = {row["caseId"] for row in _rows(sink / "cases.jsonl")}
    cases = [case for case in arm_cases(root, arm) if case["caseId"] not in done]
    env = {**environment, **RANKING_ENV, **arm.env}
    journals = [root / p for p in (*JOURNALS, *EXTRA_JOURNALS)] + sorted(
        output.glob("*-budget*/attempts.jsonl"))
    responses = load_responses([p for p in journals if p.exists()])
    budget = CappedAnswerBudget(budget_directory(output, name), arm.qwen_cap)
    budget.workflow_limit = CASE_CALLS
    judge = CountedJudgeProvider(DeepSeekOpenAIChatClient(settings), cap=arm.judge_cap)
    counts: dict[str, Counter[str]] = defaultdict(Counter)
    stop = None
    with ExitStack() as resources:
        providers = counting(replaying(wrap_diagnostic_providers(
            resources.enter_context(build_query_providers(env, development_deep_thinking=True)),
            budget, allow_deep_thinking=True), responses), budget, counts)
        try:
            asyncio.run(_answer_rows(
                root, sink, env, providers, judge, budget, f"T159_E4_{name}", cases,
                router=RouterProfile.V4, arm=BookRAGAnswerProfile.PLAN_SOLVE_V1,
                force_bookrag=False))
        except (DiagnosticStop, ValueError, OSError) as exc:
            stop = budget.stop_reason or f"{type(exc).__name__}: {exc}"
    with (sink / "calls.jsonl").open("a", encoding="utf-8") as stream:
        for case_id, roles in counts.items():
            stream.write(json.dumps({"caseId": case_id, "calls": dict(roles)}) + "\n")
    summary = {"arm": name, "cases": len(cases) + len(done),
               "recorded": len(_rows(sink / "cases.jsonl")), "qwenCalls": budget.calls,
               "judgeCalls": judge.calls, "stopReason": stop, "judge": manifest}
    with (output / "runs.jsonl").open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(summary, ensure_ascii=False) + "\n")
    return summary


def budget_directory(output: Path, name: str) -> Path:
    """A fresh budget directory: ``DiagnosticBudget`` never reuses one (resumed arms)."""
    directory, suffix = output / f"{name}-budget", 2
    while directory.exists():
        directory, suffix = output / f"{name}-budget-{suffix}", suffix + 1
    return directory


def reconstruct_calls(base: Mapping[str, Mapping[str, Any]],
                      rows: Mapping[str, Mapping[str, Any]],
                      journal: Sequence[Mapping[str, Any]]) -> dict[str, dict[str, Any]]:
    """Logical calls of rows whose counter was lost (T159E, written before resuming).

    Router 1; planner 1 when retrieval went to BookRAG and the router plan was unusable (route
    fallback or an invalid plan in the saved router response); generation-side calls are the
    live journal calls for a BookRAG case and the baseline's for a Hybrid case (its retrieval and
    so its generation input are unchanged and replay, invisible to the journal)."""
    started = {str(r["call"]): r for r in journal if r.get("event") == "START"}
    roles: dict[str, Counter[str]] = defaultdict(Counter)
    router_text: dict[str, str] = {}
    for record in journal:
        start = started.get(str(record.get("call")))
        if record.get("event") != "FINISH" or start is None:
            continue
        case_id, role = str(start["caseId"]), str(start["role"])
        roles[case_id][role] += 1
        if role == "decision" and case_id not in router_text:
            router_text[case_id] = str(record.get("responseText") or "")
    result: dict[str, dict[str, Any]] = {}
    for case_id, row in rows.items():
        trace = (row.get("workflowResponse") or {}).get("trace") or {}
        fallback = (trace.get("routeDecision") or {}).get("fallbackCause") is not None
        _, plan = split_unified_plan(router_text.get(case_id, ""))
        bookrag = routed_to_bookrag(row)
        planner = int(bookrag and (fallback or plan is None))
        if bookrag:
            live = roles[case_id]
            generation = live["decision"] - 1 + live["fast"] + live["deep"]
        else:
            generation = baseline_calls(base[case_id]) - 1 - int(routed_to_bookrag(base[case_id]))
        result[case_id] = {"decision": 1, "planner": planner, "generation": max(generation, 0)}
    return result


def write_reconstructed(root: Path, output: Path, name: str) -> dict[str, int]:
    """Rebuild lost counts of an arm's rows from its first budget journal (offline)."""
    rows = {r["caseId"]: r for r in _rows(output / name / "cases.jsonl")}
    counted = {r["caseId"] for r in _rows(output / name / "calls.jsonl")}
    journal = _rows(output / f"{name}-budget" / "attempts.jsonl")
    missing = {case_id: row for case_id, row in rows.items() if case_id not in counted}
    rebuilt = reconstruct_calls(baseline_rows(root), missing, journal)
    with (output / name / "calls-reconstructed.jsonl").open("w", encoding="utf-8") as stream:
        for case_id, calls in sorted(rebuilt.items()):
            stream.write(json.dumps({"caseId": case_id, "calls": calls,
                                     "reconstructed": True}) + "\n")
    return {"rows": len(rows), "reconstructed": len(rebuilt)}


def compare_arm(base: Mapping[str, Mapping[str, Any]], arm_rows: Mapping[str, Mapping[str, Any]],
                calls: Mapping[str, Mapping[str, int]], stress: Mapping[str, str],
                ) -> dict[str, Any]:
    """The ADR-0111 E4 gate over every dev case (a case not re-run keeps its baseline row)."""
    every = sorted(base)
    candidate = {**base, **arm_rows}
    target = [i for i in every if base[i]["caseType"] in TARGET_TYPES or i in stress]
    direct = [i for i in every if base[i]["caseType"] == "DIRECT" and i not in stress]
    behavior = [i for i in every if base[i]["caseType"] not in GROUNDED_TYPES]

    def strict(rows: Mapping[str, Mapping[str, Any]], group: Sequence[str]) -> float:
        return sum(_strict(rows[i]) for i in group) / len(group) if group else 0.0

    def matched(rows: Mapping[str, Mapping[str, Any]]) -> int:
        return sum(bool(rows[i].get("behaviorMatched")) for i in behavior)

    def total(i: str) -> int:
        return sum(calls[i].values()) if i in arm_rows and i in calls else baseline_calls(base[i])

    def pre_generation(i: str) -> int:
        if i in arm_rows and i in calls:
            return int(calls[i].get("decision", 0) + calls[i].get("planner", 0))
        return 1 + int(routed_to_bookrag(base[i]))

    base_calls = sum(baseline_calls(base[i]) for i in every) / len(every)
    cand_calls = sum(total(i) for i in every) / len(every)
    base_errors = sum(plan_errors(base[i]) for i in every)
    cand_errors = sum(plan_errors(candidate[i]) for i in every)
    reduction = (base_calls - cand_calls) / base_calls if base_calls else 0.0
    checks = {
        "devNotLower": strict(candidate, every) >= strict(base, every) - MAX_DROP,
        "targetNotLower": strict(candidate, target) >= strict(base, target) - MAX_DROP,
        "directNotLower": strict(candidate, direct) >= strict(base, direct),
        "behaviorNotLower": matched(candidate) >= matched(base),
        "efficiency": reduction >= MIN_CALL_REDUCTION or (
            base_errors > 0 and (base_errors - cand_errors) / base_errors >= MIN_ERROR_REDUCTION),
    }
    reran = sorted(arm_rows)
    return {
        "rerunCases": len(reran), "devCases": len(every),
        "strictDev": {"base": strict(base, every), "candidate": strict(candidate, every)},
        "strictTarget": {"base": strict(base, target), "candidate": strict(candidate, target)},
        "strictDirect": {"base": strict(base, direct), "candidate": strict(candidate, direct)},
        "behaviorMatched": {"base": matched(base), "candidate": matched(candidate)},
        "winsLosses": [sum(_strict(arm_rows[i]) > _strict(base[i]) for i in reran),
                       sum(_strict(arm_rows[i]) < _strict(base[i]) for i in reran)],
        "callsPerQuestion": {"base": round(base_calls, 4), "candidate": round(cand_calls, 4),
                             "reduction": round(reduction, 4)},
        "preGenerationCallsPerQuestion": {
            "base": round(sum(1 + int(routed_to_bookrag(base[i])) for i in every) / len(every), 4),
            "candidate": round(sum(pre_generation(i) for i in every) / len(every), 4)},
        "plannerSkipped": sum(1 for i in reran if i in calls and calls[i].get("planner", 0) == 0
                              and routed_to_bookrag(arm_rows[i])),
        "routerPlannerErrors": {"base": base_errors, "candidate": cand_errors},
        "routeAgreement": round(sum(_route(arm_rows[i]) == _route(base[i]) for i in reran)
                                / len(reran), 4) if reran else None,
        "checks": checks, "pass": all(checks.values()),
    }


def report(root: Path, output: Path) -> dict[str, Any]:
    base = baseline_rows(root)
    stress = stress_categories(root)
    arms = {}
    for name in ARMS:
        rows = {r["caseId"]: r for r in _rows(output / name / "cases.jsonl")}
        counted = {r["caseId"]: r["calls"] for r in _rows(output / name / "calls.jsonl")}
        rebuilt = {r["caseId"]: r["calls"]
                   for r in _rows(output / name / "calls-reconstructed.jsonl")}
        calls = {**rebuilt, **counted}  # the live counter wins where both exist
        if rows:
            arms[name] = {**compare_arm(base, rows, calls, stress),
                          "reconstructedCallCases": len(set(rebuilt) - set(counted))}
    result = {"schemaVersion": "t159-e4-report-v1", "baselineRows": len(base), "arms": arms}
    (output / "report.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n",
                                        encoding="utf-8")
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("freeze", "plan", "preflight", "run", "reconstruct",
                                         "report"))
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--arm", choices=sorted(ARMS))
    parser.add_argument("--import-from", type=Path, help="Interrupted freeze to import")
    parser.add_argument("--confirm-live-api", action="store_true")
    args = parser.parse_args()
    root = Path.cwd().resolve()
    output = args.output_dir.resolve()
    if args.mode == "freeze":
        source = args.import_from.resolve() if args.import_from else None
        print(json.dumps(freeze(root, output, source)["arms"], indent=1))
        return
    if args.mode == "reconstruct":
        if args.arm is None:
            raise SystemExit("reconstruct needs --arm")
        print(json.dumps(write_reconstructed(root, output, args.arm)))
        return
    if args.mode == "plan":
        print(json.dumps({name: len(arm_cases(root, arm)) for name, arm in ARMS.items()}))
        return
    if args.mode == "report":
        print(json.dumps(report(root, output), indent=1, ensure_ascii=False)[:6000])
        return
    from dotenv import load_dotenv

    load_dotenv(root / ".env", override=False)  # Runtime only; credentials are never logged.
    environment = dict(os.environ)
    if args.mode == "preflight":
        print(json.dumps(preflight(environment), indent=1, ensure_ascii=False))
        return
    if not args.confirm_live_api or args.arm is None:
        raise SystemExit("Live T159 E4 runs need --arm and --confirm-live-api")
    preflight(environment)
    print(json.dumps(run_arm(root, output, environment, args.arm), ensure_ascii=False))


if __name__ == "__main__":
    main()
