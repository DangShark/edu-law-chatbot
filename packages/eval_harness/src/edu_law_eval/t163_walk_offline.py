"""T163C5: Hierarchical retrieval with and without the Graph v3 walk, dev of benchmark v2, 0 LLM.

Diagnostic only. The planner intent comes from the gold reasoning type (oracle intent), the
subquery is the question itself and no section is selected, because planner v3 and
Select_by_Section need Qwen calls that belong to T163D. The numbers therefore show what the
walk adds on top of the same anchors, not what the system scores. Held-out is never read.

Arms share the GRAPH_V3_WALK anchors (BookIndex v3 NO_GRAPH + TEXT_FIRST_POOL, packed to
36000 bytes) and are then cut to each budget in ``BUDGETS`` with the engine's byte cap; at
36000 bytes text anchors already hold most gold nodes, so smaller budgets show whether a
relation step keeps gold in a shorter context:

- ANCHOR: no relation step;
- RELATE_V1: the ADR-0109 relation operators on LRG v1 (BOOKINDEX_V3 relation step);
- WALK: the Graph v3 walk with the oracle intent;
- WALK_LOOKUP: the Graph v3 walk with every intent set to LOOKUP (intent-agnostic floor).

Per reasoning type the receipt reports gold evidence recall, the share of cases with every
gold node present, gold path steps with both ends present, the units a relation step added
and how many of those were gold.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import defaultdict
from collections.abc import Callable, Mapping, Sequence
from contextlib import ExitStack
from pathlib import Path
from typing import Any, cast

from edu_law_rag.providers.query_factory import QueryChatClient, QueryProviders
from edu_law_rag.retrieval.bookrag.planner import REASONING_PLANS, BookIndexPlan
from edu_law_rag.retrieval.bookrag.relations import relate
from edu_law_rag.retrieval.bookrag.retriever import BookRAGRetriever
from edu_law_rag.retrieval.bookrag.structure import StructureContext
from edu_law_rag.retrieval.bookrag.vectors import query_variants
from edu_law_rag.retrieval.contracts import Evidence
from edu_law_rag.retrieval.rule_graph.tree import TreeIndex
from edu_law_rag.workflow.article_merge import cap_context_bytes
from edu_law_rag.workflow.contracts import QuestionContext
from edu_law_rag.workflow.question_scope import analyze_question
from edu_law_rag.workflow.runtime import build_workflow_runtime
from edu_law_rag.workflow.version_plan import VersionAblation, retrieval_documents

from edu_law_eval.offline_branch_eval import OfflineChatClient
from edu_law_eval.t145_adaptive_dev import RANKING_ENV
from edu_law_eval.t163_graph_gate import DATASET, SPLIT, TREE

# 26/10: re-published on clean-tree-v1-2 (edu-law-rag tree-rebase);
# earlier receipts used 20261018/20261024.
RULE_GRAPH = Path("data/indexes/legal-rule-graph-v1-20261026")
GRAPH_V3 = Path("data/indexes/legal-rule-graph-v3-20261026")
CONTEXT_BYTES = 36000
BUDGETS = (6000, 12000, 18000, CONTEXT_BYTES)
ENVIRONMENT = {**RANKING_ENV, "ADAPTIVE_BOOKRAG_PROFILE": "GRAPH_V3_WALK",
               "ADAPTIVE_RULE_GRAPH_BUNDLE": RULE_GRAPH.as_posix(),
               "ADAPTIVE_GRAPH_V3_RELEASE": GRAPH_V3.as_posix()}
# Gold reasoning type -> (planner category, intent) used as the oracle plan; the same table the
# planner v3 fallback applies to router V7 types.
ORACLE_PLAN: dict[str, tuple[str, str]] = {
    kind: (category, intent.value) for kind, (category, intent) in REASONING_PLANS.items()}
ARMS = ("ANCHOR", "RELATE_V1", "WALK", "WALK_LOOKUP")


def covered(evidence: Sequence[Evidence]) -> set[str]:
    return {node for item in evidence for node in (item.node_id, *item.covered_node_ids)}


def score_case(row: Mapping[str, Any], evidence: Sequence[Evidence],
               origins: Mapping[str, str]) -> dict[str, Any]:
    """Gold coverage of one arm's evidence for one case."""
    shown = covered(evidence)
    nodes = {item["evidenceId"]: item["nodeId"] for item in row["evidence"]}
    gold = set(nodes.values())
    steps = [step for step in row["reasoning"]["path"] if step["relation"] != "SAME_PARENT"]
    added = [item for item in evidence if item.node_id in origins]
    return {
        "goldNodes": len(gold), "goldFound": len(gold & shown),
        "allFound": gold <= shown,
        "steps": len(steps),
        "stepsJoined": sum(nodes[s["from"]] in shown and nodes[s["to"]] in shown for s in steps),
        "added": len(added),
        "addedGold": sum(bool(gold & ({item.node_id, *item.covered_node_ids})) for item in added),
        "bytes": sum(len(item.text.encode("utf-8")) for item in evidence),
    }


