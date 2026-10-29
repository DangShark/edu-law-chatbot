"""T164 Q4: thinking × Plan-and-Solve × worked examples at the answer step (ADR-0116 §5).

Every arm answers the same gold-routed cases of benchmark v2.2 (oracle route = gold
``expectedRoute``; router V7 still decides GENERAL_LLM/clarification) with the same retrieval:
Hybrid is deterministic and the Hierarchical branch (the T164 configuration that passed the
retrieval gate) replays its planner, concept, Article and facet choices. Only the answer step
differs:

- ``FAST``: no thinking; ``DEEP``: thinking forced;
- ``DEEP_PS``: DEEP + Plan-and-Solve for router reasoning types R1–R5 (both branches);
- ``DEEP_ICL``: DEEP + the worked examples (both branches);
- ``DEEP_PS_ICL``: both.

An arm replays only the retrieval/router journals and its own journal: the replay key holds
messages and schema, not the role or the thinking mode, so another arm's answers could come
back for identical messages (T163F v12 trap). The report pairs every arm with ``DEEP``.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from contextlib import ExitStack
from dataclasses import replace
from math import comb
from pathlib import Path
from typing import Any, cast

from edu_law_rag.providers.chat import DeepSeekOpenAIChatClient
from edu_law_rag.providers.query_factory import QueryChatClient, build_query_providers
from edu_law_rag.workflow.answer_augmentation import ICL_V1_SHA256
from edu_law_rag.workflow.contracts import Route
from edu_law_rag.workflow.evidence_selection import ReasoningMode
from edu_law_rag.workflow.runtime import build_workflow_runtime

from edu_law_eval.answer_judge import AnswerJudge
from edu_law_eval.benchmark_paths import (
    BENCHMARK_V2_2,
    BENCHMARK_V2_2_SPLIT,
    BENCHMARK_V2_3,
    BENCHMARK_V2_3_SPLIT,
)
from edu_law_eval.context_oracle import OracleContext, gold_complete, presentation_for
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
from edu_law_eval.t163_dev_live import LedgerJudge, ReplayThenLive, _metrics
from edu_law_eval.t163_f9_answers import NATIVE_V14, RETRIEVAL_JOURNALS

DATASET, SPLIT = Path(BENCHMARK_V2_2), Path(BENCHMARK_V2_2_SPLIT)
OUTPUT = Path("tmp/t164/q4")
# The configuration that passed the T164 retrieval gate (receipt tmp/t164/native-p4c.json).
T164_HIERARCHICAL = {
    **NATIVE_V14,
    "ADAPTIVE_GT_LINK_REPAIR": "data/indexes/gt-link-repair-v2-20261026",
    "ADAPTIVE_GRAPH_WALK": "ANCHORS_COMPACT_V1",
    "ADAPTIVE_GRAPH_DEFINES": "V1",
    "ADAPTIVE_CONCEPT_EQUIVALENCE": "data/indexes/concept-equivalence-v1-20261026",
    "ADAPTIVE_RULE_FACETS": "QWEN_V1",
}
JOURNALS = (*RETRIEVAL_JOURNALS,
            "tmp/t164/native-p1.budget/attempts.jsonl",
            "tmp/t164/native-p1b.budget/attempts.jsonl",
            "tmp/t164/native-p4.budget/attempts.jsonl",
            "tmp/t164/router-v7.budget/attempts.jsonl",
            "tmp/t164/router-v7b.budget/attempts.jsonl")
# The retrieval chosen after the T164 gate (user 27/10): equivalence v3 (v2-verified minus the
# three audit-false links) and P5 on every walked Article; receipt tmp/t164/native-v3-p5v2.json.
# Held-out confirmation of the answer policy runs on it, in its own output folder.
FINAL_HIERARCHICAL = {
    **T164_HIERARCHICAL,
    "ADAPTIVE_GRAPH_WALK": "ANCHORS_COMPACT_V2",
    "ADAPTIVE_CONCEPT_EQUIVALENCE": "data/indexes/concept-equivalence-v3-20261027",
}
FINAL_JOURNALS = (*JOURNALS,
                  "tmp/t164/native-noeq.budget/attempts.jsonl",
                  "tmp/t164/native-v2v.budget/attempts.jsonl")
# The promoted configuration (T164-R, user 28/10): the curated r2 data releases and Qwen's
# evidence-set choice (QWEN_V2) on benchmark v2.3; retrieval receipt tmp/t164/r2/hier-b2.json.
R2_HIERARCHICAL = {
    **FINAL_HIERARCHICAL,
    "ADAPTIVE_RULE_GRAPH_BUNDLE": "data/indexes/legal-rule-graph-v1-curated-r2-20261028",
    "ADAPTIVE_GRAPH_V3_RELEASE": "data/indexes/legal-rule-graph-v3-curated-r2-20261028",
    "ADAPTIVE_GT_LINK_REPAIR": "data/indexes/gt-link-repair-v3-curated-r2-20261028",
    "ADAPTIVE_CONCEPT_ALIASES": "data/indexes/concept-aliases-v2-curated-r2-20261028",
    "ADAPTIVE_CONCEPT_EQUIVALENCE": "data/indexes/concept-equivalence-v3-curated-r2-20261028",
    "ADAPTIVE_EVIDENCE_SET": "QWEN_V2",
}
R2_JOURNALS = (*FINAL_JOURNALS,
               "tmp/t164/r23/hier.budget/attempts.jsonl",
               "tmp/t164/r23/hybrid.budget/attempts.jsonl",
               "tmp/t164/r2/hier.budget/attempts.jsonl",
               "tmp/t164/r2/hier-b2.budget/attempts.jsonl")
RETRIEVALS: dict[str, tuple[Path, Mapping[str, str], tuple[str, ...]]] = {
    "q4": (OUTPUT, T164_HIERARCHICAL, JOURNALS),
    "final": (Path("tmp/t164/q4-final"), FINAL_HIERARCHICAL, FINAL_JOURNALS),
    "r2": (Path("tmp/t164/r2-answers"), R2_HIERARCHICAL, R2_JOURNALS),
}
# Benchmark of each retrieval; the earlier ones stay on v2.2 so their freezes still resume.
DATASETS = {"r2": (Path(BENCHMARK_V2_3), Path(BENCHMARK_V2_3_SPLIT))}
# The worked examples are locked OFF on the control arms, never left to the environment.
ARMS: dict[str, tuple[ReasoningMode, Mapping[str, str]]] = {
    "FAST": (ReasoningMode.FAST, {"ADAPTIVE_ICL_GATE": "OFF"}),
    "DEEP": (ReasoningMode.DEEP, {"ADAPTIVE_ICL_GATE": "OFF"}),
    "DEEP_PS": (ReasoningMode.DEEP, {"ADAPTIVE_PLAN_SOLVE_GATE": "REASONING_R_V1",
                                     "ADAPTIVE_ICL_GATE": "OFF"}),
    "DEEP_ICL": (ReasoningMode.DEEP, {"ADAPTIVE_ICL_GATE": "ALL_V1"}),
    "DEEP_PS_ICL": (ReasoningMode.DEEP, {"ADAPTIVE_PLAN_SOLVE_GATE": "REASONING_R_V1",
                                         "ADAPTIVE_ICL_GATE": "ALL_V1"}),
    # Q5 (user 27/10, mentor's suggestion): does the relation block help? NOMAP drops the Graph
    # v3 block of the Hierarchical branch (Hybrid as DEEP: its flips are the noise floor);
    # RELMAP sends the Graph/Tree/Link block on both branches.
    "DEEP_NOMAP": (ReasoningMode.DEEP, {"ADAPTIVE_ICL_GATE": "OFF",
                                        "ADAPTIVE_BOOKRAG_ANSWER_PROFILE": "LEGACY",
                                        "ADAPTIVE_RELATION_MAP": "OFF"}),
    "DEEP_RELMAP": (ReasoningMode.DEEP, {"ADAPTIVE_ICL_GATE": "OFF",
                                         "ADAPTIVE_RELATION_MAP": "ALL_V1"}),
    # 2×2 (user 27/10): DEEP on the other branch than the gold route; paired with DEEP it gives
    # Hybrid on Hierarchical-gold questions and Hierarchical on Hybrid-gold questions.
    "DEEP_SWAP": (ReasoningMode.DEEP, {"ADAPTIVE_ICL_GATE": "OFF"}),
    # T164-R context oracle (user 27/10): DEEP on the replayed DEEP context, gold-complete
    # gold-Hierarchical cases only, presented gold-only or gold-first (``context_oracle``).
    "ORACLE_GOLD_ONLY": (ReasoningMode.DEEP, {"ADAPTIVE_ICL_GATE": "OFF"}),
    "ORACLE_GOLD_FIRST": (ReasoningMode.DEEP, {"ADAPTIVE_ICL_GATE": "OFF"}),
}
SWAPPED = frozenset({"DEEP_SWAP"})
ORACLE = {"ORACLE_GOLD_ONLY": OracleContext.GOLD_ONLY,
          "ORACLE_GOLD_FIRST": OracleContext.GOLD_FIRST}
# The Hierarchical retrieval of Hybrid-gold questions was measured in Q3-C on the Q4 retrieval.
SWAP_JOURNALS = ("tmp/t164/native-q3c-hier.budget/attempts.jsonl",
                 "tmp/t164/native-q3c-hybrid.budget/attempts.jsonl")
CASE_CALLS = 30
ROUTES = {"HYBRID_RAG": Route.HYBRID_RAG, "HIERARCHICAL_RAG": Route.HIERARCHICAL_RAG}


def population(root: Path, side: str, retrieval: str = "q4",
               gold_route: str | None = None) -> list[dict[str, Any]]:
    """Gold-routed cases with evidence on ``side`` (dev, heldout or all), in split order, of
    the retrieval's benchmark; ``gold_route`` keeps one branch's gold cases."""
    dataset, split_path = DATASETS.get(retrieval, (DATASET, SPLIT))
    rows = {r["caseId"]: r for r in json.loads((root / dataset).read_text("utf-8"))}
    split = json.loads((root / split_path).read_text("utf-8"))
    keys = {"dev": ("devCaseIds",), "heldout": ("heldOutCaseIds",),
            "all": ("devCaseIds", "heldOutCaseIds")}[side]
    routes = set(ROUTES) if gold_route is None else {gold_route}
    return [rows[c] for key in keys for c in split[key]
            if rows[c]["reasoning"].get("expectedRoute") in routes and rows[c]["evidence"]]


def route_for(name: str, expected: str) -> Route:
    """The gold route, or for a swapped arm the other branch."""
    if name not in SWAPPED:
        return ROUTES[expected]
    return Route.HIERARCHICAL_RAG if expected == "HYBRID_RAG" else Route.HYBRID_RAG


def rows_of(directory: Path) -> dict[str, dict[str, Any]]:
    sink = directory / "rows.jsonl"
    if not sink.exists():
        return {}
    return {r["caseId"]: r for r in map(json.loads, sink.read_text("utf-8").splitlines()) if r}


def freeze(name: str, retrieval: str = "q4") -> dict[str, Any]:
    """What an arm's answers depend on: its mode, its gates, the examples, the retrieval."""
    mode, env_arm = ARMS[name]
    return {"mode": mode.value, "gates": dict(sorted(env_arm.items())),
            "iclSha256": ICL_V1_SHA256 if env_arm.get("ADAPTIVE_ICL_GATE") == "ALL_V1" else None,
            "hierarchical": dict(sorted(RETRIEVALS[retrieval][1].items())),
            **({"retrieval": retrieval} if retrieval != "q4" else {}),
            **({"route": "SWAPPED"} if name in SWAPPED else {}),
            **({"oracleContext": ORACLE[name].value} if name in ORACLE else {})}


