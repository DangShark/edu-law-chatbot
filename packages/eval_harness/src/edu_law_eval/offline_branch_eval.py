"""Offline, LLM-free scoring of forced retrieval branches on the T140 dev split.

Uses the production ``AdaptiveWorkflow.retrieve(hybrid_only=True)`` path with
providers that refuse every call, so a variant can never silently use an LLM.
Only development cases are accepted (ADR-0098); held-out IDs are refused.
"""

from __future__ import annotations

import argparse
import asyncio
import json
from collections.abc import Mapping, Sequence
from contextlib import ExitStack
from pathlib import Path
from typing import Any, cast

from edu_law_rag.providers.chat import ChatMessage
from edu_law_rag.providers.query_factory import QueryChatClient, QueryProviders
from edu_law_rag.providers.workflow import AsyncChatAdapter
from edu_law_rag.retrieval.contracts import Retriever
from edu_law_rag.retrieval.family_hybrid import (
    FamilyHybridRetriever,
    FamilyHybridSettings,
    MultiQueryHybridRetriever,
)
from edu_law_rag.retrieval.hierarchical_rag.planner import QueryPlanner
from edu_law_rag.retrieval.hierarchical_rag.selection import HierarchyOrder
from edu_law_rag.workflow.article_merge import ArticleMergeSettings
from edu_law_rag.workflow.contracts import QuestionContext
from edu_law_rag.workflow.engine import AdaptiveWorkflow
from edu_law_rag.workflow.runtime import WorkflowRuntime, build_workflow_runtime

from edu_law_eval.benchmark_paths import GOLD_360_V1, T140_SPLIT_V1
from edu_law_eval.development_quality_check import evidence_requirement_groups
from edu_law_eval.evaluation_split import load_split
from edu_law_eval.retrieval_comparison import GROUNDED_TYPES, visible_context
from edu_law_eval.retrieval_scoring import score_retrieval_case

DATASET = Path(GOLD_360_V1)
METRICS = ("recallAt5", "mrrAt5", "finalContextRecall")
T138_CASES = Path("tmp/t138/retrieval100-20261016/live/cases.jsonl")
ARTICLE_MERGE_GRID = (1200, 1400, 1600, 1800, 2000, 2500)
ARTICLE_MERGE_HEADS: tuple[int | None, ...] = (5, 10, None)


def _merge_name(branch: str, limit: int, head: int | None) -> str:
    return f"{branch}_MERGE_{limit}_HEAD_{head or 'ALL'}"


def _merge_parameters(name: str) -> tuple[int, int | None]:
    _, _, limit, _, head = name.split("_")
    return int(limit), None if head == "ALL" else int(head)
DEFAULT_GRID = tuple(
    (dense, lexical, limit)
    for dense, lexical in ((1, 1), (1, 2), (1, 3), (2, 1), (3, 1), (1, 5), (1, 10))
    for limit in (20, 50, 100)
)


class OfflineChatClient:
    """A provider that fails loudly; offline branch scoring must not reach an LLM."""

    model = "offline-no-llm"

    def complete_json(self, messages: Sequence[ChatMessage]) -> str:
        raise RuntimeError("Offline branch evaluation attempted an LLM call")


class SavedPlanClient:
    """Replays planner responses recorded by earlier live runs, keyed by question.

    The planner prompt is unchanged by T140, so a saved response is the plan the
    production planner returned for that exact question; unknown questions fail.
    """

    model = "saved-planner-replay"

    def __init__(self, responses: Mapping[str, str]) -> None:
        self._responses = dict(responses)

    def complete_json(self, messages: Sequence[ChatMessage]) -> str:
        question = messages[-1].content
        if question not in self._responses:
            raise RuntimeError("No saved planner response for this question")
        return self._responses[question]


def load_saved_plans(logs: Sequence[Path]) -> dict[str, str]:
    """First recorded planner response per question across attempt logs, in order."""
    plans: dict[str, str] = {}
    for log in logs:
        starts: dict[str, str] = {}
        for line in log.read_text(encoding="utf-8").splitlines():
            event = json.loads(line)
            call = str(event["call"])
            if event["event"] == "START" and event.get("role") == "planner":
                starts[call] = event["messages"][-1]["content"]
            elif event["event"] == "FINISH" and call in starts and event.get("responseText"):
                plans.setdefault(starts.pop(call), str(event["responseText"]))
    return plans