def summarize(scores: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    def ratio(part: str, whole: str) -> float | None:
        total = sum(s[whole] for s in scores)
        return round(sum(s[part] for s in scores) / total, 4) if total else None

    return {
        "cases": len(scores),
        "goldRecall": ratio("goldFound", "goldNodes"),
        "allFoundRate": round(sum(s["allFound"] for s in scores) / len(scores), 4)
        if scores else None,
        "stepRecall": ratio("stepsJoined", "steps"),
        "added": sum(s["added"] for s in scores),
        "addedGold": sum(s["addedGold"] for s in scores),
        "meanBytes": round(sum(s["bytes"] for s in scores) / len(scores)) if scores else None,
    }


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _offline_providers() -> QueryProviders:
    refuse = cast(QueryChatClient, OfflineChatClient())
    return QueryProviders(decision=refuse, fast=refuse, deep=refuse, planner=refuse,
                          rerank=refuse, support=refuse, resources=ExitStack())


def dev_rows(root: Path) -> list[dict[str, Any]]:
    rows = {r["caseId"]: r for r in json.loads((root / DATASET).read_text("utf-8"))}
    split = json.loads((root / SPLIT).read_text("utf-8"))
    if split["sourceSha256"] != _sha(root / DATASET):
        raise ValueError("Split does not belong to the locked benchmark")
    return [rows[case_id] for case_id in split["devCaseIds"]
            if rows[case_id]["reasoning"]["type"] in ORACLE_PLAN and rows[case_id]["evidence"]]


def run(root: Path, output: Path) -> dict[str, Any]:
    if output.exists():
        raise ValueError("Receipt exists; write a new file")
    rows = dev_rows(root)
    runtime = build_workflow_runtime(root, ENVIRONMENT, providers=_offline_providers())
    try:
        retriever = cast(BookRAGRetriever, runtime.bookrag)
        if retriever.bookindex is None or retriever.relations is None:
            raise ValueError("GRAPH_V3_WALK runtime has no BookIndex operators or walk")
        rule_graph = runtime.workflow._rule_graph
        structure = StructureContext(TreeIndex.from_citation_tree(root / TREE),
                                     runtime.sources, rule_graph)
        walk = retriever.relations
        steps: dict[str, Callable[..., tuple[tuple[Evidence, ...], dict[str, str]]]] = {
            "RELATE_V1": lambda q, p, e, d: relate(q, p, e, structure, d),
            "WALK": walk,
            "WALK_LOOKUP": lambda q, p, e, d: walk(q, {**p, "intent": "LOOKUP",
                                                       "category": "SINGLE_HOP"}, e, d),
        }
        per_arm: dict[str, dict[str, list[dict[str, Any]]]] = {
            f"{arm}@{budget}": defaultdict(list) for arm in ARMS for budget in BUDGETS}
        cases: list[dict[str, Any]] = []
        for row in rows:
            kind = row["reasoning"]["type"]
            category, intent = ORACLE_PLAN[kind]
            question = " ".join(str(row["question"]).split())
            plan = BookIndexPlan.model_validate(
                {"category": category, "intent": intent, "subqueries": [question],
                 "entities": []}).model_dump()
            documents = retrieval_documents(analyze_question(question, QuestionContext()),
                                            VersionAblation.NONE)
            retriever.operators.embeddings.encode_queries(query_variants(question, plan))
            result = retriever.bookindex.retrieve(question, plan, context_bytes=CONTEXT_BYTES,
                                                  document_ids=documents)
            anchors = retriever.evidence_for_result(result)
            record: dict[str, Any] = {"caseId": row["caseId"], "type": kind, "arms": {}}
            for arm in ARMS:
                walked, origins = (anchors, {}) if arm == "ANCHOR" else steps[arm](
                    question, plan, anchors, documents)
                for budget in BUDGETS:
                    evidence = cap_context_bytes(walked, budget)
                    scored = score_case(row, evidence, origins)
                    per_arm[f"{arm}@{budget}"][kind].append(scored)
                    record["arms"][f"{arm}@{budget}"] = {
                        **scored, "origins": {k: v for k, v in origins.items()
                                              if k in covered(evidence)}}
            cases.append(record)
    finally:
        runtime.resources.close()
    receipt = {
        "task": "T163C5", "decision": "ADR-0114", "side": "dev", "providerCalls": 0,
        "intent": "ORACLE_FROM_GOLD_REASONING_TYPE (diagnostic, not a system score)",
        "contextBytes": CONTEXT_BYTES, "budgets": BUDGETS, "environment": ENVIRONMENT,
        "summary": {arm: {kind: summarize(scores) for kind, scores in sorted(groups.items())}
                    | {"ALL": summarize([s for v in groups.values() for s in v])}
                    for arm, groups in per_arm.items()},
        "inputs": {p.as_posix(): _sha(root / p) for p in (
            DATASET, SPLIT, TREE, GRAPH_V3 / "manifest.json", GRAPH_V3 / "edges.jsonl",
            RULE_GRAPH / "manifest.json")},
        "cases": cases,
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes((json.dumps(receipt, ensure_ascii=False, indent=1) + "\n").encode("utf-8"))
    return receipt


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m edu_law_eval.t163_walk_offline")
    parser.add_argument("--repository-root", type=Path, default=Path.cwd())
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    root = args.repository_root.resolve()
    receipt = run(root, (root / args.output).resolve())
    for arm, groups in receipt["summary"].items():
        print(arm, json.dumps({k: [v[m] for m in ("goldRecall", "allFoundRate", "stepRecall",
                                                  "added", "addedGold", "meanBytes")]
                               for k, v in groups.items()}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
