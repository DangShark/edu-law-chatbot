"""F29: where the gold Articles sit in what the router sees, with no LLM call.

The router (V10.1) reads the first Articles of the Hybrid answer pack and may only name those.
This module ranks every gold Article of a case in that list and in the wider Hybrid candidate pool,
so a development set can keep the cases whose gold Article is out of the router's view."""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

from edu_law_rag.workflow.contracts import QuestionContext
from edu_law_rag.workflow.router_evidence import RouterArticle, article_key

ROUTES = ("HYBRID_RAG", "HIERARCHICAL_RAG")


@dataclass(frozen=True)
class ReachCase:
    case_id: str
    question: str
    gold_articles: tuple[str, ...]
    expected_route: str
    reasoning_type: str
    source_case_id: str | None = None


def gold_articles(evidence: Iterable[Mapping[str, Any]]) -> tuple[str, ...]:
    """Article keys of the gold evidence, in first-seen order."""
    return tuple(dict.fromkeys(article_key(str(item["nodeId"])) for item in evidence))


def load_development_reach_cases(path: Path) -> tuple[ReachCase, ...]:
    """v2.3 cases routed to a retrieval branch that carry gold evidence."""
    cases = json.loads(path.read_text(encoding="utf-8"))
    return tuple(
        ReachCase(case["caseId"], case["question"], gold_articles(case["evidence"]),
                  case["reasoning"]["expectedRoute"], case["reasoning"]["type"])
        for case in cases
        if case["reasoning"].get("expectedRoute") in ROUTES and case.get("evidence")
    )


def load_rewrite_cases(path: Path) -> tuple[ReachCase, ...]:
    """A rewrite set: each case carries its source case's gold Articles and expected route."""
    payload = json.loads(path.read_text(encoding="utf-8"))
    return tuple(
        ReachCase(case["caseId"], case["question"], tuple(case["goldArticles"]),
                  case["expectedRoute"], case["reasoningType"], case["sourceCaseId"])
        for case in payload["cases"]
    )


def attach_gold(rewrites: Sequence[Mapping[str, str]], development: Sequence[ReachCase]
                ) -> tuple[ReachCase, ...]:
    """Rewritten questions keep their source case's gold Articles, route and type."""
    sources = {case.case_id: case for case in development}
    cases = []
    for index, item in enumerate(rewrites, start=1):
        source = sources[item["sourceCaseId"]]
        cases.append(ReachCase(f"rh-{index:03d}", item["question"], source.gold_articles,
                               source.expected_route, source.reasoning_type, source.case_id))
    return tuple(cases)


def rewrite_case_payload(case: ReachCase) -> dict[str, Any]:
    return {"caseId": case.case_id, "sourceCaseId": case.source_case_id,
            "question": case.question, "goldArticles": list(case.gold_articles),
            "expectedRoute": case.expected_route, "reasoningType": case.reasoning_type}


class ArticleView(Protocol):
    async def router_articles(self, question: str, context: QuestionContext
                              ) -> tuple[RouterArticle, ...]: ...

    async def router_article_pool(self, question: str, context: QuestionContext
                                  ) -> tuple[str, ...]: ...


def _rank(key: str, ranked: Sequence[str]) -> int | None:
    return ranked.index(key) + 1 if key in ranked else None


def reach_row(case: ReachCase, shown: Sequence[str], pool: Sequence[str]) -> dict[str, Any]:
    """Ranks are 1-based; None means absent. ``hidden`` = some gold Article is not shown."""
    golds = [{"article": key, "shownRank": _rank(key, shown), "poolRank": _rank(key, pool)}
             for key in case.gold_articles]
    missing = [gold for gold in golds if gold["shownRank"] is None]
    return {
        "caseId": case.case_id, "sourceCaseId": case.source_case_id,
        "expectedRoute": case.expected_route, "reasoningType": case.reasoning_type,
        "shownCount": len(shown), "gold": golds,
        "hidden": bool(missing),
        "allHidden": len(missing) == len(golds),
        "missingInPool": sum(gold["poolRank"] is None for gold in missing),
    }


async def reach_rows(cases: Sequence[ReachCase], view: ArticleView) -> list[dict[str, Any]]:
    rows = []
    for case in cases:
        shown = await view.router_articles(case.question, QuestionContext())
        pool = await view.router_article_pool(case.question, QuestionContext())
        rows.append(reach_row(case, [article.node_key for article in shown], pool))
    return rows


