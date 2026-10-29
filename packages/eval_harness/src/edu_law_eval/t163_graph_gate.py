"""G-graph gate of Legal Rule Graph v3 (ADR-0114, T163B), 0 LLM.

Measured on the **dev** side of benchmark v2 only. A gold path step is joined when Graph v3
has a simple path between the two evidence anchors (``GraphIndex.connected``):

* R2 — steps ``REFERS_TO``/``EXCEPTION_TO`` of R2 cases, one edge of either relation (≥ 0.90);
* R1 — steps ``CORRESPONDS_TO`` of R1 cases, one ``CORRESPONDS_TO`` edge (≥ 0.85);
* R3/R4 — every non-``SAME_PARENT`` step of R3 and R4 cases, at most two edges of any
  relation (≥ 0.60). Tree adjacency is not an edge here.

Edge precision comes from a hand audit (deterministic references ≥ 0.95, model edges
≥ 0.90). The receipt also reports a chance rate per group: the same step sources paired with
step targets of other cases of the group in the same regulation, so a dense graph cannot pass
by joining everything.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any

from edu_law_rag.retrieval.rule_graph.graph_v3 import EdgeRelation, GraphEdge, GraphIndex
from edu_law_rag.retrieval.rule_graph.tree import TreeIndex

DATASET = Path("data/benchmarks/edu-law-benchmark-v2.json")
SPLIT = Path("data/benchmarks/edu-law-benchmark-v2-split-v1.json")
TREE = Path("data/indexes/bookrag-aiteamvn-2048-v2-aligned-20261026/citation-tree.json")
THRESHOLDS = {"r2": 0.90, "r1": 0.85, "r3r4": 0.60, "deterministic": 0.95, "model": 0.90}
ALL = frozenset(EdgeRelation)
GROUPS: dict[str, tuple[frozenset[str], frozenset[str] | None, frozenset[EdgeRelation], int]] = {
    "r2": (frozenset({"R2_REFERENCE_EXCEPTION"}), frozenset({"REFERS_TO", "EXCEPTION_TO"}),
           frozenset({EdgeRelation.REFERS_TO, EdgeRelation.EXCEPTION_TO}), 1),
    "r1": (frozenset({"R1_CROSS_DOCUMENT"}), frozenset({"CORRESPONDS_TO"}),
           frozenset({EdgeRelation.CORRESPONDS_TO}), 1),
    "r3r4": (frozenset({"R3_MULTI_HOP_CHAIN", "R4_CALCULATION"}), None, ALL, 2),
}


def gold_steps(rows: Iterable[Mapping[str, Any]], types: frozenset[str],
               relations: frozenset[str] | None) -> list[tuple[str, str, str, str]]:
    """``(sourceCaseId, relation, from node, to node)`` of the selected gold path steps."""
    steps = []
    for row in rows:
        if row["reasoning"]["type"] not in types:
            continue
        nodes = {e["evidenceId"]: e["nodeId"] for e in row["evidence"]}
        for step in row["reasoning"]["path"]:
            wanted = (step["relation"] != "SAME_PARENT" if relations is None
                      else step["relation"] in relations)
            if wanted:
                steps.append((row["sourceCaseId"], step["relation"], nodes[step["from"]],
                              nodes[step["to"]]))
    return steps


def _document(node_id: str) -> str:
    return node_id.split(":")[1]


def measure(index: GraphIndex, rows: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for name, (types, step_relations, edge_relations, hops) in GROUPS.items():
        steps = gold_steps(rows, types, step_relations)
        joined = [index.connected(a, b, edge_relations, hops) for _, _, a, b in steps]
        chance_hits = chance_total = 0
        for case, _, source, _ in steps:
            for other, _, _, target in steps:
                if other != case and _document(source) == _document(target):
                    chance_total += 1
                    chance_hits += index.connected(source, target, edge_relations, hops)
        result[name] = {
            "joined": sum(joined), "steps": len(steps),
            "rate": round(sum(joined) / len(steps), 4) if steps else None,
            "chanceRate": round(chance_hits / chance_total, 4) if chance_total else None,
            "missed": [list(step) for step, ok in zip(steps, joined, strict=True) if not ok],
        }
    return result


def evaluate(measured: Mapping[str, Any], precision: Mapping[str, float | None]
             ) -> dict[str, Any]:
    checks: dict[str, bool | None] = {
        name: (measured[name]["rate"] is not None
               and measured[name]["rate"] >= THRESHOLDS[name]) for name in GROUPS}
    for layer in ("deterministic", "model"):
        value = precision.get(layer)
        checks[f"precision.{layer}"] = None if value is None else value >= THRESHOLDS[layer]
    passed = None if any(v is None for v in checks.values()) else all(checks.values())
    return {"checks": checks, "passed": passed}


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run_gate(root: Path, edges_path: Path, output: Path,
             precision: Mapping[str, float | None]) -> dict[str, Any]:
    if output.exists():
        raise ValueError("Gate receipt exists; write a new file")
    tree = TreeIndex.from_citation_tree(root / TREE)
    edges = [GraphEdge.model_validate(json.loads(line))
             for line in (root / edges_path).read_text("utf-8").splitlines() if line]
    rows = {r["caseId"]: r for r in json.loads((root / DATASET).read_text("utf-8"))}
    split = json.loads((root / SPLIT).read_text("utf-8"))
    if split["sourceSha256"] != _sha(root / DATASET):
        raise ValueError("Split does not belong to the locked benchmark")
    dev = [rows[case_id] for case_id in split["devCaseIds"]]
    measured = measure(GraphIndex(tree, edges), dev)
    receipt = {
        "gate": "T163B G-graph", "decision": "ADR-0114", "side": "dev",
        "thresholds": THRESHOLDS, "measured": measured, "precision": dict(precision),
        **evaluate(measured, precision),
        "inputs": {p.as_posix(): _sha(root / p) for p in (DATASET, SPLIT, TREE, edges_path)},
        "edges": len(edges), "providerCalls": 0,
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes((json.dumps(receipt, ensure_ascii=False, indent=1) + "\n").encode("utf-8"))
    return receipt


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m edu_law_eval.t163_graph_gate")
    parser.add_argument("--repository-root", type=Path, default=Path.cwd())
    parser.add_argument("--edges", type=Path,
                        default=Path("data/reports/t163-legal-rule-graph-v3/staging-edges.jsonl"))
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--audit-precision", type=Path, default=None,
                        help="JSON {deterministic: float|null, model: float|null}")
    args = parser.parse_args(argv)
    root = args.repository_root.resolve()
    precision = (json.loads(args.audit_precision.read_text("utf-8"))
                 if args.audit_precision else {"deterministic": None, "model": None})
    receipt = run_gate(root, args.edges, (root / args.output).resolve(), precision)
    print(json.dumps({k: {m: v[m] for m in ("joined", "steps", "rate", "chanceRate")}
                      for k, v in receipt["measured"].items()}, ensure_ascii=False))
    print(json.dumps({"checks": receipt["checks"], "passed": receipt["passed"]}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
