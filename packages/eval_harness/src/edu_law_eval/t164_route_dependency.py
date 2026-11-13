"""F21.4 (user 09/11): does "the cited Articles depend on each other" route better than counting?

Only benchmark v2.3. Reads the stored Hybrid answers of ``FULL_HYBRID_ONLY`` and router V7's branch
of ``FULL_SYSTEM_V2``; the only calls are the dependency question on the cases V7 sent to Hybrid
whose answer cites two Articles or more. No answer and no judge, so Overall is not measured here.
One run of one prompt under one hard cap. The real number comes from the sealed benchmark.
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

from edu_law_rag.providers.chat import ProviderRequestError
from edu_law_rag.providers.query_factory import build_query_providers
from edu_law_rag.providers.workflow import AsyncChatAdapter
from edu_law_rag.retrieval.contracts import Evidence
from edu_law_rag.workflow.contracts import AnswerResponse
from edu_law_rag.workflow.route_escalation import (
    DEPENDENCY_PROMPT_SHA256,
    ArticleDependencyJudge,
    ArticleRelation,
    cited_articles,
    spans_articles,
    writes_calculation,
)
from edu_law_rag.workflow.runtime import RESEARCH_PROFILE_V7_ENVIRONMENT

from edu_law_eval.diagnostic_budget import (
    DiagnosticBudget,
    DiagnosticStop,
    append_receipt,
    wrap_diagnostic_providers,
)
from edu_law_eval.t145_adaptive_dev import preflight
from edu_law_eval.t164_q4_answers import DATASETS, RETRIEVALS, routed, rows_of, sign_test

OUTPUT = Path("tmp/t164/route-dependency")
ANSWERS = Path("tmp/t164/r3-answers")
RETRIEVAL = "r3"
HIERARCHICAL, HYBRID = "HIERARCHICAL_RAG", "HYBRID_RAG"
CASE_CALLS = 2  # one call; one more only for a rate-limited attempt the budget journals
# Declared before the run (todo F21.4): whole-set accuracy, held-out accuracy, wrong moves.
GATE = {"all": 0.845, "heldout": 0.828, "wrongMovesBelow": 6}


def _answer(row: Mapping[str, Any]) -> AnswerResponse | None:
    if row.get("actualResponseType") != "ANSWER":
        return None
    return AnswerResponse.model_validate(row["workflowResponse"])


def candidates(v2: Mapping[str, Mapping[str, Any]],
               hybrid: Mapping[str, Mapping[str, Any]]) -> list[str]:
    """Grounded cases V7 sent to Hybrid whose stored Hybrid answer cites two Articles or more."""
    chosen = []
    for case_id, row in v2.items():
        if row.get("expectedRoute") not in (HYBRID, HIERARCHICAL) or routed(row) != HYBRID:
            continue
        answer = _answer(hybrid[case_id])
        if answer is not None and spans_articles(answer):
            chosen.append(case_id)
    return chosen


def _accuracy(hits: Sequence[bool]) -> dict[str, Any]:
    return {"correct": sum(hits), "cases": len(hits),
            "rate": round(sum(hits) / len(hits), 4) if hits else None}


def score(v2: Mapping[str, Mapping[str, Any]], hybrid: Mapping[str, Mapping[str, Any]],
          decisions: Mapping[str, Mapping[str, Any]], dev_ids: set[str]) -> dict[str, Any]:
    """V7 alone, the Article count and the dependency question, on the same grounded cases. An
    unanswered dependency question leaves the question on Hybrid and is listed."""
    grounded = [c for c, r in v2.items() if r.get("expectedRoute") in (HYBRID, HIERARCHICAL)]
    gold = {c: v2[c]["expectedRoute"] for c in grounded}
    first = {c: routed(v2[c]) for c in grounded}
    answers = {c: _answer(hybrid[c]) for c in grounded if first[c] == HYBRID}
    calculates = {c for c, a in answers.items() if a is not None and writes_calculation(a)}
    spans = {c for c, a in answers.items() if a is not None and spans_articles(a)}
    dependent = {c for c, d in decisions.items() if d.get("relation") == ArticleRelation.DEPENDENT}
    policies = {"v7": set(), "articleCount": spans | calculates,
                "dependencyNoCalculation": dependent, "dependency": dependent | calculates}

    def view(moves: set[str]) -> dict[str, Any]:
        def branch(case_id: str) -> str | None:
            return HIERARCHICAL if case_id in moves else first[case_id]

        by_type: dict[str, list[bool]] = defaultdict(list)
        for case_id in grounded:
            by_type[v2[case_id]["reasoningTypeGold"]].append(branch(case_id) == gold[case_id])
        return {
            "all": _accuracy([branch(c) == gold[c] for c in grounded]),
            "dev": _accuracy([branch(c) == gold[c] for c in grounded if c in dev_ids]),
            "heldout": _accuracy([branch(c) == gold[c] for c in grounded if c not in dev_ids]),
            "moves": len(moves),
            "wrongMoves": sorted(c for c in moves if gold[c] == HYBRID),
            "byGoldType": {k: _accuracy(v) for k, v in sorted(by_type.items())},
        }

    views = {name: view(moves) for name, moves in policies.items()}
    chosen = views["dependency"]
    kept = sum((c in dependent) and gold[c] == HIERARCHICAL for c in spans)
    dropped = sum(c in spans - policies["dependency"] and gold[c] == HIERARCHICAL for c in spans)
    fixed = sum(c in spans - policies["dependency"] and gold[c] == HYBRID for c in spans)
    return {
        "policies": views,
        "asked": {
            "cases": len(decisions),
            "relations": dict(Counter(str(d.get("relation")) for d in decisions.values())),
            "unanswered": sorted(c for c, d in decisions.items() if not d.get("relation")),
            "goldHierarchicalKept": kept, "goldHierarchicalDropped": dropped,
            "goldHybridDropped": sorted(c for c in spans
                                        if c not in policies["dependency"] and gold[c] == HYBRID),
            "signVsCount": sign_test(fixed, dropped),
        },
        "gate": {**GATE, "passed": bool(
            chosen["all"]["rate"] >= GATE["all"]
            and chosen["heldout"]["rate"] >= GATE["heldout"]
            and len(chosen["wrongMoves"]) < GATE["wrongMovesBelow"])},
    }


def _inputs(root: Path) -> tuple[dict[str, dict[str, Any]], dict[str, dict[str, Any]], set[str]]:
    split = json.loads((root / DATASETS[RETRIEVAL][1]).read_text("utf-8"))
    return (rows_of(root / ANSWERS / "FULL_SYSTEM_V2"),
            rows_of(root / ANSWERS / "FULL_HYBRID_ONLY"), set(split["devCaseIds"]))


def run(root: Path, environment: Mapping[str, str], *, qwen_cap: int) -> dict[str, Any]:
    v2, hybrid, _ = _inputs(root)
    directory = root / OUTPUT
    directory.mkdir(parents=True, exist_ok=True)
    freeze = directory / "freeze.json"
    if freeze.exists():
        if json.loads(freeze.read_text("utf-8"))["promptSha256"] != DEPENDENCY_PROMPT_SHA256:
            raise SystemExit("The prompt changed since freeze.json: this pilot has one prompt")
    else:
        freeze.write_text(json.dumps({"promptSha256": DEPENDENCY_PROMPT_SHA256, "gate": GATE},
                                     indent=1) + "\n", "utf-8")
    done = rows_of(directory)
    chosen = candidates(v2, hybrid)
    todo = [c for c in chosen if c not in done]
    prior = sum(1 for journal in directory.glob("budget-*/attempts.jsonl")
                for line in journal.read_text("utf-8").splitlines()
                if '"event": "START"' in line)
    if prior + len(todo) > qwen_cap:
        raise SystemExit(f"{prior + len(todo)} calls needed, cap {qwen_cap}: nothing was sent")
    budget = DiagnosticBudget(directory / f"budget-{len(list(directory.glob('budget-*')))}",
                              "DEVELOPMENT", prior_calls=prior)
    budget.cap, budget.workflow_limit = qwen_cap, CASE_CALLS
    env = {**environment, **RETRIEVALS[RETRIEVAL][1], **RESEARCH_PROFILE_V7_ENVIRONMENT}
    stop: str | None = None
    with ExitStack() as resources:
        providers = wrap_diagnostic_providers(
            resources.enter_context(build_query_providers(env, development_deep_thinking=True)),
            budget, allow_deep_thinking=True)
        judge = ArticleDependencyJudge(AsyncChatAdapter(providers.decision))

        async def ask_all() -> None:
            for index, case_id in enumerate(todo, 1):
                row = hybrid[case_id]
                answer = _answer(row)
                assert answer is not None
                evidence = tuple(Evidence.model_validate(item)
                                 for item in row["contextSnapshots"][-1]["evidence"])
                articles = cited_articles(answer, evidence)
                before = budget.calls
                budget.begin(case_id, "ROUTE_DEPENDENCY")
                error: str | None = None
                decision = None
                try:
                    decision = await judge.decide(str(row["question"]), answer.answer, articles)
                except ProviderRequestError as exc:
                    error = type(exc).__name__  # recorded; a case is never retried
                finally:
                    budget.end()
                append_receipt(directory / "rows.jsonl", {
                    "caseId": case_id, "expectedRoute": row["expectedRoute"],
                    "reasoningTypeGold": row["reasoningTypeGold"], "articles": len(articles),
                    "relation": decision.relation.value if decision else None,
                    "reason": decision.reason if decision else None, "error": error,
                    "qwenCalls": budget.calls - before})
                print(f"{index}/{len(todo)} {case_id} "
                      f"{decision.relation.value if decision else error or 'INVALID'} "
                      f"qwen={budget.calls}/{qwen_cap}", flush=True)
                if budget.stop_reason:
                    raise DiagnosticStop(budget.stop_reason)

        try:
            asyncio.run(ask_all())
        except (DiagnosticStop, OSError) as exc:
            stop = budget.stop_reason or f"{type(exc).__name__}: {exc}"
    receipt = {"written": len(rows_of(directory)), "stopReason": stop, "qwenCalls": budget.calls,
               "qwenCap": qwen_cap, "promptSha256": DEPENDENCY_PROMPT_SHA256}
    append_receipt(directory / "segments.jsonl", receipt)
    return receipt


def report(root: Path) -> dict[str, Any]:
    v2, hybrid, dev = _inputs(root)
    summary = score(v2, hybrid, rows_of(root / OUTPUT), dev)
    target = root / OUTPUT / "report.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes((json.dumps(summary, ensure_ascii=False, indent=1) + "\n").encode("utf-8"))
    return summary


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m edu_law_eval.t164_route_dependency")
    parser.add_argument("mode", choices=("candidates", "run", "report"))
    parser.add_argument("--qwen-cap", type=int, default=33)
    parser.add_argument("--confirm-live-api", action="store_true")
    args = parser.parse_args(argv)
    root = Path.cwd().resolve()
    if args.mode == "candidates":
        v2, hybrid, _ = _inputs(root)
        chosen = candidates(v2, hybrid)
        print(json.dumps({"cases": len(chosen), "ids": chosen}))
        return 0
    if args.mode == "report":
        print(json.dumps(report(root), ensure_ascii=False, indent=1))
        return 0
    if not args.confirm_live_api:
        raise SystemExit("This run calls Qwen: it requires --confirm-live-api")
    from dotenv import load_dotenv

    load_dotenv(root / ".env", override=False)  # credentials are never logged
    environment = dict(os.environ)
    preflight({**environment, **RETRIEVALS[RETRIEVAL][1], **RESEARCH_PROFILE_V7_ENVIRONMENT})
    print(json.dumps(run(root, environment, qwen_cap=args.qwen_cap)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
