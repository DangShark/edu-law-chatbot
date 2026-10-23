"""T157K: live dev measurement of BookIndex v3 (ADR-0109) — Gate R and Gate A.

User-approved envelope (20/10/2026): Gate R ≤ 350 Qwen / 0 judge; Gate A ≤ 1.800 Qwen / ≤ 200
DeepSeek judge. Criteria and the Gate A candidate rule were written in tasks/todo.md (T157K)
before any call. Only dev cases are read; held-out is refused by ``development_cases``.

Requests already answered by an earlier live run (same messages and output schema) are replayed
from its journal instead of called again, so the baseline keeps the exact router, clarification
and planner decisions it had (T145/T151/T152 journals). Only unseen requests reach the provider
and count against the envelope.

- ``retrieval`` (Gate R): BookRAG forced on the 155 grounded dev cases; PAPER_V1 (planner v1)
  vs BOOKINDEX_V3 (planner v3 + Select_by_Section on the DEEP role, thinking on).
- ``answers`` (Gate A): router V4 for both arms, thinking on the DEEP role. The baseline (V4 +
  PAPER_V1 + PLAN_SOLVE_V1) reuses the T151 ON rows and answers fresh only pilot-057 (gold
  revised in T154) and the 30 stress dev cases. The candidate (MAP_REDUCE_V1, on BookIndex v3
  retrieval only if Gate R passed) answers the cases the baseline sent to BookRAG; Hybrid cases
  have identical inputs and configuration and reuse the baseline row (ties).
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

from edu_law_rag.providers.chat import ChatMessage, DeepSeekOpenAIChatClient
from edu_law_rag.providers.output_schema import current_output_schema
from edu_law_rag.providers.query_factory import (
    QueryChatClient,
    QueryProviders,
    build_query_providers,
)
from edu_law_rag.workflow.answer_augmentation import BookRAGAnswerProfile
from edu_law_rag.workflow.routing import RouterProfile

from edu_law_eval.diagnostic_budget import DiagnosticStop, wrap_diagnostic_providers
from edu_law_eval.judge_provider import judge_config_manifest, make_deepseek_judge_settings
from edu_law_eval.offline_branch_eval import DATASET, METRICS, development_cases, summarize
from edu_law_eval.retrieval_benchmark import RetrievalBudget
from edu_law_eval.retrieval_comparison import GROUNDED_TYPES
from edu_law_eval.t140_dev_answer import CountedJudgeProvider, _strict
from edu_law_eval.t140_dev_answer import summarize as summarize_answers
from edu_law_eval.t140_dev_retrieval import collect
from edu_law_eval.t143_graph_v2_gate import T141_PROFILE
from edu_law_eval.t145_adaptive_dev import (
    RANKING_ENV,
    SPLIT,
    CappedAnswerBudget,
    MemoClient,
    _answer_cases,
    _answer_rows,
    preflight,
)
from edu_law_eval.t150_rule_graph_dev import TARGET_TYPES, verifier_fail
from edu_law_eval.t151_thinking_dev import provider_error, telemetry
from edu_law_eval.t153_g3_offline import JOURNALS, load_responses, request_key
from edu_law_eval.t153_structured_offline import RULE_GRAPH
from edu_law_eval.t157_bookindex_offline import STRESS_MANIFESTS, stress_categories

BASE, CAND = "BOOKRAG_PAPER_V1", "BOOKINDEX_V3"
ANSWER_BASE, ANSWER_CAND = "ADAPTIVE_V4_PLAN_SOLVE_V1_THINK1024", "ADAPTIVE_V4_MAP_REDUCE_V1"
RETRIEVAL_QWEN_CAP, ANSWER_QWEN_CAP, ANSWER_JUDGE_CAP = 350, 1800, 200
ANSWER_CASE_CALLS = 30
RANK_TOLERANCE, FCR_TOLERANCE, STRESS_GAIN = 0.005, 0.006, 0.10
MIN_GAIN, MAX_EXTRA_VERIFIER_FAIL, MAX_EXTRA_PROVIDER_ERRORS = 0.03, 2, 2
T151_ROWS = Path("tmp/t151/dev-v1/run/cases.jsonl")
T151_SUMMARY = Path("tmp/t151/dev-v1/run-summary.json")
T151_ARM = "ADAPTIVE_V4_PLAN_SOLVE_V1_THINK1024"
REVISED_SINCE_T151 = frozenset({"pilot-057"})  # T154 gold revision
BOOKINDEX_ENV = {"ADAPTIVE_BOOKRAG_PROFILE": "BOOKINDEX_V3"}
SOURCES = Path("packages/rag_engine/src/edu_law_rag")
FROZEN = (
    DATASET, SPLIT, RULE_GRAPH / "manifest.json", *STRESS_MANIFESTS, T151_ROWS, T151_SUMMARY,
    *(SOURCES / name for name in (
        "retrieval/bookrag/bookindex.py", "retrieval/bookrag/bookindex_operators.py",
        "retrieval/bookrag/concept_linking.py", "retrieval/bookrag/relations.py",
        "retrieval/bookrag/planner.py", "retrieval/bookrag/retriever.py",
        "retrieval/bookrag/structure.py", "retrieval/bookrag/operators.py",
        "workflow/map_reduce.py", "workflow/answer_augmentation.py", "workflow/grounded.py",
        "workflow/engine.py", "workflow/runtime.py", "workflow/routing.py",
        "providers/query_factory.py", "providers/empiriolabs.py")),
)


class GateRBudget(RetrievalBudget):
    """Retrieval envelope; planner v3 and Select_by_Section run on the DEEP role."""

    def __init__(self, directory: Path) -> None:
        super().__init__(directory)
        self.cap = RETRIEVAL_QWEN_CAP

    def reserve(self, role: str, messages: Sequence[ChatMessage]) -> int:
        if role == "deep":
            return super(RetrievalBudget, self).reserve(role, messages)
        return super().reserve(role, messages)


class ReplayThenLive:
    """Answers a request an earlier live run already made with its recorded response."""

    def __init__(self, client: Any, responses: Mapping[str, str]) -> None:
        self._client, self._responses, self.hits = client, dict(responses), 0

    @property
    def model(self) -> str:
        return str(self._client.model)

    def complete_json(self, messages: Sequence[ChatMessage]) -> str:
        key = request_key([m.model_dump() for m in messages], current_output_schema())
        if key in self._responses:
            self.hits += 1
            return self._responses[key]
        return str(self._client.complete_json(messages))


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def freeze(root: Path, output: Path) -> dict[str, Any]:
    if not output.is_relative_to(root / "tmp") or output.exists():
        raise ValueError("Use a new output directory under repository tmp")
    output.mkdir(parents=True)
    payload = {"schemaVersion": "t157-live-freeze-v1",
               "hashes": {p.as_posix(): _sha(root / p) for p in FROZEN}}
    (output / "freeze.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return payload


def check_freeze(root: Path, output: Path) -> None:
    frozen = json.loads((output / "freeze.json").read_text("utf-8"))
    drift = [p for p, digest in frozen["hashes"].items() if _sha(root / p) != digest]
    if drift:
        raise ValueError(f"Inputs changed since the T157 freeze: {drift}")


def replaying(providers: QueryProviders, responses: Mapping[str, str]) -> QueryProviders:
    """Replay-then-live for router/clarification, planner and DEEP; memo across arms."""
    def wrap(client: Any) -> QueryChatClient:
        return cast(QueryChatClient, ReplayThenLive(client, responses))

    return replace(providers,
                   decision=cast(QueryChatClient, MemoClient(wrap(providers.decision))),
                   planner=cast(QueryChatClient, MemoClient(wrap(providers.planner))),
                   deep=wrap(providers.deep))


def replay_hits(providers: QueryProviders) -> dict[str, int]:
    """Hits of the replay layer per role (beneath the cross-arm memo where there is one)."""
    hits: dict[str, int] = {}
    for role in ("decision", "planner", "deep"):
        client: Any = getattr(providers, role)
        inner = getattr(client, "_client", client) if isinstance(client, MemoClient) else client
        hits[role] = int(getattr(inner, "hits", 0))
    return hits


def _journal_paths(root: Path, extra: Sequence[Path] = ()) -> list[Path]:
    return [p for p in (*(root / j for j in JOURNALS), *extra) if p.exists()]


def _flat(record: Mapping[str, Any]) -> dict[str, Any]:
    score = record.get("score") or {}
    return {"caseId": record["caseId"], **{m: float(score.get(m) or 0.0) for m in METRICS}}


def gate_retrieval(records: Sequence[Mapping[str, Any]],
                   categories: Mapping[str, str]) -> dict[str, Any]:
    """ADR-0109 Gate R on the cases both arms attempted; an ERROR scores zero."""
    by_method: dict[str, dict[str, dict[str, Any]]] = defaultdict(dict)
    for record in records:
        by_method[str(record["method"])][str(record["caseId"])] = _flat(record)
    shared = sorted(set(by_method.get(BASE, {})) & set(by_method.get(CAND, {})))
    groups: dict[str, dict[str, dict[str, float]]] = {}
    for method in (BASE, CAND):
        per: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for case_id in shared:
            row = by_method[method][case_id]
            per["STRESS" if case_id in categories else "GOLD300"].append(row)
            if case_id in categories:
                per[f"STRESS_{categories[case_id]}"].append(row)
        groups[method] = {g: {"n": float(len(r)), **summarize(r)} for g, r in sorted(per.items())}
    base, cand = groups[BASE], groups[CAND]
    if "GOLD300" not in base or "STRESS" not in base:
        return {"shared": len(shared), "metrics": groups, "checks": {}, "pass": False}
    checks = {
        "gold300Recall": cand["GOLD300"]["recallAt5"] >= base["GOLD300"]["recallAt5"]
        - RANK_TOLERANCE,
        "gold300Mrr": cand["GOLD300"]["mrrAt5"] >= base["GOLD300"]["mrrAt5"] - RANK_TOLERANCE,
        "gold300Fcr": cand["GOLD300"]["finalContextRecall"]
        >= base["GOLD300"]["finalContextRecall"] - FCR_TOLERANCE,
        "stressRecallGain": cand["STRESS"]["recallAt5"]
        >= base["STRESS"]["recallAt5"] + STRESS_GAIN,
        "noStressGroupLower": all(cand[g]["recallAt5"] >= base[g]["recallAt5"]
                                  for g in base if g.startswith("STRESS_") and g in cand),
    }
    return {"shared": len(shared), "metrics": groups, "checks": checks,
            "pass": all(checks.values())}


def run_retrieval(root: Path, output: Path, environment: Mapping[str, str]) -> dict[str, Any]:
    check_freeze(root, output)
    cases = development_cases(root, root / SPLIT)
    categories = stress_categories(root)
    budget = GateRBudget(output / "retrieval-budget")
    sink = output / "retrieval.jsonl"
    env = {**environment, **RANKING_ENV, "ADAPTIVE_RULE_GRAPH_BUNDLE": RULE_GRAPH.as_posix()}
    responses = load_responses(_journal_paths(root))
    stop = None
    records: list[dict[str, Any]] = []
    with ExitStack() as resources:
        providers = replaying(wrap_diagnostic_providers(
            resources.enter_context(build_query_providers(env, development_deep_thinking=True)),
            budget, allow_deep_thinking=True), responses)
        options = {**T141_PROFILE, "router_profile": RouterProfile.V4, "bookrag_only": True}
        try:
            for method, extra in ((BASE, {}), (CAND, BOOKINDEX_ENV)):
                records += asyncio.run(collect(providers, root, {**env, **extra}, method, cases,
                                               budget, sink, options=options))
        except (DiagnosticStop, OSError) as exc:
            stop = budget.stop_reason or f"{type(exc).__name__}: {exc}"
            records = [json.loads(x) for x in sink.read_text("utf-8").splitlines()] \
                if sink.exists() else []
    summary = {
        "schemaVersion": "t157-gate-r-v1", "side": "DEV_ONLY", "qwenCalls": budget.calls,
        "replayHits": replay_hits(providers),
        "stopReason": stop, "cases": len(cases),
        "statuses": {m: dict(Counter(str(r["status"]) for r in records if r["method"] == m))
                     for m in (BASE, CAND)},
        "gate": gate_retrieval(records, categories),
        "telemetry": telemetry(_journal(budget.journal)),
    }
    (output / "retrieval-summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return summary


def _journal(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text("utf-8").splitlines() if line.strip()]


def routed_to_bookrag(row: Mapping[str, Any]) -> bool:
    response = row.get("workflowResponse") or {}
    trace = response.get("trace") or {}
    return "HIERARCHICAL_RAG" in (response.get("route"), trace.get("initialRoute"))


def gate_answers(base: Mapping[str, Mapping[str, Any]], cand: Mapping[str, Mapping[str, Any]],
                 stress: set[str]) -> dict[str, Any]:
    """ADR-0109 Gate A over every dev case (Hybrid cases are ties by construction)."""
    shared = sorted(set(base) & set(cand))

    def strict(rows: Mapping[str, Mapping[str, Any]], ids: Sequence[str]) -> float:
        return sum(_strict(rows[i]) for i in ids) / len(ids) if ids else 0.0

    def count(rows: Mapping[str, Mapping[str, Any]], test: Any, ids: Sequence[str]) -> int:
        return sum(bool(test(rows[i])) for i in ids)

    target = [i for i in shared if i in stress or base[i]["caseType"] in TARGET_TYPES]
    direct = [i for i in shared if i not in stress and base[i]["caseType"] == "DIRECT"]
    behavior = [i for i in shared if base[i]["caseType"] not in GROUNDED_TYPES]
    stress_ids = [i for i in shared if i in stress]
    wins = sum(_strict(cand[i]) > _strict(base[i]) for i in target)
    losses = sum(_strict(cand[i]) < _strict(base[i]) for i in target)
    matched = {"base": count(base, lambda r: r.get("behaviorMatched"), behavior),
               "candidate": count(cand, lambda r: r.get("behaviorMatched"), behavior)}
    fails = {"base": count(base, verifier_fail, shared),
             "candidate": count(cand, verifier_fail, shared)}
    errors = {"base": count(base, provider_error, shared),
              "candidate": count(cand, provider_error, shared)}
    checks = {
        "targetGain": strict(cand, target) >= strict(base, target) + MIN_GAIN,
        "winsExceedLosses": wins > losses,
        "directNotLower": strict(cand, direct) >= strict(base, direct),
        "behaviorNotLower": matched["candidate"] >= matched["base"],
        "verifierFail": fails["candidate"] <= fails["base"] + MAX_EXTRA_VERIFIER_FAIL,
        "providerErrors": errors["candidate"] <= errors["base"] + MAX_EXTRA_PROVIDER_ERRORS,
    }
    return {"shared": len(shared), "targetCases": len(target), "directCases": len(direct),
            "behaviorCases": len(behavior), "stressCases": len(stress_ids),
            "strictTarget": {"base": strict(base, target), "candidate": strict(cand, target)},
            "strictStress": {"base": strict(base, stress_ids),
                             "candidate": strict(cand, stress_ids)},
            "strictDirect": {"base": strict(base, direct), "candidate": strict(cand, direct)},
            "winsLosses": [wins, losses], "behaviorMatched": matched, "verifierFail": fails,
            "providerErrors": errors, "checks": checks, "pass": all(checks.values())}


def _t151_rows(root: Path) -> dict[str, dict[str, Any]]:
    rows = (json.loads(line) for line in (root / T151_ROWS).read_text("utf-8").splitlines())
    return {r["caseId"]: r for r in rows
            if r["method"] == T151_ARM and r["caseId"] not in REVISED_SINCE_T151}


def run_answers(root: Path, output: Path, environment: Mapping[str, str]) -> dict[str, Any]:
    check_freeze(root, output)
    gate_r = json.loads((output / "retrieval-summary.json").read_text("utf-8"))["gate"]
    judge_settings = make_deepseek_judge_settings(environment)
    manifest = judge_config_manifest(judge_settings).model_dump(mode="json", by_alias=True)
    if manifest != json.loads((root / T151_SUMMARY).read_text("utf-8"))["judge"]:
        raise ValueError("Judge configuration differs from the reused T151 baseline")
    cases = _answer_cases(root, None, behavior=True)
    reused = _t151_rows(root)
    fresh = [c for c in cases if c["caseId"] not in reused]
    env = {**environment, **RANKING_ENV, "ADAPTIVE_RULE_GRAPH_BUNDLE": RULE_GRAPH.as_posix()}
    cand_env = {**env, **(BOOKINDEX_ENV if gate_r["pass"] else {})}
    responses = load_responses(_journal_paths(root, (output / "retrieval-budget" /
                                                     "attempts.jsonl",)))
    (output / "answers").mkdir(parents=True, exist_ok=False)
    budget = CappedAnswerBudget(output / "answers-budget", ANSWER_QWEN_CAP)
    budget.workflow_limit = ANSWER_CASE_CALLS
    judge = CountedJudgeProvider(DeepSeekOpenAIChatClient(judge_settings), cap=ANSWER_JUDGE_CAP)
    base_rows: dict[str, dict[str, Any]] = dict(reused)
    cand_rows: dict[str, dict[str, Any]] = {}
    stop = None
    with ExitStack() as resources:
        providers = replaying(wrap_diagnostic_providers(
            resources.enter_context(build_query_providers(env, development_deep_thinking=True)),
            budget, allow_deep_thinking=True), responses)
        try:
            for row in asyncio.run(_answer_rows(
                    root, output / "answers", env, providers, judge, budget, ANSWER_BASE, fresh,
                    router=RouterProfile.V4, arm=BookRAGAnswerProfile.PLAN_SOLVE_V1,
                    force_bookrag=False)):
                base_rows[row["caseId"]] = row
            routed = [c for c in cases if c["caseId"] in base_rows
                      and routed_to_bookrag(base_rows[c["caseId"]])]
            for row in asyncio.run(_answer_rows(
                    root, output / "answers", cand_env, providers, judge, budget, ANSWER_CAND,
                    routed, router=RouterProfile.V4, arm=BookRAGAnswerProfile.MAP_REDUCE_V1,
                    force_bookrag=False)):
                cand_rows[row["caseId"]] = row
        except (DiagnosticStop, ValueError, OSError) as exc:
            stop = budget.stop_reason or f"{type(exc).__name__}: {exc}"
    candidate = {cid: cand_rows.get(cid, row) for cid, row in base_rows.items()
                 if cid in cand_rows or not routed_to_bookrag(row)}
    grounded = sum(c["caseType"] in GROUNDED_TYPES for c in cases)
    summary: dict[str, Any] = {
        "schemaVersion": "t157-gate-a-v1", "side": "DEV_ONLY",
        "candidateRetrieval": "BOOKINDEX_V3" if gate_r["pass"] else "PAPER_V1",
        "thinking": {"role": "DEEP", "thinkingBudget": 1024, "temperature": 0},
        "judge": manifest, "qwenCalls": budget.calls, "judgeCalls": judge.calls,
        "stopReason": stop, "cases": len(cases), "reusedBaseRows": len(reused),
        "freshBaseRows": len(base_rows) - len(reused), "candidateRows": len(cand_rows),
        "replayHits": replay_hits(providers),
        "summary": {ANSWER_BASE: summarize_answers(list(base_rows.values()), grounded),
                    ANSWER_CAND: summarize_answers(list(candidate.values()), grounded)},
        "gate": gate_answers(base_rows, candidate, set(stress_categories(root))),
        "telemetry": telemetry(_journal(budget.journal)),
    }
    (output / "answers-summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("freeze", "preflight", "retrieval", "answers"))
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--confirm-live-api", action="store_true")
    args = parser.parse_args()
    root = Path.cwd().resolve()
    output = args.output_dir.resolve()
    if args.mode == "freeze":
        print(json.dumps(freeze(root, output), indent=1)[:600])
        return
    from dotenv import load_dotenv

    load_dotenv(root / ".env", override=False)  # Runtime only; credentials are never logged.
    environment = dict(os.environ)
    if args.mode == "preflight":
        print(json.dumps(preflight(environment), indent=1, ensure_ascii=False))
        return
    if not args.confirm_live_api:
        raise SystemExit("Live T157 runs require --confirm-live-api (user-approved envelope)")
    preflight(environment)
    report = (run_retrieval if args.mode == "retrieval" else run_answers)(root, output,
                                                                          environment)
    print(json.dumps({k: report.get(k) for k in ("qwenCalls", "judgeCalls", "stopReason")}))
    print(json.dumps(report.get("gate"), indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