def offline_providers(planner: OfflineChatClient | SavedPlanClient | None = None,
                      ) -> QueryProviders:
    # The workflow only uses ``model`` and ``complete_json``; these replay/refusing
    # clients implement exactly that surface of the remote client types.
    client = cast(QueryChatClient, OfflineChatClient())
    chosen = cast(QueryChatClient, planner) if planner is not None else client
    return QueryProviders(decision=client, fast=client, deep=client, planner=chosen,
                          rerank=client, support=client, resources=ExitStack())


def development_cases(
    root: Path, split_path: Path, *, include_behavior: bool = False,
) -> list[dict[str, Any]]:
    split = load_split(split_path, root / DATASET)
    dev = set(split["devCaseIds"])
    cases: list[dict[str, Any]] = json.loads((root / DATASET).read_text(encoding="utf-8"))
    return [case for case in cases if case["caseId"] in dev
            and (include_behavior or case["caseType"] in GROUNDED_TYPES)]


def _workflow(runtime: WorkflowRuntime, hybrid: Retriever,
              article_merge_bytes: int | None = None,
              article_merge_head: int | None = None) -> AdaptiveWorkflow:
    offline = AsyncChatAdapter(OfflineChatClient())
    assert runtime.hierarchical_rag is not None
    return AdaptiveWorkflow(provider=offline, retriever=runtime.hierarchical_rag,
                            hybrid_retriever=hybrid, sources=runtime.sources,
                            article_merge_bytes=article_merge_bytes,
                            article_merge_head=article_merge_head)


def top5_bytes(evidence: Sequence[Any]) -> int:
    """UTF-8 bytes of the first five presented units (the Recall@5/MRR@5 window)."""
    return sum(len(item.text.encode("utf-8")) for item in evidence[:5])


async def score_hybrid_branch(
    runtime: WorkflowRuntime, hybrid: Retriever, cases: Sequence[Mapping[str, Any]],
    article_merge_bytes: int | None = None, article_merge_head: int | None = None,
) -> list[dict[str, Any]]:
    workflow = _workflow(runtime, hybrid, article_merge_bytes, article_merge_head)
    rows = []
    for case in cases:
        result = await workflow.retrieve(str(case["question"]), QuestionContext(),
                                         request_id=f"t140-offline-{case['caseId']}",
                                         hybrid_only=True)
        units = visible_context(result.evidence, runtime.sources)
        score = score_retrieval_case(evidence_requirement_groups(case), units)
        rows.append({"caseId": case["caseId"], "caseType": case["caseType"],
                     "status": result.status, "unitCount": len(units),
                     "top5Bytes": top5_bytes(result.evidence),
                     **{metric: getattr(score, _attribute(metric)) for metric in METRICS}})
    return rows


async def score_hierarchy_branch(
    runtime: WorkflowRuntime, cases: Sequence[Mapping[str, Any]],
    article_merge_bytes: int | None = None, article_merge_head: int | None = None,
) -> list[dict[str, Any]]:
    workflow = (runtime.workflow if article_merge_bytes is None else _workflow(
        runtime, cast(Retriever, runtime.article_hybrid), article_merge_bytes,
        article_merge_head))
    rows = []
    for case in cases:
        result = await workflow.retrieve(
            str(case["question"]), QuestionContext(),
            request_id=f"t140-replay-{case['caseId']}", hierarchical_rag_only=True,
        )
        units = visible_context(result.evidence, runtime.sources)
        score = score_retrieval_case(evidence_requirement_groups(case), units)
        rows.append({"caseId": case["caseId"], "caseType": case["caseType"],
                     "status": result.status, "unitCount": len(units),
                     "top5Bytes": top5_bytes(result.evidence),
                     **{metric: getattr(score, _attribute(metric)) for metric in METRICS}})
    return rows


