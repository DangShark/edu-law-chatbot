"""BOOKRAG_V5_EXPERIMENT: hash-bound isolate gate for a reviewed v5 graph."""

from __future__ import annotations

import hashlib
from pathlib import Path

from edu_law_rag.graph.entities.gradient_journal import json_bytes, write_immutable
from edu_law_rag.graph.publication.gradient_candidate import (
    GradientReviewedCandidateManifest,
)
from edu_law_rag.graph.publication.gradient_ownership import (
    GradientOwnershipClosureManifest,
)
from edu_law_rag.graph.publication.isolate_repair import (
    IsolateRepairPublicationManifest,
    apply_isolate_audit_repairs,
)
from edu_law_rag.graph.review.isolate_audit import (
    IsolateAuditAssistant,
    IsolateAuditFinalSet,
    IsolateAuditManifest,
    IsolateAuditProposalSet,
    finalize_isolate_audit,
    prepare_isolate_audit_manifest,
    run_isolate_audit_review,
)
from edu_law_rag.providers.chat import JsonChatProvider


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _resolve_sources(
    *, repository_root: Path, ownership_closure_manifest_path: Path
) -> tuple[Path, Path, Path, Path]:
    root = repository_root.resolve()
    closure_path = ownership_closure_manifest_path.resolve()
    runs_root = (root / "data/graph_extraction/bookrag-v5/er-runs").resolve()
    ownership_run = closure_path.parent
    review_directory = ownership_run.parent.parent
    candidate_run = review_directory.parent
    if (
        closure_path.name != "ownership-closure.manifest.json"
        or ownership_run.parent.name != "ownership"
        or review_directory.name != "review"
        or candidate_run.parent != runs_root
    ):
        raise ValueError("isolate gate requires a direct v5 ownership-closure artifact")

    candidate_manifest_path = candidate_run / "candidate-manifest.json"
    reviewed_manifest_path = review_directory / "reviewed-candidate.manifest.json"
    graph_path = ownership_run / "ownership-closed-graph-v5.json"
    mapping_path = ownership_run / "ownership-closed-mapping-v5.json"
    required = (
        candidate_manifest_path,
        reviewed_manifest_path,
        closure_path,
        graph_path,
        mapping_path,
    )
    if any(not path.is_file() for path in required):
        raise ValueError("isolate gate is missing a reviewed ownership source artifact")

    closure = GradientOwnershipClosureManifest.model_validate_json(
        closure_path.read_bytes()
    )
    reviewed = GradientReviewedCandidateManifest.model_validate_json(
        reviewed_manifest_path.read_bytes()
    )
    if (
        closure.reviewed_candidate_manifest_sha256 != _sha256(reviewed_manifest_path)
        or reviewed.candidate_manifest_sha256 != _sha256(candidate_manifest_path)
        or closure.source_graph_sha256 != reviewed.graph_sha256
        or closure.source_mapping_sha256 != reviewed.mapping_sha256
        or closure.graph_sha256 != _sha256(graph_path)
        or closure.mapping_sha256 != _sha256(mapping_path)
        or closure.ownership_count != closure.provision_count
    ):
        raise ValueError("isolate gate ownership provenance is inconsistent")
    return closure_path, graph_path, mapping_path, ownership_run / "isolate"


def prepare_gradient_isolate_audit(
    *, repository_root: Path, ownership_closure_manifest_path: Path
) -> IsolateAuditManifest:
    """Build one immutable isolate case manifest from the ownership-closed graph."""

    _, graph_path, mapping_path, output_directory = _resolve_sources(
        repository_root=repository_root,
        ownership_closure_manifest_path=ownership_closure_manifest_path,
    )
    temporary_path = output_directory / "audit-manifest.json.tmp-build"
    try:
        manifest = prepare_isolate_audit_manifest(
            clean_tree_path=repository_root.resolve()
            / "data/processed/clean-tree-v1-1.json",
            graph_path=graph_path,
            mapping_path=mapping_path,
            output_path=temporary_path,
            repository_root=repository_root,
        )
    finally:
        temporary_path.unlink(missing_ok=True)
    content = json_bytes(manifest.model_dump(mode="json", by_alias=True))
    write_immutable(output_directory / "audit-manifest.json", content)
    return manifest


def run_gradient_isolate_review(
    *,
    repository_root: Path,
    ownership_closure_manifest_path: Path,
    provider: JsonChatProvider,
    batch_size: int = 12,
    limit: int | None = None,
    workers: int = 1,
) -> IsolateAuditProposalSet:
    """Run a resumable LLM topology proposal over every v5 isolate case."""

    prepare_gradient_isolate_audit(
        repository_root=repository_root,
        ownership_closure_manifest_path=ownership_closure_manifest_path,
    )
    _, _, _, output_directory = _resolve_sources(
        repository_root=repository_root,
        ownership_closure_manifest_path=ownership_closure_manifest_path,
    )
    return run_isolate_audit_review(
        manifest_path=output_directory / "audit-manifest.json",
        output_path=output_directory / "proposal.json",
        assistant=IsolateAuditAssistant(provider),
        repository_root=repository_root,
        batch_size=batch_size,
        limit=limit,
        max_concurrency=workers,
    )


def finalize_gradient_isolate_review(
    *,
    repository_root: Path,
    ownership_closure_manifest_path: Path,
    reviewer: str,
    confirmed: bool,
    override_set_path: Path | None = None,
) -> tuple[IsolateAuditFinalSet, IsolateRepairPublicationManifest]:
    """Confirm isolate dispositions and apply only explicitly reviewed repairs."""

    _, graph_path, mapping_path, output_directory = _resolve_sources(
        repository_root=repository_root,
        ownership_closure_manifest_path=ownership_closure_manifest_path,
    )
    audit_path = output_directory / "audit-manifest.json"
    proposal_path = output_directory / "proposal.json"
    if not audit_path.is_file() or not proposal_path.is_file():
        raise ValueError("isolate final review is missing its manifest or complete proposal")

    pending_final = output_directory / "final-review.pending.json"
    pending_graph = output_directory / "isolate-closed-graph-v5.pending.json"
    pending_mapping = output_directory / "isolate-closed-mapping-v5.pending.json"
    pending_manifest = output_directory / "isolate-repair-v5.pending.manifest.json"
    pending_paths = (pending_final, pending_graph, pending_mapping, pending_manifest)
    if any(path.exists() for path in pending_paths):
        raise ValueError("isolate gate has stale pending outputs")
    try:
        final = finalize_isolate_audit(
            manifest_path=audit_path,
            proposal_path=proposal_path,
            override_set_path=override_set_path,
            output_path=pending_final,
            reviewer=reviewer,
            confirmed=confirmed,
            repository_root=repository_root,
        )
        publication = apply_isolate_audit_repairs(
            graph_path=graph_path,
            mapping_path=mapping_path,
            audit_manifest_path=audit_path,
            final_audit_path=pending_final,
            graph_output_path=pending_graph,
            mapping_output_path=pending_mapping,
            publication_manifest_path=pending_manifest,
            repository_root=repository_root,
        )
        for source, name in (
            (pending_final, "final-review.json"),
            (pending_graph, "isolate-closed-graph-v5.json"),
            (pending_mapping, "isolate-closed-mapping-v5.json"),
            (pending_manifest, "isolate-repair-v5.manifest.json"),
        ):
            write_immutable(output_directory / name, source.read_bytes())
    finally:
        for path in pending_paths:
            path.unlink(missing_ok=True)
    return final, publication


__all__ = [
    "finalize_gradient_isolate_review",
    "prepare_gradient_isolate_audit",
    "run_gradient_isolate_review",
]