def check_freeze(directory: Path, name: str, retrieval: str = "q4") -> None:
    """The first segment writes ``freeze.json``; a resume must see the same arm definition and,
    for an ICL arm, the same approved examples (hash)."""
    current = freeze(name, retrieval)
    path = directory / "freeze.json"
    if not path.exists():
        path.write_text(json.dumps(current, ensure_ascii=False, indent=1) + "\n", "utf-8")
        return
    if json.loads(path.read_text("utf-8")) != current:
        raise SystemExit(f"{name}: arm definition or ICL text changed since freeze.json")


def run_arm(root: Path, name: str, side: str, environment: Mapping[str, str], *,
            qwen_cap: int, judge_cap: int, retrieval: str = "q4",
            gold_route: str | None = None) -> dict[str, Any]:
    mode, env_arm = ARMS[name]
    output, hierarchical, journal_patterns = RETRIEVALS[retrieval]
    directory = root / output / name
    directory.mkdir(parents=True, exist_ok=True)
    check_freeze(directory, name, retrieval)
    done = rows_of(directory)
    cases = population(root, side, retrieval, gold_route)
    deep: dict[str, dict[str, Any]] = {}
    if name in ORACLE:
        if retrieval != "q4" or side != "dev":
            raise SystemExit("The context oracle pairs with the Q4 dev DEEP contexts only")
        deep = rows_of(root / output / "DEEP")
        cases = [dict(c) for c in gold_complete(cases, deep)]
    cases = [c for c in cases if c["caseId"] not in done]
    own = sorted(directory.glob("budget-*/attempts.jsonl"))
    prior = sum(sum(1 for line in j.read_text("utf-8").splitlines() if '"event": "START"' in line)
                for j in own)
    budget = DiagnosticBudget(directory / f"budget-{len(list(directory.glob('budget-*')))}",
                              "DEVELOPMENT", prior_calls=prior)
    budget.cap, budget.workflow_limit = qwen_cap, CASE_CALLS
    patterns = (*journal_patterns, *(SWAP_JOURNALS if name in SWAPPED else ()))
    journals = [p for pattern in patterns for p in sorted(root.glob(pattern))]
    responses = load_responses([*journals, *own], ordered=True)
    env = {**environment, **hierarchical, **env_arm}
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
                hook = (presentation_for(case, ORACLE[name], deep[case["caseId"]])
                        if name in ORACLE else None)
                try:
                    row = await run_candidate_answer_case(
                        runtime=runtime, judge=judge, case=case,
                        retrieval_route=route_for(name, case["reasoning"]["expectedRoute"]),
                        reasoning_mode=mode, evidence_presentation=hook)
                finally:
                    budget.end()
                append_receipt(directory / "rows.jsonl", {
                    "method": name, "reasoningTypeGold": case["reasoning"]["type"],
                    "expectedRoute": case["reasoning"]["expectedRoute"],
                    "qwenCalls": budget.calls - before[0],
                    "judgeCalls": judge_provider.calls - before[1],
                    **({"oracleContext": hook.receipt()} if hook is not None else {}), **row})
                print(f"{name} {len(done) + index}/{len(done) + len(cases)} {case['caseId']} "
                      f"strict={_strict(row)} qwen={budget.calls}/{qwen_cap} "
                      f"judge={judge_provider.calls}/{judge_cap}", flush=True)
                if budget.stop_reason:
                    raise DiagnosticStop(budget.stop_reason)

        try:
            asyncio.run(answer_all())
        except (DiagnosticStop, OSError) as exc:
            stop = budget.stop_reason or f"{type(exc).__name__}: {exc}"
        finally:
            runtime.close()
    receipt = {"arm": name, "side": side, "written": len(rows_of(directory)),
               "stopReason": stop, "qwenCalls": budget.calls, "judgeCalls": judge_provider.calls,
               "judge": judge_config_manifest(judge_settings).model_dump(mode="json",
                                                                         by_alias=True)}
    append_receipt(directory / "segments.jsonl", receipt)
    return receipt