async def run_hierarchy_replay(
    root: Path, split_path: Path, output: Path, plan_logs: Sequence[Path],
) -> dict[str, Any]:
    root, output = root.resolve(), output.resolve()
    if not output.is_relative_to(root / "tmp") or output.exists():
        raise ValueError("Use a new output directory under repository tmp")
    plans = load_saved_plans(plan_logs)
    cases = [case for case in development_cases(root, split_path)
             if str(case["question"]) in plans]
    variants: dict[str, list[dict[str, Any]]] = {}
    for order in HierarchyOrder:
        runtime = build_workflow_runtime(
            root, {}, providers=offline_providers(SavedPlanClient(plans)),
            hierarchy_order=order,
        )
        try:
            variants[order.value] = await score_hierarchy_branch(runtime, cases)
        finally:
            runtime.close()
    report = {
        "schemaVersion": "t140-hierarchy-replay-v1", "split": split_path.as_posix(),
        "side": "DEV_ONLY", "caseCount": len(cases), "llmCalls": 0,
        "planSource": [log.as_posix() for log in plan_logs],
        "summary": {name: summarize(rows) for name, rows in variants.items()},
    }
    _write_report(output, report, variants)
    return report


def _write_report(output: Path, report: Mapping[str, Any],
                  variants: Mapping[str, Sequence[Mapping[str, Any]]]) -> None:
    output.mkdir(parents=True)
    (output / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    with (output / "rows.jsonl").open("w", encoding="utf-8") as handle:
        for name, rows in variants.items():
            for row in rows:
                handle.write(json.dumps({"variant": name, **row}) + "\n")


def _attribute(metric: str) -> str:
    return {"recallAt5": "recall_at_5", "mrrAt5": "mrr_at_5",
            "finalContextRecall": "final_context_recall"}[metric]


def summarize(rows: Sequence[Mapping[str, Any]]) -> dict[str, float]:
    summary = {m: sum(float(r[m] or 0) for r in rows) / len(rows) for m in METRICS}
    summary["objective"] = sum(summary[m] for m in METRICS) / len(METRICS)
    if all("top5Bytes" in r for r in rows):
        summary["top5Bytes"] = sum(float(r["top5Bytes"]) for r in rows) / len(rows)
    return summary


def hybrid_top5_cap(root: Path, ratio: float = 1.1) -> float:
    """ratio x mean top-5 bytes of HybridRAG native in its scored context (T138 receipt)."""
    rows = [json.loads(line) for line in (root / T138_CASES).read_text("utf8").splitlines()]
    sizes = [sum(len(u["text"].encode("utf-8")) for u in r["metricContext"][:5])
             for r in rows if r["method"] == "B2_HYBRID"]
    return ratio * sum(sizes) / len(sizes)


async def run_article_merge_grid(
    root: Path, split_path: Path, output: Path, plan_logs: Sequence[Path],
    thresholds: Sequence[int] = ARTICLE_MERGE_GRID,
    heads: Sequence[int | None] = ARTICLE_MERGE_HEADS,
) -> dict[str, Any]:
    """ADR-0099: choose the merge threshold on dev under the top-5 byte constraint."""
    root, output = root.resolve(), output.resolve()
    if not output.is_relative_to(root / "tmp") or output.exists():
        raise ValueError("Use a new output directory under repository tmp")
    cap = hybrid_top5_cap(root)
    cases = development_cases(root, split_path)
    plans = load_saved_plans(plan_logs)
    replay_cases = [case for case in cases if str(case["question"]) in plans]
    runtime = build_workflow_runtime(root, {}, providers=offline_providers(SavedPlanClient(plans)))
    variants: dict[str, list[dict[str, Any]]] = {}
    try:
        settings = FamilyHybridSettings.load(root)
        assert runtime.hierarchical_rag is not None
        hybrid = FamilyHybridRetriever(
            runtime.hierarchical_rag.operators,
            runtime.sources,
            dense_weight=settings.dense_rrf_weight,
            lexical_weight=settings.lexical_rrf_weight,
            candidate_limit=settings.candidate_limit,
            rank_constant=settings.rank_constant,
        )
        variants["HYBRID_OFF"] = await score_hybrid_branch(runtime, hybrid, cases)
        for limit in thresholds:
            for head in heads:
                variants[_merge_name("HYBRID", limit, head)] = await score_hybrid_branch(
                    runtime, hybrid, cases, limit, head)
        summary = {name: summarize(rows) for name, rows in variants.items()}
        base = summary["HYBRID_OFF"]
        # Feasible: top-5 byte cap, and no main metric below the unmerged branch.
        feasible = {k: v for k, v in summary.items() if k.startswith("HYBRID_MERGE_")
                    and v["top5Bytes"] <= cap and all(v[m] >= base[m] for m in METRICS)}
        selected = (max(feasible, key=lambda k: (round(feasible[k]["objective"], 6),
                                                 -feasible[k]["top5Bytes"]))
                    if feasible else None)
        if selected is not None and replay_cases:
            limit, head = _merge_parameters(selected)
            name = _merge_name("HIERARCHY", limit, head)
            variants["HIERARCHY_OFF"] = await score_hierarchy_branch(runtime, replay_cases)
            variants[name] = await score_hierarchy_branch(runtime, replay_cases, limit, head)
            summary.update({k: summarize(variants[k]) for k in ("HIERARCHY_OFF", name)})
    finally:
        runtime.close()
    report = {
        "schemaVersion": "t141-article-merge-grid-v1", "split": split_path.as_posix(),
        "side": "DEV_ONLY", "caseCount": len(cases), "hierarchyReplayCases": len(replay_cases),
        "llmCalls": 0, "top5ByteCap": cap,
        "constraint": "mean top-5 bytes <= 1.1 x HybridRAG native scored-context mean (T138)",
        "objective": ("mean(recallAt5, mrrAt5, finalContextRecall) among variants within the "
                      "byte cap and not below HYBRID_OFF on any metric; tie -> shorter top-5"),
        "summary": summary, "selected": selected,
    }
    _write_report(output, report, variants)
    return report


async def run_hybrid_grid(
    root: Path, split_path: Path, output: Path,
    grid: Sequence[tuple[float, float, int]] = DEFAULT_GRID,
) -> dict[str, Any]:
    root, output = root.resolve(), output.resolve()
    if not output.is_relative_to(root / "tmp") or output.exists():
        raise ValueError("Use a new output directory under repository tmp")
    cases = development_cases(root, split_path)
    runtime = build_workflow_runtime(root, {}, providers=offline_providers())
    try:
        assert runtime.hierarchical_rag is not None and runtime.article_hybrid is not None
        variants: dict[str, list[dict[str, Any]]] = {
            "ARTICLE_LEGACY": await score_hybrid_branch(runtime, runtime.article_hybrid, cases),
        }
        for dense, lexical, limit in grid:
            retriever = FamilyHybridRetriever(
                runtime.hierarchical_rag.operators, runtime.sources, dense_weight=dense,
                lexical_weight=lexical, candidate_limit=limit,
            )
            variants[f"FAMILY_d{dense}_l{lexical}_c{limit}"] = await score_hybrid_branch(
                runtime, retriever, cases)
    finally:
        runtime.close()
    summary = {name: summarize(rows) for name, rows in variants.items()}
    family = {k: v for k, v in summary.items() if k.startswith("FAMILY_")}
    best = max(family, key=lambda k: (round(family[k]["objective"], 6), -len(k), k))
    report = {
        "schemaVersion": "t140-hybrid-grid-v1", "split": split_path.as_posix(),
        "side": "DEV_ONLY", "caseCount": len(cases), "llmCalls": 0,
        "objective": "mean(recallAt5, mrrAt5, finalContextRecall) on dev grounded cases",
        "summary": summary, "selected": best,
    }
    _write_report(output, report, variants)
    return report


MULTI_QUERY_WEIGHTS = ((1.0, 0.5), (1.0, 1.0))


async def run_multi_query_gate(
    root: Path, split_path: Path, output: Path, plan_logs: Sequence[Path],
    weights: Sequence[tuple[float, float]] = MULTI_QUERY_WEIGHTS,
) -> dict[str, Any]:
    """ADR-0099 P2 gate: accept only if no metric falls below the P1-only branch."""
    root, output = root.resolve(), output.resolve()
    if not output.is_relative_to(root / "tmp") or output.exists():
        raise ValueError("Use a new output directory under repository tmp")
    plans = load_saved_plans(plan_logs)
    cases = [case for case in development_cases(root, split_path)
             if str(case["question"]) in plans]
    merge = ArticleMergeSettings.load(root)
    runtime = build_workflow_runtime(root, {}, providers=offline_providers(SavedPlanClient(plans)))
    variants: dict[str, list[dict[str, Any]]] = {}
    try:
        settings = FamilyHybridSettings.load(root)
        assert runtime.hierarchical_rag is not None
        hybrid = FamilyHybridRetriever(
            runtime.hierarchical_rag.operators,
            runtime.sources,
            dense_weight=settings.dense_rrf_weight,
            lexical_weight=settings.lexical_rrf_weight,
            candidate_limit=settings.candidate_limit,
            rank_constant=settings.rank_constant,
        )
        variants["P1_ONLY"] = await score_hybrid_branch(
            runtime, hybrid, cases, merge.max_article_bytes, merge.head_units)
        planner = QueryPlanner(AsyncChatAdapter(SavedPlanClient(plans)))
        for question_weight, subquery_weight in weights:
            retriever = MultiQueryHybridRetriever(
                hybrid, planner, question_weight=question_weight,
                subquery_weight=subquery_weight)
            name = f"P1_P2_q{question_weight:g}_s{subquery_weight:g}"
            variants[name] = await score_hybrid_branch(
                runtime, retriever, cases, merge.max_article_bytes, merge.head_units)
    finally:
        runtime.close()
    summary = {name: summarize(rows) for name, rows in variants.items()}
    base = summary["P1_ONLY"]
    passing = {k: v for k, v in summary.items() if k != "P1_ONLY"
               and all(v[m] >= base[m] for m in METRICS)}
    selected = (max(passing, key=lambda k: round(passing[k]["objective"], 6))
                if passing else None)
    report = {
        "schemaVersion": "t141-multi-query-gate-v1", "split": split_path.as_posix(),
        "side": "DEV_ONLY", "caseCount": len(cases), "llmCalls": 0,
        "planSource": [log.as_posix() for log in plan_logs],
        "rule": "accept a variant only if recallAt5, mrrAt5 and finalContextRecall are all "
                ">= P1_ONLY on the same dev cases",
        "summary": summary, "selected": selected,
        "decision": "ACCEPT" if selected else "REJECT",
    }
    _write_report(output, report, variants)
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("hybrid-grid", "hierarchy-replay",
                                         "article-merge-grid", "multi-query-gate"))
    parser.add_argument("--split", type=Path, default=Path(T140_SPLIT_V1))
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--plan-log", type=Path, action="append", default=[])
    args = parser.parse_args()
    if args.mode == "multi-query-gate":
        gate = asyncio.run(run_multi_query_gate(Path.cwd(), args.split, args.output_dir,
                                                args.plan_log))
        print(json.dumps({"decision": gate["decision"], "selected": gate["selected"],
                          "summary": gate["summary"]}))
        return
    if args.mode == "article-merge-grid":
        grid = asyncio.run(run_article_merge_grid(Path.cwd(), args.split, args.output_dir,
                                                  args.plan_log))
        print(json.dumps({"cap": grid["top5ByteCap"], "selected": grid["selected"],
                          "summary": grid["summary"]}))
        return
    if args.mode == "hierarchy-replay":
        replay = asyncio.run(run_hierarchy_replay(Path.cwd(), args.split, args.output_dir,
                                                  args.plan_log))
        print(json.dumps({"cases": replay["caseCount"], "summary": replay["summary"]}))
        return
    report = asyncio.run(run_hybrid_grid(Path.cwd(), args.split, args.output_dir))
    print(json.dumps({"selected": report["selected"],
                      "summary": {k: report["summary"][k]
                                  for k in ("ARTICLE_LEGACY", report["selected"])}}))


if __name__ == "__main__":
    main()
