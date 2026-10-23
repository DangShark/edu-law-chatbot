"""T161 G0: Legal Rule Graph v2 quality gate before any Qwen/judge call (ADR-0112 §4). 0 LLM.

(a) Connectivity. A gold group is the set of evidence nodes of one case inside one regulation,
    when it has at least two nodes. It is connected when every node reaches another node of the
    group (either direction) within two rule-to-rule steps. Same definition as the T161 survey
    baseline (v1, naive consequence→condition chaining: 60/169 = 0.36 over all gold-360).
    The gate uses the dev cases (T140 split + rule-chain DEV) on "L2+L3" as ADR-0112 §4 words it:
    the same chaining with concept equality widened by one L2 relation, plus the verified L3
    RuleLinks. Reported beside it on the same groups, never gating: v1 naive, L3 alone, the split
    into same-Article and cross-Article groups, and the share connected when same-Article
    siblings count as joined through the Tree (a candidate metric awaiting a user decision).
(b) Every T160 §6 change in ``t161-version-checks-v1.json`` is AMENDED on the right unit with an
    expected aspect (UNIT_AMENDED, ARTICLE_AMENDED) or MOVED/SPLIT (MOVED). ARTICLE_STABLE checks
    (no false AMENDED) are reported but are not part of the ADR criterion.
(c) Audit precision ≥ 0.90 per layer, read from the release ``audit-v2.json``.
(d) Every unit (retrieval family) has a structure label towards every other regulation.

The threshold for (a) is 0.60 on the first release (user decision 22/10); later releases pass a
stricter ``--connectivity-threshold``. The graph builder never reads these files.
"""

from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from edu_law_rag.retrieval.rule_graph.chains import neighbours
from edu_law_rag.retrieval.rule_graph.contracts import RuleCard
from edu_law_rag.retrieval.rule_graph.contracts_v2 import (
    ConceptRelation,
    NormativeLabel,
    RuleLink,
    StructureLabel,
    VersionEdge,
)
from edu_law_rag.retrieval.rule_graph.release import load_rule_graph
from edu_law_rag.retrieval.rule_graph.release_v2 import THRESHOLD, collect, load_rule_graph_v2
from edu_law_rag.retrieval.rule_graph.tree import TreeIndex
from edu_law_rag.retrieval.rule_graph.versioning import DOCUMENT_PAIRS, article_summary

from edu_law_eval.benchmark_paths import (
    GOLD_360_V1,
    RULE_CHAIN_V1,
    RULE_CHAIN_V1_MANIFEST,
    T140_SPLIT_V1,
)

TREE = Path("data/indexes/bookrag-aiteamvn-2048-v2-aligned-20261017/citation-tree.json")
GOLD = Path(GOLD_360_V1)
SPLIT = Path(T140_SPLIT_V1)
CHAIN_SET = Path(RULE_CHAIN_V1)
CHAIN_MANIFEST = Path(RULE_CHAIN_V1_MANIFEST)
CHECKS = Path("data/benchmarks/t161-version-checks-v1.json")
CONNECTIVITY_FIRST = 0.60
CONNECTIVITY_CEILING = 0.75
HOPS = 2
_STABLE = (NormativeLabel.IDENTICAL, NormativeLabel.REWORDED)

Successors = Mapping[str, set[str]]


# ------------------------------------------------------------------------------ (a) connectivity

@dataclass(frozen=True)
class GoldGroup:
    case_id: str
    document_id: str
    nodes: tuple[str, ...]


def _document(node_id: str) -> str:
    return node_id.split(":")[1]


def gold_groups(cases: Iterable[Mapping[str, Any]]) -> list[GoldGroup]:
    out = []
    for case in cases:
        nodes = sorted({e["nodeId"] for e in case.get("evidence", []) if e.get("nodeId")})
        by_document: dict[str, list[str]] = defaultdict(list)
        for node in nodes:
            by_document[_document(node)].append(node)
        out += [GoldGroup(case["caseId"], document, tuple(group))
                for document, group in sorted(by_document.items()) if len(group) >= 2]
    return out


def rules_at(rules: Iterable[RuleCard]) -> dict[str, set[str]]:
    """Every node id prefix from the Article down → the rule ids inside it."""
    index: dict[str, set[str]] = defaultdict(set)
    for rule in rules:
        parts = rule.provision.node_id.split(":")
        for depth in range(4, len(parts) + 1):
            index[":".join(parts[:depth])].add(rule.rule_id)
    return index