def sign_test(wins: int, losses: int) -> float:
    """Two-sided exact sign test on the discordant pairs (ties dropped)."""
    n = wins + losses
    if n == 0:
        return 1.0
    tail = sum(comb(n, k) for k in range(0, min(wins, losses) + 1)) / 2 ** n
    return float(round(min(1.0, 2 * tail), 4))


def report(root: Path, side: str, retrieval: str = "q4") -> dict[str, Any]:
    output = RETRIEVALS[retrieval][0]
    cases = {c["caseId"]: c for c in population(root, side, retrieval)}
    # The oracle arms answer a subset; they are paired with DEEP on their own cases below so
    # the common set of the other arms stays the full population.
    arms = {name: rows_of(root / output / name) for name in ARMS if name not in ORACLE}
    arms = {name: rows for name, rows in arms.items() if rows}
    common = sorted(set(cases).intersection(*(set(r) for r in arms.values())))
    summary: dict[str, Any] = {"schemaVersion": "t164-q4-report-v1", "side": side,
                               "cases": len(common), "arms": {}, "pairedWithDeep": {}}
    for name, rows in arms.items():
        groups: dict[str, list[Mapping[str, Any]]] = defaultdict(list)
        for case_id in common:
            case = cases[case_id]
            for key in ("ALL", case["reasoning"]["type"], case["reasoning"]["expectedRoute"]):
                groups[key].append(rows[case_id])
        summary["arms"][name] = {
            key: {**_metrics(group),
                  "qwenPerCase": round(sum(r["qwenCalls"] for r in group) / len(group), 2),
                  "latencyMs": round(sum(r.get("latencyMs") or 0 for r in group) / len(group))}
            for key, group in sorted(groups.items())}
    if "DEEP" in arms:
        for name, rows in arms.items():
            if name == "DEEP":
                continue
            tally: dict[str, Counter[str]] = defaultdict(Counter)
            for case_id in common:
                a, b = _strict(rows[case_id]), _strict(arms["DEEP"][case_id])
                outcome = "win" if a > b else "loss" if a < b else "tie"
                for key in ("ALL", cases[case_id]["reasoning"]["type"]):
                    tally[key][outcome] += 1
            summary["pairedWithDeep"][name] = {
                key: {**dict(t), "signP": sign_test(t["win"], t["loss"])}
                for key, t in sorted(tally.items())}
    oracle = {name: rows_of(root / output / name) for name in ORACLE}
    if "DEEP" in arms and any(oracle.values()):
        summary["oracle"] = oracle_report(cases, arms["DEEP"],
                                          {k: v for k, v in oracle.items() if v})
    out = root / output / f"report-{side}.json"
    out.write_bytes((json.dumps(summary, ensure_ascii=False, indent=1) + "\n").encode("utf-8"))
    return summary


