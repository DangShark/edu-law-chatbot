"""T163F F1/F7: text-free Hierarchical retrieval on every gold-Hierarchical dev case (ADR-0115).

0 LLM by default: the planner responses of the T163D HIER_A2 run are replayed (order-keeping
request identity) and the router V7 reasoning type of each case is read from the HYBRID_A row,
so every case sees the plan and route type of the live run. A request that was never made live
(Select_by_Section for a router-typed R5 the planner had not marked as structure) is reported
as ``replayMissing`` and left out; ``--live-sections`` would make those few planner calls.

Measured on the evidence the engine hands to generation (Article merge, 36 KB cap):
- ``native``: GRAPH_NATIVE_V1 alone — the gate of ADR-0115 (gold recall ≥ 0.95 and every gold
  node present in ≥ 0.90 of the cases, over all gold-Hierarchical dev cases);
- ``withEscalation``: weakly anchored cases take the Hybrid branch's evidence instead.
Each missed gold node is put in its first failing stage (LINK_MISS / NOT_IN_POOL / CUT).
Held-out is never read.
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from contextlib import ExitStack
from dataclasses import replace
from pathlib import Path
from typing import Any, cast

from edu_law_rag.providers.query_factory import (
    QueryChatClient,
    QueryProviders,
    build_query_providers,
)
from edu_law_rag.retrieval.contracts import RetrievalRequest
from edu_law_rag.workflow.contracts import (
    QuestionContext,
    ReasoningType,
    Route,
    RouteDecision,
    RouteReason,
)
from edu_law_rag.workflow.engine import weak_anchor
from edu_law_rag.workflow.question_scope import analyze_question
from edu_law_rag.workflow.runtime import build_workflow_runtime
from edu_law_rag.workflow.version_plan import VersionAblation, retrieval_documents

from edu_law_eval.benchmark_paths import BENCHMARK_V2_3, BENCHMARK_V2_3_SPLIT
from edu_law_eval.diagnostic_budget import DiagnosticBudget, wrap_diagnostic_providers
from edu_law_eval.offline_branch_eval import OfflineChatClient
from edu_law_eval.retrieval_recall import case_recall, context_unit, grouped_macro
from edu_law_eval.t153_g3_offline import load_responses
from edu_law_eval.t163_dev_live import COMMON_ENV, OUTPUT, ReplayThenLive, router_type, rows_of

# User 26/10: T163F measures on benchmark v2.1 (audited corrections, same IDs and split).
# User 26/10: v2.2 (300 câu) là benchmark từ nay; 28/10: v2.3 = v2.2 sửa câu chữ 54 câu.
# Receipt cũ ghi v2.1/v2.2 trong `inputs`.
DATASET, SPLIT = Path(BENCHMARK_V2_3), Path(BENCHMARK_V2_3_SPLIT)

ENVIRONMENT = {**COMMON_ENV, "ADAPTIVE_BOOKRAG_PROFILE": "GRAPH_NATIVE_V1"}
GATE = {"recall": 0.95, "allFound": 0.90}
SOURCE_ARM = "HIER_A2"
# T163F: gold-reference F1 of the context prefix at the full pack and two smaller budgets.
BUDGETS = (36000, 18000, 12000)
# Profile flags of ADR-0115 an experiment may set (``--env``), and the Rule Graph / Graph v3
# releases a curated data candidate replaces (T164-R B); anything else is refused.
TUNABLE = frozenset({"ADAPTIVE_CONCEPT_ALIAS_SCOPE", "ADAPTIVE_HIERARCHY_ORDER",
                     "ADAPTIVE_GRAPH_NATIVE_PACK", "ADAPTIVE_ARTICLE_SELECTION",
                     "ADAPTIVE_CONCEPT_CARDS", "ADAPTIVE_GRAPH_WALK",
                     "ADAPTIVE_GRAPH_DEFINES", "ADAPTIVE_RULE_FACETS",
                     "ADAPTIVE_CONCEPT_EQUIVALENCE", "ADAPTIVE_EVIDENCE_SET",
                     "ADAPTIVE_RULE_GRAPH_BUNDLE", "ADAPTIVE_GRAPH_V3_RELEASE"})


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


SIDES = {"dev": ("devCaseIds",), "heldout": ("heldOutCaseIds",),
         "all": ("devCaseIds", "heldOutCaseIds")}


def gold_hierarchical(root: Path, side: str = "dev", *, dataset: Path = DATASET,
                      split_path: Path = SPLIT,
                      population: str = "HIERARCHICAL_RAG") -> list[dict[str, Any]]:
    """Gold-Hierarchical cases with evidence; held-out only when ``side`` asks for it (user
    25/10: score the branch on every gold-Hierarchical case of both splits). ``population``
    "HYBRID_RAG" takes the gold-Hybrid cases instead (T164 Q3 C: the cost of a misroute)."""
    rows = {r["caseId"]: r for r in json.loads((root / dataset).read_text("utf-8"))}
    split = json.loads((root / split_path).read_text("utf-8"))
    if split["sourceSha256"] != _sha(root / dataset):
        raise ValueError("Split does not belong to the locked benchmark")
    return [rows[c] for key in SIDES[side] for c in split[key]
            if rows[c]["reasoning"].get("expectedRoute") == population
            and rows[c]["evidence"]]


def score(gold: set[str], shown: set[str]) -> dict[str, Any]:
    return {"goldFound": len(gold & shown), "gold": len(gold), "allFound": gold <= shown}


def summarize(rows: Sequence[Mapping[str, Any]], key: str) -> dict[str, Any]:
    scored = [r[key] for r in rows if r.get(key)]
    gold = sum(s["gold"] for s in scored)
    return {"cases": len(scored),
            "recall": round(sum(s["goldFound"] for s in scored) / gold, 4) if gold else None,
            "allFound": round(sum(s["allFound"] for s in scored) / len(scored), 4)
            if scored else None}


def budget_quality(gold: set[str], units: Sequence[tuple[set[str], int]],
                   budgets: Sequence[int] = BUDGETS) -> dict[str, dict[str, float]]:
    """Gold-reference precision/recall/F1 of the context prefix that fits each byte budget.

    Precision is the share of units covering some gold node (the gold is a minimal set, so
    it is a lower bound); recall is the share of gold nodes shown."""
    result: dict[str, dict[str, float]] = {}
    for budget in budgets:
        kept: list[set[str]] = []
        used = 0
        for covered, size in units:
            if used + size > budget:
                break
            kept.append(covered)
            used += size
        shown = set().union(*kept) if kept else set()
        precision = sum(1 for c in kept if c & gold) / len(kept) if kept else 0.0
        recall = len(gold & shown) / len(gold) if gold else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        result[str(budget)] = {"P": precision, "R": recall, "F1": f1,
                               "allFound": float(gold <= shown)}
    return result


def mean_quality(rows: Sequence[Mapping[str, Any]]) -> dict[str, dict[str, float]]:
    scored = [r["quality"] for r in rows if r.get("quality")]
    if not scored:
        return {}
    return {budget: {key: round(sum(q[budget][key] for q in scored) / len(scored), 4)
                     for key in scored[0][budget]} for budget in scored[0]}


def stored_router_row(row: Mapping[str, Any] | None,
                      question: str) -> Mapping[str, Any] | None:
    """The T163D router V7 row of a case, only while it routed the benchmark's current question
    (v2.3 re-worded 53 questions, user 28/10); otherwise the router runs on the new wording."""
    return row if row is not None and row.get("question") == question else None


def report_groups(row: Mapping[str, Any]) -> tuple[str, ...]:
    """ADR-0117 reporting groups: all cases, each side, each gold type, type within side."""
    return ("ALL", row["side"], row["type"], f"{row['side']}/{row['type']}")


def stage(node: str, shown: set[str], linked: set[str], sections: set[str], ranked: set[str],
          article_concepts: Mapping[str, set[str]], index: Any,
          family_of: Mapping[str, str]) -> str:
    if node in shown:
        return "FOUND"
    article = index.ancestor(node, "ARTICLE") or node
    if not (article_concepts.get(article, set()) & linked) and node not in sections:
        return "LINK_MISS"
    return "NOT_IN_POOL" if family_of.get(node, node) not in ranked else "CUT"


def run(root: Path, output: Path, *, aliases: str | None = None, selection: bool = False,
        live_cap: int = 0, environment: Mapping[str, str] | None = None,
        replay: Sequence[Path] = (), gt_link_repair: str | None = None,
        tuning: Mapping[str, str] | None = None, side: str = "dev",
        population: str = "HIERARCHICAL_RAG", branch: str = "HIERARCHICAL_RAG",
        ) -> dict[str, Any]:
    """``aliases`` names a concept-alias release (B); ``selection`` lets Qwen choose concepts
    (A). ``live_cap`` > 0 makes requests the HIER_A2 journals do not hold live (the concept
    choice, a Select_by_Section never run) under that Qwen cap; 0 keeps the run at 0 LLM.
    ``replay`` adds earlier journals of this harness (concept choices) to the replayed calls;
    ``tuning`` sets ``TUNABLE`` profile flags. A case with no router V7 row of the T163D dev
    run (every held-out case) gets its reasoning type from a live router V7 call."""
    if side not in SIDES:
        raise ValueError(f"side must be one of {sorted(SIDES)}")
    if output.exists():
        raise ValueError("Receipt exists; write a new file")
    if set(tuning or {}) - TUNABLE:
        raise ValueError(f"Only {sorted(TUNABLE)} may be tuned")
    source = root / OUTPUT / "dev"
    router = rows_of(source, "HYBRID_A")
    responses = load_responses(
        [*sorted((source / SOURCE_ARM).glob("*/budget-*/attempts.jsonl")), *replay],
        ordered=True)
    env = {**ENVIRONMENT, **({"ADAPTIVE_CONCEPT_ALIASES": aliases} if aliases else {}),
           **({"ADAPTIVE_CONCEPT_SELECTION": "QWEN_V1"} if selection else {}),
           **({"ADAPTIVE_GT_LINK_REPAIR": gt_link_repair} if gt_link_repair else {}),
           **dict(tuning or {})}
    resources = ExitStack()
    budget: DiagnosticBudget | None = None
    if live_cap > 0:
        budget = DiagnosticBudget(output.with_suffix(".budget"), "DEVELOPMENT")
        budget.cap = live_cap
        live = wrap_diagnostic_providers(resources.enter_context(build_query_providers(
            {**dict(environment or {}), **env}, development_deep_thinking=True)),
            budget, allow_deep_thinking=True)
        providers = replace(
            live, decision=cast(QueryChatClient, ReplayThenLive(live.decision, responses)),
            deep=cast(QueryChatClient, ReplayThenLive(live.deep, responses)),
            planner=cast(QueryChatClient, ReplayThenLive(live.planner, responses)))
    else:
        refuse = cast(QueryChatClient, OfflineChatClient())
        replayed = cast(QueryChatClient, ReplayThenLive(refuse, responses))
        providers = QueryProviders(decision=replayed, fast=refuse, deep=replayed,
                                   planner=replayed, rerank=refuse, support=refuse,
                                   resources=resources)
    runtime = build_workflow_runtime(root, env, providers=providers)
    workflow, retriever = runtime.workflow, runtime.bookrag
    if retriever is None or retriever.bookindex is None:
        raise ValueError("GRAPH_NATIVE_V1 runtime has no BookIndex operators")
    index = retriever.bookindex.index
    family_of = retriever.operators.family_index.family_for_node
    article_concepts: dict[str, set[str]] = defaultdict(set)
    for concept, nodes in index.concept_nodes.items():
        for node in nodes:
            article_concepts[index.ancestor(node, "ARTICLE") or node].add(concept)
    records: list[dict[str, Any]] = []
    dev_ids = set(json.loads((root / SPLIT).read_text("utf-8"))["devCaseIds"])

    async def measure() -> None:
        for case in gold_hierarchical(root, side, population=population):
            question = str(case["question"])
            if budget is not None:
                budget.begin(str(case["caseId"]), "NATIVE")
            try:
                stored = stored_router_row(router.get(case["caseId"]), question)
                if stored is not None:
                    kind = router_type(stored)
                else:
                    routed = await workflow._routing.route(question, QuestionContext())
                    kind = routed.reasoning_type.value if routed.reasoning_type else None
            except RuntimeError:
                records.append({"caseId": case["caseId"], "type": case["reasoning"]["type"],
                                "replayMissing": True})
                continue
            finally:
                if budget is not None:
                    budget.end()
            analysis = analyze_question(question, QuestionContext())
            request = RetrievalRequest(question=question, top_k=40, reasoning_type=kind,
                                       document_ids=retrieval_documents(analysis,
                                                                        VersionAblation.NONE))
            decision = RouteDecision(route=Route(branch), confidence=1,
                                     reason=RouteReason.MULTI_PROVISION,
                                     reasoning_type=ReasoningType(kind) if kind else None)
            facets = workflow._question_facets(question)
            record: dict[str, Any] = {"caseId": case["caseId"],
                                      "type": case["reasoning"]["type"], "routerType": kind}
            gold = {e["nodeId"] for e in case["evidence"]}
            if budget is not None:
                budget.begin(str(case["caseId"]), "NATIVE")
            try:
                selection, _ = await workflow._prepare_evidence(request, decision, facets)
            except RuntimeError:
                records.append({**record, "replayMissing": True})
                continue
            finally:
                if budget is not None:
                    budget.end()
            shown = {n for e in selection.evidence for n in (e.node_id, *e.covered_node_ids)}
            diag = selection.diagnostics
            anchor = diag.get("bookIndex", {}).get("anchor", {})
            linked = set(anchor.get("linkedConcepts", []))
            sections = {n for s in diag.get("validatedPlan", {}).get("sections", [])
                        for n in index.section_nodes(s)}
            ranked = set(diag.get("rankedFamilyIds", []))
            units = [({e.node_id, *e.covered_node_ids}, len(e.text.encode("utf-8")))
                     for e in selection.evidence]
            context = [context_unit(e.node_id, e.covered_node_ids, e.text)
                       for e in selection.evidence]
            plan = diag.get("validatedPlan", {})
            origins = diag.get("bookIndex", {}).get("familyOrigins", {})
            record.update({
                "side": "dev" if case["caseId"] in dev_ids else "heldout",
                "missed": {n: stage(n, shown, linked, sections, ranked, article_concepts, index,
                                    family_of) for n in sorted(gold - shown)},
                "articles": anchor.get("articles", []), "concepts": plan.get("concepts", []),
                "sections": plan.get("sections", []), "intent": plan.get("intent"),
                "native": score(gold, shown), "weak": weak_anchor(diag),
                "quality": budget_quality(gold, units),
                # ADR-0117: Macro Recall@k / allFound at the reporting cutoffs.
                "recallAt": case_recall(gold, context),
                "bytes": sum(len(e.text.encode("utf-8")) for e in selection.evidence),
                "stages": dict(Counter(stage(n, shown, linked, sections, ranked,
                                             article_concepts, index, family_of) for n in gold)),
                "plannerFallback": diag.get("validatedPlan", {}).get("fallback"),
                "evidenceSet": diag.get("evidenceSetSelection"),  # T164-R B
                # T164 P5/Q2: the final context, in order, to study packing and stopping.
                "units": [{"node": e.node_id, "bytes": len(e.text.encode("utf-8")),
                           "covered": sorted(e.covered_node_ids),
                           "gold": bool(gold & {e.node_id, *e.covered_node_ids}),
                           "added": diag.get("bookIndexRelations", {}).get(e.node_id),
                           # T164-R: which operator brought the unit (Link/Tree/Graph share).
                           "origin": origins.get(family_of.get(e.node_id, e.node_id))}
                          for e in selection.evidence],
            })
            if record["weak"]:
                hybrid = decision.model_copy(update={"route": Route.HYBRID_RAG})
                escalated, _ = await workflow._prepare_evidence(request, hybrid, facets)
                hybrid_shown = {n for e in escalated.evidence
                                for n in (e.node_id, *e.covered_node_ids)}
                record["withEscalation"] = score(gold, hybrid_shown)
                record["recallAtWithEscalation"] = case_recall(
                    gold, [context_unit(e.node_id, e.covered_node_ids, e.text)
                           for e in escalated.evidence])
            else:
                record["withEscalation"] = record["native"]
                record["recallAtWithEscalation"] = record["recallAt"]
            records.append(record)

    try:
        asyncio.run(measure())
    finally:
        runtime.resources.close()
        resources.close()
    measured = [r for r in records if not r.get("replayMissing")]
    by_type: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in measured:
        by_type[r["type"]].append(r)
    native = summarize(measured, "native")
    sides = {s: [r for r in measured if r["side"] == s] for s in ("dev", "heldout")}
    receipt = {
        "task": "T163F", "decision": "ADR-0115", "side": side,
        "population": f"gold {population} cases with evidence (expectedRoute), {side}",
        "branch": branch,
        "bySide": {s: {"native": summarize(rows, "native"), "quality": mean_quality(rows),
                       **{k: summarize([r for r in rows if r["type"] == k], "native")
                          for k in sorted(by_type)}}
                   for s, rows in sides.items() if rows},
        "gate": {**GATE, "measured": native,
                 "passed": bool(native["recall"] is not None and native["recall"] >= GATE["recall"]
                                and native["allFound"] >= GATE["allFound"])},
        "native": {"ALL": native,
                   **{k: summarize(v, "native") for k, v in sorted(by_type.items())}},
        "withEscalation": {"ALL": summarize(measured, "withEscalation"),
                           **{k: summarize(v, "withEscalation")
                              for k, v in sorted(by_type.items())}},
        "quality": mean_quality(measured),
        "macroRecall": grouped_macro(measured, report_groups),
        "macroRecallWithEscalation": grouped_macro(measured, report_groups,
                                                   "recallAtWithEscalation"),
        "weakAnchors": sum(r["weak"] for r in measured),
        "stages": dict(sum((Counter(r["stages"]) for r in measured), Counter())),
        "replayMissing": [r["caseId"] for r in records if r.get("replayMissing")],
        "meanBytes": round(sum(r["bytes"] for r in measured) / max(1, len(measured))),
        "environment": env, "qwenCalls": budget.calls if budget is not None else 0,
        "inputs": {p.as_posix(): _sha(root / p) for p in (DATASET, SPLIT)},
        "cases": records,
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes((json.dumps(receipt, ensure_ascii=False, indent=1) + "\n").encode("utf-8"))
    return receipt


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m edu_law_eval.t163_native_offline")
    parser.add_argument("--repository-root", type=Path, default=Path.cwd())
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--aliases", default=None, help="Concept-alias release under data/indexes")
    parser.add_argument("--concept-selection", action="store_true", help="Qwen chooses concepts")
    parser.add_argument("--gt-link-repair", default=None,
                        help="GT-Link repair release under data/indexes")
    parser.add_argument("--live-cap", type=int, default=0,
                        help="Qwen cap for requests the journals do not hold (needs "
                             "--confirm-live-api); 0 = offline")
    parser.add_argument("--confirm-live-api", action="store_true")
    parser.add_argument("--replay", type=Path, action="append", default=[],
                        help="Extra attempts.jsonl to replay (an earlier run's concept choices)")
    parser.add_argument("--population", choices=("HIERARCHICAL_RAG", "HYBRID_RAG"),
                        default="HIERARCHICAL_RAG", help="Gold route of the measured cases")
    parser.add_argument("--branch", choices=("HIERARCHICAL_RAG", "HYBRID_RAG"),
                        default="HIERARCHICAL_RAG", help="Branch that retrieves (forced)")
    parser.add_argument("--side", choices=sorted(SIDES), default="dev",
                        help="Gold-Hierarchical cases of dev, held-out or both")
    parser.add_argument("--env", action="append", default=[], metavar="KEY=VALUE",
                        help=f"Profile flag to tune, one of {sorted(TUNABLE)}")
    args = parser.parse_args(argv)
    tuning = dict(item.split("=", 1) for item in args.env)
    root = args.repository_root.resolve()
    environment: dict[str, str] = {}
    if args.live_cap > 0:
        if not args.confirm_live_api:
            raise SystemExit("Live calls require --confirm-live-api (ADR-0115 budget)")
        import os

        from dotenv import load_dotenv

        load_dotenv(root / ".env", override=False)  # credentials are never logged
        environment = dict(os.environ)
    receipt = run(root, (root / args.output).resolve(), aliases=args.aliases,
                  selection=args.concept_selection, live_cap=args.live_cap,
                  environment=environment, replay=[root / p for p in args.replay],
                  gt_link_repair=args.gt_link_repair, tuning=tuning, side=args.side,
                  population=args.population, branch=args.branch)
    print(json.dumps({k: receipt[k] for k in ("gate", "weakAnchors", "stages", "replayMissing",
                                              "meanBytes", "qwenCalls", "quality")},
                     ensure_ascii=False))
    for name in ("native", "withEscalation"):
        print(name, json.dumps({k: [v["recall"], v["allFound"], v["cases"]]
                                for k, v in receipt[name].items()}, ensure_ascii=False))
    for name in ("macroRecall", "macroRecallWithEscalation"):
        print(name, json.dumps({k: [v["recall"], v["allFound"]]
                                for k, v in receipt[name].get("ALL", {}).items()}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