def naive_successors(rules: Sequence[RuleCard], stop: frozenset[str],
                     near: Mapping[str, set[str]] | None = None) -> dict[str, set[str]]:
    """The v1 baseline: a rule's result concepts equal a condition concept of a same-regulation
    rule (no typing, no quotes). ``near`` (L2 neighbours) widens equality by one relation."""
    near = near or {}
    by_condition: dict[tuple[str, str], set[str]] = defaultdict(set)
    for rule in rules:
        for condition in rule.conditions:
            for concept in set(condition.concept_ids) - stop:
                by_condition[(rule.provision.document_id, concept)].add(rule.rule_id)
    succ: dict[str, set[str]] = {}
    for rule in rules:
        out = set(rule.about)
        if rule.consequence is not None:
            out |= set(rule.consequence.concept_ids)
        widened = {c for concept in out - stop for c in (concept, *near.get(concept, ()))} - stop
        succ[rule.rule_id] = {s for concept in widened
                              for s in by_condition[(rule.provision.document_id, concept)]
                              if s != rule.rule_id}
    return succ


def link_successors(links: Iterable[RuleLink]) -> dict[str, set[str]]:
    succ: dict[str, set[str]] = defaultdict(set)
    for link in links:
        succ[link.source_rule_id].add(link.target_rule_id)
    return succ


def union(*graphs: Successors) -> dict[str, set[str]]:
    out: dict[str, set[str]] = defaultdict(set)
    for graph in graphs:
        for rule, targets in graph.items():
            out[rule] |= targets
    return out


def _reach(start: set[str], succ: Successors, hops: int) -> set[str]:
    seen, front = set(start), set(start)
    for _ in range(hops):
        front = {t for rule in front for t in succ.get(rule, ())} - seen
        seen |= front
    return seen


def connected(group: GoldGroup, index: Mapping[str, set[str]], succ: Successors,
              hops: int = HOPS) -> bool | None:
    """None when a node has no rule card (counted as not connected)."""
    per = {node: index.get(node, set()) for node in group.nodes}
    if any(not rules for rules in per.values()):
        return None
    reach = {node: _reach(rules, succ, hops) for node, rules in per.items()}
    return all(any(per[b] & reach[a] or per[a] & reach[b] for b in group.nodes if b != a)
               for a in group.nodes)


def connectivity(groups: Sequence[GoldGroup], index: Mapping[str, set[str]],
                 succ: Successors) -> dict[str, Any]:
    verdicts = {f"{g.case_id}|{g.document_id}": connected(g, index, succ) for g in groups}
    ok = sum(v is True for v in verdicts.values())
    return {"groups": len(groups), "connected": ok,
            "withoutRules": sum(v is None for v in verdicts.values()),
            "rate": round(ok / len(groups), 4) if groups else 0.0,
            "notConnected": sorted(k for k, v in verdicts.items() if v is not True)}


def dev_cases(gold: Sequence[Mapping[str, Any]], split: Mapping[str, Any],
              chain_cases: Sequence[Mapping[str, Any]],
              chain_manifest: Mapping[str, Any]) -> list[Mapping[str, Any]]:
    dev = set(split["devCaseIds"])
    chain_dev = {i for i, c in chain_manifest["cases"].items() if c["split"] == "DEV"}
    return ([c for c in gold if c["caseId"] in dev]
            + [c for c in chain_cases if c["caseId"] in chain_dev])


# ------------------------------------------------------------------------- (b) version checks

def _inside(tree: TreeIndex, node_id: str | None, root: str) -> bool:
    return node_id is not None and (node_id == root or node_id in tree.subtree(root))


def _between(edges: Iterable[VersionEdge], tree: TreeIndex, older: str,
             newer: str) -> list[VersionEdge]:
    return [e for e in edges if e.older is not None and e.newer is not None
            and _inside(tree, e.older.node_id, older) and _inside(tree, e.newer.node_id, newer)]