def oracle_report(cases: Mapping[str, Mapping[str, Any]], deep: Mapping[str, Mapping[str, Any]],
                  oracle: Mapping[str, Mapping[str, Mapping[str, Any]]]) -> dict[str, Any]:
    """Strict accuracy of DEEP and each oracle arm on the cases every oracle arm answered,
    pairs with DEEP and with each other, and the cases each arm still fails."""
    common = sorted(set(deep).intersection(*(set(r) for r in oracle.values())))
    arms = {"DEEP": deep, **oracle}
    result: dict[str, Any] = {"cases": len(common), "strict": {}, "paired": {}, "failing": {},
                              "replayMismatch": sorted(
                                  c for rows in oracle.values() for c in common
                                  if not rows[c].get("oracleContext", {}).get(
                                      "matchesDeepContext", False))}
    for name, rows in arms.items():
        result["strict"][name] = {
            key: round(sum(_strict(rows[c]) for c in group) / len(group), 4)
            for key, group in _groups(common, cases).items()}
        result["failing"][name] = [c for c in common if not _strict(rows[c])]
    names = list(arms)
    for i, first in enumerate(names):
        for second in names[i + 1:]:
            wins = sum(_strict(arms[second][c]) > _strict(arms[first][c]) for c in common)
            losses = sum(_strict(arms[second][c]) < _strict(arms[first][c]) for c in common)
            result["paired"][f"{second} vs {first}"] = {
                "win": wins, "loss": losses, "signP": sign_test(wins, losses)}
    return result