def reach_summary(rows: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    def share(predicate: Any) -> int:
        return sum(1 for row in rows if predicate(row))

    hidden_pool_ranks = Counter(
        "absent" if gold["poolRank"] is None else
        "9-30" if gold["poolRank"] <= 30 else ">30"
        for row in rows for gold in row["gold"] if gold["shownRank"] is None)
    return {
        "cases": len(rows),
        "allGoldShown": share(lambda row: not row["hidden"]),
        "someGoldHidden": share(lambda row: row["hidden"]),
        "allGoldHidden": share(lambda row: row["allHidden"]),
        "hiddenByRoute": dict(Counter(row["expectedRoute"] for row in rows if row["hidden"])),
        "hiddenGoldPoolRank": dict(hidden_pool_ranks),
    }


async def run_reach(root: Path, sets: Mapping[str, Sequence[ReachCase]], output: Path, *,
                    base_environment: Mapping[str, str]) -> dict[str, Any]:
    """Build the served runtime with a zero call cap: any LLM call stops the run."""
    from edu_law_rag.providers.query_factory import build_query_providers, runtime_deep_thinking
    from edu_law_rag.workflow.runtime import build_workflow_runtime

    from edu_law_eval.capability.adaptive_adapter import (
        CallCounter,
        cap_providers,
        research_environment,
    )

    environment = research_environment(base_environment)
    output.mkdir(parents=True, exist_ok=True)
    counter = CallCounter(0, output / "qwen-calls.jsonl")
    result: dict[str, Any] = {"note": "scope = regex only (no extraction call); 0 LLM call"}
    with build_query_providers(environment, development_deep_thinking=runtime_deep_thinking(
            environment)) as providers:
        runtime = build_workflow_runtime(root, environment,
                                         providers=cap_providers(providers, counter))
        try:
            for name, cases in sets.items():
                rows = await reach_rows(cases, runtime.workflow)
                with (output / f"{name}.jsonl").open("w", encoding="utf-8") as handle:
                    for row in rows:
                        handle.write(json.dumps(row, ensure_ascii=False) + "\n")
                result[name] = reach_summary(rows)
        finally:
            runtime.close()
    result["qwenCalls"] = counter.calls
    (output / "reach.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n",
                                       encoding="utf-8")
    return result


class RouteView(ArticleView, Protocol):
    async def route_decision(self, question: str, context: QuestionContext) -> Any: ...


async def route_rows(cases: Sequence[ReachCase], view: RouteView) -> list[dict[str, Any]]:
    """The served router's decision next to the reach of each case (scope + router calls)."""
    rows = []
    for case in cases:
        shown = await view.router_articles(case.question, QuestionContext())
        pool = await view.router_article_pool(case.question, QuestionContext())
        decision = await view.route_decision(case.question, QuestionContext())
        row = reach_row(case, [article.node_key for article in shown], pool)
        row["router"] = {
            "route": decision.route.value,
            "reasoningType": getattr(decision.reasoning_type, "value", None),
            "neededArticleCount": decision.needed_article_count,
            "needsCalculation": decision.needs_calculation,
            "fallbackCause": decision.fallback_cause,
        }
        rows.append(row)
    return rows


async def run_route_probe(root: Path, sets: Mapping[str, Sequence[ReachCase]], output: Path, *,
                          qwen_cap: int, base_environment: Mapping[str, str]) -> dict[str, Any]:
    """F29: the served router (V10.1 + scope step) on chosen cases, behind a hard call cap."""
    from edu_law_rag.providers.query_factory import build_query_providers, runtime_deep_thinking
    from edu_law_rag.workflow.runtime import build_workflow_runtime

    from edu_law_eval.capability.adaptive_adapter import (
        CallCounter,
        cap_providers,
        research_environment,
    )

    environment = research_environment(base_environment)
    output.mkdir(parents=True, exist_ok=True)
    counter = CallCounter(qwen_cap, output / "qwen-calls.jsonl")
    result: dict[str, Any] = {"routerProfile": environment["ADAPTIVE_ROUTER_PROFILE"]}
    with build_query_providers(environment, development_deep_thinking=runtime_deep_thinking(
            environment)) as providers:
        runtime = build_workflow_runtime(root, environment,
                                         providers=cap_providers(providers, counter))
        try:
            for name, cases in sets.items():
                rows = await route_rows(cases, runtime.workflow)
                with (output / f"{name}.jsonl").open("w", encoding="utf-8") as handle:
                    for row in rows:
                        handle.write(json.dumps(row, ensure_ascii=False) + "\n")
                result[name] = {
                    "cases": len(rows),
                    "routes": dict(Counter(row["router"]["route"] for row in rows)),
                    "hiddenRoutes": dict(Counter(row["router"]["route"]
                                                 for row in rows if row["hidden"])),
                }
        finally:
            runtime.close()
    result["qwenCalls"] = counter.calls
    (output / "route-probe.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return result


__all__ = [
    "RouteView",
    "route_rows",
    "run_route_probe",
    "ReachCase",
    "attach_gold",
    "gold_articles",
    "load_development_reach_cases",
    "load_rewrite_cases",
    "reach_row",
    "reach_rows",
    "reach_summary",
    "rewrite_case_payload",
    "run_reach",
]
