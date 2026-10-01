"""BOOKRAG_V5_EXPERIMENT: explicit runtime entrypoints; no pipeline logic here."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

from dotenv import load_dotenv

from edu_law_rag.graph.entities.gradient_er_run import run_gradient_er
from edu_law_rag.graph.entities.gradient_models import smoke_local_models
from edu_law_rag.graph.entities.gradient_review_adapter import prepare_gradient_review_sources
from edu_law_rag.graph.entities.gradient_run import run_raw_extraction
from edu_law_rag.graph.publication.gradient_candidate import (
    materialize_gradient_reviewed_candidate,
)
from edu_law_rag.graph.publication.gradient_isolate import (
    finalize_gradient_isolate_review,
    prepare_gradient_isolate_audit,
    run_gradient_isolate_review,
)
from edu_law_rag.graph.publication.gradient_isolate_review import (
    finalize_isolate_relation_review,
    prepare_isolate_relation_review_sources,
)
from edu_law_rag.graph.publication.gradient_ownership import (
    apply_gradient_ownership_repairs,
    prepare_gradient_ownership_review_sources,
    run_gradient_ownership_extraction,
)
from edu_law_rag.graph.publication.gradient_publish import publish_gradient_v5
from edu_law_rag.graph.review.candidate_review import (
    GRAPH_REVIEW_PROMPT_VERSION_V2,
    GRAPH_REVIEW_PROMPT_VERSION_V5,
    GraphReviewAssistant,
    finalize_graph_review,
    prepare_graph_review_batches,
    run_graph_review,
)
from edu_law_rag.graph.review.precision import (
    finalize_regulates_precision_review,
    prepare_regulates_precision_sample,
)
from edu_law_rag.providers.chat import (
    DeepSeekChatSettings,
    DeepSeekOpenAIChatClient,
    ProviderSettingsError,
)


def _provider_limits(command: str) -> tuple[int, int]:
    if command == "gradient-v5-isolate-review":
        return 32_768, 600
    return 8192, 180


def register_gradient_commands(
    subcommands: argparse._SubParsersAction[argparse.ArgumentParser],
) -> None:
    for name in (
        "gradient-v5-preflight",
        "gradient-v5-extract",
        "gradient-v5-model-smoke",
        "gradient-v5-er",
        "gradient-v5-review",
        "gradient-v5-ownership-extract",
    ):
        parser = subcommands.add_parser(name)
        parser.add_argument("--repository-root", type=Path, default=Path.cwd())
        parser.add_argument("--allow-live", action="store_true")
        parser.add_argument("--limit", type=int, default=None)
        parser.add_argument("--workers", type=int, default=4)
        parser.add_argument("--allow-model-download", action="store_true")
        parser.add_argument("--retry-failed", action="store_true")
        parser.add_argument("--retry-failures", action="store_true")
        parser.add_argument("--candidate-manifest", type=Path, default=None)
        parser.add_argument("--resume-parent", type=Path, default=None)
    finalize = subcommands.add_parser("gradient-v5-finalize-review")
    finalize.add_argument("--repository-root", type=Path, default=Path.cwd())
    finalize.add_argument("--candidate-manifest", type=Path, required=True)
    finalize.add_argument("--reviewer", default="codex-human-review-proxy")
    finalize.add_argument("--review-overrides", type=Path, default=None)
    finalize.add_argument("--confirm-review", action="store_true")
    materialize = subcommands.add_parser("gradient-v5-materialize-reviewed")
    materialize.add_argument("--repository-root", type=Path, default=Path.cwd())
    materialize.add_argument("--candidate-manifest", type=Path, required=True)
    ownership_review = subcommands.add_parser("gradient-v5-ownership-review")
    ownership_review.add_argument("--repository-root", type=Path, default=Path.cwd())
    ownership_review.add_argument("--allow-live", action="store_true")
    ownership_review.add_argument("--candidate-manifest", type=Path, required=True)
    ownership_review.add_argument("--ownership-run-manifest", type=Path, required=True)
    ownership_review.add_argument("--workers", type=int, default=4)
    ownership_review.add_argument("--limit", type=int, default=None)
    ownership_review.add_argument("--retry-failures", action="store_true")
    finalize_ownership = subcommands.add_parser("gradient-v5-finalize-ownership-review")
    finalize_ownership.add_argument("--repository-root", type=Path, default=Path.cwd())
    finalize_ownership.add_argument("--candidate-manifest", type=Path, required=True)
    finalize_ownership.add_argument("--ownership-run-manifest", type=Path, required=True)
    finalize_ownership.add_argument("--reviewer", default="codex-human-review-proxy")
    finalize_ownership.add_argument("--review-overrides", type=Path, default=None)
    finalize_ownership.add_argument("--confirm-review", action="store_true")
    materialize_ownership = subcommands.add_parser("gradient-v5-materialize-ownership")
    materialize_ownership.add_argument("--repository-root", type=Path, default=Path.cwd())
    materialize_ownership.add_argument("--candidate-manifest", type=Path, required=True)
    materialize_ownership.add_argument(
        "--ownership-run-manifest", type=Path, required=True
    )
    prepare_precision = subcommands.add_parser("gradient-v5-prepare-precision")
    prepare_precision.add_argument("--repository-root", type=Path, default=Path.cwd())
    prepare_precision.add_argument("--candidate-manifest", type=Path, required=True)
    prepare_precision.add_argument("--sample-size", type=int, default=60)
    finalize_precision = subcommands.add_parser("gradient-v5-finalize-precision")
    finalize_precision.add_argument("--repository-root", type=Path, default=Path.cwd())
    finalize_precision.add_argument("--candidate-manifest", type=Path, required=True)
    finalize_precision.add_argument("--judgments", type=Path, required=True)
    finalize_precision.add_argument("--confirm-review", action="store_true")
    isolate_review = subcommands.add_parser("gradient-v5-isolate-review")
    isolate_review.add_argument("--repository-root", type=Path, default=Path.cwd())
    isolate_review.add_argument("--allow-live", action="store_true")
    isolate_review.add_argument("--ownership-closure-manifest", type=Path, required=True)
    isolate_review.add_argument("--batch-size", type=int, default=12)
    isolate_review.add_argument("--workers", type=int, default=4)
    isolate_review.add_argument("--limit", type=int, default=None)
    isolate_relation_review = subcommands.add_parser("gradient-v5-isolate-relation-review")
    isolate_relation_review.add_argument("--repository-root", type=Path, default=Path.cwd())
    isolate_relation_review.add_argument("--allow-live", action="store_true")
    isolate_relation_review.add_argument(
        "--ownership-closure-manifest", type=Path, required=True
    )
    isolate_relation_review.add_argument("--workers", type=int, default=4)
    isolate_relation_review.add_argument("--limit", type=int, default=None)
    isolate_relation_review.add_argument("--retry-failures", action="store_true")
    finalize_isolate_relation = subcommands.add_parser(
        "gradient-v5-finalize-isolate-relation-review"
    )
    finalize_isolate_relation.add_argument(
        "--repository-root", type=Path, default=Path.cwd()
    )
    finalize_isolate_relation.add_argument(
        "--ownership-closure-manifest", type=Path, required=True
    )
    finalize_isolate_relation.add_argument(
        "--reviewer", default="codex-human-review-proxy"
    )
    finalize_isolate_relation.add_argument(
        "--review-overrides", type=Path, default=None
    )
    finalize_isolate_relation.add_argument("--confirm-review", action="store_true")
    finalize_isolate = subcommands.add_parser("gradient-v5-finalize-isolate-review")
    finalize_isolate.add_argument("--repository-root", type=Path, default=Path.cwd())
    finalize_isolate.add_argument("--ownership-closure-manifest", type=Path, required=True)
    finalize_isolate.add_argument("--reviewer", default="codex-human-review-proxy")
    finalize_isolate.add_argument("--review-overrides", type=Path, default=None)
    finalize_isolate.add_argument("--confirm-review", action="store_true")
    publish = subcommands.add_parser("gradient-v5-publish")
    publish.add_argument("--repository-root", type=Path, default=Path.cwd())
    publish.add_argument("--ownership-closure-manifest", type=Path, required=True)
    publish.add_argument("--precision-review", type=Path, required=True)
    publish.add_argument("--confirm-publication", action="store_true")


def dispatch_gradient_command(
    args: argparse.Namespace,
    repository_root: Path,
    config_path: Path,
) -> int | None:
    if args.command == "gradient-v5-publish":
        if not args.confirm_publication:
            print("Explicit --confirm-publication is required for clean Graph v5 output.")
            return 2
        closure_path = args.ownership_closure_manifest
        precision_path = args.precision_review
        if not closure_path.is_absolute():
            closure_path = repository_root / closure_path
        if not precision_path.is_absolute():
            precision_path = repository_root / precision_path
        v5_publication = publish_gradient_v5(
            repository_root=repository_root,
            ownership_closure_manifest_path=closure_path,
            precision_review_path=precision_path,
            confirmed=True,
        )
        print(v5_publication.model_dump_json(indent=2, by_alias=True))
        return 0
    if args.command in {
        "gradient-v5-materialize-ownership",
        "gradient-v5-prepare-precision",
        "gradient-v5-finalize-precision",
    }:
        candidate_path = args.candidate_manifest
        if not candidate_path.is_absolute():
            candidate_path = repository_root / candidate_path
        review_directory = candidate_path.parent / "review"
        if args.command == "gradient-v5-materialize-ownership":
            ownership_path = args.ownership_run_manifest
            if not ownership_path.is_absolute():
                ownership_path = repository_root / ownership_path
            closure = apply_gradient_ownership_repairs(
                repository_root=repository_root,
                candidate_manifest_path=candidate_path,
                ownership_run_manifest_path=ownership_path,
            )
            print(closure.model_dump_json(indent=2, by_alias=True))
            return 0
        sample_path = review_directory / "regulates-precision-sample-v5.json"
        if args.command == "gradient-v5-prepare-precision":
            sample = prepare_regulates_precision_sample(
                clean_tree_path=repository_root
                / "data/processed/clean-tree-v1-1.json",
                relation_candidates_path=review_directory
                / "relation-candidates-v5-reviewed-entities.json",
                review_manifest_path=review_directory
                / "relation-review-v5-projection.json",
                output_path=sample_path,
                repository_root=repository_root,
                requested_sample_size=args.sample_size,
            )
            print(sample.model_dump_json(indent=2, by_alias=True))
            return 0
        if not args.confirm_review:
            print("Explicit --confirm-review is required for REGULATES precision review.")
            return 2
        judgments_path = args.judgments
        if not judgments_path.is_absolute():
            judgments_path = repository_root / judgments_path
        report_path = (
            repository_root
            / "data/reports/bookrag-v5"
            / candidate_path.parent.name
            / "regulates-precision-v5.json"
        )
        precision = finalize_regulates_precision_review(
            sample_path=sample_path,
            judgments_path=judgments_path,
            output_path=report_path,
            repository_root=repository_root,
            confirmed=True,
        )
        print(precision.model_dump_json(indent=2, by_alias=True))
        return 0
    if args.command == "gradient-v5-finalize-isolate-review":
        if not args.confirm_review:
            print("Explicit --confirm-review is required for final human-proxy review.")
            return 2
        closure_path = args.ownership_closure_manifest
        if not closure_path.is_absolute():
            closure_path = repository_root / closure_path
        isolate_overrides = args.review_overrides
        if isolate_overrides is not None and not isolate_overrides.is_absolute():
            isolate_overrides = repository_root / isolate_overrides
        final, publication = finalize_gradient_isolate_review(
            repository_root=repository_root,
            ownership_closure_manifest_path=closure_path,
            reviewer=args.reviewer,
            confirmed=True,
            override_set_path=isolate_overrides,
        )
        print(
            json.dumps(
                {
                    "finalReview": final.model_dump(mode="json", by_alias=True),
                    "isolatePublication": publication.model_dump(
                        mode="json", by_alias=True
                    ),
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0
    if args.command == "gradient-v5-finalize-isolate-relation-review":
        if not args.confirm_review:
            print("Explicit --confirm-review is required for final relation review.")
            return 2
        closure_path = args.ownership_closure_manifest
        if not closure_path.is_absolute():
            closure_path = repository_root / closure_path
        review_overrides = args.review_overrides
        if review_overrides is not None and not review_overrides.is_absolute():
            review_overrides = repository_root / review_overrides
        relation_final, overrides = finalize_isolate_relation_review(
            repository_root=repository_root,
            ownership_closure_manifest_path=closure_path,
            reviewer=args.reviewer,
            confirmed=True,
            relation_override_set_path=review_overrides,
        )
        print(
            json.dumps(
                {
                    "reviewedRelationCount": len(relation_final.decisions),
                    "isolateOverrideCount": len(overrides.overrides),
                },
                ensure_ascii=False,
            )
        )
        return 0
    if args.command in {
        "gradient-v5-finalize-review",
        "gradient-v5-materialize-reviewed",
        "gradient-v5-finalize-ownership-review",
    }:
        offline_manifest_path = args.candidate_manifest
        if not offline_manifest_path.is_absolute():
            offline_manifest_path = repository_root / offline_manifest_path
        if args.command in {
            "gradient-v5-finalize-review",
            "gradient-v5-finalize-ownership-review",
        }:
            if not args.confirm_review:
                print("Explicit --confirm-review is required for final human-proxy review.")
                return 2
            review_overrides = args.review_overrides
            if review_overrides is not None and not review_overrides.is_absolute():
                review_overrides = repository_root / review_overrides
            if args.command == "gradient-v5-finalize-review":
                review_directory = offline_manifest_path.parent / "review"
                review_manifest = finalize_graph_review(
                    proposal_report_path=review_directory / "proposal-report.json",
                    entity_candidates_path=review_directory / "entity-candidates.json",
                    relation_candidates_path=review_directory / "relation-candidates.json",
                    output_path=review_directory / "final-review.json",
                    reviewer=args.reviewer,
                    confirmed=True,
                    override_set_path=review_overrides,
                )
            else:
                offline_ownership_manifest = args.ownership_run_manifest
                if not offline_ownership_manifest.is_absolute():
                    offline_ownership_manifest = repository_root / offline_ownership_manifest
                ownership_sources = prepare_gradient_ownership_review_sources(
                    repository_root=repository_root,
                    candidate_manifest_path=offline_manifest_path,
                    ownership_run_manifest_path=offline_ownership_manifest,
                )
                review_manifest = finalize_graph_review(
                    proposal_report_path=offline_ownership_manifest.parent
                    / "proposal-report.json",
                    canonical_entity_set_path=ownership_sources.canonical_entities_path,
                    relation_candidates_path=ownership_sources.relation_candidates_path,
                    output_path=offline_ownership_manifest.parent / "final-review.json",
                    reviewer=args.reviewer,
                    confirmed=True,
                    override_set_path=review_overrides,
                )
            print(review_manifest.model_dump_json(indent=2, by_alias=True))
        else:
            reviewed_manifest = materialize_gradient_reviewed_candidate(
                repository_root=repository_root,
                candidate_manifest_path=offline_manifest_path,
            )
            print(reviewed_manifest.model_dump_json(indent=2, by_alias=True))
        return 0
    if args.command == "gradient-v5-model-smoke":
        result = smoke_local_models(repository_root, allow_download=args.allow_model_download)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    if args.command not in {
        "gradient-v5-preflight",
        "gradient-v5-extract",
        "gradient-v5-er",
        "gradient-v5-review",
        "gradient-v5-ownership-extract",
        "gradient-v5-ownership-review",
        "gradient-v5-isolate-review",
        "gradient-v5-isolate-relation-review",
    }:
        return None
    if args.command in {
        "gradient-v5-extract",
        "gradient-v5-er",
        "gradient-v5-review",
        "gradient-v5-ownership-extract",
        "gradient-v5-ownership-review",
        "gradient-v5-isolate-review",
        "gradient-v5-isolate-relation-review",
    } and not args.allow_live:
        print("Explicit --allow-live is required before DeepSeek API calls.")
        return 2
    candidate_manifest: Path | None = None
    ownership_run_manifest: Path | None = None
    ownership_closure_manifest: Path | None = None
    if args.command in {
        "gradient-v5-review",
        "gradient-v5-ownership-extract",
        "gradient-v5-ownership-review",
    }:
        if args.candidate_manifest is None:
            print("Explicit --candidate-manifest is required for this v5 stage.")
            return 2
        candidate_manifest = args.candidate_manifest
        if not candidate_manifest.is_absolute():
            candidate_manifest = repository_root / candidate_manifest
    if args.command == "gradient-v5-ownership-review":
        ownership_run_manifest = args.ownership_run_manifest
        if not ownership_run_manifest.is_absolute():
            ownership_run_manifest = repository_root / ownership_run_manifest
    if args.command in {
        "gradient-v5-isolate-review",
        "gradient-v5-isolate-relation-review",
    }:
        ownership_closure_manifest = args.ownership_closure_manifest
        if not ownership_closure_manifest.is_absolute():
            ownership_closure_manifest = repository_root / ownership_closure_manifest
    # Runtime-only credential loading. Never print settings, env, or exception chains.
    load_dotenv(dotenv_path=repository_root / ".env", override=False)
    try:
        max_tokens, timeout_seconds = _provider_limits(args.command)
        settings = DeepSeekChatSettings.from_mapping(
            os.environ,
            max_tokens=max_tokens,
            timeout_seconds=timeout_seconds,
        )
    except ProviderSettingsError as exc:
        print(str(exc))  # This exception contains fixed, sanitized configuration messages.
        return 2
    if args.command == "gradient-v5-preflight":
        print("DeepSeek settings validated; locked model=deepseek-flash; no API call.")
        return 0
    try:
        with DeepSeekOpenAIChatClient(settings) as provider:
            if args.command == "gradient-v5-er":
                resume_parent = args.resume_parent
                if resume_parent is not None and not resume_parent.is_absolute():
                    resume_parent = repository_root / resume_parent
                result = run_gradient_er(
                    repository_root,
                    provider,
                    synthesis_workers=args.workers,
                    progress=lambda s: print(s, flush=True),
                    retry_failed=args.retry_failed,
                    resume_parent_run=resume_parent,
                )
            elif args.command == "gradient-v5-isolate-relation-review":
                assert ownership_closure_manifest is not None
                prepare_isolate_relation_review_sources(
                    repository_root=repository_root,
                    ownership_closure_manifest_path=ownership_closure_manifest,
                )
                review_directory = (
                    ownership_closure_manifest.parent / "isolate/relation-review"
                )
                candidate_path = review_directory / "relation-candidates.json"
                canonical_path = (
                    ownership_closure_manifest.parents[2]
                    / "canonical-entities-v5-reviewed.json"
                )
                batches = prepare_graph_review_batches(
                    clean_tree_path=repository_root
                    / "data/processed/clean-tree-v1-1.json",
                    canonical_entity_set_path=canonical_path,
                    relation_candidates_path=candidate_path,
                    relation_batch_size=10,
                )
                report = run_graph_review(
                    batches=batches,
                    clean_tree_path=repository_root
                    / "data/processed/clean-tree-v1-1.json",
                    canonical_entity_set_path=canonical_path,
                    relation_candidates_path=candidate_path,
                    output_path=review_directory / "proposal-report.json",
                    assistant=GraphReviewAssistant(
                        provider, prompt_version=GRAPH_REVIEW_PROMPT_VERSION_V2
                    ),
                    model_name=provider.model,
                    prompt_version=GRAPH_REVIEW_PROMPT_VERSION_V2,
                    limit=args.limit,
                    retry_failures=args.retry_failures,
                    max_concurrency=args.workers,
                )
                result = report.model_dump(mode="json", by_alias=True)
            elif args.command == "gradient-v5-isolate-review":
                assert ownership_closure_manifest is not None
                isolate_manifest = prepare_gradient_isolate_audit(
                    repository_root=repository_root,
                    ownership_closure_manifest_path=ownership_closure_manifest,
                )
                proposal = run_gradient_isolate_review(
                    repository_root=repository_root,
                    ownership_closure_manifest_path=ownership_closure_manifest,
                    provider=provider,
                    batch_size=args.batch_size,
                    limit=args.limit,
                    workers=args.workers,
                )
                completed = proposal.decision_count == isolate_manifest.case_count
                result = {
                    "status": "COMPLETED" if completed else "PARTIAL",
                    "caseCount": isolate_manifest.case_count,
                    "decisionCount": proposal.decision_count,
                    "model": proposal.model_name,
                    "promptVersion": proposal.prompt_version,
                }
            elif args.command == "gradient-v5-review":
                assert candidate_manifest is not None
                review_sources = prepare_gradient_review_sources(
                    repository_root=repository_root,
                    candidate_manifest_path=candidate_manifest,
                )
                batches = prepare_graph_review_batches(
                    clean_tree_path=repository_root / "data/processed/clean-tree-v1-1.json",
                    entity_candidates_path=review_sources.entity_candidates_path,
                    relation_candidates_path=review_sources.relation_candidates_path,
                    batch_size=20,
                    relation_batch_size=10,
                )
                report = run_graph_review(
                    batches=batches,
                    clean_tree_path=repository_root / "data/processed/clean-tree-v1-1.json",
                    entity_candidates_path=review_sources.entity_candidates_path,
                    relation_candidates_path=review_sources.relation_candidates_path,
                    output_path=candidate_manifest.parent / "review/proposal-report.json",
                    assistant=GraphReviewAssistant(
                        provider, prompt_version=GRAPH_REVIEW_PROMPT_VERSION_V5
                    ),
                    model_name=provider.model,
                    prompt_version=GRAPH_REVIEW_PROMPT_VERSION_V5,
                    limit=args.limit,
                    retry_failures=args.retry_failures,
                    max_concurrency=args.workers,
                )
                result = report.model_dump(mode="json", by_alias=True)
            elif args.command == "gradient-v5-ownership-review":
                assert candidate_manifest is not None
                assert ownership_run_manifest is not None
                ownership_sources = prepare_gradient_ownership_review_sources(
                    repository_root=repository_root,
                    candidate_manifest_path=candidate_manifest,
                    ownership_run_manifest_path=ownership_run_manifest,
                )
                batches = prepare_graph_review_batches(
                    clean_tree_path=repository_root / "data/processed/clean-tree-v1-1.json",
                    canonical_entity_set_path=ownership_sources.canonical_entities_path,
                    relation_candidates_path=ownership_sources.relation_candidates_path,
                    relation_batch_size=10,
                )
                report = run_graph_review(
                    batches=batches,
                    clean_tree_path=repository_root / "data/processed/clean-tree-v1-1.json",
                    canonical_entity_set_path=ownership_sources.canonical_entities_path,
                    relation_candidates_path=ownership_sources.relation_candidates_path,
                    output_path=ownership_run_manifest.parent / "proposal-report.json",
                    assistant=GraphReviewAssistant(
                        provider, prompt_version=GRAPH_REVIEW_PROMPT_VERSION_V2
                    ),
                    model_name=provider.model,
                    prompt_version=GRAPH_REVIEW_PROMPT_VERSION_V2,
                    limit=args.limit,
                    retry_failures=args.retry_failures,
                    max_concurrency=args.workers,
                )
                result = report.model_dump(mode="json", by_alias=True)
            elif args.command == "gradient-v5-ownership-extract":
                assert candidate_manifest is not None
                ownership = run_gradient_ownership_extraction(
                    repository_root=repository_root,
                    candidate_manifest_path=candidate_manifest,
                    provider=provider,
                    workers=args.workers,
                    retry_failed=args.retry_failed,
                )
                result = ownership.model_dump(mode="json", by_alias=True)
            else:
                result = run_raw_extraction(
                    repository_root,
                    provider,
                    limit=args.limit,
                    workers=args.workers,
                    progress=lambda s: print(s, flush=True),
                    retry_failed=args.retry_failed,
                )
        print(json.dumps(result, ensure_ascii=False, indent=2))
        if args.command in {
            "gradient-v5-review",
            "gradient-v5-ownership-review",
            "gradient-v5-isolate-relation-review",
        }:
            return 0 if result["completed"] and not result["failedBatchCount"] else 1
        if args.command == "gradient-v5-isolate-review":
            return 0 if result["status"] == "COMPLETED" else 1
        return 1 if result["status"] == "FAILED" else 0
    except (ValueError, RuntimeError, OSError) as exc:
        print(f"V5 stopped: {type(exc).__name__}; inspect the experiment journal, not credentials.")
        return 1
