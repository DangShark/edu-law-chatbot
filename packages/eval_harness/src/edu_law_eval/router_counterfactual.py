"""F29 (user 14/11/2026, plan A): what the router does when Hybrid misses the decisive Article.

Natural paraphrases rarely hide a gold Article from the router (2/48), so the test is controlled:
v2.3 questions with one gold Article, answered by Hybrid, are routed on a view where every unit of
that Article is removed, as if Hybrid had missed it. Router V10.2 is also shown the gold Article by
heading (``HEADING``) or not at all (``ABSENT``). The v2.3 regression (G3) routes each question on
its natural view; G2 runs the Hierarchical branch on the questions whose gold is naturally hidden.
Scope is the regex scope (``ADAPTIVE_SCOPE_EXTRACTION=OFF``): on v2.3 it equals the served scope."""

from __future__ import annotations

import json
import random
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import replace
from pathlib import Path
from typing import Any

from edu_law_rag.workflow.contracts import QuestionContext
from edu_law_rag.workflow.router_evidence import (
    ROUTER_MORE_ARTICLES,
    RouterHeading,
    article_key,
)

from edu_law_eval.router_reach import ReachCase

CF_SEED = 20261114
CF_SIZE = 50
# Declared before measuring (user 14/11): G1 on each counterfactual condition, G2 on the natural
# hidden cases, G3 on v2.3.
G1_MIN_HIERARCHICAL = 0.70
G1_MIN_GAIN = 0.20
G2_MIN_FOUND = 0.60
G3_MAX_HYBRID_SHIFT = 0.05


def counterfactual_cases(cases: Sequence[ReachCase], reach: Mapping[str, Mapping[str, Any]],
                         *, size: int = CF_SIZE, seed: int = CF_SEED) -> tuple[ReachCase, ...]:
    """Hybrid-routed v2.3 cases with exactly one gold Article that the router does see."""
    eligible = [case for case in cases
                if case.expected_route == "HYBRID_RAG" and len(case.gold_articles) == 1
                and not reach[case.case_id]["hidden"]]
    picked = random.Random(seed).sample(eligible, min(size, len(eligible)))
    return tuple(sorted(picked, key=lambda case: case.case_id))


def with_heading(more: Sequence[RouterHeading], gold: RouterHeading, position: int
                 ) -> tuple[RouterHeading, ...]:
    """``more`` with the gold heading at ``position``, renumbered B1.., cut to the usual limit."""
    items = list(more)
    items.insert(min(position, len(items)), gold)
    return tuple(replace(item, id=f"B{index}")
                 for index, item in enumerate(items[:ROUTER_MORE_ARTICLES], start=1))


def heading_position(case_id: str, seed: int = CF_SEED) -> int:
    """Where the gold heading goes, per case, independent of the run order."""
    return random.Random(f"{seed}:{case_id}").randrange(ROUTER_MORE_ARTICLES)


def _decision(decision: Any) -> dict[str, Any]:
    return {"route": decision.route.value,
            "reasoningType": getattr(decision.reasoning_type, "value", None),
            "neededArticleCount": decision.needed_article_count,
            "needsCalculation": decision.needs_calculation,
            "decisiveArticleShown": decision.decisive_article_shown,
            "neededBeyondContext": decision.needed_beyond_context,
            "fallbackCause": decision.fallback_cause}


def hierarchical_share(rows: Sequence[Mapping[str, Any]], arm: str) -> float:
    return (sum(row[arm]["route"] == "HIERARCHICAL_RAG" for row in rows) / len(rows)
            if rows else 0.0)


def route_share(rows: Sequence[Mapping[str, Any]], arm: str, route: str) -> float:
    return sum(row[arm]["route"] == route for row in rows) / len(rows) if rows else 0.0


