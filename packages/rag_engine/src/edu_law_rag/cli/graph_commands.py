from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

from edu_law_rag.graph.publication.builder import build_clean_graph
from edu_law_rag.graph.publication.isolate_repair import apply_isolate_audit_repairs
from edu_law_rag.graph.publication.ownership_repair import apply_reviewed_ownership_repairs
from edu_law_rag.graph.publication.selective_cleanup import publish_selective_isolate_cleanup
from edu_law_rag.graph.quality.audit import build_processed_artifact_quality_report
from edu_law_rag.graph.quality.visualization import build_graph_visualization
from edu_law_rag.graph.review.candidate_review import (
    GraphReviewAssistant,
    finalize_graph_review,
    load_graph_review_config,
    prepare_graph_review_batches,
    run_graph_review,
)
from edu_law_rag.graph.review.isolate_audit import (
    IsolateAuditAssistant,
    IsolateAuditManifest,
    finalize_isolate_audit,
    load_isolate_audit_config,
    prepare_isolate_audit_manifest,
    run_isolate_audit_review,
)
from edu_law_rag.graph.review.precision import (
    finalize_regulates_precision_review,
    prepare_regulates_precision_sample,
)
from edu_law_rag.providers.chat import (
    DeepSeekChatSettings,
    DeepSeekOpenAIChatClient,
    ProviderRequestError,
    ProviderResponseError,
    ProviderSettingsError,
)


def _resolve_path(repository_root: Path, path: Path) -> Path:
    return path.resolve() if path.is_absolute() else (repository_root / path).resolve()


