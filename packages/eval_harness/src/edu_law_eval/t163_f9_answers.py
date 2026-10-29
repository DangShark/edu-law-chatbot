"""T163F F9: answers of both branches on every gold-Hierarchical case (ADR-0115).

User 25/10: the retrieval gate is measured on the 172 gold-Hierarchical cases of dev and
held-out; if the text-free branch still trails Hybrid on recall, the value of the graph is
measured at the answer step (relations between evidence, R2/R3, a shorter context). Budget
limits were lifted by the user; each arm still has a hard cap and a judge ledger.

Arms, both forced on the branch (``retrieval_route``) as in T163D, router V7 deciding only
GENERAL_LLM/clarification, Plan-and-Solve OFF:

- ``HYBRID_F``: the Hybrid branch (dense + BM25 + RRF) with the current shared pipeline;
- ``HIER_F``: the text-free Hierarchical branch, configuration v14 (GRAPH_NATIVE_V1, Qwen
  concept and Article choice, A1–A3 anchors) with the Graph v3 evidence map.

Hybrid is re-run, not reused from T163D: the shared generation fix (documentCoverage) changed
both branches. ``HIER_F`` replays the router/clarification responses of ``HYBRID_F`` and the
plans of the retrieval measurement, so both arms see one routing decision and one plan.
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from contextlib import ExitStack
from dataclasses import replace
from pathlib import Path
from typing import Any, cast

from edu_law_rag.providers.chat import DeepSeekOpenAIChatClient
from edu_law_rag.providers.query_factory import QueryChatClient, build_query_providers
from edu_law_rag.workflow.contracts import Route
from edu_law_rag.workflow.evidence_selection import ReasoningMode
from edu_law_rag.workflow.runtime import build_workflow_runtime

from edu_law_eval.answer_judge import AnswerJudge
from edu_law_eval.benchmark_paths import BENCHMARK_V2_1, BENCHMARK_V2_1_SPLIT
from edu_law_eval.development_quality_check import run_candidate_answer_case
from edu_law_eval.diagnostic_budget import (
    DiagnosticBudget,
    DiagnosticStop,
    append_receipt,
    wrap_diagnostic_providers,
)
from edu_law_eval.judge_provider import judge_config_manifest, make_deepseek_judge_settings
from edu_law_eval.t140_dev_answer import _strict
from edu_law_eval.t145_adaptive_dev import preflight
from edu_law_eval.t153_g3_offline import load_responses
from edu_law_eval.t163_dev_live import COMMON_ENV, LedgerJudge, ReplayThenLive, _metrics
from edu_law_eval.t163_native_offline import ENVIRONMENT as NATIVE_ENV
from edu_law_eval.t163_native_offline import budget_quality, gold_hierarchical

# F9 was frozen on v2.1 (freeze.json); it stays pinned there after the move to v2.2.
DATASET, SPLIT = Path(BENCHMARK_V2_1), Path(BENCHMARK_V2_1_SPLIT)

OUTPUT = Path("tmp/t163/f9-v2.1")
# The answers measured on benchmark v2 (25–26/10) that the v2.1 re-score carries over.
V2_OUTPUT = Path("tmp/t163/f9")
V2_DATASET = Path("data/benchmarks/edu-law-benchmark-v2.json")
# Fields the judge or the retrieval score reads; a v2.1 case equal on all of them keeps its row.
JUDGED_FIELDS = ("question", "userContext", "caseType", "applicability", "referenceAnswer",
                 "requiredClaims", "prohibitedClaims", "missingInformation", "evidence")
NATIVE_V14 = {
    **NATIVE_ENV,
    "ADAPTIVE_CONCEPT_ALIASES": "data/indexes/concept-aliases-v1-20261026",
    "ADAPTIVE_CONCEPT_SELECTION": "QWEN_V1",
    "ADAPTIVE_GT_LINK_REPAIR": "data/indexes/gt-link-repair-v1-20261026",
    "ADAPTIVE_HIERARCHY_ORDER": "RELEVANCE_V1",
    "ADAPTIVE_CONCEPT_ALIAS_SCOPE": "CANDIDATES",
    "ADAPTIVE_ARTICLE_SELECTION": "QWEN_V1",
    "ADAPTIVE_GRAPH_NATIVE_PACK": "ANCHORED_V1",
}
ARMS: dict[str, tuple[Route, Mapping[str, str], tuple[str, ...]]] = {
    # name -> (forced route, environment, earlier arms whose journals are replayed)
    "HYBRID_F": (Route.HYBRID_RAG, COMMON_ENV, ()),
    "HIER_F": (Route.HIERARCHICAL_RAG, NATIVE_V14, ("HYBRID_F",)),
}
CAPS = {"HYBRID_F": (1200, 400), "HIER_F": (1800, 400)}  # (Qwen, judge) per arm
CASE_CALLS = 30
# Plans, concept and Article choices of the retrieval measurement (T163F F7b/F7c).
RETRIEVAL_JOURNALS = (
    "tmp/t163/d/dev/HIER_A2/*/budget-*/attempts.jsonl",
    "tmp/t163/f/native-v4-ab-dev.budget/attempts.jsonl",
    "tmp/t163/f/native-v8-abg-dev.budget/attempts.jsonl",
    "tmp/t163/f/native-v11-art2-dev.budget/attempts.jsonl",
    "tmp/t163/f/native-v11-all.budget/attempts.jsonl",
    "tmp/t163/f/native-v14-anchored-all.budget/attempts.jsonl",
)
FROZEN = (DATASET.as_posix(), SPLIT.as_posix(),
          "packages/rag_engine/src/edu_law_rag/workflow/grounded.py",
          "packages/rag_engine/src/edu_law_rag/workflow/engine.py",
          "packages/rag_engine/src/edu_law_rag/workflow/runtime.py",
          "packages/rag_engine/src/edu_law_rag/retrieval/bookrag/graph_anchors.py",
          "packages/rag_engine/src/edu_law_rag/retrieval/bookrag/article_selection.py",
          "packages/rag_engine/src/edu_law_rag/retrieval/bookrag/bookindex.py")


def _gold(root: Path) -> list[dict[str, Any]]:
    return gold_hierarchical(root, "all", dataset=DATASET, split_path=SPLIT)


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_freeze(root: Path, output: Path) -> None:
    """The first run writes ``freeze.json``; later runs (resumes) must see the same inputs."""
    hashes = {p: _sha(root / p) for p in FROZEN}
    frozen = output / "freeze.json"
    if not frozen.exists():
        output.mkdir(parents=True, exist_ok=True)
        frozen.write_text(json.dumps({"hashes": hashes}, indent=1) + "\n", "utf-8")
        return
    drift = [p for p, h in json.loads(frozen.read_text("utf-8"))["hashes"].items()
             if hashes.get(p) != h]
    if drift:
        raise SystemExit(f"Inputs changed since the F9 freeze: {drift}")


def _journals(root: Path, patterns: Sequence[str]) -> list[Path]:
    return [p for pattern in patterns for p in sorted(root.glob(pattern))]


def rows_of(output: Path, arm: str) -> dict[str, dict[str, Any]]:
    sink = output / arm / "rows.jsonl"
    if not sink.exists():
        return {}
    return {r["caseId"]: r for r in map(json.loads, sink.read_text("utf-8").splitlines()) if r}


def run_arm(root: Path, output: Path, name: str, environment: Mapping[str, str],
            case_ids: set[str] | None = None, *, arm: str | None = None,
            reasoning_mode: ReasoningMode | None = None,
            replay_patterns: Sequence[str] | None = None) -> dict[str, Any]:
    """``arm`` names the ARMS entry when the output directory ``name`` differs (DEEP arms);
    ``replay_patterns`` replaces the default journals (no answer-generation calls for DEEP)."""
    route, env_arm, replay_from = ARMS[arm or name]
    check_freeze(root, output)
    directory = output / name
    directory.mkdir(parents=True, exist_ok=True)
    done = rows_of(output, name)
    cases = [c for c in _gold(root) if c["caseId"] not in done
             and (case_ids is None or c["caseId"] in case_ids)]
    prior = sum(sum(1 for line in j.read_text("utf-8").splitlines() if '"event": "START"' in line)
                for j in directory.glob("budget-*/attempts.jsonl"))
    qwen_cap, judge_cap = CAPS[name]
    budget = DiagnosticBudget(directory / f"budget-{len(list(directory.glob('budget-*')))}",
                              "DEVELOPMENT", prior_calls=prior)
    budget.cap, budget.workflow_limit = qwen_cap, CASE_CALLS
    if replay_patterns is not None:
        patterns = list(replay_patterns)
    else:
        patterns = [*RETRIEVAL_JOURNALS] if (arm or name) == "HIER_F" else []
        patterns += [f"{output.relative_to(root).as_posix()}/{source}/budget-*/attempts.jsonl"
                     for source in (*replay_from, name)]
    responses = load_responses(_journals(root, patterns), ordered=True)
    env = {**environment, **env_arm}
    judge_settings = make_deepseek_judge_settings(environment)
    judge_provider = LedgerJudge(DeepSeekOpenAIChatClient(judge_settings),
                                 directory / "judge.jsonl", judge_cap)
    stop: str | None = None
    with ExitStack() as resources:
        live = wrap_diagnostic_providers(
            resources.enter_context(build_query_providers(env, development_deep_thinking=True)),
            budget, allow_deep_thinking=True)

        def wrap(client: Any) -> QueryChatClient:
            return cast(QueryChatClient, ReplayThenLive(client, responses))

        providers = replace(live, decision=wrap(live.decision), planner=wrap(live.planner),
                            deep=wrap(live.deep), fast=wrap(live.fast))
        runtime = build_workflow_runtime(root, env, providers=providers)
        judge = AnswerJudge(judge_provider, runtime.sources)

        async def answer_all() -> None:
            for index, case in enumerate(cases, 1):
                before = (budget.calls, judge_provider.calls)
                budget.begin(str(case["caseId"]), name)
                try:
                    row = await run_candidate_answer_case(runtime=runtime, judge=judge,
                                                          case=case, retrieval_route=route,
                                                          reasoning_mode=reasoning_mode)
                finally:
                    budget.end()
                append_receipt(directory / "rows.jsonl", {
                    "method": name, "reasoningTypeGold": case["reasoning"]["type"],
                    "qwenCalls": budget.calls - before[0],
                    "judgeCalls": judge_provider.calls - before[1], **row})
                print(f"{name} {len(done) + index}/{len(done) + len(cases)} {case['caseId']} "
                      f"{row['actualResponseType']} strict={_strict(row)} "
                      f"qwen={budget.calls}/{qwen_cap} judge={judge_provider.calls}/{judge_cap}",
                      flush=True)
                if budget.stop_reason:
                    raise DiagnosticStop(budget.stop_reason)

        try:
            asyncio.run(answer_all())
        except (DiagnosticStop, OSError) as exc:
            stop = budget.stop_reason or f"{type(exc).__name__}: {exc}"
        finally:
            runtime.close()
    receipt = {"arm": name, "written": len(rows_of(output, name)), "stopReason": stop,
               "qwenCalls": budget.calls, "judgeCalls": judge_provider.calls,
               "replayHits": {role: getattr(getattr(providers, role), "hits", 0)
                              for role in ("decision", "planner", "deep", "fast")},
               "judge": judge_config_manifest(judge_settings).model_dump(mode="json",
                                                                         by_alias=True)}
    append_receipt(directory / "segments.jsonl", receipt)
    return receipt


def rescore_plan(old: Mapping[str, Mapping[str, Any]],
                 new: Sequence[Mapping[str, Any]]) -> dict[str, str]:
    """caseId -> REUSE (gold unchanged), REJUDGE (same question, new gold) or REGENERATE."""
    plan: dict[str, str] = {}
    for case in new:
        before = old.get(str(case["caseId"]))
        if before is None or before["question"] != case["question"]:
            plan[str(case["caseId"])] = "REGENERATE"
        elif all(before.get(key) == case.get(key) for key in JUDGED_FIELDS):
            plan[str(case["caseId"])] = "REUSE"
        else:
            plan[str(case["caseId"])] = "REJUDGE"
    return plan


def rescore_arm(root: Path, output: Path, name: str,
                environment: Mapping[str, str]) -> dict[str, Any]:
    """User 26/10: answers of unchanged cases are reused; cases whose gold the v2.1 audit fixed
    are judged again on the stored answer, and a case whose question changed is answered anew."""
    from edu_law_rag.workflow.runtime import bookrag_sources

    from edu_law_eval.development_quality_check import evidence_requirement_groups
    from edu_law_eval.retrieval_comparison import visible_context
    from edu_law_eval.retrieval_scoring import score_retrieval_case
    from edu_law_eval.t161_judge_drift import judge_input

    check_freeze(root, output)
    old = {r["caseId"]: r for r in json.loads((root / V2_DATASET).read_text("utf-8"))}
    cases = {c["caseId"]: c for c in _gold(root)}
    plan = rescore_plan(old, list(cases.values()))
    stored = rows_of(root / V2_OUTPUT, name)
    directory = output / name
    directory.mkdir(parents=True, exist_ok=True)
    done = rows_of(output, name)
    judge_settings = make_deepseek_judge_settings(environment)
    judge_provider = LedgerJudge(DeepSeekOpenAIChatClient(judge_settings),
                                 directory / "judge.jsonl", CAPS[name][1])
    sources = bookrag_sources(root)
    judge = AnswerJudge(judge_provider, sources)
    for case_id, action in plan.items():
        if case_id in done or action == "REGENERATE":
            continue
        row = dict(stored[case_id])
        if action == "REJUDGE":
            from edu_law_rag.retrieval.contracts import Evidence

            case = cases[case_id]
            before = judge_provider.calls
            row["judgeScore"] = judge.evaluate(judge_input(case, row)).model_dump(
                mode="json", by_alias=True)
            evidence = tuple(Evidence.model_validate(e) for e in row.get("finalContext") or ())
            row["retrievalScore"] = score_retrieval_case(
                evidence_requirement_groups(case), visible_context(evidence, sources),
                evaluate_precision=True).model_dump(mode="json", by_alias=True)
            row["judgeCalls"] = judge_provider.calls - before
            row["reasoningTypeGold"] = case["reasoning"]["type"]
        append_receipt(directory / "rows.jsonl", {**row, "v2_1Rescore": action})
    regenerate = {case_id for case_id, action in plan.items() if action == "REGENERATE"}
    if regenerate - set(done):
        receipt = run_arm(root, output, name, environment, regenerate)
    else:
        receipt = {"arm": name, "written": len(rows_of(output, name))}
    actions = dict(sorted(Counter(plan.values()).items()))
    append_receipt(directory / "rescore.jsonl", {"arm": name, "plan": actions,
                                                 "rejudgeCalls": judge_provider.calls,
                                                 "regenerated": sorted(regenerate)})
    return {**receipt, "plan": actions}


DEEP_OUTPUT = Path("tmp/t163/f9-deep")


def answered_deep(row: Mapping[str, Any]) -> bool:
    """The answer step of a stored row ran in DEEP mode (from its trace)."""
    trace = json.dumps((row.get("workflowResponse") or {}).get("trace") or {})
    return '"reasoningMode": "DEEP"' in trace


def deep_arm(root: Path, name: str, environment: Mapping[str, str]) -> dict[str, Any]:
    """Both branches answer in DEEP (thinking) mode, so the comparison is not a thinking effect.

    Rows of the v2.1 run that already answered in DEEP are reused; the other cases run again
    with DEEP forced. Answer-generation calls are never replayed (the replay key does not carry
    the role, so a FAST answer could come back), only retrieval-planning journals."""
    output = (root / DEEP_OUTPUT).resolve()
    check_freeze(root, output)
    stored = rows_of(root / OUTPUT, name)
    directory = output / name
    directory.mkdir(parents=True, exist_ok=True)
    done = rows_of(output, name)
    rerun = set()
    for case_id, row in stored.items():
        if case_id in done:
            continue
        if answered_deep(row):
            append_receipt(directory / "rows.jsonl", {**row, "deepRescore": "REUSE"})
        else:
            rerun.add(case_id)
    patterns = [*RETRIEVAL_JOURNALS] if name == "HIER_F" else []
    receipt: dict[str, Any] = {"arm": name}
    if rerun - set(done):
        receipt = run_arm(root, output, name, environment, rerun - set(done),
                          reasoning_mode=ReasoningMode.DEEP, replay_patterns=patterns)
    append_receipt(directory / "deep.jsonl", {"arm": name, "rerun": sorted(rerun)})
    return {**receipt, "reused": len(stored) - len(rerun), "rerun": len(rerun)}


def _context(row: Mapping[str, Any], gold: set[str]) -> dict[str, float]:
    units = [({e["nodeId"], *e.get("coveredNodeIds", [])}, len(e["text"].encode("utf-8")))
             for e in row.get("finalContext") or []]
    quality = budget_quality(gold, units, (10**9,))[str(10**9)]
    return {"bytes": sum(size for _, size in units), "units": len(units),
            "recall": quality["R"], "precision": quality["P"], "f1": quality["F1"]}


def report(root: Path, output: Path) -> dict[str, Any]:
    cases = {c["caseId"]: c for c in _gold(root)}
    split = json.loads((root / SPLIT).read_text("utf-8"))
    dev = set(split["devCaseIds"])
    arms = {name: rows_of(output, name) for name in ARMS}
    common = sorted(set.intersection(*(set(r) for r in arms.values())) & set(cases))
    summary: dict[str, Any] = {"schemaVersion": "t163f-f9-report-v1", "cases": len(common),
                               "arms": {}, "paired": {}}
    for name, rows in arms.items():
        groups: dict[str, list[Mapping[str, Any]]] = defaultdict(list)
        contexts: dict[str, list[dict[str, float]]] = defaultdict(list)
        for case_id in common:
            row, case = rows[case_id], cases[case_id]
            gold = {e["nodeId"] for e in case["evidence"]}
            side = "dev" if case_id in dev else "heldout"
            for key in ("ALL", case["reasoning"]["type"], side):
                groups[key].append(row)
                contexts[key].append(_context(row, gold))
        summary["arms"][name] = {
            key: {**_metrics(rows_), "context": {
                k: round(sum(c[k] for c in contexts[key]) / len(contexts[key]), 4)
                for k in ("bytes", "units", "recall", "precision", "f1")}}
            for key, rows_ in sorted(groups.items())}
    wins: dict[str, list[int]] = defaultdict(lambda: [0, 0, 0])
    for case_id in common:
        kind = cases[case_id]["reasoning"]["type"]
        hier, hyb = _strict(arms["HIER_F"][case_id]), _strict(arms["HYBRID_F"][case_id])
        slot = 0 if hier > hyb else 1 if hier < hyb else 2
        for key in ("ALL", kind):
            wins[key][slot] += 1
    summary["paired"] = {k: {"hierWins": v[0], "hybridWins": v[1], "ties": v[2]}
                         for k, v in sorted(wins.items())}
    (output / "report.json").write_bytes(
        (json.dumps(summary, ensure_ascii=False, indent=1) + "\n").encode("utf-8"))
    return summary


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m edu_law_eval.t163_f9_answers")
    parser.add_argument("mode", choices=("run", "rescore", "deep", "report", "deep-report"))
    parser.add_argument("--arm", choices=list(ARMS))
    parser.add_argument("--confirm-live-api", action="store_true")
    args = parser.parse_args(argv)
    root = Path.cwd().resolve()
    output = (root / OUTPUT).resolve()
    if args.mode in ("report", "deep-report"):
        summary = report(root, output if args.mode == "report" else (root / DEEP_OUTPUT).resolve())
        print(json.dumps({"cases": summary["cases"], "paired": summary["paired"].get("ALL"),
                          "ALL": {k: v["ALL"] for k, v in summary["arms"].items()}},
                         ensure_ascii=False, indent=1))
        return 0
    if not args.confirm_live_api or args.arm is None:
        raise SystemExit("F9 runs require --arm and --confirm-live-api")
    from dotenv import load_dotenv

    load_dotenv(root / ".env", override=False)  # credentials are never logged
    environment = dict(os.environ)
    preflight({**environment, **COMMON_ENV})
    if args.mode == "deep":
        print(json.dumps(deep_arm(root, args.arm, environment), ensure_ascii=False, default=str))
        return 0
    if args.mode == "rescore":
        print(json.dumps(rescore_arm(root, output, args.arm, environment), ensure_ascii=False,
                         default=str))
        return 0
    receipt = run_arm(root, output, args.arm, environment)
    print(json.dumps({k: receipt[k] for k in ("arm", "written", "stopReason", "qwenCalls",
                                              "judgeCalls", "replayHits")}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
