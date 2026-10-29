"""T164 Q3: router V7 vs V8 on every benchmark v2.2 question (ADR-0116).

One router call per question (decision role, as the engine wires it). Earlier journals are
replayed by request identity, so a V7 decision the T163 runs already made costs nothing; the
rest is live under ``--live-cap``. The receipt reports branch accuracy against the gold
``expectedRoute`` (HYBRID_RAG / HIERARCHICAL_RAG / GENERAL_LLM; clarification and insufficient
cases have no gold route and are reported apart), the gold-Hierarchical cases sent to Hybrid,
the gold-Hybrid cases sent to Hierarchical, type accuracy, and every decision.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from contextlib import ExitStack
from pathlib import Path
from typing import Any, cast

from edu_law_rag.providers.query_factory import QueryChatClient, build_query_providers
from edu_law_rag.providers.workflow import AsyncChatAdapter
from edu_law_rag.workflow.contracts import QuestionContext
from edu_law_rag.workflow.routing import RouterProfile, RoutingAgent

from edu_law_eval.benchmark_paths import BENCHMARK_V2_2, BENCHMARK_V2_2_SPLIT
from edu_law_eval.diagnostic_budget import DiagnosticBudget, wrap_diagnostic_providers
from edu_law_eval.t153_g3_offline import load_responses
from edu_law_eval.t163_dev_live import COMMON_ENV, ReplayThenLive

DATASET, SPLIT = Path(BENCHMARK_V2_2), Path(BENCHMARK_V2_2_SPLIT)
BRANCHES = ("HYBRID_RAG", "HIERARCHICAL_RAG", "GENERAL_LLM")


def summarize(rows: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Branch and type accuracy over the cases that have a gold route."""
    routed = [r for r in rows if r["goldRoute"] in BRANCHES]
    hier = [r for r in routed if r["goldRoute"] == "HIERARCHICAL_RAG"]
    hybrid = [r for r in routed if r["goldRoute"] == "HYBRID_RAG"]
    confusion: dict[str, Counter[str]] = defaultdict(Counter)
    for r in routed:
        confusion[r["goldType"]][r["route"]] += 1
    return {
        "cases": len(routed),
        "branchAccuracy": round(sum(r["route"] == r["goldRoute"] for r in routed)
                                / max(1, len(routed)), 4),
        "typeAccuracy": round(sum(r["type"] == r["goldType"] for r in routed)
                              / max(1, len(routed)), 4),
        "hierarchicalToHybrid": round(sum(r["route"] == "HYBRID_RAG" for r in hier)
                                      / max(1, len(hier)), 4),
        "hybridToHierarchical": round(sum(r["route"] == "HIERARCHICAL_RAG" for r in hybrid)
                                      / max(1, len(hybrid)), 4),
        "fallbacks": sum(r["fallback"] is not None for r in rows),
        "confusion": {k: dict(v) for k, v in sorted(confusion.items())},
        "noGoldRoute": dict(Counter(f"{r['goldType']}->{r['route']}" for r in rows
                                    if r["goldRoute"] not in BRANCHES)),
    }


def run(root: Path, output: Path, profile: str, *, live_cap: int,
        environment: Mapping[str, str], replay: Sequence[Path],
        role: str = "decision") -> dict[str, Any]:
    """``role`` "deep" sends the router prompt to the DEEP role (same Qwen, thinking allowed).
    Replay keys hold messages and schema, not the role, so a DEEP run must not replay
    decision-role journals (T163F v12 trap)."""
    if role == "deep" and replay:
        raise ValueError("A DEEP-role router run must not replay decision-role journals")
    if output.exists():
        raise ValueError("Receipt exists; write a new file")
    cases = json.loads((root / DATASET).read_text("utf-8"))
    split = json.loads((root / SPLIT).read_text("utf-8"))
    dev = set(split["devCaseIds"])
    responses = load_responses(list(replay), ordered=True)
    budget = DiagnosticBudget(output.with_suffix(".budget"), "DEVELOPMENT")
    budget.cap = live_cap
    resources = ExitStack()
    env = {**COMMON_ENV, "ADAPTIVE_ROUTER_PROFILE": profile}
    live = wrap_diagnostic_providers(resources.enter_context(build_query_providers(
        {**environment, **env}, development_deep_thinking=True)), budget,
        allow_deep_thinking=True)
    decision = cast(QueryChatClient, ReplayThenLive(getattr(live, role), responses))
    agent = RoutingAgent(AsyncChatAdapter(decision), profile=RouterProfile(profile))
    rows: list[dict[str, Any]] = []

    async def measure() -> None:
        for case in cases:
            budget.begin(str(case["caseId"]), f"ROUTER_{profile}")
            try:
                routed = await agent.route(str(case["question"]), QuestionContext())
            finally:
                budget.end()
            rows.append({
                "caseId": case["caseId"], "side": "dev" if case["caseId"] in dev else "heldout",
                "goldType": case["reasoning"]["type"],
                "goldRoute": case["reasoning"].get("expectedRoute"),
                "route": routed.route.value,
                "type": routed.reasoning_type.value if routed.reasoning_type else None,
                "fallback": routed.fallback_cause, "confidence": routed.confidence,
            })

    try:
        asyncio.run(measure())
    finally:
        resources.close()
    receipt = {
        "task": "T164 Q3", "decision": "ADR-0116", "profile": profile, "role": role,
        "ALL": summarize(rows),
        "bySide": {side: summarize([r for r in rows if r["side"] == side])
                   for side in ("dev", "heldout")},
        "qwenCalls": budget.calls, "replayHits": getattr(decision, "hits", 0),
        "inputs": {DATASET.as_posix(): case_sha(root / DATASET)}, "cases": rows,
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes((json.dumps(receipt, ensure_ascii=False, indent=1) + "\n").encode("utf-8"))
    return receipt


def case_sha(path: Path) -> str:
    import hashlib

    return hashlib.sha256(path.read_bytes()).hexdigest()


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m edu_law_eval.t164_router_eval")
    parser.add_argument("--repository-root", type=Path, default=Path.cwd())
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--profile", choices=("V7", "V8"), required=True)
    parser.add_argument("--live-cap", type=int, required=True)
    parser.add_argument("--role", choices=("decision", "deep"), default="decision")
    parser.add_argument("--confirm-live-api", action="store_true")
    parser.add_argument("--replay", type=Path, action="append", default=[],
                        help="attempts.jsonl journals whose router calls are replayed")
    args = parser.parse_args(argv)
    if args.live_cap > 0 and not args.confirm_live_api:
        raise SystemExit("Live router calls require --confirm-live-api (ADR-0116 budget)")
    root = args.repository_root.resolve()
    from dotenv import load_dotenv

    load_dotenv(root / ".env", override=False)  # credentials are never logged
    receipt = run(root, (root / args.output).resolve(), args.profile, live_cap=args.live_cap,
                  environment=dict(os.environ), replay=[root / p for p in args.replay],
                  role=args.role)
    print(json.dumps({k: receipt[k] for k in ("profile", "ALL", "qwenCalls", "replayHits")},
                     ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
