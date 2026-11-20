"""``visualize-tree-graph-link``: an offline HTML explorer of Tree, Graph and Link (0 LLM)."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

COMMAND = "visualize-tree-graph-link"
# The promoted Hierarchical profile since 31/10 (``R3_HIERARCHICAL`` in eval_harness).
DEFAULT_TREE = Path(
    "data/indexes/hierarchical-rag-aiteamvn-2048-v2-aligned-20261026/citation-tree.json"
)
DEFAULT_RULE_GRAPH = Path("data/indexes/legal-rule-graph-v1-curated-r3-20261030")
DEFAULT_GRAPH_V3 = Path("data/indexes/legal-rule-graph-v3-curated-r4b-20261116")  # ADR-0129
DEFAULT_GT_LINK = Path("data/indexes/gt-link-repair-v3-curated-r3-20261030")
DEFAULT_ALIASES = Path("data/indexes/concept-aliases-v2-curated-r3-20261030")
# T164-F (user 07/11): a generated, local view — not a current report of data/reports.
VIEW_ROOT = Path("output/views")
DEFAULT_OUTPUT = VIEW_ROOT / "tree-graph-link-r4b-20261116.html"


def register_tree_graph_link_commands(subcommands: Any) -> None:
    parser = subcommands.add_parser(
        COMMAND, help="Ghi trang HTML trực quan hóa Tree, Graph v3 và Link (không gọi LLM)")
    parser.add_argument("--repository-root", type=Path, default=Path.cwd())
    parser.add_argument("--tree", type=Path, default=DEFAULT_TREE)
    parser.add_argument("--rule-graph", type=Path, default=DEFAULT_RULE_GRAPH)
    parser.add_argument("--graph-v3", type=Path, default=DEFAULT_GRAPH_V3)
    parser.add_argument("--gt-link-repair", type=Path, default=DEFAULT_GT_LINK)
    parser.add_argument("--concept-aliases", type=Path, default=DEFAULT_ALIASES)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)


def dispatch_tree_graph_link_command(args: argparse.Namespace, root: Path,
                                     _config: Path) -> int | None:
    if args.command != COMMAND:
        return None
    from edu_law_rag.retrieval.rule_graph.tree_graph_link_view import (
        ViewSources,
        build_view,
        render_view_html,
        view_summary,
    )

    output = (root / args.output).resolve()
    if not output.is_relative_to((root / VIEW_ROOT).resolve()):
        raise ValueError("The Tree–Graph–Link page must be written under output/views")
    sources = ViewSources(tree=root / args.tree, rule_graph=root / args.rule_graph,
                          graph_v3=root / args.graph_v3, gt_link_repair=root / args.gt_link_repair,
                          concept_aliases=root / args.concept_aliases)
    payload = build_view(sources)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(render_view_html(payload), encoding="utf-8")
    summary = {"output": str(output), **view_summary(payload)}
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    return 0
