"""F21.2 (user 08/11): measure router V9's branch accuracy on benchmark v2.3, nothing else.

No answer and no judge: only the router's own Qwen call through the production boundary
``AdaptiveWorkflow.route_decision``, on the research profile with ``V9``. The prompt is written on
the dev side. Held-out runs once, on a prompt already measured on dev; a changed prompt needs a new
tag. Every tag shares one hard Qwen cap. The final numbers come from the sealed benchmark, not here.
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
from typing import Any

from edu_law_rag.providers.chat import ProviderRequestError, ProviderResponseError
from edu_law_rag.providers.query_factory import build_query_providers
from edu_law_rag.workflow.contracts import QuestionContext, RouteDecision
from edu_law_rag.workflow.routing import RouterProfile, router_prompt_sha256
from edu_law_rag.workflow.runtime import RESEARCH_PROFILE_ENVIRONMENT, build_workflow_runtime

from edu_law_eval.diagnostic_budget import (
    DiagnosticBudget,
    DiagnosticStop,
    append_receipt,
    wrap_diagnostic_providers,
)
from edu_law_eval.t145_adaptive_dev import preflight
from edu_law_eval.t164_q4_answers import (
    DATASETS,
    RETRIEVALS,
    routed,
    rows_of,
    sign_test,
)

OUTPUT = Path("tmp/t164/router-v9")
BASELINE = Path("tmp/t164/r3-answers/FULL_SYSTEM_V2")
RETRIEVAL = "r3"
SIDES = ("dev", "heldout", "outscope")
ENVIRONMENT = {**RESEARCH_PROFILE_ENVIRONMENT, "ADAPTIVE_ROUTER_PROFILE": RouterProfile.V9.value}
CASE_CALLS = 2  # one call; one more only for a rate-limited attempt the budget journals
HIERARCHICAL, HYBRID, GENERAL = "HIERARCHICAL_RAG", "HYBRID_RAG", "GENERAL_LLM"


def cases_for(root: Path, side: str) -> list[dict[str, Any]]:
    """The grounded cases of a split side in split order, or the out-of-scope check."""
    dataset, split_path = DATASETS[RETRIEVAL]
    rows = {r["caseId"]: r for r in json.loads((root / dataset).read_text("utf-8"))}
    split = json.loads((root / split_path).read_text("utf-8"))
    ordered = [rows[c] for key in ("devCaseIds", "heldOutCaseIds") for c in split[key]]
    if side == "outscope":
        return [c for c in ordered if c["caseType"] == "OUT_OF_SCOPE"]
    key = {"dev": "devCaseIds", "heldout": "heldOutCaseIds"}[side]
    return [rows[c] for c in split[key]
            if rows[c]["reasoning"].get("expectedRoute") in (HYBRID, HIERARCHICAL)
            and rows[c]["evidence"]]


def spent(output: Path) -> int:
    """Qwen calls of every tag so far: the cap is one budget, never reset by a new tag."""
    return sum(1 for journal in output.glob("*/budget-*/attempts.jsonl")
               for line in journal.read_text("utf-8").splitlines()
               if '"event": "START"' in line)


def check_side(output: Path, tag: str, side: str, prompt_sha256: str) -> None:
    """A tag is one prompt; held-out needs that prompt on dev first and never runs a second one."""
    directory = output / f"{tag}-{side}"
    freeze = directory / "freeze.json"
    if freeze.exists() and json.loads(freeze.read_text("utf-8"))["promptSha256"] != prompt_sha256:
        raise SystemExit(f"{tag}: the prompt changed since freeze.json; use a new tag")
    if side != "heldout":
        return
    dev = output / f"{tag}-dev" / "freeze.json"
    if not dev.exists() or json.loads(dev.read_text("utf-8"))["promptSha256"] != prompt_sha256:
        raise SystemExit(f"{tag}: held-out needs this prompt measured on dev first")
    others = [p.name for p in output.glob("*-heldout") if p.name != directory.name]
    if others:
        raise SystemExit(f"Held-out already ran on {others}: it runs once")


def decision_row(case: Mapping[str, Any], side: str, decision: RouteDecision | None,
                 error: str | None, calls: int) -> dict[str, Any]:
    return {
        "caseId": case["caseId"], "side": side, "caseType": case["caseType"],
        "reasoningTypeGold": case["reasoning"]["type"],
        "expectedRoute": case["reasoning"].get("expectedRoute"),
        "route": decision.route.value if decision else None,
        "reasoningType": decision.reasoning_type.value
        if decision and decision.reasoning_type else None,
        "neededArticleCount": decision.needed_article_count if decision else None,
        "needsCalculation": decision.needs_calculation if decision else None,
        "confidence": decision.confidence if decision else None,
        "fallbackCause": decision.fallback_cause if decision else None,
        "error": error, "qwenCalls": calls,
    }


def _type_is_hierarchical(row: Mapping[str, Any]) -> bool:
    return str(row.get("reasoningType") or "")[:1] == "R"


def _accuracy(hits: Sequence[bool]) -> dict[str, Any]:
    return {"correct": sum(hits), "cases": len(hits),
            "rate": round(sum(hits) / len(hits), 4) if hits else None}


def score(rows: Sequence[Mapping[str, Any]],
          baseline: Mapping[str, str | None] | None = None) -> dict[str, Any]:
    """Branch accuracy overall and by gold type, what each signal contributes, and the pairs with
    the V7 branch of the same cases. An error or a missing decision counts as wrong."""
    graded = [r for r in rows if r["expectedRoute"] in (HYBRID, HIERARCHICAL)]
    by_type: dict[str, list[bool]] = defaultdict(list)
    for row in graded:
        by_type[row["reasoningTypeGold"]].append(row["route"] == row["expectedRoute"])

    def signal(*, articles: bool, calculation: bool) -> dict[str, Any]:
        def branch(row: Mapping[str, Any]) -> str | None:
            if row["route"] is None or row["fallbackCause"]:
                return str(row["route"]) if row["route"] else None
            if row["route"] == GENERAL:
                return GENERAL
            hierarchical = (_type_is_hierarchical(row)
                            or (articles and (row["neededArticleCount"] or 0) >= 2)
                            or (calculation and bool(row["needsCalculation"])))
            return HIERARCHICAL if hierarchical else HYBRID
        return _accuracy([branch(r) == r["expectedRoute"] for r in graded])

    result: dict[str, Any] = {
        "branchAccuracy": _accuracy([r["route"] == r["expectedRoute"] for r in graded]),
        "byGoldType": {k: _accuracy(v) for k, v in sorted(by_type.items())},
        "signals": {"typeOnly": signal(articles=False, calculation=False),
                    "typeAndArticles": signal(articles=True, calculation=False),
                    "typeAndCalculation": signal(articles=False, calculation=True),
                    "all": signal(articles=True, calculation=True)},
        "confusion": {gold: dict(sorted(counts.items()))
                      for gold, counts in sorted(_confusion(graded).items())},
        "fallbacks": dict(Counter(str(r["fallbackCause"]) for r in rows if r["fallbackCause"])),
        "errors": sorted(r["caseId"] for r in rows if r["error"]),
        "sentGeneral": sorted(r["caseId"] for r in graded if r["route"] == GENERAL),
    }
    if baseline is not None:
        shared = [r for r in graded if r["caseId"] in baseline]
        wins = sum(r["route"] == r["expectedRoute"] != baseline[r["caseId"]] for r in shared)
        losses = sum(baseline[r["caseId"]] == r["expectedRoute"] != r["route"] for r in shared)
        result["vsV7"] = {
            "v7": _accuracy([baseline[r["caseId"]] == r["expectedRoute"] for r in shared]),
            "win": wins, "loss": losses, "signP": sign_test(wins, losses),
        }
    return result


def _confusion(rows: Sequence[Mapping[str, Any]]) -> dict[str, Counter[str]]:
    confusion: dict[str, Counter[str]] = defaultdict(Counter)
    for row in rows:
        confusion[str(row["expectedRoute"])][str(row["route"])] += 1
    return confusion


def baseline_routes(root: Path) -> dict[str, str | None]:
    return {case_id: routed(row) for case_id, row in rows_of(root / BASELINE).items()}


def run_side(root: Path, tag: str, side: str, environment: Mapping[str, str],
             *, qwen_cap: int) -> dict[str, Any]:
    output = root / OUTPUT
    prompt = router_prompt_sha256(RouterProfile.V9)
    check_side(output, tag, side, prompt)
    directory = output / f"{tag}-{side}"
    directory.mkdir(parents=True, exist_ok=True)
    freeze = directory / "freeze.json"
    if not freeze.exists():
        freeze.write_text(json.dumps({"tag": tag, "side": side, "promptSha256": prompt},
                                     indent=1) + "\n", "utf-8")
    done = rows_of(directory)
    cases = [c for c in cases_for(root, side) if c["caseId"] not in done]
    before = spent(output)
    if before >= qwen_cap:
        raise SystemExit(f"Qwen cap reached: {before}/{qwen_cap}")
    budget = DiagnosticBudget(directory / f"budget-{len(list(directory.glob('budget-*')))}",
                              "DEVELOPMENT", prior_calls=before)
    budget.cap, budget.workflow_limit = qwen_cap, CASE_CALLS
    env = {**environment, **RETRIEVALS[RETRIEVAL][1], **ENVIRONMENT}
    stop: str | None = None
    with ExitStack() as resources:
        providers = wrap_diagnostic_providers(
            resources.enter_context(build_query_providers(env, development_deep_thinking=True)),
            budget, allow_deep_thinking=True)
        runtime = build_workflow_runtime(root, env, providers=providers)

        async def decide_all() -> None:
            for index, case in enumerate(cases, 1):
                calls = budget.calls
                budget.begin(str(case["caseId"]), f"ROUTER_V9_{tag}")
                decision: RouteDecision | None = None
                error: str | None = None
                try:
                    decision = await runtime.workflow.route_decision(
                        str(case["question"]), QuestionContext())
                except (ProviderRequestError, ProviderResponseError) as exc:
                    error = type(exc).__name__  # recorded as wrong; a case is never retried
                finally:
                    budget.end()
                append_receipt(directory / "rows.jsonl", decision_row(
                    case, side, decision, error, budget.calls - calls))
                print(f"{tag}-{side} {index}/{len(cases)} {case['caseId']} "
                      f"route={decision.route.value if decision else error} "
                      f"qwen={budget.calls}/{qwen_cap}", flush=True)
                if budget.stop_reason:
                    raise DiagnosticStop(budget.stop_reason)

        try:
            asyncio.run(decide_all())
        except (DiagnosticStop, OSError) as exc:
            stop = budget.stop_reason or f"{type(exc).__name__}: {exc}"
        finally:
            runtime.close()
    receipt = {"tag": tag, "side": side, "written": len(rows_of(directory)), "stopReason": stop,
               "qwenCallsTotal": budget.calls, "qwenCap": qwen_cap, "promptSha256": prompt}
    append_receipt(directory / "segments.jsonl", receipt)
    return receipt


def report(root: Path, tag: str) -> dict[str, Any]:
    output = root / OUTPUT
    baseline = baseline_routes(root)
    summary: dict[str, Any] = {"tag": tag, "qwenCallsTotal": spent(output), "sides": {}}
    every: list[Mapping[str, Any]] = []
    for side in SIDES:
        rows = list(rows_of(output / f"{tag}-{side}").values())
        if not rows:
            continue
        if side == "outscope":
            summary["outOfScope"] = {
                "cases": len(rows), "general": sum(r["route"] == GENERAL for r in rows),
                "kept": sorted(r["caseId"] for r in rows if r["route"] != GENERAL)}
            continue
        every.extend(rows)
        summary["sides"][side] = score(rows, baseline)
    if len(summary["sides"]) == 2:
        summary["all"] = score(every, baseline)
    target = output / f"report-{tag}.json"
    target.write_bytes((json.dumps(summary, ensure_ascii=False, indent=1) + "\n").encode("utf-8"))
    return summary


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m edu_law_eval.t164_router_v9")
    parser.add_argument("mode", choices=("run", "report"))
    parser.add_argument("--tag", required=True)
    parser.add_argument("--side", choices=SIDES, default="dev")
    parser.add_argument("--qwen-cap", type=int, default=520)
    parser.add_argument("--confirm-live-api", action="store_true")
    args = parser.parse_args(argv)
    root = Path.cwd().resolve()
    if args.mode == "report":
        print(json.dumps(report(root, args.tag), ensure_ascii=False, indent=1))
        return 0
    if not args.confirm_live_api:
        raise SystemExit("A router run calls Qwen: it requires --confirm-live-api")
    from dotenv import load_dotenv

    load_dotenv(root / ".env", override=False)  # credentials are never logged
    environment = dict(os.environ)
    preflight({**environment, **RETRIEVALS[RETRIEVAL][1], **ENVIRONMENT})
    print(json.dumps(run_side(root, args.tag, args.side, environment, qwen_cap=args.qwen_cap)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
