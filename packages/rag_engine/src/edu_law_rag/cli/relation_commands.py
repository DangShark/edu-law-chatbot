from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

from edu_law_rag.graph.relations.batch import (
    load_relation_batch_config,
    prepare_relation_extraction_batch,
)
from edu_law_rag.graph.relations.candidates import build_relation_candidate_set
from edu_law_rag.graph.relations.extraction import RelationExtractor
from edu_law_rag.graph.relations.runner import (
    retry_relation_extraction_failures,
    run_relation_extraction_full,
    run_relation_extraction_smoke,
    run_selective_relation_extraction,
)
from edu_law_rag.providers.chat import (
    DeepSeekChatSettings,
    DeepSeekOpenAIChatClient,
    ProviderSettingsError,
)


def _resolve_path(repository_root: Path, path: Path) -> Path:
    return path.resolve() if path.is_absolute() else (repository_root / path).resolve()


def register_relation_commands(subcommands: Any) -> None:
    consolidate_relations = subcommands.add_parser(
        "consolidate-relations",
        help="Consolidate a completed relation extraction into review candidates offline",
    )
    consolidate_relations.add_argument(
        "--report",
        type=Path,
        default=Path("data/graph_extraction/relation-full-v5.json"),
    )
    consolidate_relations.add_argument(
        "--output",
        type=Path,
        default=Path("data/graph_extraction/relation-candidates-v5.json"),
    )
    consolidate_relations.add_argument("--repository-root", type=Path, default=Path.cwd())
    prepare_relations = subcommands.add_parser(
        "prepare-relation-batch",
        help="Prepare grounded chapter-level relation contexts without calling an LLM",
    )
    prepare_relations.add_argument(
        "--config",
        type=Path,
        default=Path("configs/graph/relation-extraction-v4.yaml"),
    )
    prepare_relations.add_argument("--repository-root", type=Path, default=Path.cwd())
    for command, help_text in (
        (
            "extract-relation-smoke",
            "Call the configured LLM for five approved relation smoke contexts",
        ),
        ("extract-relations", "Run or resume relation extraction over all contexts"),
        (
            "extract-selective-relations",
            "Run a hash-bound selective relation repair without a fake smoke batch",
        ),
        (
            "retry-relation-failures",
            "Retry only failed contexts in the current full relation report",
        ),
    ):
        relation_command = subcommands.add_parser(command, help=help_text)
        relation_command.add_argument(
            "--config",
            type=Path,
            default=Path("configs/graph/relation-extraction-v4.yaml"),
        )
        relation_command.add_argument("--repository-root", type=Path, default=Path.cwd())
        relation_command.add_argument("--env-file", type=Path, default=Path(".env"))
        relation_command.add_argument("--limit", type=int)
        relation_command.add_argument(
            "--confirm-live-api",
            action="store_true",
            help="Required opt-in acknowledging that this command sends legal text to DeepSeek",
        )


def dispatch_relation_command(
    args: argparse.Namespace,
    repository_root: Path,
    config_path: Path,
) -> int | None:
    if args.command == "consolidate-relations":
        relation_candidates = build_relation_candidate_set(
            extraction_report_path=_resolve_path(repository_root, args.report),
            output_path=_resolve_path(repository_root, args.output),
            repository_root=repository_root,
        )
        print(
            json.dumps(
                {
                    "sourceContextCount": relation_candidates.source_context_count,
                    "rawCandidateCount": relation_candidates.raw_candidate_count,
                    "candidateCount": relation_candidates.candidate_count,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0
    if args.command == "prepare-relation-batch":
        relation_manifest = prepare_relation_extraction_batch(
            config_path=config_path, repository_root=repository_root
        )
        print(
            f"Prepared {relation_manifest.context_count} relation-extraction contexts; "
            "no LLM request was sent."
        )
        return 0
    if args.command in {
        "extract-relation-smoke",
        "extract-relations",
        "extract-selective-relations",
        "retry-relation-failures",
    }:
        if not args.confirm_live_api:
            print(
                "Live relation extraction is disabled unless --confirm-live-api is supplied.",
                file=sys.stderr,
            )
            return 2
        env_path = (
            args.env_file.resolve()
            if args.env_file.is_absolute()
            else (repository_root / args.env_file).resolve()
        )
        load_dotenv(dotenv_path=env_path, override=False)
        relation_config = load_relation_batch_config(config_path)
        try:
            settings = DeepSeekChatSettings.from_mapping(
                os.environ,
                max_tokens=relation_config.max_output_tokens,
                timeout_seconds=relation_config.timeout_seconds,
            )
        except ProviderSettingsError as exc:
            print(f"Invalid DeepSeek API configuration: {exc}", file=sys.stderr)
            return 2
        client = DeepSeekOpenAIChatClient(settings)
        try:
            run_relation_extraction = {
                "extract-relation-smoke": run_relation_extraction_smoke,
                "extract-relations": run_relation_extraction_full,
                "extract-selective-relations": run_selective_relation_extraction,
                "retry-relation-failures": retry_relation_extraction_failures,
            }[args.command]
            relation_extraction_report = run_relation_extraction(
                config_path=config_path,
                repository_root=repository_root,
                extractor=RelationExtractor(client, prompt_version=relation_config.prompt_version),
                limit=args.limit,
            )
        finally:
            client.close()
        print(
            json.dumps(
                {
                    "status": relation_extraction_report.run_status.value,
                    "successfulContexts": relation_extraction_report.successful_context_count,
                    "failedContexts": relation_extraction_report.failed_context_count,
                    "targetContexts": len(relation_extraction_report.target_context_ids),
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0 if relation_extraction_report.failed_context_count == 0 else 3
    return None


__all__ = ["dispatch_relation_command", "register_relation_commands"]
