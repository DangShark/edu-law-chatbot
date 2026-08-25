from __future__ import annotations

import argparse
import json
import os
import sys
from collections.abc import Sequence
from pathlib import Path

from dotenv import load_dotenv

from edu_law_rag.entity_batch import prepare_entity_extraction_batch
from edu_law_rag.entity_candidates import build_entity_candidate_set
from edu_law_rag.entity_extraction import EntityExtractor
from edu_law_rag.entity_smoke import (
    retry_entity_extraction_failures,
    run_entity_extraction_full,
    run_entity_extraction_smoke,
)
from edu_law_rag.graph_build import build_reviewed_graph
from edu_law_rag.graph_review import (
    GraphReviewAssistant,
    finalize_graph_review,
    load_graph_review_config,
    prepare_graph_review_batches,
    run_graph_review,
)
from edu_law_rag.indexing import build_local_index_from_config
from edu_law_rag.llm_provider import (
    FptChatSettings,
    FptOpenAIChatClient,
    ProviderSettingsError,
)
from edu_law_rag.relation_batch import (
    load_relation_batch_config,
    prepare_relation_extraction_batch,
)
from edu_law_rag.relation_candidates import build_relation_candidate_set
from edu_law_rag.relation_extraction import RelationExtractor
from edu_law_rag.relation_runner import (
    retry_relation_extraction_failures,
    run_relation_extraction_full,
    run_relation_extraction_smoke,
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="edu-law-rag")
    subcommands = parser.add_subparsers(dest="command", required=True)
    build_index = subcommands.add_parser(
        "build-index", help="Rebuild the local Standard RAG index"
    )
    build_index.add_argument(
        "--config", type=Path, default=Path("configs/retrieval/standard-v1.yaml")
    )
    build_index.add_argument("--repository-root", type=Path, default=Path.cwd())
    prepare_entities = subcommands.add_parser(
        "prepare-entity-batch",
        help="Prepare grounded entity-extraction contexts without calling an LLM",
    )
    prepare_entities.add_argument(
        "--config",
        type=Path,
        default=Path("configs/graph/entity-extraction-v1.yaml"),
    )
    prepare_entities.add_argument("--repository-root", type=Path, default=Path.cwd())
    smoke_entities = subcommands.add_parser(
        "extract-entity-smoke",
        help="Call the configured LLM for the five approved entity smoke contexts",
    )
    smoke_entities.add_argument(
        "--config",
        type=Path,
        default=Path("configs/graph/entity-extraction-v1.yaml"),
    )
    smoke_entities.add_argument("--repository-root", type=Path, default=Path.cwd())
    smoke_entities.add_argument("--env-file", type=Path, default=Path(".env"))
    smoke_entities.add_argument("--limit", type=int)
    smoke_entities.add_argument(
        "--confirm-live-api",
        action="store_true",
        help="Required opt-in acknowledging that this command sends legal text to FPT",
    )
    full_entities = subcommands.add_parser(
        "extract-entities",
        help="Run or resume LLM entity extraction over all prepared contexts",
    )
    full_entities.add_argument(
        "--config",
        type=Path,
        default=Path("configs/graph/entity-extraction-v1.yaml"),
    )
    full_entities.add_argument("--repository-root", type=Path, default=Path.cwd())
    full_entities.add_argument("--env-file", type=Path, default=Path(".env"))
    full_entities.add_argument("--limit", type=int)
    full_entities.add_argument(
        "--confirm-live-api",
        action="store_true",
        help="Required opt-in acknowledging that this command sends legal text to FPT",
    )
    retry_entities = subcommands.add_parser(
        "retry-entity-failures",
        help="Retry only failed contexts in the current full extraction report",
    )
    retry_entities.add_argument(
        "--config",
        type=Path,
        default=Path("configs/graph/entity-extraction-v1.yaml"),
    )
    retry_entities.add_argument("--repository-root", type=Path, default=Path.cwd())
    retry_entities.add_argument("--env-file", type=Path, default=Path(".env"))
    retry_entities.add_argument("--limit", type=int)
    retry_entities.add_argument(
        "--confirm-live-api",
        action="store_true",
        help="Required opt-in acknowledging that this command sends legal text to FPT",
    )
    consolidate_entities = subcommands.add_parser(
        "consolidate-entities",
        help="Consolidate a completed full extraction into review candidates offline",
    )
    consolidate_entities.add_argument(
        "--report",
        type=Path,
        default=Path("data/graph_extraction/entity-full-v3.json"),
    )
    consolidate_entities.add_argument(
        "--output",
        type=Path,
        default=Path("data/graph_extraction/entity-candidates-v3.json"),
    )
    consolidate_entities.add_argument(
        "--repository-root", type=Path, default=Path.cwd()
    )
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
    consolidate_relations.add_argument(
        "--repository-root", type=Path, default=Path.cwd()
    )
    prepare_relations = subcommands.add_parser(
        "prepare-relation-batch",
        help="Prepare grounded chapter-level relation contexts without calling an LLM",
    )
    prepare_relations.add_argument(
        "--config",
        type=Path,
        default=Path("configs/graph/relation-extraction-v1.yaml"),
    )
    prepare_relations.add_argument("--repository-root", type=Path, default=Path.cwd())
    for command, help_text in (
        (
            "extract-relation-smoke",
            "Call the configured LLM for five approved relation smoke contexts",
        ),
        ("extract-relations", "Run or resume relation extraction over all contexts"),
        (
            "retry-relation-failures",
            "Retry only failed contexts in the current full relation report",
        ),
    ):
        relation_command = subcommands.add_parser(command, help=help_text)
        relation_command.add_argument(
            "--config",
            type=Path,
            default=Path("configs/graph/relation-extraction-v1.yaml"),
        )
        relation_command.add_argument(
            "--repository-root", type=Path, default=Path.cwd()
        )
        relation_command.add_argument("--env-file", type=Path, default=Path(".env"))
        relation_command.add_argument("--limit", type=int)
        relation_command.add_argument(
            "--confirm-live-api",
            action="store_true",
            help="Required opt-in acknowledging that this command sends legal text to FPT",
        )
    review_graph = subcommands.add_parser(
        "review-graph-candidates",
        help="Run or resume second-pass LLM review for all graph candidates",
    )
    review_graph.add_argument(
        "--config",
        type=Path,
        default=Path("configs/graph/graph-review-v1.yaml"),
    )
    review_graph.add_argument("--repository-root", type=Path, default=Path.cwd())
    review_graph.add_argument("--env-file", type=Path, default=Path(".env"))
    review_graph.add_argument("--limit", type=int)
    review_graph.add_argument("--retry-failures", action="store_true")
    review_graph.add_argument(
        "--confirm-live-api",
        action="store_true",
        help="Required opt-in acknowledging that this command sends legal text to FPT",
    )
    finalize_review = subcommands.add_parser(
        "finalize-graph-review",
        help="Create the final hash-bound review manifest after reviewer inspection",
    )
    finalize_review.add_argument(
        "--config",
        type=Path,
        default=Path("configs/graph/graph-review-v1.yaml"),
    )
    finalize_review.add_argument("--repository-root", type=Path, default=Path.cwd())
    finalize_review.add_argument("--confirm-review", action="store_true")
    build_graph = subcommands.add_parser(
        "build-clean-graph",
        help="Build the retrieval-safe graph from approved review decisions",
    )
    build_graph.add_argument(
        "--config",
        type=Path,
        default=Path("configs/graph/graph-review-v1.yaml"),
    )
    build_graph.add_argument("--repository-root", type=Path, default=Path.cwd())
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    repository_root = Path(args.repository_root).resolve()
    if args.command in {"consolidate-entities", "consolidate-relations"}:
        report_path = (
            args.report.resolve()
            if args.report.is_absolute()
            else (repository_root / args.report).resolve()
        )
        output_path = (
            args.output.resolve()
            if args.output.is_absolute()
            else (repository_root / args.output).resolve()
        )
        builder = (
            build_entity_candidate_set
            if args.command == "consolidate-entities"
            else build_relation_candidate_set
        )
        candidates = builder(
            extraction_report_path=report_path,
            output_path=output_path,
            repository_root=repository_root,
        )
        print(
            json.dumps(
                {
                    "sourceContextCount": candidates.source_context_count,
                    "rawCandidateCount": candidates.raw_candidate_count,
                    "candidateCount": candidates.candidate_count,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0
    config_path = (
        args.config.resolve()
        if args.config.is_absolute()
        else (repository_root / args.config).resolve()
    )
    if args.command in {
        "review-graph-candidates",
        "finalize-graph-review",
        "build-clean-graph",
    }:
        graph_review_config = load_graph_review_config(config_path)

        def review_path(path: Path) -> Path:
            return (repository_root / path).resolve()

        clean_tree_path = review_path(graph_review_config.clean_tree_path)
        entity_candidates_path = review_path(
            graph_review_config.entity_candidates_path
        )
        relation_candidates_path = review_path(
            graph_review_config.relation_candidates_path
        )
        proposal_report_path = review_path(
            graph_review_config.proposal_report_path
        )
        final_review_path = review_path(graph_review_config.final_review_path)
        if args.command == "review-graph-candidates":
            if not args.confirm_live_api:
                print(
                    "Live graph review is disabled unless --confirm-live-api is supplied.",
                    file=sys.stderr,
                )
                return 2
            batches = prepare_graph_review_batches(
                clean_tree_path=clean_tree_path,
                entity_candidates_path=entity_candidates_path,
                relation_candidates_path=relation_candidates_path,
                batch_size=graph_review_config.batch_size,
                relation_batch_size=graph_review_config.relation_batch_size,
                max_context_characters=(
                    graph_review_config.max_context_characters
                ),
            )
            env_path = (
                args.env_file.resolve()
                if args.env_file.is_absolute()
                else (repository_root / args.env_file).resolve()
            )
            load_dotenv(dotenv_path=env_path, override=False)
            try:
                settings = FptChatSettings.from_mapping(
                    os.environ,
                    max_tokens=graph_review_config.max_output_tokens,
                    timeout_seconds=graph_review_config.timeout_seconds,
                )
            except ProviderSettingsError as exc:
                print(f"Invalid FPT LLM configuration: {exc}", file=sys.stderr)
                return 2
            client = FptOpenAIChatClient(settings)
            try:
                report = run_graph_review(
                    batches=batches,
                    clean_tree_path=clean_tree_path,
                    entity_candidates_path=entity_candidates_path,
                    relation_candidates_path=relation_candidates_path,
                    output_path=proposal_report_path,
                    assistant=GraphReviewAssistant(client),
                    model_name=settings.model,
                    limit=args.limit,
                    retry_failures=args.retry_failures,
                    max_concurrency=graph_review_config.max_concurrency,
                    seed_report_path=(
                        review_path(graph_review_config.seed_proposal_report_path)
                        if graph_review_config.seed_proposal_report_path
                        else None
                    ),
                )
            finally:
                client.close()
            print(
                json.dumps(
                    {
                        "completed": report.completed,
                        "successfulBatches": report.successful_batch_count,
                        "failedBatches": report.failed_batch_count,
                        "targetBatches": len(report.target_batch_ids),
                    },
                    ensure_ascii=False,
                    indent=2,
                )
            )
            return 0 if report.completed and not report.failed_batch_count else 3
        if args.command == "finalize-graph-review":
            final_review = finalize_graph_review(
                proposal_report_path=proposal_report_path,
                entity_candidates_path=entity_candidates_path,
                relation_candidates_path=relation_candidates_path,
                output_path=final_review_path,
                reviewer=graph_review_config.reviewer,
                confirmed=args.confirm_review,
                override_set_path=(
                    review_path(graph_review_config.review_overrides_path)
                    if graph_review_config.review_overrides_path
                    else None
                ),
            )
            print(
                json.dumps(
                    {
                        "reviewer": final_review.reviewer,
                        "decisionCount": len(final_review.decisions),
                    },
                    ensure_ascii=False,
                    indent=2,
                )
            )
            return 0
        graph_result = build_reviewed_graph(
            clean_tree_path=clean_tree_path,
            entity_candidates_path=entity_candidates_path,
            relation_candidates_path=relation_candidates_path,
            review_manifest_path=final_review_path,
            graph_output_path=review_path(graph_review_config.graph_output_path),
            mapping_output_path=review_path(graph_review_config.mapping_output_path),
            unresolved_output_path=review_path(
                graph_review_config.unresolved_output_path
            ),
            build_manifest_output_path=review_path(
                graph_review_config.build_manifest_output_path
            ),
            repository_root=repository_root,
        )
        print(
            json.dumps(
                {
                    "approvedEntities": graph_result.manifest.approved_entity_count,
                    "approvedRelations": graph_result.manifest.approved_relation_count,
                    "unresolved": graph_result.manifest.unresolved_count,
                    "graphSha256": graph_result.manifest.graph_sha256,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0
    if args.command == "build-index":
        manifest = build_local_index_from_config(
            config_path=config_path, repository_root=repository_root
        )
        print(
            f"Built {manifest.point_count} points in collection "
            f"{manifest.collection_name}."
        )
        return 0
    if args.command == "prepare-entity-batch":
        entity_manifest = prepare_entity_extraction_batch(
            config_path=config_path, repository_root=repository_root
        )
        print(
            f"Prepared {entity_manifest.context_count} entity-extraction contexts; "
            "no LLM request was sent."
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
        "extract-entity-smoke",
        "extract-entities",
        "retry-entity-failures",
    }:
        if not args.confirm_live_api:
            print(
                "Live entity extraction is disabled unless --confirm-live-api is supplied.",
                file=sys.stderr,
            )
            return 2
        env_path = (
            args.env_file.resolve()
            if args.env_file.is_absolute()
            else (repository_root / args.env_file).resolve()
        )
        load_dotenv(dotenv_path=env_path, override=False)
        try:
            settings = FptChatSettings.from_mapping(os.environ)
        except ProviderSettingsError as exc:
            print(f"Invalid FPT LLM configuration: {exc}", file=sys.stderr)
            return 2
        client = FptOpenAIChatClient(settings)
        try:
            run_entity_extraction = {
                "extract-entity-smoke": run_entity_extraction_smoke,
                "extract-entities": run_entity_extraction_full,
                "retry-entity-failures": retry_entity_extraction_failures,
            }[args.command]
            entity_extraction_report = run_entity_extraction(
                config_path=config_path,
                repository_root=repository_root,
                extractor=EntityExtractor(client),
                limit=args.limit,
            )
        finally:
            client.close()
        print(
            json.dumps(
                {
                    "status": entity_extraction_report.run_status.value,
                    "successfulContexts": entity_extraction_report.successful_context_count,
                    "failedContexts": entity_extraction_report.failed_context_count,
                    "targetContexts": len(entity_extraction_report.target_context_ids),
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0 if entity_extraction_report.failed_context_count == 0 else 3
    if args.command in {
        "extract-relation-smoke",
        "extract-relations",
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
            settings = FptChatSettings.from_mapping(
                os.environ,
                max_tokens=relation_config.max_output_tokens,
                timeout_seconds=relation_config.timeout_seconds,
            )
        except ProviderSettingsError as exc:
            print(f"Invalid FPT LLM configuration: {exc}", file=sys.stderr)
            return 2
        client = FptOpenAIChatClient(settings)
        try:
            run_relation_extraction = {
                "extract-relation-smoke": run_relation_extraction_smoke,
                "extract-relations": run_relation_extraction_full,
                "retry-relation-failures": retry_relation_extraction_failures,
            }[args.command]
            relation_extraction_report = run_relation_extraction(
                config_path=config_path,
                repository_root=repository_root,
                extractor=RelationExtractor(client),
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
    raise AssertionError("unreachable command")


if __name__ == "__main__":
    raise SystemExit(main())
