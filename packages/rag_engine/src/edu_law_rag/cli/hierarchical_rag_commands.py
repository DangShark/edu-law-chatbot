from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from edu_law_rag.retrieval.hierarchical_rag.bundle import HierarchicalRAGConfig, load_bundle
from edu_law_rag.retrieval.hierarchical_rag.encoder import import_model, validate_model
from edu_law_rag.retrieval.hierarchical_rag.importer import import_release
from edu_law_rag.retrieval.hierarchical_rag.version_alignment import (
    build_candidates,
    publish_alignment_release,
)
from edu_law_rag.workflow.runtime import load_hierarchical_rag_config


def register_hierarchical_rag_commands(subcommands: Any) -> None:
    verify = subcommands.add_parser(
        "hierarchical-rag-verify", help="Verify the active immutable HierarchicalRAG bundle"
    )
    verify.add_argument("--repository-root", type=Path, default=Path.cwd())
    importer = subcommands.add_parser(
        "hierarchical-rag-import", help="Import an authorized immutable release"
    )
    importer.add_argument("--repository-root", type=Path, default=Path.cwd())
    importer.add_argument("--source-index", type=Path, required=True)
    importer.add_argument("--vectors", type=Path, required=True)
    importer.add_argument("--source-model", type=Path, required=True)
    importer.add_argument("--release", required=True)
    candidates = subcommands.add_parser(
        "hierarchical-rag-align-candidates",
        help="Propose cross-version CORRESPONDS_TO candidates (ADR-0100; 0 LLM, read-only)",
    )
    candidates.add_argument("--repository-root", type=Path, default=Path.cwd())
    candidates.add_argument("--output", type=Path, required=True)
    publish = subcommands.add_parser(
        "hierarchical-rag-align-publish",
        help="Publish reviewed CORRESPONDS_TO edges as a new release (never activates it)",
    )
    publish.add_argument("--repository-root", type=Path, default=Path.cwd())
    publish.add_argument("--candidates", type=Path, required=True)
    publish.add_argument("--review", type=Path, required=True)
    publish.add_argument("--release", required=True)


def dispatch_hierarchical_rag_command(
    args: argparse.Namespace, root: Path, _config: Path
) -> int | None:
    if args.command not in {
        "hierarchical-rag-verify",
        "hierarchical-rag-import",
        "hierarchical-rag-align-candidates",
        "hierarchical-rag-align-publish",
    }:
        return None
    if args.command == "hierarchical-rag-align-candidates":
        output = args.output.resolve()
        if output.exists():
            raise ValueError("Alignment candidate output already exists")
        ledger = build_candidates(root, load_hierarchical_rag_config(root))
        output.parent.mkdir(parents=True, exist_ok=True)
        text = json.dumps(ledger, ensure_ascii=False, indent=2)
        output.write_text(text + "\n", encoding="utf-8")
        print(f"Alignment candidates: {len(ledger['candidates'])} -> {output}")
        return 0
    if args.command == "hierarchical-rag-align-publish":
        destination = (root / "data/indexes" / args.release).resolve()
        manifest = publish_alignment_release(
            root, load_hierarchical_rag_config(root), args.candidates, args.review, destination,
        )
        print(f"Aligned release published (not activated): {manifest['releaseId']}")
        return 0
    if args.command == "hierarchical-rag-verify":
        records, allowed, bundle = load_bundle(root, load_hierarchical_rag_config(root))
        print(
            f"HierarchicalRAG verified: {len(records)} tree nodes, {len(allowed)} provisions, "
            f"{len(bundle['entities'])} graph nodes, {len(bundle['edges'])} semantic edges"
        )
        return 0
    destination = (root / "data/indexes" / args.release).resolve()
    if not destination.is_relative_to((root / "data/indexes").resolve()):
        raise ValueError("HierarchicalRAG release must stay inside data/indexes")
    config = HierarchicalRAGConfig(bundle_path=destination.relative_to(root))
    model = root / config.model_cache_path
    if model.exists():
        validate_model(root, config.model_cache_path)
    manifest = import_release(root, args.source_index, args.vectors, destination)
    if not model.exists():
        import_model(args.source_model, model)
    print(
        f"HierarchicalRAG imported: {manifest['releaseId']}; "
        "update hierarchical-rag-v1.yaml to activate it"
    )
    return 0
