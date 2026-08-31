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
from edu_law_rag.graph.publication.builder import (
    build_reviewed_graph,
    build_reviewed_graph_v2,
    build_reviewed_graph_v3,
    build_reviewed_graph_v4,
)
from edu_law_rag.graph.publication.isolate_repair import apply_isolate_audit_repairs
from edu_law_rag.graph.publication.ownership_repair import apply_reviewed_ownership_repairs
from edu_law_rag.graph.publication.selective_cleanup import publish_selective_isolate_cleanup
from edu_law_rag.graph.quality.audit import build_processed_artifact_quality_report
from edu_law_rag.graph.quality.visualization import build_graph_visualization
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
    FptChatSettings,
    FptOpenAIChatClient,
    ProviderRequestError,
    ProviderResponseError,
    ProviderSettingsError,
)
from edu_law_rag.retrieval.standard.index import build_local_index_from_config


def _resolve_path(repository_root: Path, path: Path) -> Path:
    return path.resolve() if path.is_absolute() else (repository_root / path).resolve()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="edu-law-rag")
    subcommands = parser.add_subparsers(dest="command", required=True)
    build_index = subcommands.add_parser("build-index", help="Rebuild the local Standard RAG index")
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
    prepare_entities_v4 = subcommands.add_parser(
        "prepare-entity-batch-v4",
        help="Prepare closed-coverage entity contexts without calling an LLM",
    )
    prepare_entities_v4.add_argument(
        "--config",
        type=Path,
        default=Path("configs/graph/entity-extraction-v4.yaml"),
    )
    prepare_entities_v4.add_argument("--repository-root", type=Path, default=Path.cwd())
    for command, help_text in (
        (
            "extract-entity-smoke-v4",
            "Run the six closed-coverage smoke contexts with DeepSeek-V4-Flash",
        ),
        (
            "extract-entities-v4",
            "Run or resume closed-coverage extraction over every v4 context",
        ),
        (
            "retry-entity-failures-v4",
            "Retry failed contexts in the current v4 full report",
        ),
    ):
        entity_v4_command = subcommands.add_parser(command, help=help_text)
        entity_v4_command.add_argument(
            "--config",
            type=Path,
            default=Path("configs/graph/entity-extraction-v4.yaml"),
        )
        entity_v4_command.add_argument("--repository-root", type=Path, default=Path.cwd())
        entity_v4_command.add_argument("--env-file", type=Path, default=Path(".env"))
        entity_v4_command.add_argument("--limit", type=int)
        entity_v4_command.add_argument(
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
    consolidate_entities.add_argument("--repository-root", type=Path, default=Path.cwd())
    consolidate_entities_v4 = subcommands.add_parser(
        "consolidate-entities-v4",
        help="Consolidate v4 candidates and closed-coverage dispositions offline",
    )
    consolidate_entities_v4.add_argument(
        "--report",
        type=Path,
        default=Path("data/graph_extraction/entity-full-v4.json"),
    )
    consolidate_entities_v4.add_argument(
        "--candidate-output",
        type=Path,
        default=Path("data/graph_extraction/entity-candidates-v4.json"),
    )
    consolidate_entities_v4.add_argument(
        "--disposition-output",
        type=Path,
        default=Path("data/graph_extraction/entity-dispositions-v4.json"),
    )
    consolidate_entities_v4.add_argument("--repository-root", type=Path, default=Path.cwd())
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
        default=Path("data/processed/clean-tree.json"),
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
                help="Required opt-in acknowledging that legal text is sent to FPT",
            )
        if command == "finalize-entity-disposition-review-v4":
            disposition_command.add_argument("--confirm-review", action="store_true")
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
            default=Path("configs/graph/relation-extraction-v1.yaml"),
        )
        relation_command.add_argument("--repository-root", type=Path, default=Path.cwd())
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
    prepare_precision = subcommands.add_parser(
        "prepare-regulates-precision-sample",
        help="Create the deterministic stratified REGULATES precision sample",
    )
    prepare_precision.add_argument(
        "--config",
        type=Path,
        default=Path("configs/graph/graph-review-v2.yaml"),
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
        default=Path("configs/graph/graph-review-v2.yaml"),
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
        default=Path("configs/graph/graph-review-v1.yaml"),
    )
    build_graph.add_argument("--repository-root", type=Path, default=Path.cwd())
    visualize_graph = subcommands.add_parser(
        "visualize-graph",
        help="Analyze and render the complete reviewed entity graph offline",
    )
    visualize_graph.add_argument(
        "--graph",
        type=Path,
        default=Path("data/processed/clean-graph.json"),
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
        "--output",
        type=Path,
        default=Path("data/reports/processed-artifact-quality-v1.json"),
    )
    audit_graph.add_argument(
        "--graph",
        type=Path,
        default=Path("data/processed/clean-graph.json"),
    )
    audit_graph.add_argument(
        "--mapping",
        type=Path,
        default=Path("data/processed/entity-tree-mapping.json"),
    )
    audit_graph.add_argument(
        "--manifest",
        type=Path,
        default=Path("data/processed/clean-graph.manifest.json"),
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
        default=Path("data/processed/clean-graph-v4-repaired.json"),
    )
    ownership_repair.add_argument(
        "--mapping",
        type=Path,
        default=Path("data/processed/entity-tree-mapping-v4-repaired.json"),
    )
    ownership_repair.add_argument(
        "--source-manifest",
        type=Path,
        default=Path("data/processed/isolate-repair-v4.manifest.json"),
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
        default=Path("data/processed/clean-graph-v4-final.json"),
    )
    ownership_repair.add_argument(
        "--mapping-output",
        type=Path,
        default=Path("data/processed/entity-tree-mapping-v4-final.json"),
    )
    ownership_repair.add_argument(
        "--manifest-output",
        type=Path,
        default=Path("data/processed/clean-graph-v4-final.manifest.json"),
    )
    ownership_repair.add_argument("--confirm-publication", action="store_true")
    ownership_repair.add_argument("--repository-root", type=Path, default=Path.cwd())
    selective_cleanup = subcommands.add_parser(
        "publish-selective-isolate-cleanup",
        help="Publish the reviewed selective disposition of the final Graph v4 isolates",
    )
    for option, default in (
        ("--graph", "data/processed/clean-graph-v4-final.json"),
        ("--mapping", "data/processed/entity-tree-mapping-v4-final.json"),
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
        ("--graph-output", "data/processed/clean-graph-v4-1.json"),
        ("--mapping-output", "data/processed/entity-tree-mapping-v4-1.json"),
        ("--redirects-output", "data/graph_extraction/entity-redirects-v4-1.json"),
        (
            "--manifest-output",
            "data/processed/selective-isolate-cleanup-v4-1.manifest.json",
        ),
    ):
        selective_cleanup.add_argument(option, type=Path, default=Path(default))
    selective_cleanup.add_argument("--confirm-publication", action="store_true")
    selective_cleanup.add_argument("--repository-root", type=Path, default=Path.cwd())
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
        help="Required opt-in acknowledging that entity evidence is sent to FPT",
    )
    finalize_identity = subcommands.add_parser(
        "finalize-entity-resolution",
        help="Finalize grounded entity identity proposals without an API call",
    )
    finalize_identity.add_argument(
        "--source-graph",
        type=Path,
        default=Path("data/processed/clean-graph.json"),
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
        default=Path("data/processed/clean-graph.json"),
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
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    repository_root = Path(args.repository_root).resolve()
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
                settings = FptChatSettings.from_mapping(
                    os.environ,
                    max_tokens=config.max_output_tokens,
                    timeout_seconds=config.timeout_seconds,
                )
            except ProviderSettingsError as exc:
                print(f"Invalid FPT LLM configuration: {exc}", file=sys.stderr)
                return 2
            if settings.model != config.model:
                print("Configured isolate review model differs from .env model.", file=sys.stderr)
                return 2
            client = FptOpenAIChatClient(settings)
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
    if args.command == "audit-graph-quality":
        output_path = (
            args.output.resolve()
            if args.output.is_absolute()
            else (repository_root / args.output).resolve()
        )
        quality_report = build_processed_artifact_quality_report(
            clean_tree_path=(repository_root / "data/processed/clean-tree.json").resolve(),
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
    if args.command == "consolidate-entities-v4":
        report_path = _resolve_path(repository_root, args.report)
        candidate_path = _resolve_path(repository_root, args.candidate_output)
        disposition_path = _resolve_path(repository_root, args.disposition_output)
        candidates_v4, dispositions_v4 = build_closed_entity_candidate_set(
            extraction_report_path=report_path,
            candidate_output_path=candidate_path,
            disposition_output_path=disposition_path,
            repository_root=repository_root,
        )
        print(
            json.dumps(
                {
                    "rawCandidateCount": candidates_v4.raw_candidate_count,
                    "candidateCount": candidates_v4.candidate_count,
                    "targetCount": dispositions_v4.target_count,
                    "decisionCounts": dispositions_v4.decision_counts,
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
                settings = FptChatSettings.from_mapping(
                    os.environ,
                    max_tokens=disposition_config.max_output_tokens,
                    timeout_seconds=disposition_config.timeout_seconds,
                )
            except ProviderSettingsError as exc:
                print(f"Invalid FPT LLM configuration: {exc}", file=sys.stderr)
                return 2
            client = FptOpenAIChatClient(settings)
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
    config_path = (
        args.config.resolve()
        if args.config.is_absolute()
        else (repository_root / args.config).resolve()
    )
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
            settings = FptChatSettings.from_mapping(
                os.environ,
                max_tokens=resolution_config.max_output_tokens,
                timeout_seconds=resolution_config.timeout_seconds,
            )
        except ProviderSettingsError as exc:
            print(f"Invalid FPT LLM configuration: {exc}", file=sys.stderr)
            return 2
        client = FptOpenAIChatClient(settings)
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
        if graph_review_config.schema_version == "4.0":
            if (
                graph_review_config.source_graph_path is None
                or graph_review_config.identity_source_manifest_path is None
                or canonical_entity_set_path is None
                or graph_review_config.entity_redirects_path is None
                or graph_review_config.precision_report_path is None
            ):
                raise ValueError("graph review v4 build sources are incomplete")
            graph_result = build_reviewed_graph_v4(
                **build_arguments,
                identity_source_graph_path=review_path(graph_review_config.source_graph_path),
                identity_source_manifest_path=review_path(
                    graph_review_config.identity_source_manifest_path
                ),
                canonical_entity_set_path=canonical_entity_set_path,
                entity_redirects_path=review_path(graph_review_config.entity_redirects_path),
                precision_review_path=review_path(graph_review_config.precision_report_path),
            )
        elif graph_review_config.schema_version == "3.0":
            if (
                graph_review_config.source_graph_path is None
                or graph_review_config.source_mapping_path is None
                or graph_review_config.source_unresolved_path is None
                or graph_review_config.repair_extraction_report_path is None
                or graph_review_config.repair_disposition_output_path is None
                or canonical_entity_set_path is None
            ):
                raise ValueError("graph review v3 build sources are incomplete")
            graph_result = build_reviewed_graph_v3(
                **build_arguments,
                source_graph_path=review_path(graph_review_config.source_graph_path),
                source_mapping_path=review_path(graph_review_config.source_mapping_path),
                source_unresolved_path=review_path(graph_review_config.source_unresolved_path),
                canonical_entity_set_path=canonical_entity_set_path,
                repair_extraction_report_path=review_path(
                    graph_review_config.repair_extraction_report_path
                ),
                repair_disposition_output_path=review_path(
                    graph_review_config.repair_disposition_output_path
                ),
            )
        elif graph_review_config.schema_version == "2.0":
            if (
                graph_review_config.source_graph_path is None
                or canonical_entity_set_path is None
                or graph_review_config.entity_redirects_path is None
                or graph_review_config.precision_report_path is None
            ):
                raise ValueError("graph review v2 build sources are incomplete")
            graph_result = build_reviewed_graph_v2(
                **build_arguments,
                source_graph_path=review_path(graph_review_config.source_graph_path),
                canonical_entity_set_path=canonical_entity_set_path,
                entity_redirects_path=review_path(graph_review_config.entity_redirects_path),
                precision_review_path=review_path(graph_review_config.precision_report_path),
            )
        else:
            if entity_candidates_path is None:
                raise ValueError("graph review v1 entity candidates are missing")
            graph_result = build_reviewed_graph(
                **build_arguments,
                entity_candidates_path=entity_candidates_path,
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
        print(f"Built {manifest.point_count} points in collection {manifest.collection_name}.")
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
    if args.command == "prepare-entity-batch-v4":
        entity_manifest_v4 = prepare_closed_entity_extraction_batch(
            config_path=config_path, repository_root=repository_root
        )
        print(
            json.dumps(
                {
                    "contextCount": entity_manifest_v4.context_count,
                    "provisionTargetCount": (entity_manifest_v4.provision_target_count),
                    "conceptTargetCount": entity_manifest_v4.concept_target_count,
                    "smokeContextIds": (entity_manifest_v4.recommended_smoke_context_ids),
                    "liveApiCalled": False,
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
        "extract-entity-smoke-v4",
        "extract-entities-v4",
        "retry-entity-failures-v4",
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
        entity_config_v4 = load_closed_entity_batch_config(config_path)
        try:
            settings = FptChatSettings.from_mapping(
                os.environ,
                max_tokens=entity_config_v4.max_output_tokens,
                timeout_seconds=entity_config_v4.timeout_seconds,
            )
        except ProviderSettingsError as exc:
            print(f"Invalid FPT LLM configuration: {exc}", file=sys.stderr)
            return 2
        client = FptOpenAIChatClient(settings)
        try:
            run_entity_v4 = {
                "extract-entity-smoke-v4": run_closed_entity_extraction_smoke,
                "extract-entities-v4": run_closed_entity_extraction_full,
                "retry-entity-failures-v4": (retry_closed_entity_extraction_failures),
            }[args.command]
            base_entity_extractor = ClosedEntityExtractor(client)
            entity_extractor_v4 = (
                SplitClosedEntityExtractor(base_entity_extractor, max_targets_per_request=1)
                if args.command == "retry-entity-failures-v4"
                else base_entity_extractor
            )
            report_v4 = run_entity_v4(
                config_path=config_path,
                repository_root=repository_root,
                extractor=entity_extractor_v4,
                limit=args.limit,
            )
        finally:
            client.close()
        print(
            json.dumps(
                {
                    "status": report_v4.run_status.value,
                    "successfulContexts": report_v4.successful_context_count,
                    "failedContexts": report_v4.failed_context_count,
                    "targetContexts": len(report_v4.target_context_ids),
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0 if report_v4.failed_context_count == 0 else 3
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
    raise AssertionError("unreachable command")


if __name__ == "__main__":
    raise SystemExit(main())
