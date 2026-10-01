from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

from edu_law_rag.graph.entities.batch import (
    load_closed_entity_batch_config,
    prepare_closed_entity_extraction_batch,
)
from edu_law_rag.graph.entities.candidates import (
    build_closed_entity_candidate_set,
    build_entity_review_inputs_v4,
)
from edu_law_rag.graph.entities.canonicalization import (
    finalize_entity_resolution_review,
    publish_canonical_entity_set,
)
from edu_law_rag.graph.entities.catalog import build_entity_identity_source_v4
from edu_law_rag.graph.entities.disposition_review import (
    EntityDispositionReviewAssistant,
    EntityDispositionReviewResponseError,
    finalize_entity_disposition_review,
    load_entity_disposition_review_config,
    prepare_entity_disposition_review_manifest,
    run_entity_disposition_review,
)
from edu_law_rag.graph.entities.extraction import (
    ClosedEntityExtractor,
    SplitClosedEntityExtractor,
)
from edu_law_rag.graph.entities.resolution import (
    EntityIdentityManifest,
    EntityResolutionAssistant,
    build_entity_identity_manifest,
    load_entity_resolution_config,
    prepare_entity_resolution_batches,
)
from edu_law_rag.graph.entities.resolution_runner import run_entity_resolution
from edu_law_rag.graph.entities.runner import (
    retry_closed_entity_extraction_failures,
    run_closed_entity_extraction_full,
    run_closed_entity_extraction_smoke,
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


def register_entity_commands(subcommands: Any) -> None:
    prepare_entities = subcommands.add_parser(
        "prepare-entity-batch",
        help="Prepare closed-coverage entity contexts without calling an LLM",
    )
    prepare_entities.add_argument(
        "--config",
        type=Path,
        default=Path("configs/graph/entity-extraction-v4.yaml"),
    )
    prepare_entities.add_argument("--repository-root", type=Path, default=Path.cwd())
    for command, help_text in (
        (
            "extract-entity-smoke",
            "Run the six closed-coverage smoke contexts with DeepSeek-V4.1-Flash",
        ),
        (
            "extract-entities",
            "Run or resume closed-coverage extraction over every context",
        ),
        (
            "retry-entity-failures",
            "Retry failed contexts in the current full report",
        ),
    ):
        entity_command = subcommands.add_parser(command, help=help_text)
        entity_command.add_argument(
            "--config",
            type=Path,
            default=Path("configs/graph/entity-extraction-v4.yaml"),
        )
        entity_command.add_argument("--repository-root", type=Path, default=Path.cwd())
        entity_command.add_argument("--env-file", type=Path, default=Path(".env"))
        entity_command.add_argument("--limit", type=int)
        entity_command.add_argument(
            "--confirm-live-api",
            action="store_true",
            help="Required opt-in acknowledging that this command sends legal text to DeepSeek",
        )
    consolidate_entities = subcommands.add_parser(
        "consolidate-entities",
        help="Consolidate candidates and closed-coverage dispositions offline",
    )
    consolidate_entities.add_argument(
        "--report",
        type=Path,
        default=Path("data/graph_extraction/entity-full-v4.json"),
    )
    consolidate_entities.add_argument(
        "--candidate-output",
        type=Path,
        default=Path("data/graph_extraction/entity-candidates-v4.json"),
    )
    consolidate_entities.add_argument(
        "--disposition-output",
        type=Path,
        default=Path("data/graph_extraction/entity-dispositions-v4.json"),
    )
    consolidate_entities.add_argument("--repository-root", type=Path, default=Path.cwd())
    prepare_entity_review_v4 = subcommands.add_parser(
        "prepare-entity-review-v4",
        help="Create semantic-review inputs for all v4 entity candidates",
    )
    prepare_entity_review_v4.add_argument(
        "--candidates",
        type=Path,
        default=Path("data/graph_extraction/entity-candidates-v4.json"),
    )
    prepare_entity_review_v4.add_argument(
        "--review-entities",
        type=Path,
        default=Path("data/graph_extraction/entity-candidates-v4-review.json"),
    )
    prepare_entity_review_v4.add_argument(
        "--empty-relations",
        type=Path,
        default=Path("data/graph_extraction/relation-candidates-v4-empty.json"),
    )
    prepare_entity_review_v4.add_argument("--repository-root", type=Path, default=Path.cwd())
    prepare_identity_source_v4 = subcommands.add_parser(
        "prepare-entity-identity-source-v4",
        help="Merge reviewed v4 candidates with canonical v2 before identity review",
    )
    prepare_identity_source_v4.add_argument(
        "--clean-tree",
        type=Path,
        default=Path("output/archives/legacy-processed/clean-tree.json"),
    )
    prepare_identity_source_v4.add_argument(
        "--base-canonical",
        type=Path,
        default=Path("data/graph_extraction/canonical-entities-v2.json"),
    )
    prepare_identity_source_v4.add_argument(
        "--candidates",
        type=Path,
        default=Path("data/graph_extraction/entity-candidates-v4-review.json"),
    )
    prepare_identity_source_v4.add_argument(
        "--dispositions",
        type=Path,
        default=Path("data/graph_extraction/entity-dispositions-v4.json"),
    )
    prepare_identity_source_v4.add_argument(
        "--semantic-review",
        type=Path,
        default=Path("data/graph_extraction/entity-review-final-v4.json"),
    )
    prepare_identity_source_v4.add_argument(
        "--disposition-review-manifest",
        type=Path,
        default=Path("data/graph_extraction/entity-disposition-cases-v4.json"),
    )
    prepare_identity_source_v4.add_argument(
        "--disposition-final-review",
        type=Path,
        default=Path("data/graph_extraction/entity-disposition-final-v4.json"),
    )
    prepare_identity_source_v4.add_argument(
        "--graph-output",
        type=Path,
        default=Path("data/graph_extraction/entity-identity-source-v4.json"),
    )
    prepare_identity_source_v4.add_argument(
        "--manifest-output",
        type=Path,
        default=Path("data/graph_extraction/entity-identity-source-v4.manifest.json"),
    )
    prepare_identity_source_v4.add_argument("--repository-root", type=Path, default=Path.cwd())
    for command, help_text in (
        (
            "prepare-entity-disposition-review-v4",
            "Prepare the unresolved v4 disposition review cases offline",
        ),
        (
            "review-entity-dispositions-v4",
            "Ask DeepSeek to adjudicate every unresolved v4 entity disposition",
        ),
        (
            "finalize-entity-disposition-review-v4",
            "Finalize inspected, hash-bound v4 disposition proposals",
        ),
    ):
        disposition_command = subcommands.add_parser(command, help=help_text)
        disposition_command.add_argument(
            "--config",
            type=Path,
            default=Path("configs/graph/entity-disposition-review-v4.yaml"),
        )
        disposition_command.add_argument("--repository-root", type=Path, default=Path.cwd())
        if command == "review-entity-dispositions-v4":
            disposition_command.add_argument("--env-file", type=Path, default=Path(".env"))
            disposition_command.add_argument(
                "--confirm-live-api",
                action="store_true",
                help="Required opt-in acknowledging that legal text is sent to DeepSeek",
            )
        if command == "finalize-entity-disposition-review-v4":
            disposition_command.add_argument("--confirm-review", action="store_true")
    prepare_identity = subcommands.add_parser(
        "prepare-entity-resolution",
        help="Prepare duplicate and alias-collision cases without calling an LLM",
    )
    prepare_identity.add_argument(
        "--config",
        type=Path,
        default=Path("configs/graph/entity-resolution-v1.yaml"),
    )
    prepare_identity.add_argument("--repository-root", type=Path, default=Path.cwd())
    review_identity = subcommands.add_parser(
        "review-entity-identities",
        help="Run or resume LLM identity proposals over the prepared case manifest",
    )
    review_identity.add_argument(
        "--config",
        type=Path,
        default=Path("configs/graph/entity-resolution-v1.yaml"),
    )
    review_identity.add_argument("--repository-root", type=Path, default=Path.cwd())
    review_identity.add_argument("--env-file", type=Path, default=Path(".env"))
    review_identity.add_argument("--limit", type=int)
    review_identity.add_argument("--retry-failures", action="store_true")
    review_identity.add_argument(
        "--confirm-live-api",
        action="store_true",
        help="Required opt-in acknowledging that entity evidence is sent to DeepSeek",
    )
    finalize_identity = subcommands.add_parser(
        "finalize-entity-resolution",
        help="Finalize grounded entity identity proposals without an API call",
    )
    finalize_identity.add_argument(
        "--source-graph",
        type=Path,
        default=Path("output/archives/legacy-processed/clean-graph.json"),
    )
    finalize_identity.add_argument(
        "--case-manifest",
        type=Path,
        default=Path("data/graph_extraction/entity-identity-cases-v1.json"),
    )
    finalize_identity.add_argument(
        "--proposal-report",
        type=Path,
        default=Path("data/graph_extraction/entity-resolution-proposals-v6.json"),
    )
    finalize_identity.add_argument(
        "--overrides",
        type=Path,
        default=Path("data/graph_extraction/entity-resolution-overrides-v1.json"),
    )
    finalize_identity.add_argument(
        "--output",
        type=Path,
        default=Path("data/graph_extraction/entity-resolution-final-v1.json"),
    )
    finalize_identity.add_argument("--reviewer", required=True)
    finalize_identity.add_argument("--confirm-review", action="store_true")
    finalize_identity.add_argument(
        "--without-overrides",
        action="store_true",
        help="Finalize directly from proposals when no reviewer override is needed",
    )
    finalize_identity.add_argument("--repository-root", type=Path, default=Path.cwd())
    publish_identity = subcommands.add_parser(
        "publish-canonical-entities",
        help="Publish canonical entities and redirect map from the final review",
    )
    publish_identity.add_argument(
        "--source-graph",
        type=Path,
        default=Path("output/archives/legacy-processed/clean-graph.json"),
    )
    publish_identity.add_argument(
        "--case-manifest",
        type=Path,
        default=Path("data/graph_extraction/entity-identity-cases-v1.json"),
    )
    publish_identity.add_argument(
        "--final-review",
        type=Path,
        default=Path("data/graph_extraction/entity-resolution-final-v1.json"),
    )
    publish_identity.add_argument(
        "--canonical-output",
        type=Path,
        default=Path("data/graph_extraction/canonical-entities-v2.json"),
    )
    publish_identity.add_argument(
        "--redirect-output",
        type=Path,
        default=Path("data/graph_extraction/entity-redirects-v2.json"),
    )
    publish_identity.add_argument("--repository-root", type=Path, default=Path.cwd())


def dispatch_entity_command(
    args: argparse.Namespace,
    repository_root: Path,
    config_path: Path,
) -> int | None:
    if args.command == "finalize-entity-resolution":
        override_path = (
            None if args.without_overrides else _resolve_path(repository_root, args.overrides)
        )
        identity_review = finalize_entity_resolution_review(
            source_graph_path=_resolve_path(repository_root, args.source_graph),
            case_manifest_path=_resolve_path(repository_root, args.case_manifest),
            proposal_report_path=_resolve_path(repository_root, args.proposal_report),
            output_path=_resolve_path(repository_root, args.output),
            reviewer=args.reviewer,
            confirmed=args.confirm_review,
            override_set_path=override_path,
        )
        print(
            json.dumps(
                {
                    "reviewer": identity_review.reviewer,
                    "decisionCount": len(identity_review.decisions),
                    "rejectedEntityCount": len(identity_review.rejected_entities),
                    "additionalAliasSuppressionCount": len(
                        identity_review.additional_alias_suppressions
                    ),
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0
    if args.command == "publish-canonical-entities":
        canonical, redirects = publish_canonical_entity_set(
            source_graph_path=_resolve_path(repository_root, args.source_graph),
            case_manifest_path=_resolve_path(repository_root, args.case_manifest),
            final_review_path=_resolve_path(repository_root, args.final_review),
            canonical_output_path=_resolve_path(repository_root, args.canonical_output),
            redirect_output_path=_resolve_path(repository_root, args.redirect_output),
        )
        print(
            json.dumps(
                {
                    "canonicalEntityCount": len(canonical.entities),
                    "rejectedEntityCount": len(canonical.rejected_entity_ids),
                    "redirectCount": len(redirects.redirects),
                    "ambiguousPhraseCount": len(canonical.ambiguous_phrases),
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0
    if args.command == "consolidate-entities":
        report_path = _resolve_path(repository_root, args.report)
        candidate_path = _resolve_path(repository_root, args.candidate_output)
        disposition_path = _resolve_path(repository_root, args.disposition_output)
        entity_candidates, dispositions = build_closed_entity_candidate_set(
            extraction_report_path=report_path,
            candidate_output_path=candidate_path,
            disposition_output_path=disposition_path,
            repository_root=repository_root,
        )
        print(
            json.dumps(
                {
                    "rawCandidateCount": entity_candidates.raw_candidate_count,
                    "candidateCount": entity_candidates.candidate_count,
                    "targetCount": dispositions.target_count,
                    "decisionCounts": dispositions.decision_counts,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0
    if args.command == "prepare-entity-review-v4":
        review_entities, empty_relations = build_entity_review_inputs_v4(
            candidate_set_path=_resolve_path(repository_root, args.candidates),
            review_entity_output_path=_resolve_path(repository_root, args.review_entities),
            empty_relation_output_path=_resolve_path(repository_root, args.empty_relations),
            repository_root=repository_root,
        )
        print(
            json.dumps(
                {
                    "entityCandidateCount": review_entities.candidate_count,
                    "relationCandidateCount": empty_relations.candidate_count,
                    "liveApiCalled": False,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0
    if args.command == "prepare-entity-identity-source-v4":
        identity_source = build_entity_identity_source_v4(
            clean_tree_path=_resolve_path(repository_root, args.clean_tree),
            base_canonical_path=_resolve_path(repository_root, args.base_canonical),
            candidate_set_path=_resolve_path(repository_root, args.candidates),
            disposition_set_path=_resolve_path(repository_root, args.dispositions),
            semantic_review_path=_resolve_path(repository_root, args.semantic_review),
            disposition_review_manifest_path=_resolve_path(
                repository_root, args.disposition_review_manifest
            ),
            disposition_final_review_path=_resolve_path(
                repository_root, args.disposition_final_review
            ),
            graph_output_path=_resolve_path(repository_root, args.graph_output),
            manifest_output_path=_resolve_path(repository_root, args.manifest_output),
            repository_root=repository_root,
        )
        print(
            json.dumps(
                {
                    "baseEntityCount": identity_source.base_entity_count,
                    "retainedBaseEntityCount": (identity_source.retained_base_entity_count),
                    "retiredBaseEntityCount": (identity_source.retired_base_entity_count),
                    "approvedCandidateCount": (identity_source.approved_candidate_count),
                    "rejectedCandidateCount": (identity_source.rejected_candidate_count),
                    "exactIdMergeCount": identity_source.exact_id_merge_count,
                    "outputEntityCount": identity_source.output_entity_count,
                    "unresolvedDispositionCount": (identity_source.unresolved_disposition_count),
                    "liveApiCalled": False,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0
    if args.command in {
        "prepare-entity-disposition-review-v4",
        "review-entity-dispositions-v4",
        "finalize-entity-disposition-review-v4",
    }:
        disposition_config_path = _resolve_path(repository_root, args.config)
        disposition_config = load_entity_disposition_review_config(disposition_config_path)

        def resolve_disposition_path(path: Path) -> Path:
            return _resolve_path(repository_root, path)

        disposition_manifest_path = resolve_disposition_path(disposition_config.case_manifest_path)
        proposal_path = resolve_disposition_path(disposition_config.proposal_output_path)
        if args.command == "prepare-entity-disposition-review-v4":
            disposition_manifest = prepare_entity_disposition_review_manifest(
                clean_tree_path=resolve_disposition_path(disposition_config.clean_tree_path),
                candidate_set_path=resolve_disposition_path(disposition_config.candidate_set_path),
                disposition_set_path=resolve_disposition_path(
                    disposition_config.disposition_set_path
                ),
                semantic_review_path=resolve_disposition_path(
                    disposition_config.semantic_review_path
                ),
                entity_source_path=resolve_disposition_path(disposition_config.entity_source_path),
                output_path=disposition_manifest_path,
                repository_root=repository_root,
            )
            print(
                json.dumps(
                    {
                        "caseCount": disposition_manifest.case_count,
                        "liveApiCalled": False,
                    },
                    ensure_ascii=False,
                    indent=2,
                )
            )
            return 0
        if args.command == "review-entity-dispositions-v4":
            if not args.confirm_live_api:
                print(
                    "Live disposition review is disabled unless --confirm-live-api is supplied.",
                    file=sys.stderr,
                )
                return 2
            env_path = _resolve_path(repository_root, args.env_file)
            load_dotenv(dotenv_path=env_path, override=False)
            try:
                settings = DeepSeekChatSettings.from_mapping(
                    os.environ,
                    max_tokens=disposition_config.max_output_tokens,
                    timeout_seconds=disposition_config.timeout_seconds,
                )
            except ProviderSettingsError as exc:
                print(f"Invalid DeepSeek API configuration: {exc}", file=sys.stderr)
                return 2
            client = DeepSeekOpenAIChatClient(settings)
            try:
                try:
                    proposal = run_entity_disposition_review(
                        manifest_path=disposition_manifest_path,
                        output_path=proposal_path,
                        assistant=EntityDispositionReviewAssistant(client),
                        repository_root=repository_root,
                        batch_size=disposition_config.batch_size,
                    )
                except (
                    EntityDispositionReviewResponseError,
                    ProviderRequestError,
                    ProviderResponseError,
                ) as exc:
                    print(f"Disposition review failed safely: {exc}", file=sys.stderr)
                    return 3
            finally:
                client.close()
            print(
                json.dumps(
                    {
                        "decisionCount": proposal.decision_count,
                        "model": proposal.model_name,
                    },
                    ensure_ascii=False,
                    indent=2,
                )
            )
            return 0
        if not args.confirm_review:
            print(
                "Final disposition review requires --confirm-review after inspection.",
                file=sys.stderr,
            )
            return 2
        final = finalize_entity_disposition_review(
            manifest_path=disposition_manifest_path,
            proposal_path=proposal_path,
            override_path=(
                resolve_disposition_path(disposition_config.review_overrides_path)
                if disposition_config.review_overrides_path
                else None
            ),
            output_path=resolve_disposition_path(disposition_config.final_review_path),
            reviewer=disposition_config.reviewer,
            repository_root=repository_root,
        )
        print(
            json.dumps(
                {
                    "decisionCount": final.decision_count,
                    "reviewer": final.reviewer,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0
    if args.command in {
        "prepare-entity-resolution",
        "review-entity-identities",
    }:
        resolution_config = load_entity_resolution_config(config_path)

        def identity_path(path: Path) -> Path:
            return (repository_root / path).resolve()

        clean_tree_path = identity_path(resolution_config.clean_tree_path)
        source_graph_path = identity_path(resolution_config.source_graph_path)
        manifest_path = identity_path(resolution_config.case_manifest_path)
        proposal_path = identity_path(resolution_config.proposal_report_path)
        if args.command == "prepare-entity-resolution":
            identity_manifest = build_entity_identity_manifest(
                clean_tree_path=clean_tree_path,
                graph_path=source_graph_path,
                output_path=manifest_path,
                repository_root=repository_root,
                near_duplicate_threshold=(resolution_config.near_duplicate_threshold),
            )
            identity_batches = prepare_entity_resolution_batches(
                identity_manifest,
                batch_size=resolution_config.batch_size,
                max_context_characters=(resolution_config.max_context_characters),
            )
            print(
                json.dumps(
                    {
                        "caseCount": identity_manifest.case_count,
                        "phraseCollisions": identity_manifest.phrase_collision_count,
                        "exactCanonicalDuplicates": (
                            identity_manifest.exact_canonical_duplicate_count
                        ),
                        "nearDuplicates": identity_manifest.near_duplicate_count,
                        "batchCount": len(identity_batches),
                    },
                    ensure_ascii=False,
                    indent=2,
                )
            )
            return 0
        if not args.confirm_live_api:
            print(
                "Live entity resolution is disabled unless --confirm-live-api is supplied.",
                file=sys.stderr,
            )
            return 2
        identity_manifest = EntityIdentityManifest.model_validate_json(
            manifest_path.read_text(encoding="utf-8")
        )
        identity_batches = prepare_entity_resolution_batches(
            identity_manifest,
            batch_size=resolution_config.batch_size,
            max_context_characters=resolution_config.max_context_characters,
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
                max_tokens=resolution_config.max_output_tokens,
                timeout_seconds=resolution_config.timeout_seconds,
            )
        except ProviderSettingsError as exc:
            print(f"Invalid DeepSeek API configuration: {exc}", file=sys.stderr)
            return 2
        client = DeepSeekOpenAIChatClient(settings)
        try:
            identity_report = run_entity_resolution(
                manifest=identity_manifest,
                manifest_path=manifest_path,
                batches=identity_batches,
                output_path=proposal_path,
                reviewer=EntityResolutionAssistant(client),
                model_name=settings.model,
                repository_root=repository_root,
                limit=args.limit,
                retry_failures=args.retry_failures,
                max_concurrency=resolution_config.max_concurrency,
                seed_report_path=(
                    identity_path(resolution_config.seed_proposal_report_path)
                    if resolution_config.seed_proposal_report_path
                    else None
                ),
                prior_manifest_path=(
                    identity_path(resolution_config.prior_case_manifest_path)
                    if resolution_config.prior_case_manifest_path
                    else None
                ),
            )
        finally:
            client.close()
        print(
            json.dumps(
                {
                    "completed": identity_report.completed,
                    "successfulBatches": identity_report.successful_batch_count,
                    "failedBatches": identity_report.failed_batch_count,
                    "targetBatches": len(identity_report.target_batch_ids),
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0 if identity_report.completed and not identity_report.failed_batch_count else 3
    if args.command == "prepare-entity-batch":
        entity_manifest = prepare_closed_entity_extraction_batch(
            config_path=config_path, repository_root=repository_root
        )
        print(
            json.dumps(
                {
                    "contextCount": entity_manifest.context_count,
                    "provisionTargetCount": entity_manifest.provision_target_count,
                    "conceptTargetCount": entity_manifest.concept_target_count,
                    "smokeContextIds": entity_manifest.recommended_smoke_context_ids,
                    "liveApiCalled": False,
                },
                ensure_ascii=False,
                indent=2,
            )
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
        entity_config = load_closed_entity_batch_config(config_path)
        try:
            settings = DeepSeekChatSettings.from_mapping(
                os.environ,
                max_tokens=entity_config.max_output_tokens,
                timeout_seconds=entity_config.timeout_seconds,
            )
        except ProviderSettingsError as exc:
            print(f"Invalid DeepSeek API configuration: {exc}", file=sys.stderr)
            return 2
        client = DeepSeekOpenAIChatClient(settings)
        try:
            run_entity_extraction = {
                "extract-entity-smoke": run_closed_entity_extraction_smoke,
                "extract-entities": run_closed_entity_extraction_full,
                "retry-entity-failures": retry_closed_entity_extraction_failures,
            }[args.command]
            base_extractor = ClosedEntityExtractor(client)
            extractor = (
                SplitClosedEntityExtractor(base_extractor, max_targets_per_request=1)
                if args.command == "retry-entity-failures"
                else base_extractor
            )
            entity_extraction_report = run_entity_extraction(
                config_path=config_path,
                repository_root=repository_root,
                extractor=extractor,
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
    return None


__all__ = ["dispatch_entity_command", "register_entity_commands"]
