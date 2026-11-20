"""``edu-law-rag tree-rebase``: move the serving artifacts onto a corrected clean Tree (26/10).

User 26/10: the corrected Tree (``clean-tree-v1-2``) is used from now on. This re-publishes, as
new immutable releases suffixed with ``--suffix``, the two HierarchicalRAG bundles the runtime
loads, the
Legal Rule Graph v1 (quotes rebased), and the releases that bind the Tree or the Legal Rule Graph
(Graph v3, GT-Link repair, concept aliases, concept cards). It never edits a release or a config;
switching configs is a separate, reviewed change. The Standard index is rebuilt with
``edu-law-rag build-index`` on a new config. 0 LLM; the bundles re-embed changed families only.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

# The serving releases a correction starts from (26/10: the clean-tree-v1-2 rebase made these).
BUNDLES = ("hierarchical-rag-aiteamvn-2048-v1-full-reviewed-20261026",
           "hierarchical-rag-aiteamvn-2048-v2-aligned-20261026")
RULE_GRAPH = "legal-rule-graph-v1-20261026"
REBOUND = ("legal-rule-graph-v3-20261026", "gt-link-repair-v1-20261026",
           "concept-aliases-v1-20261026", "concept-cards-v1-20261026")
HELP = {"tree-rebase": "Re-publish bundles and graph releases on a corrected clean Tree (0 LLM)"}


def register_tree_rebase_commands(subcommands: Any) -> None:
    parser = subcommands.add_parser("tree-rebase", help=HELP["tree-rebase"])
    parser.add_argument("--repository-root", type=Path, default=Path.cwd())
    parser.add_argument("--report", type=Path, required=True,
                        help="Clean-tree correction report (edu-law data correct-clean-tree)")
    parser.add_argument("--suffix", required=True, help="Release suffix, e.g. 20261026")


def _renamed(release: str, suffix: str) -> str:
    stem, _, tail = release.rpartition("-")
    return f"{stem}-{suffix}" if tail.isdigit() and len(tail) == 8 else f"{release}-{suffix}"


def run_tree_rebase(root: Path, report_path: Path, suffix: str) -> dict[str, Any]:
    from edu_law_rag.retrieval.hierarchical_rag.bundle import HierarchicalRAGConfig
    from edu_law_rag.retrieval.hierarchical_rag.source_correction import publish_corrected_bundle
    from edu_law_rag.retrieval.rule_graph.graph_v3 import validate_edge
    from edu_law_rag.retrieval.rule_graph.graph_v3_release import load_release
    from edu_law_rag.retrieval.rule_graph.release import load_rule_graph
    from edu_law_rag.retrieval.rule_graph.tree import TreeIndex
    from edu_law_rag.retrieval.tree_rebase import load_edits, rebase_rule_graph, rebind_release

    indexes = root / "data/indexes"
    edits, report = load_edits(root, report_path)
    tree_sha = report["output"]["sha256"]
    provenance = {"correctionReport": report_path.as_posix(), "treeSha256": tree_sha}
    done: dict[str, Any] = {}
    for bundle in BUNDLES:
        target = indexes / _renamed(bundle, suffix)
        manifest = publish_corrected_bundle(
            root, HierarchicalRAGConfig(bundle_path=Path("data/indexes") / bundle), target, edits,
            report, report_path)
        done[target.name] = manifest["sourceCorrection"]
    rule_graph = indexes / _renamed(RULE_GRAPH, suffix)
    lrg = rebase_rule_graph(indexes / RULE_GRAPH, rule_graph, edits, tree_sha, provenance)
    load_rule_graph(rule_graph)
    done[rule_graph.name] = lrg["rebasedFrom"]
    tree_path = f"data/indexes/{_renamed(BUNDLES[1], suffix)}/citation-tree.json"
    for release in REBOUND:
        target = indexes / _renamed(release, suffix)
        manifest = rebind_release(indexes / release, target, provenance=provenance,
                                  tree_sha256=tree_sha, tree_path=tree_path,
                                  rule_graph=rule_graph.name)
        done[target.name] = {k: manifest.get(k) for k in ("ruleGraph", "treeSha256")}
    tree = TreeIndex.from_citation_tree(root / report["output"]["path"])
    graph_v3 = load_release(indexes / _renamed(REBOUND[0], suffix))
    if graph_v3.tree_sha256 != tree.source_sha256:
        raise ValueError("Rebound Graph v3 does not name the corrected Tree")
    invalid = [e.edge_id for e in graph_v3.edges if validate_edge(e, tree)]
    if invalid:
        raise ValueError(f"Graph v3 edges no longer valid on the corrected Tree: {invalid[:5]}")
    return done


def dispatch_tree_rebase_command(args: argparse.Namespace, root: Path,
                                 _config: Path) -> int | None:
    if args.command not in HELP:
        return None
    print(json.dumps(run_tree_rebase(root, args.report, args.suffix), ensure_ascii=False,
                     indent=1))
    return 0


__all__ = ["dispatch_tree_rebase_command", "register_tree_rebase_commands", "run_tree_rebase"]
