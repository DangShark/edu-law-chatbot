"""F21.9 (user 09/11): router V10, question + retrieval before any answer, on benchmark v2.3.

Only the router's own call through the production boundary ``AdaptiveWorkflow.route_decision``, on
the research profile with V10. No answer and no judge, so Overall is not measured here. One prompt;
two arms on dev; the arm chosen by the declared rule runs once on held-out and on the out-of-scope
check. ``preview`` makes no call. The real number comes from the sealed benchmark.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import statistics
from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from contextlib import ExitStack
from dataclasses import replace
from pathlib import Path
from time import perf_counter
from typing import Any

from edu_law_rag.providers.query_factory import build_query_providers
from edu_law_rag.workflow.contracts import QuestionContext, RouteDecision
from edu_law_rag.workflow.question_scope import analyze_question
from edu_law_rag.workflow.router_evidence import ArticleLinks, RouterArticle
from edu_law_rag.workflow.routing import RouterProfile, context_decision, router_prompt_sha256
from edu_law_rag.workflow.runtime import (
    RESEARCH_PROFILE_ENVIRONMENT,
    build_workflow_runtime,
    load_graph_v3_release,
    load_rule_graph_release,
)
from edu_law_rag.workflow.scope_guard import out_of_scope_kept

from edu_law_eval.diagnostic_budget import (
    DiagnosticBudget,
    DiagnosticStop,
    append_receipt,
    wrap_diagnostic_providers,
)
from edu_law_eval.t145_adaptive_dev import preflight
from edu_law_eval.t164_q4_answers import RETRIEVALS, routed, rows_of, sign_test
from edu_law_eval.t164_route_90 import code_signals, with_dependency
from edu_law_eval.t164_route_dependency import _inputs
from edu_law_eval.t164_router_v9 import RETRIEVAL, cases_for

OUTPUT = Path("tmp/t164/router-v10")
QWEN_CAP = 388
ENVIRONMENT = {**RESEARCH_PROFILE_ENVIRONMENT, "ADAPTIVE_ROUTER_PROFILE": RouterProfile.V10.value}
ARMS = ("fast", "deep")
SIDES = ("dev", "heldout", "outscope")
HIERARCHICAL, HYBRID, GENERAL = "HIERARCHICAL_RAG", "HYBRID_RAG", "GENERAL_LLM"
CASE_CALLS = 2  # one call; one more only for a rate-limited attempt the budget journals
# Declared before the run (todo F21.9), on the 245 grounded cases.
ADOPT_AT, DISCUSS_AT = 214, 206
PROMPT_SHA256 = router_prompt_sha256(RouterProfile.V10)


def spent(output: Path) -> int:
    """Qwen calls of every arm and side: one budget."""
    return sum(1 for journal in output.glob("*/budget-*/attempts.jsonl")
               for line in journal.read_text("utf-8").splitlines()
               if '"event": "START"' in line)


def decision_row(case: Mapping[str, Any], side: str, decision: RouteDecision,
                 calls: int, seconds: float) -> dict[str, Any]:
    return {
        "caseId": case["caseId"], "side": side, "caseType": case["caseType"],
        "reasoningTypeGold": case["reasoning"]["type"],
        "expectedRoute": case["reasoning"].get("expectedRoute"),
        "route": decision.route.value,
        "finalType": decision.reasoning_type.value if decision.reasoning_type else None,
        "questionType": (decision.question_reasoning_type.value
                         if decision.question_reasoning_type else None),
        "neededArticleCount": decision.needed_article_count,
        "neededArticlesJoined": decision.needed_articles_joined,
        "needsCalculation": decision.needs_calculation,
        "fallbackCause": decision.fallback_cause,
        "qwenCalls": calls, "seconds": round(seconds, 2),
    }


def _rate(hits: Sequence[bool]) -> dict[str, Any]:
    return {"correct": sum(hits), "cases": len(hits),
            "rate": round(sum(hits) / len(hits), 4) if hits else None}


def _is_reasoning(kind: Any) -> bool:
    return str(kind or "").startswith("R")


def choose_arm(fast: Sequence[Mapping[str, Any]],
               deep: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """The declared rule on dev: most correct, then fewest wrong moves, then no thinking."""
    def entry(arm: str, rows: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
        return {"arm": arm, "correct": sum(r["route"] == r["expectedRoute"] for r in rows),
                "cases": len(rows),
                "wrongMoves": sum(r["route"] == HIERARCHICAL and r["expectedRoute"] == HYBRID
                                  for r in rows)}

    first, second = entry("fast", fast), entry("deep", deep)
    better = (second["correct"], -second["wrongMoves"]) > (first["correct"], -first["wrongMoves"])
    return {"chosen": second["arm"] if better else first["arm"], "arms": [first, second]}


def check_side(output: Path, arm: str, side: str) -> None:
    """Dev runs for both arms. The other sides run only for the arm dev chose, after both ended."""
    freeze = output / f"{arm}-{side}" / "freeze.json"
    if freeze.exists() and json.loads(freeze.read_text("utf-8"))["promptSha256"] != PROMPT_SHA256:
        raise SystemExit("The prompt changed since freeze.json: this pilot has one prompt")
    if side == "dev":
        return
    fast, deep = rows_of(output / "fast-dev"), rows_of(output / "deep-dev")
    if not fast or len(fast) != len(deep):
        raise SystemExit("Both arms must finish dev first")
    chosen = choose_arm(list(fast.values()), list(deep.values()))["chosen"]
    if arm != chosen:
        raise SystemExit(f"Held-out and out-of-scope run on the arm dev chose: {chosen}")


def score(rows: Sequence[Mapping[str, Any]], v7: Mapping[str, str | None],
          answer_based: Mapping[str, bool] | None = None) -> dict[str, Any]:
    """Branch accuracy, by gold type, what each signal adds, how often Hybrid was the default, and
    the pairs with V7 and the answer-based rule. A fallback counts as whatever branch it took."""
    graded = [r for r in rows if r["expectedRoute"] in (HYBRID, HIERARCHICAL)]
    by_type: dict[str, list[bool]] = defaultdict(list)
    for row in graded:
        by_type[row["reasoningTypeGold"]].append(row["route"] == row["expectedRoute"])

    def signal(*, question: bool, final: bool, calculation: bool, joined: bool) -> dict[str, Any]:
        def hierarchical(row: Mapping[str, Any]) -> bool:
            if row["fallbackCause"] or row["route"] == GENERAL:
                return bool(row["route"] == HIERARCHICAL)
            return bool((question and _is_reasoning(row["questionType"]))
                        or (final and _is_reasoning(row["finalType"]))
                        or (calculation and row["needsCalculation"])
                        or (joined and row["neededArticlesJoined"]))
        return _rate([hierarchical(r) == (r["expectedRoute"] == HIERARCHICAL) for r in graded])

    def paired(other: Mapping[str, bool], name: str) -> dict[str, Any]:
        shared = [r for r in graded if r["caseId"] in other]
        win = sum((r["route"] == r["expectedRoute"])
                  and other[r["caseId"]] != (r["expectedRoute"] == HIERARCHICAL) for r in shared)
        loss = sum((r["route"] != r["expectedRoute"])
                   and other[r["caseId"]] == (r["expectedRoute"] == HIERARCHICAL) for r in shared)
        return {name: _rate([other[r["caseId"]] == (r["expectedRoute"] == HIERARCHICAL)
                             for r in shared]),
                "win": win, "loss": loss, "signP": sign_test(win, loss)}

    return {
        "branchAccuracy": _rate([r["route"] == r["expectedRoute"] for r in graded]),
        "byGoldType": {k: _rate(v) for k, v in sorted(by_type.items())},
        "signals": {
            "questionTypeOnly": signal(question=True, final=False, calculation=False, joined=False),
            "finalTypeOnly": signal(question=False, final=True, calculation=False, joined=False),
            "eitherType": signal(question=True, final=True, calculation=False, joined=False),
            "eitherTypeCalculation": signal(question=True, final=True, calculation=True,
                                            joined=False),
            "all": signal(question=True, final=True, calculation=True, joined=True),
        },
        "wrongMoves": sorted(r["caseId"] for r in graded
                             if r["route"] == HIERARCHICAL and r["expectedRoute"] == HYBRID),
        "missed": sorted(r["caseId"] for r in graded
                         if r["route"] != HIERARCHICAL and r["expectedRoute"] == HIERARCHICAL),
        "sentGeneral": sorted(r["caseId"] for r in graded if r["route"] == GENERAL),
        "fallbacks": dict(Counter(str(r["fallbackCause"]) for r in graded if r["fallbackCause"])),
        "toHierarchical": sum(r["route"] == HIERARCHICAL for r in graded),
        "secondsMean": round(statistics.mean(r["seconds"] for r in graded), 1) if graded else None,
        "secondsMax": max((r["seconds"] for r in graded), default=None),
        "vsV7": paired({c: b == HIERARCHICAL for c, b in v7.items()}, "v7"),
        **({"vsAnswerBased": paired(answer_based, "answerBased")} if answer_based else {}),
    }


def verdict(correct: int) -> str:
    if correct >= ADOPT_AT:
        return "ADOPT_V10"
    return "USER_AND_MENTOR_DECIDE" if correct >= DISCUSS_AT else "KEEP_ANSWER_BASED"


def _usage(output: Path, directory: str) -> dict[str, Any]:
    tokens, completion, cost, finish = [], [], [], Counter[str]()
    for journal in (output / directory).glob("budget-*/attempts.jsonl"):
        for line in journal.read_text("utf-8").splitlines():
            event = json.loads(line)
            if event.get("event") != "FINISH":
                continue
            wire = event.get("wireResponse") or {}
            finish[str(wire.get("finishReason") or event.get("errorCode"))] += 1
            usage = wire.get("usage") or {}
            if usage:
                tokens.append(usage.get("prompt_tokens") or 0)
                completion.append(usage.get("completion_tokens") or 0)
                cost.append(usage.get("cost_usd") or 0)
    return {"promptTokensMean": round(statistics.mean(tokens)) if tokens else None,
            "completionTokensMean": round(statistics.mean(completion)) if completion else None,
            "completionTokensMax": max(completion, default=None),
            "costUsdTotal": round(sum(cost), 4), "finish": dict(finish)}


def run_side(root: Path, arm: str, side: str, environment: Mapping[str, str]) -> dict[str, Any]:
    output = root / OUTPUT
    check_side(output, arm, side)
    directory = output / f"{arm}-{side}"
    directory.mkdir(parents=True, exist_ok=True)
    freeze = directory / "freeze.json"
    if not freeze.exists():
        freeze.write_text(json.dumps({"arm": arm, "side": side, "promptSha256": PROMPT_SHA256},
                                     indent=1) + "\n", "utf-8")
    done = rows_of(directory)
    cases = [c for c in cases_for(root, side) if c["caseId"] not in done]
    before = spent(output)
    if before + len(cases) > QWEN_CAP:
        raise SystemExit(f"{before + len(cases)} calls needed, cap {QWEN_CAP}: nothing was sent")
    budget = DiagnosticBudget(directory / f"budget-{len(list(directory.glob('budget-*')))}",
                              "DEVELOPMENT", prior_calls=before)
    budget.cap, budget.workflow_limit = QWEN_CAP, CASE_CALLS
    env = {**environment, **RETRIEVALS[RETRIEVAL][1], **ENVIRONMENT}
    stop: str | None = None
    with ExitStack() as resources:
        live = wrap_diagnostic_providers(
            resources.enter_context(build_query_providers(env, development_deep_thinking=True)),
            budget, allow_deep_thinking=True)
        # The router calls the decision role; the deep arm gives it the thinking client.
        providers = replace(live, decision=live.deep) if arm == "deep" else live
        runtime = build_workflow_runtime(root, env, providers=providers)

        async def decide_all() -> None:
            for index, case in enumerate(cases, 1):
                calls = budget.calls
                budget.begin(str(case["caseId"]), f"ROUTER_V10_{arm}")
                started = perf_counter()
                try:
                    decision = await runtime.workflow.route_decision(
                        str(case["question"]), QuestionContext())
                finally:
                    budget.end()
                append_receipt(directory / "rows.jsonl", decision_row(
                    case, side, decision, budget.calls - calls, perf_counter() - started))
                print(f"{arm}-{side} {index}/{len(cases)} {case['caseId']} "
                      f"{decision.route.value} {decision.fallback_cause or ''} "
                      f"qwen={budget.calls}/{QWEN_CAP}", flush=True)
                if budget.stop_reason:
                    raise DiagnosticStop(budget.stop_reason)

        try:
            asyncio.run(decide_all())
        except (DiagnosticStop, OSError) as exc:
            stop = budget.stop_reason or f"{type(exc).__name__}: {exc}"
        finally:
            runtime.close()
    receipt = {"arm": arm, "side": side, "written": len(rows_of(directory)), "stopReason": stop,
               "qwenCallsTotal": budget.calls, "qwenCap": QWEN_CAP, "promptSha256": PROMPT_SHA256}
    append_receipt(directory / "segments.jsonl", receipt)
    return receipt


def journal_key(article: Mapping[str, Any]) -> str:
    """The Article handle a stored prompt implies; the handle itself never reaches the LLM."""
    match = re.search(r"Điều (\d+)", str(article["location"]))
    if match is None:
        return str(article["id"])
    return f"node:{article['document_id']}:attached_regulation:article_{match.group(1)}"


def without_unsure(rows: Mapping[str, Mapping[str, Any]], responses: Mapping[str, str],
                   shown: Mapping[str, Sequence[Mapping[str, Any]]],
                   links: ArticleLinks) -> list[dict[str, Any]]:
    """F21.9 variant, no call: the stored outputs through the same rule, ignoring ``certain``.

    Everything else stays: an out-of-scope answer still meets the scope guard, and a case without
    a valid output keeps the Hybrid branch it took."""
    replayed = []
    for case_id, row in rows.items():
        if case_id not in responses:
            replayed.append(dict(row))
            continue
        articles = tuple(RouterArticle(id=a["id"], document_id=a["document_id"],
                                       location=a["location"], text=a["text"],
                                       node_key=journal_key(a)) for a in shown[case_id])
        payload = json.loads(context_decision(responses[case_id], articles, links,
                                              honor_unsure=False))
        if not payload:
            replayed.append(dict(row))
            continue
        route = payload["route"]
        if route == GENERAL and not out_of_scope_kept(
                str(row.get("question") or ""),
                regulatory_lookup=analyze_question(str(row.get("question") or ""),
                                                   QuestionContext()).regulatory_lookup):
            route = HYBRID  # the production scope guard reopens it
        replayed.append({**row, "route": route, "fallbackCause": None,
                         "finalType": payload.get("reasoningType"),
                         "questionType": payload.get("questionReasoningType"),
                         "neededArticlesJoined": payload.get("neededArticlesJoined"),
                         "needsCalculation": payload.get("needsCalculation")})
    return replayed


def _journal(output: Path, directory: str) -> tuple[dict[str, str], dict[str, list[Any]]]:
    responses: dict[str, str] = {}
    shown: dict[str, list[Any]] = {}
    for journal in (output / directory).glob("budget-*/attempts.jsonl"):
        starts: dict[str, tuple[str, list[Any]]] = {}
        for line in journal.read_text("utf-8").splitlines():
            event = json.loads(line)
            if event.get("event") == "START":
                body = json.loads(event["messages"][-1]["content"])
                starts[str(event["call"])] = (event["caseId"], body["retrievedArticles"])
            elif event.get("status") == "RESPONSE" and str(event.get("call")) in starts:
                case_id, articles = starts[str(event["call"])]
                responses[case_id], shown[case_id] = event["responseText"], articles
    return responses, shown


def variant_report(root: Path, output: Path, arm: str, v7: Mapping[str, str | None],
                   answer_based: Mapping[str, bool], links: ArticleLinks) -> dict[str, Any]:
    """The variant on dev, held-out, both, and the out-of-scope check."""
    questions = {c["caseId"]: c["question"]
                 for side in SIDES for c in cases_for(root, side)}

    def side(name: str) -> list[dict[str, Any]]:
        rows = {c: {**r, "question": questions[c]}
                for c, r in rows_of(output / f"{arm}-{name}").items()}
        return without_unsure(rows, *_journal(output, f"{arm}-{name}"), links)

    dev, held, outside = side("dev"), side("heldout"), side("outscope")
    result: dict[str, Any] = {"arm": arm, "dev": score(dev, v7, answer_based)}
    if held:
        result["heldout"] = score(held, v7, answer_based)
        whole = score([*dev, *held], v7, answer_based)
        result["all"] = {**whole, "verdict": verdict(whole["branchAccuracy"]["correct"])}
    if outside:
        result["outOfScope"] = {"cases": len(outside),
                                "general": sum(r["route"] == GENERAL for r in outside),
                                "kept": sorted(r["caseId"] for r in outside
                                               if r["route"] != GENERAL)}
    return result


def graph_links(root: Path) -> ArticleLinks:
    """The same pairs the runtime builds, read from the two verified releases."""
    profile = RESEARCH_PROFILE_ENVIRONMENT
    edges = load_graph_v3_release(root, profile["ADAPTIVE_GRAPH_V3_RELEASE"])
    graph = load_rule_graph_release(root, profile["ADAPTIVE_RULE_GRAPH_BUNDLE"])
    references = (edge for group in graph.references_by_node.values() for edge in group)
    return ArticleLinks.from_graph(edges.edges, references)


def report(root: Path) -> dict[str, Any]:
    output = root / OUTPUT
    v2, hybrid, _ = _inputs(root)
    v7 = {c: routed(r) for c, r in v2.items()
          if r.get("expectedRoute") in (HYBRID, HIERARCHICAL)}
    answer_based = with_dependency(code_signals(v2, hybrid),
                                   rows_of(root / "tmp/t164/route-90/dependency-deep"))
    summary: dict[str, Any] = {"qwenCallsTotal": spent(output), "qwenCap": QWEN_CAP,
                               "promptSha256": PROMPT_SHA256, "dev": {}}
    dev_rows = {arm: list(rows_of(output / f"{arm}-dev").values()) for arm in ARMS}
    for arm, rows in dev_rows.items():
        if rows:
            summary["dev"][arm] = {**score(rows, v7, answer_based),
                                   "usage": _usage(output, f"{arm}-dev")}
    if all(dev_rows.values()) and len(dev_rows["fast"]) == len(dev_rows["deep"]):
        picked = choose_arm(dev_rows["fast"], dev_rows["deep"])
        summary["choice"] = picked
        arm = picked["chosen"]
        held = list(rows_of(output / f"{arm}-heldout").values())
        if held:
            combined = [*dev_rows[arm], *held]
            whole = score(combined, v7, answer_based)
            summary["heldout"] = {**score(held, v7, answer_based),
                                  "usage": _usage(output, f"{arm}-heldout")}
            summary["all"] = {**whole, "verdict": verdict(whole["branchAccuracy"]["correct"]),
                              "complete": whole["branchAccuracy"]["cases"] == 245}
        outside = list(rows_of(output / f"{arm}-outscope").values())
        if outside:
            summary["outOfScope"] = {
                "cases": len(outside), "general": sum(r["route"] == GENERAL for r in outside),
                "kept": sorted(r["caseId"] for r in outside if r["route"] != GENERAL),
                "fallbacks": dict(Counter(str(r["fallbackCause"]) for r in outside
                                          if r["fallbackCause"]))}
        summary["withoutUnsure"] = variant_report(root, output, arm, v7, answer_based,
                                                  graph_links(root))
    target = output / "report.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes((json.dumps(summary, ensure_ascii=False, indent=1) + "\n").encode("utf-8"))
    return summary


def gold_readable(case: Mapping[str, Any], shown: Mapping[str, str]) -> bool:
    """Every gold quote readable in what the router is shown. Scores the view, never an input."""
    from edu_law_rag.workflow.router_evidence import article_key

    def flat(text: Any) -> str:
        return " ".join(str(text).split()).lower()

    quotes = [(article_key(str(e.get("nodeId"))), flat(e.get("quote")))
              for e in case["evidence"] if e.get("quote")]
    return all(quote[:60] in flat(shown.get(key, "")) for key, quote in quotes)


def preview(root: Path, environment: Mapping[str, str]) -> dict[str, Any]:
    """No LLM call: what router V10 would be shown on every case, through the real runtime."""
    env = {**environment, **RETRIEVALS[RETRIEVAL][1], **ENVIRONMENT}
    cases = [*cases_for(root, "dev"), *cases_for(root, "heldout"), *cases_for(root, "outscope")]
    sizes, counts, readable, empty = [], [], [], []
    with ExitStack() as resources:
        providers = resources.enter_context(
            build_query_providers(env, development_deep_thinking=True))
        runtime = build_workflow_runtime(root, env, providers=providers)
        links = runtime.workflow._routing._article_links

        async def look_at_all() -> None:
            for case in cases:
                articles = await runtime.workflow.router_articles(
                    str(case["question"]), QuestionContext())
                if not articles:
                    empty.append(case["caseId"])
                counts.append(len(articles))
                sizes.append(sum(len(a.text.encode("utf-8")) for a in articles))
                if case["evidence"]:
                    readable.append(gold_readable(case, {a.node_key: a.text for a in articles}))

        try:
            asyncio.run(look_at_all())
        finally:
            runtime.close()
    return {"cases": len(cases), "articleLinks": len(links) if links is not None else None,
            "articlesMean": round(statistics.mean(counts), 2), "articlesMax": max(counts),
            "bytesMean": round(statistics.mean(sizes)), "bytesMax": max(sizes), "empty": empty,
            "goldReadable": _rate(readable)}


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m edu_law_eval.t164_router_v10")
    parser.add_argument("mode", choices=("preview", "run", "report"))
    parser.add_argument("--arm", choices=ARMS)
    parser.add_argument("--side", choices=SIDES, default="dev")
    parser.add_argument("--confirm-live-api", action="store_true")
    args = parser.parse_args(argv)
    root = Path.cwd().resolve()
    if args.mode == "report":
        print(json.dumps(report(root), ensure_ascii=False, indent=1))
        return 0
    from dotenv import load_dotenv

    load_dotenv(root / ".env", override=False)  # credentials are never logged
    environment = dict(os.environ)
    preflight({**environment, **RETRIEVALS[RETRIEVAL][1], **ENVIRONMENT})
    if args.mode == "preview":
        print(json.dumps(preview(root, environment), ensure_ascii=False))
        return 0
    if not args.confirm_live_api or args.arm is None:
        raise SystemExit("A run calls Qwen: it requires --arm and --confirm-live-api")
    print(json.dumps(run_side(root, args.arm, args.side, environment)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