def version_check(check: Mapping[str, Any], edges: Sequence[VersionEdge],
                  tree: TreeIndex) -> dict[str, Any]:
    kind, older, newer = check["kind"], check["older"], check["newer"]
    found: list[str]
    if kind == "UNIT_AMENDED":
        expected = set(check["aspects"])
        amended = [e for e in _between(edges, tree, older, newer)
                   if e.normative is NormativeLabel.AMENDED]
        found = sorted({c.aspect.value for e in amended for c in e.changes})
        passed = bool(expected & set(found))
    elif kind in ("ARTICLE_AMENDED", "ARTICLE_STABLE"):
        label = article_summary(edges, tree, older, newer).normative
        found = [label.value]
        passed = (label is NormativeLabel.AMENDED) if kind == "ARTICLE_AMENDED" \
            else label in _STABLE
    elif kind == "MOVED":
        found = sorted({e.structure.value for e in _between(edges, tree, older, newer)})
        passed = bool({StructureLabel.MOVED.value, StructureLabel.SPLIT.value} & set(found))
    else:
        raise ValueError(f"Unknown version check kind {kind}")
    return {"id": check["id"], "kind": kind, "passed": passed, "found": found}


def version_checks(checks: Sequence[Mapping[str, Any]], edges: Sequence[VersionEdge],
                   tree: TreeIndex) -> dict[str, Any]:
    results = [version_check(c, edges, tree) for c in checks]
    change = [r for r in results if r["kind"] != "ARTICLE_STABLE"]
    stable = [r for r in results if r["kind"] == "ARTICLE_STABLE"]
    return {"changes": len(change), "changesPassed": sum(r["passed"] for r in change),
            "stable": len(stable), "stablePassed": sum(r["passed"] for r in stable),
            "results": results}


# ------------------------------------------------------------------------------- (d) coverage

def structure_coverage(edges: Sequence[VersionEdge], tree: TreeIndex,
                       family_ids: Iterable[str]) -> dict[str, Any]:
    """(family, other regulation) pairs without any structure label."""
    labelled: set[tuple[str, str]] = set()
    for e in edges:
        if e.older is not None:
            labelled.add((e.older.node_id, e.newer.document_id if e.newer is not None
                          else str(e.counterpart_document)))
        if e.newer is not None:
            labelled.add((e.newer.node_id, e.older.document_id if e.older is not None
                          else str(e.counterpart_document)))
    expected = set()
    for family in family_ids:
        document = tree.families[family].document_id
        for older_doc, newer_doc in DOCUMENT_PAIRS:
            if document == older_doc:
                expected.add((family, newer_doc))
            elif document == newer_doc:
                expected.add((family, older_doc))
    missing = sorted(expected - labelled)
    return {"expected": len(expected), "missing": len(missing),
            "missingSample": [f"{f}|{d}" for f, d in missing[:20]]}


# ------------------------------------------------------------------------------------- gate

def _same_article(group: GoldGroup) -> bool:
    return len({":".join(node.split(":")[:4]) for node in group.nodes}) == 1


def connectivity_report(groups: Sequence[GoldGroup], rules: Sequence[RuleCard],
                        stop: frozenset[str], relations: Iterable[ConceptRelation],
                        links: Iterable[RuleLink], threshold: float) -> dict[str, Any]:
    index = rules_at(rules)
    near = neighbours(relations)
    l3 = link_successors(links)
    l2_l3 = union(naive_successors(rules, stop, near), l3)
    gated = connectivity(groups, index, l2_l3)
    split = {kind: [g for g in groups if _same_article(g) is (kind == "sameArticle")]
             for kind in ("sameArticle", "crossArticle")}
    tree_joined = sum(1 for g in groups if _same_article(g)
                      or f"{g.case_id}|{g.document_id}" not in gated["notConnected"])
    by_kind = {}
    for kind, members in split.items():
        result = connectivity(members, index, l2_l3)
        by_kind[kind] = {k: v for k, v in result.items() if k != "notConnected"}
    return {"threshold": threshold, "l2PlusL3": gated, "passed": gated["rate"] >= threshold,
            "diagnostics": {
                "v1Naive": connectivity(groups, index, naive_successors(rules, stop)),
                "l3Only": connectivity(groups, index, l3),
                "l2PlusL3ByGroupKind": by_kind,
                "sameArticleJoinedByTree": {
                    "connected": tree_joined,
                    "rate": round(tree_joined / len(groups), 4) if groups else 0.0,
                    "note": "candidate metric, not ADR-0112; needs a user decision"}}}


def _rules(core: Any) -> tuple[list[RuleCard], frozenset[str]]:
    rules = list({r.rule_id: r for cards in core.rules_by_node.values() for r in cards}.values())
    return rules, frozenset(c.concept_id for c in core.vocabulary.concepts if c.stop)