def _groups(common: Sequence[str],
            cases: Mapping[str, Mapping[str, Any]]) -> dict[str, list[str]]:
    groups: dict[str, list[str]] = defaultdict(list)
    for case_id in common:
        for key in ("ALL", cases[case_id]["reasoning"]["type"]):
            groups[key].append(case_id)
    return dict(sorted(groups.items()))


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m edu_law_eval.t164_q4_answers")
    parser.add_argument("mode", choices=("run", "report"))
    parser.add_argument("--arm", choices=list(ARMS))
    parser.add_argument("--side", choices=("dev", "heldout", "all"), default="dev")
    parser.add_argument("--qwen-cap", type=int, default=600)
    parser.add_argument("--judge-cap", type=int, default=200)
    parser.add_argument("--retrieval", choices=sorted(RETRIEVALS), default="q4",
                        help="q4: the frozen Q4 contexts; final: the chosen T164 retrieval; "
                             "r2: the promoted T164-R configuration on benchmark v2.3")
    parser.add_argument("--gold-route", choices=sorted(ROUTES), default=None,
                        help="Answer only the cases of this gold branch")
    parser.add_argument("--confirm-live-api", action="store_true")
    args = parser.parse_args(argv)
    root = Path.cwd().resolve()
    if args.mode == "report":
        summary = report(root, args.side, args.retrieval)
        print(json.dumps({"cases": summary["cases"],
                          "ALL": {k: v["ALL"] for k, v in summary["arms"].items()},
                          "paired": {k: v.get("ALL") for k, v in
                                     summary["pairedWithDeep"].items()},
                          "oracle": summary.get("oracle", {}).get("strict")},
                         ensure_ascii=False, indent=1))
        return 0
    if not args.confirm_live_api or args.arm is None:
        raise SystemExit("Q4 runs require --arm and --confirm-live-api")
    from dotenv import load_dotenv

    load_dotenv(root / ".env", override=False)  # credentials are never logged
    environment = dict(os.environ)
    preflight({**environment, **RETRIEVALS[args.retrieval][1]})
    receipt = run_arm(root, args.arm, args.side, environment, qwen_cap=args.qwen_cap,
                      judge_cap=args.judge_cap, retrieval=args.retrieval,
                      gold_route=args.gold_route)
    print(json.dumps({k: receipt[k] for k in ("arm", "side", "written", "stopReason",
                                              "qwenCalls", "judgeCalls")}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
