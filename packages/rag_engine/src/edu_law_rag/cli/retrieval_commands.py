from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

from edu_law_rag.retrieval.standard.index import build_local_index_from_config


def register_retrieval_commands(subcommands: Any) -> None:
    build_index = subcommands.add_parser("build-index", help="Rebuild the local Standard RAG index")
    build_index.add_argument(
        "--config", type=Path, default=Path("configs/retrieval/standard-v1.yaml")
    )
    build_index.add_argument("--repository-root", type=Path, default=Path.cwd())


def dispatch_retrieval_command(
    args: argparse.Namespace,
    repository_root: Path,
    config_path: Path,
) -> int | None:
    if args.command == "build-index":
        manifest = build_local_index_from_config(
            config_path=config_path, repository_root=repository_root
        )
        print(f"Built {manifest.point_count} points in collection {manifest.collection_name}.")
        return 0
    return None


__all__ = ["dispatch_retrieval_command", "register_retrieval_commands"]