def gates(cf_rows: Sequence[Mapping[str, Any]], g2_rows: Sequence[Mapping[str, Any]],
          v23_rows: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    base = hierarchical_share(cf_rows, "v10_1")
    g1 = {}
    for arm in ("v10_2_heading", "v10_2_absent"):
        share = hierarchical_share(cf_rows, arm)
        g1[arm] = {"hierarchical": share, "v10_1": base,
                   "pass": share >= G1_MIN_HIERARCHICAL and share - base >= G1_MIN_GAIN - 1e-9}
    found = sum(row["found"] for row in g2_rows)
    g2 = {"found": found, "of": len(g2_rows),
          "pass": bool(g2_rows) and found / len(g2_rows) >= G2_MIN_FOUND}
    shift = abs(route_share(v23_rows, "v10_2", "HYBRID_RAG")
                - route_share(v23_rows, "v10_1", "HYBRID_RAG"))
    fallbacks = {arm: sum(row[arm]["fallbackCause"] is not None for row in v23_rows)
                 for arm in ("v10_1", "v10_2")}
    out_of_scope = [row for row in v23_rows if row["expectedRoute"] == "GENERAL_LLM"]
    kept = {arm: sum(row[arm]["route"] == "GENERAL_LLM" for row in out_of_scope)
            for arm in ("v10_1", "v10_2")}
    g3 = {"hybridShift": shift, "fallbacks": fallbacks, "outOfScopeKept": kept,
          "outOfScopeCases": len(out_of_scope),
          "pass": (shift <= G3_MAX_HYBRID_SHIFT + 1e-9
                   and fallbacks["v10_2"] <= fallbacks["v10_1"]
                   and kept["v10_2"] >= kept["v10_1"])}
    return {"G1": g1, "G2": g2, "G3": g3,
            "pass": all(item["pass"] for item in g1.values()) and g2["pass"] and g3["pass"]}


def route_agreement(rows: Sequence[Mapping[str, Any]], arm: str) -> dict[str, Any]:
    """Informational: the router's branch against the v2.3 label."""
    labelled = [row for row in rows if row["expectedRoute"] in ("HYBRID_RAG", "HIERARCHICAL_RAG",
                                                                "GENERAL_LLM")]
    by_label = Counter((row["expectedRoute"], row[arm]["route"]) for row in labelled)
    return {"agree": sum(row[arm]["route"] == row["expectedRoute"] for row in labelled),
            "of": len(labelled),
            "pairs": {f"{a}->{b}": n for (a, b), n in sorted(by_label.items())}}


def load_v23_route_cases(path: Path) -> tuple[ReachCase, ...]:
    """Every v2.3 case with a route label, gold Articles if any (out-of-scope has none)."""
    from edu_law_eval.router_reach import gold_articles

    cases = json.loads(path.read_text(encoding="utf-8"))
    return tuple(
        ReachCase(case["caseId"], case["question"], gold_articles(case.get("evidence") or ()),
                  case["reasoning"]["expectedRoute"], case["reasoning"]["type"])
        for case in cases if case["reasoning"].get("expectedRoute")
    )


def _rows(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


async def _hierarchical_row(workflow: Any, case: ReachCase) -> dict[str, Any]:
    """G2: does the Hierarchical branch reach the gold Articles Hybrid left out of the view?"""
    shown, _ = await workflow.router_view(case.question, QuestionContext())
    missing = [key for key in case.gold_articles if key not in {a.node_key for a in shown}]
    run = await workflow.retrieve(case.question, QuestionContext(),
                                  request_id=f"g2-{case.case_id}", bookrag_only=True)
    got = {article_key(unit.node_id) for unit in run.evidence}
    return {"caseId": case.case_id, "sourceCaseId": case.source_case_id, "hiddenGold": missing,
            "status": run.status, "found": bool(missing) and all(key in got for key in missing)}


async def run_counterfactual(
    root: Path, development_path: Path, reach_rows_path: Path, hidden: Sequence[ReachCase],
    output: Path, *, qwen_cap: int, base_environment: Mapping[str, str],
    size: int = CF_SIZE, new_profile: str = "V10_2", baseline: Path | None = None,
) -> dict[str, Any]:
    """V10.1 vs ``new_profile``. With ``baseline`` (a previous run directory of the same cases and
    seed), its V10.1 rows and G2 rows are reused and only ``new_profile`` is called; the new
    arms are stored under the ``v10_2*`` keys either way."""
    from edu_law_rag.providers.query_factory import build_query_providers, runtime_deep_thinking
    from edu_law_rag.workflow.runtime import build_workflow_runtime

    from edu_law_eval.capability.adaptive_adapter import (
        CallCapReached,
        CallCounter,
        cap_providers,
        research_environment,
    )
    from edu_law_eval.router_reach import load_development_reach_cases

    reach = {row["caseId"]: row for row in map(json.loads, reach_rows_path.read_text(
        encoding="utf-8").splitlines())}
    cf_cases = counterfactual_cases(load_development_reach_cases(development_path), reach,
                                    size=size)
    v23 = load_v23_route_cases(development_path)
    output.mkdir(parents=True, exist_ok=True)
    counter = CallCounter(qwen_cap, output / "qwen-calls.jsonl")
    base = {**research_environment(base_environment), "ADAPTIVE_SCOPE_EXTRACTION": "OFF"}
    cf_rows: dict[str, dict[str, Any]] = {
        case.case_id: {"caseId": case.case_id, "goldArticle": case.gold_articles[0],
                       "reasoningType": case.reasoning_type,
                       "headingPosition": heading_position(case.case_id) + 1}
        for case in cf_cases}
    v23_rows: dict[str, dict[str, Any]] = {
        case.case_id: {"caseId": case.case_id, "expectedRoute": case.expected_route,
                       "reasoningType": case.reasoning_type} for case in v23}
    g2_rows: list[dict[str, Any]] = []
    g2_capped = False
    profiles: tuple[str, ...] = ("V10_1", new_profile)
    if baseline is not None:
        profiles = (new_profile,)
        old_cf = {row["caseId"]: row for row in _rows(baseline / "counterfactual.jsonl")}
        old_v23 = {row["caseId"]: row for row in _rows(baseline / "v23.jsonl")}
        if set(old_cf) != set(cf_rows) or set(old_v23) != set(v23_rows):
            raise ValueError("baseline was run on other cases")
        for case_id, row in cf_rows.items():
            row["v10_1"] = old_cf[case_id]["v10_1"]
        for case_id, row in v23_rows.items():
            row["v10_1"] = old_v23[case_id]["v10_1"]
        g2_rows = _rows(baseline / "g2.jsonl")
    for profile in profiles:
        environment = {**base, "ADAPTIVE_ROUTER_PROFILE": profile}
        with build_query_providers(environment, development_deep_thinking=runtime_deep_thinking(
                environment)) as providers:
            runtime = build_workflow_runtime(root, environment,
                                             providers=cap_providers(providers, counter))
            workflow = runtime.workflow
            try:
                for case in cf_cases:
                    gold = case.gold_articles[0]
                    shown, pool = await workflow.router_view(
                        case.question, QuestionContext(), exclude=frozenset({gold}))
                    row = cf_rows[case.case_id]
                    row["goldLeaked"] = gold in {a.node_key for a in shown} or gold in pool
                    if profile == "V10_1":
                        counter.case_id = f"cf:{case.case_id}:v10_1"
                        row["v10_1"] = _decision(await workflow.route_with_view(
                            case.question, QuestionContext(), shown))
                        continue
                    absent = workflow.router_headings(pool, shown)
                    resolved = workflow.article_heading(gold)
                    assert resolved is not None, gold
                    heading = RouterHeading(id="B0", document_id=resolved[0],
                                            location=resolved[1],
                                            heading=" ".join(resolved[2].split())[:120],
                                            node_key=gold)
                    with_gold = with_heading(absent, heading, heading_position(case.case_id))
                    counter.case_id = f"cf:{case.case_id}:heading"
                    row["v10_2_heading"] = _decision(await workflow.route_with_view(
                        case.question, QuestionContext(), shown, with_gold))
                    counter.case_id = f"cf:{case.case_id}:absent"
                    row["v10_2_absent"] = _decision(await workflow.route_with_view(
                        case.question, QuestionContext(), shown, absent))
                for case in v23:
                    shown, pool = await workflow.router_view(case.question, QuestionContext())
                    more = workflow.router_headings(pool, shown)
                    counter.case_id = f"v23:{case.case_id}:{profile}"
                    v23_rows[case.case_id]["v10_1" if profile == "V10_1" else "v10_2"] = _decision(
                        await workflow.route_with_view(case.question, QuestionContext(), shown,
                                                       more))
                if profile == new_profile and baseline is None:
                    # Last on purpose: a reached cap here keeps the router rows above.
                    try:
                        for case in hidden:
                            counter.case_id = f"g2:{case.case_id}"
                            g2_rows.append(await _hierarchical_row(workflow, case))
                    except CallCapReached:
                        g2_capped = True
            finally:
                runtime.close()
    cf_list, v23_list = list(cf_rows.values()), list(v23_rows.values())
    for name, rows in (("counterfactual", cf_list), ("v23", v23_list), ("g2", g2_rows)):
        with (output / f"{name}.jsonl").open("w", encoding="utf-8") as handle:
            for item in rows:
                handle.write(json.dumps(item, ensure_ascii=False) + "\n")
    result = {
        "qwenCalls": counter.calls, "qwenCap": qwen_cap, "seed": CF_SEED, "g2Capped": g2_capped,
        "newProfile": new_profile, "baseline": None if baseline is None else baseline.as_posix(),
        "counterfactualCases": len(cf_list),
        "goldLeaked": sum(row["goldLeaked"] for row in cf_list),
        "counterfactual": {arm: {"hierarchical": hierarchical_share(cf_list, arm),
                                 "routes": dict(Counter(row[arm]["route"] for row in cf_list))}
                           for arm in ("v10_1", "v10_2_heading", "v10_2_absent")},
        "v23": {arm: {"routes": dict(Counter(row[arm]["route"] for row in v23_list)),
                      "agreement": route_agreement(v23_list, arm)}
                for arm in ("v10_1", "v10_2")},
        "gates": gates(cf_list, g2_rows, v23_list),
    }
    (output / "gate.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n",
                                      encoding="utf-8")
    return result


__all__ = [
    "CF_SEED",
    "CF_SIZE",
    "counterfactual_cases",
    "gates",
    "heading_position",
    "load_v23_route_cases",
    "route_agreement",
    "run_counterfactual",
    "with_heading",
]
