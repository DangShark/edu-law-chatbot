"""T163D: four-arm evaluation of the Adaptive RAG branches on benchmark v2 (ADR-0114).

User-approved protocol and envelope (23–24/10/2026): Qwen3.5-4B ≤ 6.000 calls and DeepSeek
judge ≤ 1.500 calls for all of T163D; dev first (≤ 3.600 / ≤ 850 here), held-out once after the
configuration is locked. Plan-and-Solve is measured on dev as (a) OFF and (b) ON for router V7
reasoning types R1–R5 on both branches; the user chooses the policy from the dev numbers.

Arms actually run (``ARMS``), every one with router V7 and the same clarification:

- ``HYBRID_A`` / ``HIER_A``: Hybrid FAMILY_V1 and Hierarchical GRAPH_V3_WALK + GRAPH_V3_MAP_V1
  forced on every case (``retrieval_route``; the router still decides GENERAL_LLM);
- ``HYBRID_B`` / ``HIER_B``: the same with the Plan-and-Solve gate, only on cases the router
  typed R1–R5 (elsewhere the gate changes nothing, so the A row is reused).

Later arms replay the router/clarification (and, for HIER_B, planner) responses of earlier arms
from their journals, so every arm of a case sees one routing decision. ``report`` composes
Adaptive (the branch the router chose) and Oracle-router (the branch of ``expectedRoute``)
from those rows without new calls. Cases are sharded (``--shard I/N``) into separate budgets;
a stopped shard resumes on the cases it has not written. Held-out is never read on dev.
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
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any, cast

from edu_law_rag.providers.chat import ChatMessage, DeepSeekOpenAIChatClient
from edu_law_rag.providers.query_factory import (
    QueryChatClient,
    QueryProviders,
    build_query_providers,
)
from edu_law_rag.workflow.answer_augmentation import PLAN_SOLVE_TYPES
from edu_law_rag.workflow.contracts import ReasoningType, Route
from edu_law_rag.workflow.routing import TAXONOMY_ROUTES
from edu_law_rag.workflow.runtime import ADR_0113_PROFILE_ENVIRONMENT, build_workflow_runtime

from edu_law_eval.answer_judge import AnswerJudge
from edu_law_eval.development_quality_check import run_candidate_answer_case
from edu_law_eval.diagnostic_budget import (
    DiagnosticBudget,
    DiagnosticStop,
    append_receipt,
    wrap_diagnostic_providers,
)
from edu_law_eval.judge_provider import judge_config_manifest, make_deepseek_judge_settings
from edu_law_eval.t140_dev_answer import _overall, _strict
from edu_law_eval.t145_adaptive_dev import preflight
from edu_law_eval.t150_rule_graph_dev import verifier_fail
from edu_law_eval.t151_thinking_dev import provider_error
from edu_law_eval.t153_g3_offline import load_responses, request_key
from edu_law_eval.t163_graph_gate import DATASET, SPLIT
from edu_law_eval.t163_walk_offline import GRAPH_V3, RULE_GRAPH

OUTPUT = Path("tmp/t163/d")
COMMON_ENV = {
    **ADR_0113_PROFILE_ENVIRONMENT,  # T164-F: the profile its receipts were measured on
    "ADAPTIVE_ROUTER_PROFILE": "V7",
    "ADAPTIVE_BOOKRAG_PROFILE": "GRAPH_V3_WALK",
    "ADAPTIVE_RULE_GRAPH_BUNDLE": RULE_GRAPH.as_posix(),
    "ADAPTIVE_GRAPH_V3_RELEASE": GRAPH_V3.as_posix(),
    "ADAPTIVE_BOOKRAG_ANSWER_PROFILE": "GRAPH_V3_MAP_V1",
    "ADAPTIVE_PLAN_SOLVE_GATE": "OFF",
}
GATE_ENV = {"ADAPTIVE_PLAN_SOLVE_GATE": "REASONING_R_V1"}
SIDE_CAPS = {"dev": (3600, 850), "heldout": (2400, 650)}  # (Qwen, judge) of the 6.000/1.500
CASE_CALLS = 30
SOURCES = Path("packages/rag_engine/src/edu_law_rag")
FROZEN = (
    DATASET, SPLIT, RULE_GRAPH / "manifest.json", GRAPH_V3 / "manifest.json",
    GRAPH_V3 / "edges.jsonl",
    *(Path("configs/retrieval") / name for name in (
        "bookrag-ranking-v1.yaml", "family-hybrid-v1.yaml", "article-merge-v1.yaml",
        "bookrag-v1.yaml")),
    *(SOURCES / name for name in (
        "retrieval/bookrag/graph_walk.py", "retrieval/bookrag/bookindex_operators.py",
        "retrieval/bookrag/structure.py", "retrieval/bookrag/relations.py",
        "retrieval/bookrag/planner.py", "retrieval/bookrag/retriever.py",
        "retrieval/bookrag/operators.py", "retrieval/family_hybrid.py",
        "retrieval/rule_graph/graph_v3.py", "workflow/answer_augmentation.py",
        "workflow/grounded.py", "workflow/verification.py", "workflow/engine.py",
        "workflow/runtime.py", "workflow/routing.py", "workflow/contracts.py",
        "workflow/clarification.py", "providers/query_factory.py", "providers/empiriolabs.py")),
)


@dataclass(frozen=True)
class Arm:
    route: Route
    environment: Mapping[str, str]
    replay_from: tuple[str, ...]  # earlier arms whose journals are replayed
    gated_only: bool  # run only cases the router typed R1–R5
    caps: tuple[int, int]  # (Qwen, judge) on dev
    freeze: str = "freeze.json"


# HIER_A ran planner v3 with the schema key order that truncated 31/173 plans; the user chose
# (24/10) to fix the order and add the deterministic fallback, and HIER_A2 re-runs the branch
# on that code (``freeze-v2.json``). HIER_A stays as the pre-fix record. Hybrid arms never call
# the planner, so their rows hold for both freezes.
ARMS: dict[str, Arm] = {
    "HYBRID_A": Arm(Route.HYBRID_RAG, COMMON_ENV, (), False, (1000, 230)),
    "HIER_A": Arm(Route.HIERARCHICAL_RAG, COMMON_ENV, ("HYBRID_A",), False, (1250, 230)),
    "HYBRID_B": Arm(Route.HYBRID_RAG, {**COMMON_ENV, **GATE_ENV}, ("HYBRID_A",), True,
                    (550, 170)),
    "HIER_A2": Arm(Route.HIERARCHICAL_RAG, COMMON_ENV, ("HYBRID_A", "HIER_A"), False,
                   (900, 200), "freeze-v2.json"),
    "HIER_B": Arm(Route.HIERARCHICAL_RAG, {**COMMON_ENV, **GATE_ENV}, ("HYBRID_A", "HIER_A2"),
                  True, (650, 170), "freeze-v2.json"),
}
# Calls the finished arms spent; with the open arms' caps they must fit SIDE_CAPS["dev"].
SPENT = {"HYBRID_A": (598, 142), "HIER_A": (509, 113), "HYBRID_B": (163, 57),
         "VOID_HIER_A2": (6, 2)}
# The Hierarchical rows each policy is scored on.
HIERARCHICAL_ROWS = {"A": "HIER_A2", "B": "HIER_B"}


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def side_cases(root: Path, side: str) -> list[dict[str, Any]]:
    rows = {r["caseId"]: r for r in json.loads((root / DATASET).read_text("utf-8"))}
    split = json.loads((root / SPLIT).read_text("utf-8"))
    if split["sourceSha256"] != _sha(root / DATASET):
        raise ValueError("Split does not belong to the locked benchmark")
    ids = split["devCaseIds" if side == "dev" else "heldOutCaseIds"]
    return [rows[case_id] for case_id in ids]


def freeze(root: Path, output: Path, name: str = "freeze.json") -> dict[str, Any]:
    if not output.is_relative_to(root / "tmp") or (output / name).exists():
        raise ValueError("Use a new freeze name or output directory under repository tmp")
    output.mkdir(parents=True, exist_ok=True)
    payload = {"schemaVersion": "t163d-freeze-v1",
               "hashes": {p.as_posix(): _sha(root / p) for p in FROZEN}}
    (output / name).write_bytes((json.dumps(payload, indent=1) + "\n").encode())
    return payload


def check_freeze(root: Path, output: Path, name: str = "freeze.json") -> None:
    frozen = json.loads((output / name).read_text("utf-8"))
    drift = [p for p, digest in frozen["hashes"].items() if _sha(root / p) != digest]
    if drift:
        raise ValueError(f"Inputs changed since the T163D freeze: {drift}")


def router_type(row: Mapping[str, Any]) -> str | None:
    decision = ((row.get("workflowResponse") or {}).get("trace") or {}).get("routeDecision")
    return (decision or {}).get("reasoningType")


def routed(row: Mapping[str, Any]) -> Route:
    """The route router V7 chose for a case (its fallback is Hybrid)."""
    kind = router_type(row)
    return TAXONOMY_ROUTES[ReasoningType(kind)][0] if kind else Route.HYBRID_RAG


def rows_of(output: Path, arm: str) -> dict[str, dict[str, Any]]:
    rows: dict[str, dict[str, Any]] = {}
    for sink in sorted((output / arm).glob("shard-*.jsonl")):
        if sink.name.endswith(".judge.jsonl"):  # the judge ledger beside each sink
            continue
        for line in sink.read_text("utf-8").splitlines():
            if line.strip():
                row = json.loads(line)
                rows[row["caseId"]] = row
    return rows


def arm_cases(output: Path, name: str, cases: Sequence[Mapping[str, Any]]
              ) -> list[Mapping[str, Any]]:
    """The cases an arm runs; the arms it replays must already hold every one of them."""
    arm = ARMS[name]
    selected = list(cases)
    if arm.gated_only:
        base = rows_of(output, "HYBRID_A")
        selected = [c for c in cases if c["caseId"] in base
                    and router_type(base[c["caseId"]]) in PLAN_SOLVE_TYPES]
    for source in arm.replay_from:
        done = rows_of(output, source)
        wanted = cases if source == "HYBRID_A" else selected
        missing = [c["caseId"] for c in wanted if c["caseId"] not in done]
        if missing:
            raise ValueError(f"{name} replays {source}; {len(missing)} of its cases are missing")
    return selected


class ReplayThenLive:
    """Answers a request an earlier arm already made with its recorded response.

    The identity keeps the schema key order: HIER_A2 must not reuse plans HIER_A got under the
    pre-fix key order (a first HIER_A2 run did, and was voided on 24/10)."""

    def __init__(self, client: Any, responses: Mapping[str, str]) -> None:
        self._client, self._responses, self.hits = client, dict(responses), 0

    @property
    def model(self) -> str:
        return str(self._client.model)

    def complete_json(self, messages: Sequence[ChatMessage]) -> str:
        from edu_law_rag.providers.output_schema import current_output_schema

        key = request_key([m.model_dump() for m in messages], current_output_schema(),
                          ordered=True)
        if key in self._responses:
            self.hits += 1
            return self._responses[key]
        return str(self._client.complete_json(messages))


class LedgerJudge:
    """Hard judge cap across segments: every call is appended to a ledger before it is sent."""

    def __init__(self, provider: DeepSeekOpenAIChatClient, ledger: Path, cap: int) -> None:
        self._provider, self._ledger, self._cap = provider, ledger, cap
        self.calls = _lines(ledger)

    @property
    def model(self) -> str:
        return self._provider.model

    def complete_json(self, messages: Sequence[ChatMessage]) -> str:
        if self.calls >= self._cap:
            raise DiagnosticStop("JUDGE_CAP")
        self.calls += 1
        append_receipt(self._ledger, {"call": self.calls})
        return self._provider.complete_json(messages)


def _lines(path: Path) -> int:
    return sum(1 for line in path.read_text("utf-8").splitlines() if line) if path.exists() else 0


def _starts(directory: Path) -> int:
    return sum(sum(1 for line in journal.read_text("utf-8").splitlines()
                   if '"event": "START"' in line)
               for journal in directory.glob("budget-*/attempts.jsonl"))


def _shard_cap(total: int, shard: tuple[int, int]) -> int:
    index, count = shard
    return total // count + (1 if index < total % count else 0)


def run_arm(root: Path, output: Path, side: str, name: str, shard: tuple[int, int],
            environment: Mapping[str, str]) -> dict[str, Any]:
    if (output / f"HOLD-{name}").exists():
        # A hold placed while the user decides on a finding; nothing is called or written.
        raise SystemExit(f"{name} is on hold: {(output / f'HOLD-{name}').read_text('utf-8')}")
    arm = ARMS[name]
    check_freeze(root, output, arm.freeze)
    cases = [c for i, c in enumerate(arm_cases(output, name, side_cases(root, side)))
             if i % shard[1] == shard[0]]
    directory = output / name
    directory.mkdir(parents=True, exist_ok=True)
    tag = f"shard-{shard[0]}-of-{shard[1]}"
    sink, judge_ledger = directory / f"{tag}.jsonl", directory / f"{tag}.judge.jsonl"
    done = {json.loads(x)["caseId"] for x in sink.read_text("utf-8").splitlines() if x} \
        if sink.exists() else set()
    pending = [c for c in cases if c["caseId"] not in done]
    shard_dir = directory / tag
    shard_dir.mkdir(exist_ok=True)
    prior = _starts(shard_dir)
    qwen_cap, judge_cap = (_shard_cap(c, shard) for c in arm.caps)
    if prior >= qwen_cap:
        raise ValueError(f"{name} {tag} already used its Qwen cap")
    segment = len(list(shard_dir.glob("budget-*")))
    budget = DiagnosticBudget(shard_dir / f"budget-{segment}", "DEVELOPMENT", prior_calls=prior)
    budget.cap, budget.workflow_limit = qwen_cap, CASE_CALLS
    if segment and pending:
        append_receipt(directory / "resume-notes.jsonl", {
            "shard": tag, "segment": segment, "priorQwenCalls": prior,
            "priorJudgeCalls": _lines(judge_ledger), "resumeFromCase": pending[0]["caseId"]})
    env = {**environment, **arm.environment}
    responses = load_responses([
        journal for source in arm.replay_from
        for journal in sorted((output / source).glob("*/budget-*/attempts.jsonl"))],
        ordered=True)
    judge_settings = make_deepseek_judge_settings(environment)
    judge_provider = LedgerJudge(DeepSeekOpenAIChatClient(judge_settings), judge_ledger,
                                 judge_cap)
    stop: str | None = None
    with ExitStack() as resources:
        live = wrap_diagnostic_providers(
            resources.enter_context(build_query_providers(env, development_deep_thinking=True)),
            budget, allow_deep_thinking=True)

        def wrap(client: Any) -> QueryChatClient:
            return cast(QueryChatClient, ReplayThenLive(client, responses))

        providers: QueryProviders = replace(live, decision=wrap(live.decision),
                                            planner=wrap(live.planner), deep=wrap(live.deep))
        runtime = build_workflow_runtime(root, env, providers=providers)
        judge = AnswerJudge(judge_provider, runtime.sources)

        async def answer_all() -> int:
            count = 0
            for case in pending:
                before = (budget.calls, judge_provider.calls)
                budget.begin(str(case["caseId"]), name)
                try:
                    row = await run_candidate_answer_case(
                        runtime=runtime, judge=judge, case=case, retrieval_route=arm.route)
                finally:
                    budget.end()
                append_receipt(sink, {
                    "method": name, "reasoningTypeGold": case["reasoning"]["type"],
                    "expectedRoute": case["reasoning"].get("expectedRoute"),
                    "qwenCalls": budget.calls - before[0],
                    "judgeCalls": judge_provider.calls - before[1], **row})
                count += 1
                print(f"{name} {tag} {len(done) + count}/{len(cases)} {case['caseId']} "
                      f"{row['actualResponseType']} strict={_strict(row)} "
                      f"qwen={budget.calls}/{qwen_cap} judge={judge_provider.calls}/{judge_cap}",
                      flush=True)
                if budget.stop_reason:
                    raise DiagnosticStop(budget.stop_reason)
            return count

        try:
            asyncio.run(answer_all())
        except (DiagnosticStop, OSError) as exc:
            stop = budget.stop_reason or f"{type(exc).__name__}: {exc}"
        finally:
            runtime.close()
    receipt = {"arm": name, "shard": tag, "side": side, "segment": segment,
               "cases": len(cases), "written": _lines(sink), "stopReason": stop,
               "qwenCalls": budget.calls, "judgeCalls": judge_provider.calls,
               "replayHits": {role: getattr(getattr(providers, role), "hits", 0)
                              for role in ("decision", "planner", "deep")},
               "judge": judge_config_manifest(judge_settings).model_dump(mode="json",
                                                                         by_alias=True)}
    append_receipt(directory / "segments.jsonl", receipt)
    return receipt


def _metrics(rows: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    grounded = [r for r in rows if r["expectedBehavior"] == "GROUNDED_ANSWER"]
    behavior = [r for r in rows if r["expectedBehavior"] != "GROUNDED_ANSWER"]

    def mean(values: Sequence[float]) -> float | None:
        return round(sum(values) / len(values), 4) if values else None

    def score(row: Mapping[str, Any], key: str) -> float:
        return float((row.get("judgeScore") or {}).get(key) or 0)

    return {
        "n": len(rows), "grounded": len(grounded),
        # User 05/11: Overall (mean of the three axes) is the main answer metric; strict and
        # each axis are reported beside it.
        "overall": mean([_overall(r) for r in grounded]),
        "strict": mean([_strict(r) for r in grounded]),
        **{key: mean([score(r, key) for r in grounded])
           for key in ("citationScore", "reasoningScore", "conclusionScore")},
        "behaviorMatched": mean([float(bool(r["behaviorMatched"])) for r in behavior]),
        "verifierFail": sum(bool(verifier_fail(r)) for r in rows),
        "providerErrors": sum(bool(provider_error(r)) for r in rows),
        "qwenCalls": sum(int(r.get("qwenCalls") or 0) for r in rows),
    }


def compose(output: Path, cases: Sequence[Mapping[str, Any]]) -> dict[str, dict[str, Any]]:
    """Per-policy arms; Adaptive/Oracle pick a branch row per case without new calls.

    Approximation: a forced Hybrid run never escalates; Adaptive takes the Hierarchical row when
    the router chose Hybrid but the Hybrid run kept no evidence (the engine's escalation trigger
    without its document-coverage part). ``HIERARCHICAL_ONLY_PRE_FIX`` is the HIER_A record."""
    rows = {name: rows_of(output, name) for name in ARMS}
    hier_a = rows[HIERARCHICAL_ROWS["A"]]
    arms: dict[str, dict[str, Any]] = defaultdict(dict)
    for case in cases:
        case_id = case["caseId"]
        if case_id not in rows["HYBRID_A"] or case_id not in hier_a:
            continue
        if case_id in rows["HIER_A"]:
            arms["HIERARCHICAL_ONLY_PRE_FIX"][case_id] = rows["HIER_A"][case_id]
        for policy in ("A", "B"):
            hybrid = rows[f"HYBRID_{policy}"].get(case_id, rows["HYBRID_A"][case_id])
            hier = rows[HIERARCHICAL_ROWS[policy]].get(case_id, hier_a[case_id])
            route = routed(rows["HYBRID_A"][case_id])
            escalate = route is Route.HYBRID_RAG and not hybrid.get("finalContext")
            expected = case["reasoning"].get("expectedRoute")
            oracle = Route(expected) if expected in ("HYBRID_RAG", "HIERARCHICAL_RAG") else route
            arms[f"HYBRID_ONLY_{policy}"][case_id] = hybrid
            arms[f"HIERARCHICAL_ONLY_{policy}"][case_id] = hier
            arms[f"ADAPTIVE_{policy}"][case_id] = (
                hier if route is Route.HIERARCHICAL_RAG or escalate else hybrid)
            arms[f"ORACLE_ROUTER_{policy}"][case_id] = (
                hier if oracle is Route.HIERARCHICAL_RAG else hybrid)
    return arms


def report(root: Path, output: Path, side: str) -> dict[str, Any]:
    cases = side_cases(root, side)
    gold = {c["caseId"]: c["reasoning"] for c in cases}
    arms = compose(output, cases)
    base = rows_of(output, "HYBRID_A")
    router_rows = [r for r in base.values() if r["caseId"] in gold]
    route_hits: Counter[bool] = Counter()
    type_hits: Counter[bool] = Counter()
    confusion: Counter[str] = Counter()
    for row in router_rows:
        reasoning = gold[row["caseId"]]
        kind = router_type(row)
        confusion[f"{reasoning['type']}->{kind or 'FALLBACK'}"] += 1
        if reasoning.get("expectedRoute"):
            route_hits[routed(row).value == reasoning["expectedRoute"]] += 1
        type_hits[kind == reasoning["type"]] += 1
    summary: dict[str, Any] = {
        "schemaVersion": "t163d-report-v1", "side": side,
        "router": {"cases": len(router_rows),
                   "routeAccuracy": round(route_hits[True] / max(1, sum(route_hits.values())), 4),
                   "typeAccuracy": round(type_hits[True] / max(1, len(router_rows)), 4),
                   "confusion": dict(sorted(confusion.items()))},
        "arms": {},
        "calls": {name: {"qwen": sum(int(r.get("qwenCalls") or 0) for r in rows_of(output, name)
                                     .values()),
                         "judge": sum(_lines(p) for p in (output / name).glob("*.judge.jsonl"))}
                  for name in ARMS},
    }
    for label, by_case in sorted(arms.items()):
        groups: dict[str, list[Mapping[str, Any]]] = defaultdict(list)
        for case_id, row in by_case.items():
            groups[gold[case_id]["type"]].append(row)
        summary["arms"][label] = {"ALL": _metrics(list(by_case.values())),
                                  **{k: _metrics(v) for k, v in sorted(groups.items())}}
    (output / f"report-{side}.json").write_bytes(
        (json.dumps(summary, ensure_ascii=False, indent=1) + "\n").encode("utf-8"))
    return summary


def _shard(value: str) -> tuple[int, int]:
    index, count = (int(x) for x in value.split("/"))
    if not 0 <= index < count:
        raise argparse.ArgumentTypeError("--shard is I/N with 0 <= I < N")
    return index, count


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("freeze", "preflight", "run", "report"))
    parser.add_argument("--output-dir", type=Path, default=OUTPUT / "dev")
    parser.add_argument("--side", choices=("dev",), default="dev",
                        help="Held-out waits for the locked configuration (user decision)")
    parser.add_argument("--arm", choices=list(ARMS))
    parser.add_argument("--shard", type=_shard, default=(0, 1))
    parser.add_argument("--freeze-name", default="freeze.json")
    parser.add_argument("--confirm-live-api", action="store_true")
    args = parser.parse_args()
    root = Path.cwd().resolve()
    output = (root / args.output_dir).resolve()
    if args.mode == "freeze":
        print(json.dumps(freeze(root, output, args.freeze_name), indent=1)[:400])
        return
    if args.mode == "report":
        summary = report(root, output, args.side)
        print(json.dumps({"router": {k: v for k, v in summary["router"].items()
                                     if k != "confusion"}, "calls": summary["calls"],
                          "ALL": {k: v["ALL"] for k, v in summary["arms"].items()}},
                         ensure_ascii=False, indent=1))
        return
    from dotenv import load_dotenv

    load_dotenv(root / ".env", override=False)  # Runtime only; credentials are never logged.
    environment = dict(os.environ)
    if args.mode == "preflight":
        print(json.dumps(preflight({**environment, **COMMON_ENV}), indent=1, ensure_ascii=False))
        return
    if not args.confirm_live_api or args.arm is None:
        raise SystemExit("Live T163D runs require --arm and --confirm-live-api")
    preflight({**environment, **COMMON_ENV})
    receipt = run_arm(root, output, args.side, args.arm, args.shard, environment)
    print(json.dumps({k: receipt[k] for k in ("arm", "shard", "written", "cases", "stopReason",
                                              "qwenCalls", "judgeCalls", "replayHits")}))


if __name__ == "__main__":
    main()
