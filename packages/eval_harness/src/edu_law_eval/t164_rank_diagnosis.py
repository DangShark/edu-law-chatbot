"""T164-R steps 2–3 (user 27/10/2026, 0 LLM): why gold nodes of the Hierarchical branch miss the
top of the context, and how much a reorder of the same context could recover.

Reads a receipt of ``t163_native_offline`` (its ``units`` list the final context in order with
the nodes each unit's text covers and the operator that added it). Every gold node is put in
one stage:

- ``TOP5``: found in the first 5 units;
- ``LATE_WALKED``: found later in a unit the Graph walk / version alignment added (these are
  inserted after the first window by design);
- ``LATE_SIBLINGS``: found later while units of an Article that already shows a gold node,
  but are not gold themselves, sit in the first 5 (sibling Clauses crowd the head);
- ``LATE_WRONG_ANCHOR``: found later and no gold node is in the first 5 at all;
- ``LATE_OTHER``: found later for another reason;
- the final-context stages of the receipt (``LINK_MISS`` / ``NOT_IN_POOL`` / ``CUT``).

A reorder is a permutation of the final context, so the 36 KB recall never changes; only the
top-k and byte-prefix scores move. ``ORACLE`` (gold units first) is the ceiling of any reorder.
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

from edu_law_eval.retrieval_recall import ContextUnit, case_recall, grouped_macro
from edu_law_eval.t163_native_offline import gold_hierarchical, report_groups

TOP = 5
Unit = Mapping[str, Any]


def article_of(node_id: str) -> str:
    """The Article prefix of a Tree node ID (``…:article_12:clause_3`` → ``…:article_12``)."""
    parts = node_id.split(":")
    for index, part in enumerate(parts):
        if part.startswith("article_"):
            return ":".join(parts[:index + 1])
    return node_id


def covered(unit: Unit) -> frozenset[str]:
    return frozenset({str(unit["node"]), *unit.get("covered", ())})


def _first(units: Sequence[Unit], node: str) -> int | None:
    return next((i for i, unit in enumerate(units) if node in covered(unit)), None)


def node_stages(case: Mapping[str, Any], gold: set[str]) -> dict[str, str]:
    units = case["units"]
    head = units[:TOP]
    gold_head = [u for u in head if covered(u) & gold]
    gold_articles = {article_of(str(u["node"])) for u in gold_head}
    crowded = sum(1 for u in head if not covered(u) & gold
                  and article_of(str(u["node"])) in gold_articles)
    stages: dict[str, str] = {}
    for node in sorted(gold):
        rank = _first(units, node)
        if rank is None:
            stages[node] = str(case.get("missed", {}).get(node, "CUT"))
        elif rank < TOP:
            stages[node] = "TOP5"
        elif units[rank].get("added"):
            stages[node] = "LATE_WALKED"
        elif not gold_head:
            stages[node] = "LATE_WRONG_ANCHOR"
        elif crowded:
            stages[node] = "LATE_SIBLINGS"
        else:
            stages[node] = "LATE_OTHER"
    return stages


def anchor_miss(case: Mapping[str, Any], gold: set[str]) -> dict[str, Any] | None:
    """A case whose first 5 units hold no gold node; is a gold Article among the Articles the
    planner chose (then it was ranked low) or not (the Article choice / Link missed it)?"""
    if any(covered(u) & gold for u in case["units"][:TOP]):
        return None
    chosen = {article_of(str(a)) for a in case.get("articles") or ()}
    gold_articles = {article_of(n) for n in gold}
    return {"caseId": case["caseId"], "type": case["type"], "intent": case.get("intent"),
            "goldArticleChosen": bool(chosen & gold_articles),
            "headArticles": sorted({article_of(str(u["node"])) for u in case["units"][:TOP]}),
            "goldArticles": sorted(gold_articles), "concepts": case.get("concepts", [])}


def component(unit: Unit) -> str:
    """The Hierarchical component that brought a unit into the pack: ``GRAPH`` (a walked edge
    or a version counterpart), ``TREE`` (a chosen Article / section), ``LINK`` (linked concepts
    scored through the Graph's rules), ``OTHER`` (no recorded origin, e.g. a merged Article)."""
    if unit.get("added"):
        return "TREE" if str(unit["added"]) == "SECTION_EXPAND" else "GRAPH"
    return {"SECTION_SELECT": "TREE", "ENTITY_SELECT": "LINK"}.get(str(unit.get("origin")),
                                                                   "OTHER")


def gold_components(units: Sequence[Unit], gold: set[str], top: int = TOP) -> Counter[str]:
    """Components of the first-``top`` units that cover a gold node."""
    return Counter(component(u) for u in units[:top] if covered(u) & gold)


# --- reorders: permutations of the final context -------------------------------------------

def oracle(units: Sequence[Unit], gold: set[str]) -> list[Unit]:
    return [*(u for u in units if covered(u) & gold), *(u for u in units if not covered(u) & gold)]


def round_robin(units: Sequence[Unit], gold: set[str]) -> list[Unit]:
    """One unit per Article per round, Articles in order of first appearance."""
    groups: dict[str, list[Unit]] = {}
    for unit in units:
        groups.setdefault(article_of(str(unit["node"])), []).append(unit)
    ordered: list[Unit] = []
    depth = 0
    while len(ordered) < len(units):
        ordered.extend(g[depth] for g in groups.values() if depth < len(g))
        depth += 1
    return ordered


def walked_early(units: Sequence[Unit], gold: set[str]) -> list[Unit]:
    """Units the walk added right after the first unit instead of after the first window."""
    walked = [u for u in units if u.get("added")]
    rest = [u for u in units if not u.get("added")]
    return [*rest[:1], *walked, *rest[1:]]


def capped(units: Sequence[Unit], gold: set[str], per_article: int = 2) -> list[Unit]:
    """At most ``per_article`` units of an Article before every Article has had its turn."""
    seen: Counter[str] = Counter()
    head: list[Unit] = []
    tail: list[Unit] = []
    for unit in units:
        article = article_of(str(unit["node"]))
        (head if seen[article] < per_article else tail).append(unit)
        seen[article] += 1
    return [*head, *tail]


def capped_walked(units: Sequence[Unit], gold: set[str]) -> list[Unit]:
    return capped(walked_early(units, gold), gold)


REORDERS: dict[str, Callable[[Sequence[Unit], set[str]], list[Unit]]] = {
    "AS_IS": lambda units, gold: list(units),
    "ORACLE": oracle,
    "ROUND_ROBIN": round_robin,
    "CAP2": capped,
    "WALKED_EARLY": walked_early,
    "CAP2_WALKED_EARLY": capped_walked,
}


def context(units: Sequence[Unit]) -> list[ContextUnit]:
    return [ContextUnit(covered(u), int(u["bytes"])) for u in units]


def diagnose(receipt: Mapping[str, Any], gold_by_case: Mapping[str, set[str]]) -> dict[str, Any]:
    cases = [c for c in receipt["cases"] if not c.get("replayMissing") and c.get("units")]
    stages: Counter[str] = Counter()
    components: Counter[str] = Counter()
    by_type: dict[str, Counter[str]] = {}
    anchors: list[dict[str, Any]] = []
    rows: list[dict[str, Any]] = []
    for case in cases:
        gold = gold_by_case[case["caseId"]]
        found = node_stages(case, gold)
        stages.update(found.values())
        components.update(gold_components(case["units"], gold))
        by_type.setdefault(case["type"], Counter()).update(found.values())
        miss = anchor_miss(case, gold)
        if miss is not None:
            anchors.append(miss)
        rows.append({"caseId": case["caseId"], "type": case["type"], "side": case["side"],
                     "stages": found,
                     **{f"recallAt:{name}": case_recall(gold, context(reorder(case["units"], gold)))
                        for name, reorder in REORDERS.items()}})
    return {
        "task": "T164-R", "decision": "ADR-0117", "cases": len(rows),
        "nodeStages": dict(stages.most_common()),
        "goldTop5Components": dict(components.most_common()),
        "nodeStagesByType": {k: dict(v.most_common()) for k, v in sorted(by_type.items())},
        "anchorMisses": {"cases": len(anchors),
                         "goldArticleChosen": sum(a["goldArticleChosen"] for a in anchors),
                         "byType": dict(Counter(a["type"] for a in anchors).most_common()),
                         "list": anchors},
        "reorders": {name: grouped_macro(rows, report_groups, f"recallAt:{name}")
                     for name in REORDERS},
        "rows": rows,
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m edu_law_eval.t164_rank_diagnosis")
    parser.add_argument("--receipt", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--population", choices=("HIERARCHICAL_RAG", "HYBRID_RAG"),
                        default="HIERARCHICAL_RAG", help="Gold route of the receipt's cases")
    args = parser.parse_args(argv)
    root = Path.cwd().resolve()
    receipt = json.loads((root / args.receipt).read_text("utf-8"))
    if receipt.get("branch") != "HIERARCHICAL_RAG":
        raise SystemExit("The diagnosis reads a Hierarchical-branch receipt")
    gold = {str(c["caseId"]): {e["nodeId"] for e in c["evidence"]}
            for c in gold_hierarchical(root, "all", population=args.population)}
    result = diagnose(receipt, gold)
    output = root / args.output
    if output.exists():
        raise SystemExit("Output exists; write a new file")
    output.write_bytes((json.dumps(result, ensure_ascii=False, indent=1) + "\n").encode("utf-8"))
    print(json.dumps({"nodeStages": result["nodeStages"],
                      "goldTop5Components": result["goldTop5Components"],
                      "anchorMisses": {k: v for k, v in result["anchorMisses"].items()
                                       if k != "list"},
                      "reorders": {name: {cut: [v["recall"], v["allFound"]]
                                          for cut, v in groups["ALL"].items()}
                                   for name, groups in result["reorders"].items()}},
                     ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
