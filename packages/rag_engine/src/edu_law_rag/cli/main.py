from __future__ import annotations

import argparse
from collections.abc import Sequence

from edu_law_rag.cli.entity_commands import (
    dispatch_entity_command,
    register_entity_commands,
)
from edu_law_rag.cli.graph_commands import dispatch_graph_command, register_graph_commands
from edu_law_rag.cli.hierarchical_rag_commands import (
    dispatch_hierarchical_rag_command,
    register_hierarchical_rag_commands,
)
from edu_law_rag.cli.relation_commands import (
    dispatch_relation_command,
    register_relation_commands,
)
from edu_law_rag.cli.retrieval_commands import (
    dispatch_retrieval_command,
    register_retrieval_commands,
)
from edu_law_rag.cli.rule_graph_commands import (
    dispatch_rule_graph_command,
    register_rule_graph_commands,
)
from edu_law_rag.cli.rule_graph_v2_commands import (
    dispatch_rule_graph_v2_command,
    register_rule_graph_v2_commands,
)
from edu_law_rag.cli.rule_graph_v3_commands import (
    dispatch_rule_graph_v3_command,
    register_rule_graph_v3_commands,
)
from edu_law_rag.cli.tree_graph_link_commands import (
    dispatch_tree_graph_link_command,
    register_tree_graph_link_commands,
)
from edu_law_rag.cli.tree_rebase_commands import (
    dispatch_tree_rebase_command,
    register_tree_rebase_commands,
)
from edu_law_rag.cli.workflow_commands import (
    dispatch_workflow_command,
    register_workflow_commands,
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="edu-law-rag")
    subcommands = parser.add_subparsers(dest="command", required=True)
    register_hierarchical_rag_commands(subcommands)
    register_retrieval_commands(subcommands)
    register_entity_commands(subcommands)
    register_relation_commands(subcommands)
    register_graph_commands(subcommands)
    register_workflow_commands(subcommands)
    register_rule_graph_commands(subcommands)
    register_rule_graph_v2_commands(subcommands)
    register_rule_graph_v3_commands(subcommands)
    register_tree_rebase_commands(subcommands)
    register_tree_graph_link_commands(subcommands)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    repository_root = args.repository_root.resolve()
    config_path = (
        args.config.resolve()
        if hasattr(args, "config") and args.config.is_absolute()
        else (repository_root / args.config).resolve()
        if hasattr(args, "config")
        else repository_root
    )
    for dispatch in (
        dispatch_hierarchical_rag_command,
        dispatch_retrieval_command,
        dispatch_entity_command,
        dispatch_relation_command,
        dispatch_graph_command,
        dispatch_workflow_command,
        dispatch_rule_graph_command,
        dispatch_rule_graph_v2_command,
        dispatch_rule_graph_v3_command,
        dispatch_tree_rebase_command,
        dispatch_tree_graph_link_command,
    ):
        result = dispatch(args, repository_root, config_path)
        if result is not None:
            return result
    raise AssertionError("unreachable command")


if __name__ == "__main__":
    raise SystemExit(main())
