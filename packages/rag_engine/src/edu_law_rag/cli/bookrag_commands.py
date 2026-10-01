from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

from edu_law_rag.retrieval.bookrag.bundle import BookRAGConfig, load_bundle
from edu_law_rag.retrieval.bookrag.encoder import import_model, validate_model
from edu_law_rag.retrieval.bookrag.importer import import_release
from edu_law_rag.workflow.runtime import load_bookrag_config


def register_bookrag_commands(subcommands: Any) -> None:
    verify = subcommands.add_parser(
        "bookrag-verify", help="Verify the active immutable BookRAG bundle"
    )
    verify.add_argument("--repository-root", type=Path, default=Path.cwd())
    importer = subcommands.add_parser(
        "bookrag-import", help="Import an authorized immutable release"
    )
    importer.add_argument("--repository-root", type=Path, default=Path.cwd())
    importer.add_argument("--source-index", type=Path, required=True)
    importer.add_argument("--vectors", type=Path, required=True)
    importer.add_argument("--source-model", type=Path, required=True)
    importer.add_argument("--release", required=True)


def dispatch_bookrag_command(args: argparse.Namespace, root: Path, _config: Path) -> int | None:
    if args.command not in {"bookrag-verify", "bookrag-import"}:
        return None
    if args.command == "bookrag-verify":
        records, allowed, bundle = load_bundle(root, load_bookrag_config(root))
        print(
            f"BookRAG verified: {len(records)} tree nodes, {len(allowed)} provisions, "
            f"{len(bundle['entities'])} graph nodes, {len(bundle['edges'])} semantic edges"
        )
        return 0
    destination = (root / "data/indexes" / args.release).resolve()
    if not destination.is_relative_to((root / "data/indexes").resolve()):
        raise ValueError("BookRAG release must stay inside data/indexes")
    config = BookRAGConfig(bundle_path=destination.relative_to(root))
    model = root / config.model_cache_path
    if model.exists():
        validate_model(root, config.model_cache_path)
    manifest = import_release(root, args.source_index, args.vectors, destination)
    if not model.exists():
        import_model(args.source_model, model)
    print(f"BookRAG imported: {manifest['releaseId']}; update bookrag-v1.yaml to activate it")
    return 0