def _dev_groups(root: Path) -> list[GoldGroup]:
    def load(path: Path) -> Any:
        return json.loads((root / path).read_text("utf-8"))
    return gold_groups(dev_cases(load(GOLD), load(SPLIT), load(CHAIN_SET), load(CHAIN_MANIFEST)))


def _checks(root: Path) -> list[dict[str, Any]]:
    return list(json.loads((root / CHECKS).read_text("utf-8"))["checks"])


def precheck(build_dir: Path, root: Path, parent: Path, *,
             threshold: float = CONNECTIVITY_FIRST) -> dict[str, Any]:
    """(a), (b), (d) on the compiled staging before any audit or publish (0 LLM)."""
    tree = TreeIndex.from_citation_tree(root / TREE)
    staging = collect(build_dir, tree, sorted(tree.families))
    rules, stop = _rules(load_rule_graph(parent))
    b = version_checks(_checks(root), staging.edges, tree)
    b["passed"] = b["changesPassed"] == b["changes"]
    d = structure_coverage(staging.edges, tree, sorted(tree.families))
    d["passed"] = d["missing"] == 0
    return {"schema": "t161-graph-precheck/1.0", "buildDir": str(build_dir),
            "a": connectivity_report(_dev_groups(root), rules, stop, staging.relations,
                                     staging.links, threshold),
            "b": b, "d": d, "staging": staging.counts}


def evaluate(release: Path, root: Path, *,
             threshold: float = CONNECTIVITY_FIRST) -> dict[str, Any]:
    graph = load_rule_graph_v2(release)
    tree = TreeIndex.from_citation_tree(root / TREE)
    # The v2 core is the v1 parent byte for byte, so the v1 baseline uses the same rule cards.
    rules, stop = _rules(graph.core)
    report_a = connectivity_report(_dev_groups(root), rules, stop, graph.relations, graph.links,
                                   threshold)
    b = version_checks(_checks(root), graph.version_edges, tree)
    b["passed"] = b["changesPassed"] == b["changes"]
    audit = json.loads((release / "audit-v2.json").read_text("utf-8"))
    c = {"precision": audit["precision"], "threshold": THRESHOLD,
         "passed": all(v >= THRESHOLD for v in audit["precision"].values())}
    d = structure_coverage(graph.version_edges, tree, sorted(tree.families))
    d["passed"] = d["missing"] == 0
    labels = Counter(e.normative.value if e.normative else e.structure.value
                     for e in graph.version_edges)
    return {"schema": "t161-graph-gate/1.1", "release": release.name,
            "a": report_a, "b": b, "c": c, "d": d,
            "layerCounts": {"conceptRelations": len(graph.relations),
                            "ruleLinks": len(graph.links),
                            "versionEdges": len(graph.version_edges), "l4Labels": dict(labels)},
            "passed": all(x["passed"] for x in (report_a, b, c, d))}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--release", type=Path, help="Published v2 release (full G0)")
    source.add_argument("--build-dir", type=Path, help="Compiled staging: (a), (b), (d) only")
    parser.add_argument("--parent", type=Path,
                        default=Path("data/indexes/legal-rule-graph-v1-20261018"))
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--connectivity-threshold", type=float, default=CONNECTIVITY_FIRST)
    args = parser.parse_args()
    if not CONNECTIVITY_FIRST <= args.connectivity_threshold <= CONNECTIVITY_CEILING:
        raise SystemExit("G0(a) threshold must stay within 0.60-0.75 (ADR-0112)")
    root = Path.cwd().resolve()
    if args.release is not None:
        report = evaluate(args.release.resolve(), root, threshold=args.connectivity_threshold)
    else:
        report = precheck(args.build_dir.resolve(), root, (root / args.parent).resolve(),
                          threshold=args.connectivity_threshold)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=1, ensure_ascii=False) + "\n",
                           encoding="utf-8")
    summary = {"a": report["a"]["l2PlusL3"]["rate"],
               "aV1": report["a"]["diagnostics"]["v1Naive"]["rate"],
               "aTree": report["a"]["diagnostics"]["sameArticleJoinedByTree"]["rate"],
               "b": f"{report['b']['changesPassed']}/{report['b']['changes']}",
               "dMissing": report["d"]["missing"]}
    if "c" in report:
        summary.update(c=report["c"]["precision"], passed=report["passed"])
    print(json.dumps(summary))


if __name__ == "__main__":
    main()