def register_graph_commands(subcommands: Any) -> None:
    review_graph = subcommands.add_parser(
        "review-graph-candidates",
        help="Run or resume second-pass LLM review for all graph candidates",
    )
    review_graph.add_argument(
        "--config",
        type=Path,
        default=Path("configs/graph/graph-review-v4.yaml"),
    )
    review_graph.add_argument("--repository-root", type=Path, default=Path.cwd())
    review_graph.add_argument("--env-file", type=Path, default=Path(".env"))
    review_graph.add_argument("--limit", type=int)
    review_graph.add_argument("--retry-failures", action="store_true")
    review_graph.add_argument(
        "--confirm-live-api",
        action="store_true",
        help="Required opt-in acknowledging that this command sends legal text to DeepSeek",
    )
    finalize_review = subcommands.add_parser(
        "finalize-graph-review",
        help="Create the final hash-bound review manifest after reviewer inspection",
    )
    finalize_review.add_argument(
        "--config",
        type=Path,
        default=Path("configs/graph/graph-review-v4.yaml"),
    )
    finalize_review.add_argument("--repository-root", type=Path, default=Path.cwd())
    finalize_review.add_argument("--confirm-review", action="store_true")
    prepare_precision = subcommands.add_parser(
        "prepare-regulates-precision-sample",
        help="Create the deterministic stratified REGULATES precision sample",
    )
    prepare_precision.add_argument(
        "--config",
        type=Path,
        default=Path("configs/graph/graph-review-v4.yaml"),
    )
    prepare_precision.add_argument("--repository-root", type=Path, default=Path.cwd())
    prepare_precision.add_argument("--sample-size", type=int)
    finalize_precision = subcommands.add_parser(
        "finalize-regulates-precision-review",
        help="Validate reviewer judgments and calculate the REGULATES precision gate",
    )
    finalize_precision.add_argument(
        "--config",
        type=Path,
        default=Path("configs/graph/graph-review-v4.yaml"),
    )
    finalize_precision.add_argument("--repository-root", type=Path, default=Path.cwd())
    finalize_precision.add_argument("--confirm-review", action="store_true")
    build_graph = subcommands.add_parser(
        "build-clean-graph",
        help="Build the retrieval-safe graph from approved review decisions",
    )
    build_graph.add_argument(
        "--config",
        type=Path,
        default=Path("configs/graph/graph-review-v4.yaml"),
    )
    build_graph.add_argument("--repository-root", type=Path, default=Path.cwd())
    visualize_graph = subcommands.add_parser(
        "visualize-graph",
        help="Analyze and render the complete reviewed entity graph offline",
    )
    visualize_graph.add_argument(
        "--graph",
        type=Path,
        default=Path("output/archives/legacy-processed/clean-graph.json"),
    )
    visualize_graph.add_argument(
        "--report",
        type=Path,
        default=Path("data/reports/clean-graph-topology.json"),
    )
    visualize_graph.add_argument(
        "--html",
        type=Path,
        default=Path("data/reports/clean-graph-visualization.html"),
    )
    visualize_graph.add_argument("--clean-tree", type=Path)
    visualize_graph.add_argument("--mapping", type=Path)
    visualize_graph.add_argument("--redirects", type=Path)
    visualize_graph.add_argument("--repository-root", type=Path, default=Path.cwd())
    audit_graph = subcommands.add_parser(
        "audit-graph-quality",
        help="Audit published Tree, Graph, mapping, and manifest artifacts offline",
    )
    audit_graph.add_argument(
        "--clean-tree",
        type=Path,
        default=Path("output/archives/legacy-processed/clean-tree.json"),
    )
    audit_graph.add_argument(
        "--output",
        type=Path,
        default=Path("data/reports/processed-artifact-quality-v1.json"),
    )
    audit_graph.add_argument(
        "--graph",
        type=Path,
        default=Path("output/archives/legacy-processed/clean-graph.json"),
    )
    audit_graph.add_argument(
        "--mapping",
        type=Path,
        default=Path("output/archives/legacy-processed/entity-tree-mapping.json"),
    )
    audit_graph.add_argument(
        "--manifest",
        type=Path,
        default=Path("output/archives/legacy-processed/clean-graph.manifest.json"),
    )
    audit_graph.add_argument("--repository-root", type=Path, default=Path.cwd())
    for command, help_text in (
        (
            "prepare-isolate-audit-v4",
            "Prepare the exact full/semantic isolate audit manifest offline",
        ),
        (
            "review-isolates-v4",
            "Run or resume DeepSeek isolate disposition proposals",
        ),
        (
            "finalize-isolate-audit-v4",
            "Finalize the hash-bound isolate audit after reviewer inspection",
        ),
        (
            "apply-isolate-repairs-v4",
            "Publish reviewer-approved isolate repairs to a new Graph and mapping",
        ),
    ):
        isolate_command = subcommands.add_parser(command, help=help_text)
        isolate_command.add_argument(
            "--config",
            type=Path,
            default=Path("configs/graph/isolate-audit-v4.yaml"),
        )
        isolate_command.add_argument("--repository-root", type=Path, default=Path.cwd())
        if command == "review-isolates-v4":
            isolate_command.add_argument("--env-file", type=Path, default=Path(".env"))
            isolate_command.add_argument("--limit", type=int)
            isolate_command.add_argument("--confirm-live-api", action="store_true")
        if command == "finalize-isolate-audit-v4":
            isolate_command.add_argument("--confirm-review", action="store_true")
        if command == "apply-isolate-repairs-v4":
            isolate_command.add_argument("--confirm-publication", action="store_true")
    ownership_repair = subcommands.add_parser(
        "apply-ownership-repairs-v4",
        help="Publish reviewed structural ownership repairs as the final Graph v4",
    )
    ownership_repair.add_argument(
        "--graph",
        type=Path,
        default=Path("output/archives/legacy-processed/clean-graph-v4-repaired.json"),
    )
    ownership_repair.add_argument(
        "--mapping",
        type=Path,
        default=Path("output/archives/legacy-processed/entity-tree-mapping-v4-repaired.json"),
    )
    ownership_repair.add_argument(
        "--source-manifest",
        type=Path,
        default=Path("output/archives/legacy-processed/isolate-repair-v4.manifest.json"),
    )
    ownership_repair.add_argument(
        "--candidates",
        type=Path,
        default=Path("data/graph_extraction/relation-ownership-repair-candidates-v4.json"),
    )
    ownership_repair.add_argument(
        "--review",
        type=Path,
        default=Path("data/graph_extraction/graph-ownership-review-final-v4.json"),
    )
    ownership_repair.add_argument(
        "--graph-output",
        type=Path,
        default=Path("output/archives/legacy-processed/clean-graph-v4-final.json"),
    )
    ownership_repair.add_argument(
        "--mapping-output",
        type=Path,
        default=Path("output/archives/legacy-processed/entity-tree-mapping-v4-final.json"),
    )
    ownership_repair.add_argument(
        "--manifest-output",
        type=Path,
        default=Path("output/archives/legacy-processed/clean-graph-v4-final.manifest.json"),
    )
    ownership_repair.add_argument("--confirm-publication", action="store_true")
    ownership_repair.add_argument("--repository-root", type=Path, default=Path.cwd())
    selective_cleanup = subcommands.add_parser(
        "publish-selective-isolate-cleanup",
        help="Publish the reviewed selective disposition of the final Graph v4 isolates",
    )
    for option, default in (
        ("--graph", "output/archives/legacy-processed/clean-graph-v4-final.json"),
        ("--mapping", "output/archives/legacy-processed/entity-tree-mapping-v4-final.json"),
        ("--redirects", "data/graph_extraction/entity-redirects-v4.json"),
        (
            "--candidates",
            "data/graph_extraction/relation-selective-cleanup-candidates-v4-1.json",
        ),
        (
            "--review",
            "data/graph_extraction/graph-selective-cleanup-review-final-v4-1.json",
        ),
        (
            "--plan",
            "data/graph_extraction/selective-isolate-cleanup-plan-v4-1.json",
        ),
        ("--graph-output", "output/archives/legacy-processed/clean-graph-v4-1.json"),
        ("--mapping-output", "output/archives/legacy-processed/entity-tree-mapping-v4-1.json"),
        ("--redirects-output", "data/graph_extraction/entity-redirects-v4-1.json"),
        (
            "--manifest-output",
            "output/archives/legacy-processed/selective-isolate-cleanup-v4-1.manifest.json",
        ),
    ):
        selective_cleanup.add_argument(option, type=Path, default=Path(default))
    selective_cleanup.add_argument("--confirm-publication", action="store_true")
    selective_cleanup.add_argument("--repository-root", type=Path, default=Path.cwd())


def dispatch_graph_command(
    args: argparse.Namespace,
    repository_root: Path,
    config_path: Path,
) -> int | None:
    if args.command == "publish-selective-isolate-cleanup":
        if not args.confirm_publication:
            print(
                "Selective cleanup publication is disabled unless "
                "--confirm-publication is supplied.",
                file=sys.stderr,
            )
            return 2
        try:
            selective_publication = publish_selective_isolate_cleanup(
                source_graph_path=_resolve_path(repository_root, args.graph),
                source_mapping_path=_resolve_path(repository_root, args.mapping),
                source_redirects_path=_resolve_path(repository_root, args.redirects),
                relation_candidates_path=_resolve_path(repository_root, args.candidates),
                relation_review_path=_resolve_path(repository_root, args.review),
                cleanup_plan_path=_resolve_path(repository_root, args.plan),
                graph_output_path=_resolve_path(repository_root, args.graph_output),
                mapping_output_path=_resolve_path(repository_root, args.mapping_output),
                redirects_output_path=_resolve_path(repository_root, args.redirects_output),
                manifest_output_path=_resolve_path(repository_root, args.manifest_output),
                repository_root=repository_root,
            )
        except ValueError as exc:
            print(f"Selective cleanup publication failed safely: {exc}", file=sys.stderr)
            return 2
        print(
            json.dumps(
                selective_publication.model_dump(mode="json", by_alias=True),
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0
    if args.command == "apply-ownership-repairs-v4":
        if not args.confirm_publication:
            print(
                "Ownership repair publication is disabled unless "
                "--confirm-publication is supplied.",
                file=sys.stderr,
            )
            return 2
        try:
            ownership_publication = apply_reviewed_ownership_repairs(
                graph_path=_resolve_path(repository_root, args.graph),
                mapping_path=_resolve_path(repository_root, args.mapping),
                source_publication_manifest_path=_resolve_path(
                    repository_root, args.source_manifest
                ),
                relation_candidates_path=_resolve_path(repository_root, args.candidates),
                review_manifest_path=_resolve_path(repository_root, args.review),
                graph_output_path=_resolve_path(repository_root, args.graph_output),
                mapping_output_path=_resolve_path(repository_root, args.mapping_output),
                publication_manifest_path=_resolve_path(repository_root, args.manifest_output),
                repository_root=repository_root,
            )
        except ValueError as exc:
            print(f"Ownership repair publication failed safely: {exc}", file=sys.stderr)
            return 2
        print(
            json.dumps(
                {
                    "appliedOwnershipCount": (ownership_publication.applied_ownership_count),
                    "graphSha256": ownership_publication.graph_sha256,
                    "mappingSha256": ownership_publication.mapping_sha256,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0
    if args.command in {
        "prepare-isolate-audit-v4",
        "review-isolates-v4",
        "finalize-isolate-audit-v4",
        "apply-isolate-repairs-v4",
    }:
        config = load_isolate_audit_config(_resolve_path(repository_root, args.config))
        graph_path = _resolve_path(repository_root, config.graph_path)
        mapping_path = _resolve_path(repository_root, config.mapping_path)
        manifest_path = _resolve_path(repository_root, config.manifest_path)
        proposal_path = _resolve_path(repository_root, config.proposal_path)
        final_path = _resolve_path(repository_root, config.final_path)
        if args.command == "prepare-isolate-audit-v4":
            isolate_manifest = prepare_isolate_audit_manifest(
                clean_tree_path=_resolve_path(repository_root, config.clean_tree_path),
                graph_path=graph_path,
                mapping_path=mapping_path,
                output_path=manifest_path,
                repository_root=repository_root,
            )
            print(
                json.dumps(
                    {
                        "caseCount": isolate_manifest.case_count,
                        "fullIsolateCount": isolate_manifest.full_isolate_count,
                        "semanticIsolateCount": isolate_manifest.semantic_isolate_count,
                        "liveApiCalled": False,
                    },
                    ensure_ascii=False,
                    indent=2,
                )
            )
            return 0
        if args.command == "review-isolates-v4":
            if not args.confirm_live_api:
                print(
                    "Live isolate review is disabled unless --confirm-live-api is supplied.",
                    file=sys.stderr,
                )
                return 2
            load_dotenv(dotenv_path=_resolve_path(repository_root, args.env_file), override=False)
            try:
                settings = DeepSeekChatSettings.from_mapping(
                    os.environ,
                    max_tokens=config.max_output_tokens,
                    timeout_seconds=config.timeout_seconds,
                )
            except ProviderSettingsError as exc:
                print(f"Invalid DeepSeek API configuration: {exc}", file=sys.stderr)
                return 2
            if settings.model != config.model:
                print("Configured isolate review model differs from .env model.", file=sys.stderr)
                return 2
            client = DeepSeekOpenAIChatClient(settings)
            try:
                try:
                    isolate_proposal = run_isolate_audit_review(
                        manifest_path=manifest_path,
                        output_path=proposal_path,
                        assistant=IsolateAuditAssistant(client),
                        repository_root=repository_root,
                        batch_size=config.batch_size,
                        max_context_characters=config.max_context_characters,
                        limit=args.limit,
                    )
                except (ValueError, ProviderRequestError, ProviderResponseError) as exc:
                    print(f"Isolate review failed safely: {exc}", file=sys.stderr)
                    return 3
            finally:
                client.close()
            isolate_manifest = IsolateAuditManifest.model_validate_json(
                manifest_path.read_text(encoding="utf-8")
            )
            completed = isolate_proposal.decision_count == isolate_manifest.case_count
            print(
                json.dumps(
                    {
                        "completed": completed,
                        "decisionCount": isolate_proposal.decision_count,
                        "targetCount": isolate_manifest.case_count,
                        "model": isolate_proposal.model_name,
                    },
                    ensure_ascii=False,
                    indent=2,
                )
            )
            return 0 if completed else 3
        if args.command == "apply-isolate-repairs-v4":
            if not args.confirm_publication:
                print(
                    "Isolate repair publication is disabled unless "
                    "--confirm-publication is supplied.",
                    file=sys.stderr,
                )
                return 2
            if (
                config.repaired_graph_path is None
                or config.repaired_mapping_path is None
                or config.repair_publication_manifest_path is None
            ):
                print(
                    "Isolate repair publication paths are missing from config.",
                    file=sys.stderr,
                )
                return 2
            try:
                repair_publication = apply_isolate_audit_repairs(
                    graph_path=graph_path,
                    mapping_path=mapping_path,
                    audit_manifest_path=manifest_path,
                    final_audit_path=final_path,
                    graph_output_path=_resolve_path(repository_root, config.repaired_graph_path),
                    mapping_output_path=_resolve_path(
                        repository_root, config.repaired_mapping_path
                    ),
                    publication_manifest_path=_resolve_path(
                        repository_root, config.repair_publication_manifest_path
                    ),
                    repository_root=repository_root,
                )
            except ValueError as exc:
                print(f"Isolate repair publication failed safely: {exc}", file=sys.stderr)
                return 2
            print(
                json.dumps(
                    {
                        "appliedRepairCount": repair_publication.applied_repair_count,
                        "graphSha256": repair_publication.graph_sha256,
                        "mappingSha256": repair_publication.mapping_sha256,
                    },
                    ensure_ascii=False,
                    indent=2,
                )
            )
            return 0
        try:
            isolate_final = finalize_isolate_audit(
                manifest_path=manifest_path,
                proposal_path=proposal_path,
                override_set_path=(
                    _resolve_path(repository_root, config.review_overrides_path)
                    if config.review_overrides_path
                    else None
                ),
                output_path=final_path,
                reviewer=config.reviewer,
                confirmed=args.confirm_review,
                repository_root=repository_root,
            )
        except ValueError as exc:
            print(f"Isolate finalization failed safely: {exc}", file=sys.stderr)
            return 2
        print(
            json.dumps(
                {
                    "decisionCount": isolate_final.decision_count,
                    "unclassifiedIsolateCount": (isolate_final.unclassified_isolate_count),
                    "repairEntityCount": len(isolate_final.repair_entity_ids),
                    "reviewer": isolate_final.reviewer,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0
    if args.command == "audit-graph-quality":
        output_path = (
            args.output.resolve()
            if args.output.is_absolute()
            else (repository_root / args.output).resolve()
        )
        quality_report = build_processed_artifact_quality_report(
            clean_tree_path=_resolve_path(repository_root, args.clean_tree),
            graph_path=_resolve_path(repository_root, args.graph),
            mapping_path=_resolve_path(repository_root, args.mapping),
            manifest_path=_resolve_path(repository_root, args.manifest),
            output_path=output_path,
            repository_root=repository_root,
        )
        print(
            json.dumps(
                {
                    "status": quality_report.status,
                    "treeNodes": quality_report.tree.node_count,
                    "treeIsolates": quality_report.tree.isolated_node_count,
                    "graphEntities": quality_report.graph.entity_count,
                    "graphRelations": quality_report.graph.relation_count,
                    "fullIsolatedEntities": (quality_report.graph.full_isolated_entity_count),
                    "semanticIsolatedEntities": (
                        quality_report.graph.semantic_isolated_entity_count
                    ),
                    "structuralOnlyEntities": (quality_report.graph.structural_only_entity_count),
                    "mappingConsistent": quality_report.mapping.is_consistent,
                    "integrityConsistent": quality_report.integrity.is_consistent,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0 if quality_report.status == "PASS" else 3
    if args.command == "visualize-graph":

        def resolve(path: Path) -> Path:
            return path.resolve() if path.is_absolute() else (repository_root / path).resolve()

        topology_report = build_graph_visualization(
            graph_path=resolve(args.graph),
            clean_tree_path=resolve(args.clean_tree) if args.clean_tree else None,
            mapping_path=resolve(args.mapping) if args.mapping else None,
            redirects_path=resolve(args.redirects) if args.redirects else None,
            report_path=resolve(args.report),
            html_path=resolve(args.html),
            repository_root=repository_root,
        )
        print(
            json.dumps(
                {
                    "nodeCount": topology_report.node_count,
                    "relationCount": topology_report.relation_count,
                    "weakComponentCount": topology_report.weak_component_count,
                    "largestWeakComponentShare": (topology_report.largest_weak_component_share),
                    "isolatedNodeCount": topology_report.isolated_node_count,
                    "assessment": topology_report.assessment.value,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0
    if args.command in {
        "review-graph-candidates",
        "finalize-graph-review",
        "prepare-regulates-precision-sample",
        "finalize-regulates-precision-review",
        "build-clean-graph",
    }:
        graph_review_config = load_graph_review_config(config_path)

        def review_path(path: Path) -> Path:
            return (repository_root / path).resolve()

        clean_tree_path = review_path(graph_review_config.clean_tree_path)
        entity_candidates_path = (
            review_path(graph_review_config.entity_candidates_path)
            if graph_review_config.entity_candidates_path
            else None
        )
        canonical_entity_set_path = (
            review_path(graph_review_config.canonical_entity_set_path)
            if graph_review_config.canonical_entity_set_path
            else None
        )
        relation_candidates_path = review_path(graph_review_config.relation_candidates_path)
        proposal_report_path = review_path(graph_review_config.proposal_report_path)
        final_review_path = review_path(graph_review_config.final_review_path)
        if args.command == "prepare-regulates-precision-sample":
            if graph_review_config.precision_sample_path is None:
                raise ValueError("graph review config is missing precisionSamplePath")
            sample = prepare_regulates_precision_sample(
                clean_tree_path=clean_tree_path,
                relation_candidates_path=relation_candidates_path,
                review_manifest_path=final_review_path,
                output_path=review_path(graph_review_config.precision_sample_path),
                repository_root=repository_root,
                requested_sample_size=(
                    args.sample_size
                    if args.sample_size is not None
                    else graph_review_config.precision_sample_size
                ),
            )
            print(
                json.dumps(
                    {
                        "approvedPopulation": sample.approved_population_count,
                        "sampleCount": sample.sample_count,
                        "stratumCount": len(sample.strata),
                    },
                    ensure_ascii=False,
                    indent=2,
                )
            )
            return 0
        if args.command == "finalize-regulates-precision-review":
            if (
                graph_review_config.precision_sample_path is None
                or graph_review_config.precision_judgments_path is None
                or graph_review_config.precision_report_path is None
            ):
                raise ValueError("graph review config precision paths are incomplete")
            precision = finalize_regulates_precision_review(
                sample_path=review_path(graph_review_config.precision_sample_path),
                judgments_path=review_path(graph_review_config.precision_judgments_path),
                output_path=review_path(graph_review_config.precision_report_path),
                repository_root=repository_root,
                confirmed=args.confirm_review,
            )
            print(
                json.dumps(
                    {
                        "sampleCount": precision.sample_count,
                        "precision": precision.precision,
                        "threshold": precision.threshold,
                        "passed": precision.passed,
                    },
                    ensure_ascii=False,
                    indent=2,
                )
            )
            return 0 if precision.passed else 3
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
                canonical_entity_set_path=canonical_entity_set_path,
                relation_candidates_path=relation_candidates_path,
                batch_size=graph_review_config.batch_size,
                relation_batch_size=graph_review_config.relation_batch_size,
                max_context_characters=(graph_review_config.max_context_characters),
            )
            env_path = (
                args.env_file.resolve()
                if args.env_file.is_absolute()
                else (repository_root / args.env_file).resolve()
            )
            load_dotenv(dotenv_path=env_path, override=False)
            try:
                settings = DeepSeekChatSettings.from_mapping(
                    os.environ,
                    max_tokens=graph_review_config.max_output_tokens,
                    timeout_seconds=graph_review_config.timeout_seconds,
                )
            except ProviderSettingsError as exc:
                print(f"Invalid DeepSeek API configuration: {exc}", file=sys.stderr)
                return 2
            client = DeepSeekOpenAIChatClient(settings)
            try:
                report = run_graph_review(
                    batches=batches,
                    clean_tree_path=clean_tree_path,
                    entity_candidates_path=entity_candidates_path,
                    canonical_entity_set_path=canonical_entity_set_path,
                    relation_candidates_path=relation_candidates_path,
                    output_path=proposal_report_path,
                    assistant=GraphReviewAssistant(
                        client, prompt_version=graph_review_config.prompt_version
                    ),
                    model_name=settings.model,
                    prompt_version=graph_review_config.prompt_version,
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
                canonical_entity_set_path=canonical_entity_set_path,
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
        build_arguments = {
            "clean_tree_path": clean_tree_path,
            "relation_candidates_path": relation_candidates_path,
            "review_manifest_path": final_review_path,
            "graph_output_path": review_path(graph_review_config.graph_output_path),
            "mapping_output_path": review_path(graph_review_config.mapping_output_path),
            "unresolved_output_path": review_path(graph_review_config.unresolved_output_path),
            "build_manifest_output_path": review_path(
                graph_review_config.build_manifest_output_path
            ),
            "repository_root": repository_root,
        }
        if (
            graph_review_config.schema_version != "4.0"
            or graph_review_config.source_graph_path is None
            or graph_review_config.identity_source_manifest_path is None
            or canonical_entity_set_path is None
            or graph_review_config.entity_redirects_path is None
            or graph_review_config.precision_report_path is None
        ):
            raise ValueError("clean Graph publication requires complete Graph v4 sources")
        graph_result = build_clean_graph(
            **build_arguments,
            identity_source_graph_path=review_path(graph_review_config.source_graph_path),
            identity_source_manifest_path=review_path(
                graph_review_config.identity_source_manifest_path
            ),
            canonical_entity_set_path=canonical_entity_set_path,
            entity_redirects_path=review_path(graph_review_config.entity_redirects_path),
            precision_review_path=review_path(graph_review_config.precision_report_path),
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
    return None


__all__ = ["dispatch_graph_command", "register_graph_commands"]
