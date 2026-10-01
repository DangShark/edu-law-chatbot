"""BOOKRAG_V5_EXPERIMENT: reviewable relation candidates from isolate proposals."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Self

from pydantic import Field, model_validator

from edu_law_rag.graph.entities.canonicalization import CanonicalEntitySet
from edu_law_rag.graph.entities.gradient_journal import json_bytes, write_immutable
from edu_law_rag.graph.models import EntityGraph, GraphRelation, ReviewStatus, load_entity_graph
from edu_law_rag.graph.publication.builder import (
    CandidateKind,
    DecisionStatus,
    GraphReviewManifest,
)
from edu_law_rag.graph.publication.gradient_isolate import _resolve_sources
from edu_law_rag.graph.publication.isolate_repair import (
    _approved_evidence,
    _relation_endpoints,
    _relation_id,
)
from edu_law_rag.graph.relations.candidates import (
    ConsolidatedRelationCandidate,
    RelationCandidateSet,
)
from edu_law_rag.graph.review.candidate_review import (
    GRAPH_REVIEW_PROMPT_VERSION_V2,
    finalize_graph_review,
)
from edu_law_rag.graph.review.isolate_audit import (
    ISOLATE_AUDIT_PROMPT_VERSION,
    IsolateAuditDecision,
    IsolateAuditDisposition,
    IsolateAuditManifest,
    IsolateAuditOverrideSet,
    IsolateAuditProposalSet,
    _validate_audit_decision,
)
from edu_law_rag.retrieval.contracts import ContractModel


class IsolateRelationReviewSourceManifest(ContractModel):
    schema_version: str = "5.0"
    ownership_closure_manifest_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    isolate_audit_manifest_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    isolate_proposal_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    canonical_entities_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    relation_candidates_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    proposed_repair_count: int = Field(ge=0)
    reviewable_relation_count: int = Field(ge=0)
    skipped_case_ids: tuple[str, ...] = ()

    @model_validator(mode="after")
    def validate_coverage(self) -> Self:
        if self.proposed_repair_count != (
            self.reviewable_relation_count + len(self.skipped_case_ids)
        ):
            raise ValueError("isolate relation review candidate coverage is incomplete")
        if self.skipped_case_ids != tuple(sorted(set(self.skipped_case_ids))):
            raise ValueError("skipped isolate relation cases must be unique and sorted")
        return self


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build_isolate_relation_candidates(
    *,
    graph: EntityGraph,
    audit: IsolateAuditManifest,
    proposal: IsolateAuditProposalSet,
    canonical_entities_sha256: str,
    proposal_sha256: str,
) -> tuple[RelationCandidateSet, tuple[str, ...]]:
    if (
        graph.schema_version != audit.schema_version
        or proposal.schema_version != audit.schema_version
        or proposal.graph_sha256 != audit.graph_sha256
        or proposal.decision_count != audit.case_count
    ):
        raise ValueError("isolate relation candidates require a complete matching proposal")
    cases = {case.case_id: case for case in audit.cases}
    if {decision.case_id for decision in proposal.decisions} != set(cases):
        raise ValueError("isolate relation proposal has incomplete case coverage")
    entities = {entity.entity_id: entity for entity in graph.entities}
    existing = {
        (relation.relation_type, relation.source_entity_id, relation.target_entity_id)
        for relation in graph.relations
    }
    selected = set(existing)
    candidates: list[ConsolidatedRelationCandidate] = []
    skipped: list[str] = []
    proposed_count = 0
    for decision in proposal.decisions:
        if decision.disposition is not IsolateAuditDisposition.MISSED_RELATION:
            continue
        proposed_count += 1
        case = cases[decision.case_id]
        _validate_audit_decision(decision, case)
        endpoint_id = decision.candidate_endpoint_entity_id
        relation_type = decision.suggested_relation_type
        assert endpoint_id is not None and relation_type is not None
        isolate = entities[case.entity.entity_id]
        endpoint = entities[endpoint_id]
        try:
            source_id, target_id = _relation_endpoints(
                isolate=isolate,
                endpoint=endpoint,
                decision_role=decision.isolate_entity_role,
                relation_type=relation_type,
            )
        except ValueError:
            skipped.append(decision.case_id)
            continue
        identity = (relation_type, source_id, target_id)
        if identity in selected:
            skipped.append(decision.case_id)
            continue
        selected.add(identity)
        evidence = _approved_evidence(isolate, endpoint)
        relation = GraphRelation(
            relation_id=_relation_id(relation_type, source_id, target_id, evidence),
            relation_type=relation_type,
            source_entity_id=source_id,
            target_entity_id=target_id,
            evidence=evidence,
            confidence=decision.confidence,
            review_status=ReviewStatus.UNREVIEWED,
            model_name=proposal.model_name,
            prompt_version=ISOLATE_AUDIT_PROMPT_VERSION,
        )
        candidates.append(
            ConsolidatedRelationCandidate(
                relation=relation,
                source_context_ids=(decision.case_id,),
            )
        )
    candidates.sort(key=lambda item: item.relation.relation_id)
    candidate_set = RelationCandidateSet(
        schema_version="2.0",
        clean_tree_sha256=audit.clean_tree_sha256,
        canonical_entity_set_sha256=canonical_entities_sha256,
        extraction_report_sha256=proposal_sha256,
        model_name=proposal.model_name,
        prompt_version=ISOLATE_AUDIT_PROMPT_VERSION,
        source_context_count=audit.case_count,
        raw_candidate_count=proposed_count,
        candidate_count=len(candidates),
        candidates=tuple(candidates),
    )
    return candidate_set, tuple(sorted(skipped))


def prepare_isolate_relation_review_sources(
    *, repository_root: Path, ownership_closure_manifest_path: Path
) -> IsolateRelationReviewSourceManifest:
    closure_path, graph_path, _, isolate_directory = _resolve_sources(
        repository_root=repository_root,
        ownership_closure_manifest_path=ownership_closure_manifest_path,
    )
    audit_path = isolate_directory / "audit-manifest.json"
    proposal_path = isolate_directory / "proposal.json"
    canonical_path = closure_path.parents[2] / "canonical-entities-v5-reviewed.json"
    if any(not path.is_file() for path in (audit_path, proposal_path, canonical_path)):
        raise ValueError("isolate relation review is missing source artifacts")
    graph = load_entity_graph(graph_path)
    audit = IsolateAuditManifest.model_validate_json(audit_path.read_bytes())
    proposal = IsolateAuditProposalSet.model_validate_json(proposal_path.read_bytes())
    canonical = CanonicalEntitySet.model_validate_json(canonical_path.read_bytes())
    if (
        audit.graph_sha256 != _sha256(graph_path)
        or proposal.manifest_sha256 != _sha256(audit_path)
        or {entity.entity_id for entity in canonical.entities}
        != {entity.entity_id for entity in graph.entities}
    ):
        raise ValueError("isolate relation review source hashes or entities differ")
    candidates, skipped = build_isolate_relation_candidates(
        graph=graph,
        audit=audit,
        proposal=proposal,
        canonical_entities_sha256=_sha256(canonical_path),
        proposal_sha256=_sha256(proposal_path),
    )
    review_directory = isolate_directory / "relation-review"
    candidate_path = review_directory / "relation-candidates.json"
    candidate_bytes = json_bytes(candidates.model_dump(mode="json", by_alias=True))
    write_immutable(candidate_path, candidate_bytes)
    manifest = IsolateRelationReviewSourceManifest(
        ownership_closure_manifest_sha256=_sha256(closure_path),
        isolate_audit_manifest_sha256=_sha256(audit_path),
        isolate_proposal_sha256=_sha256(proposal_path),
        canonical_entities_sha256=_sha256(canonical_path),
        relation_candidates_sha256=hashlib.sha256(candidate_bytes).hexdigest(),
        proposed_repair_count=candidates.raw_candidate_count,
        reviewable_relation_count=candidates.candidate_count,
        skipped_case_ids=skipped,
    )
    write_immutable(
        review_directory / "source-manifest.json",
        json_bytes(manifest.model_dump(mode="json", by_alias=True)),
    )
    return manifest


def build_isolate_relation_review_overrides(
    *,
    proposal: IsolateAuditProposalSet,
    source_manifest: IsolateRelationReviewSourceManifest,
    candidates: RelationCandidateSet,
    relation_review: GraphReviewManifest,
    proposal_sha256: str,
    reviewer: str,
) -> IsolateAuditOverrideSet:
    """Convert a complete, independently reviewed relation set into isolate decisions."""
    if (
        source_manifest.isolate_proposal_sha256 != proposal_sha256
        or source_manifest.relation_candidates_sha256
        != relation_review.relation_candidates_sha256
        or source_manifest.canonical_entities_sha256
        != relation_review.canonical_entity_set_sha256
        or relation_review.reviewer != reviewer
        or relation_review.assistant_prompt_version != GRAPH_REVIEW_PROMPT_VERSION_V2
    ):
        raise ValueError("isolate relation review sources or reviewer differ")
    proposed_repairs = {
        decision.case_id: decision
        for decision in proposal.decisions
        if decision.disposition is IsolateAuditDisposition.MISSED_RELATION
    }
    candidate_cases: dict[str, str] = {}
    case_candidates: dict[str, str] = {}
    for candidate in candidates.candidates:
        if len(candidate.source_context_ids) != 1:
            raise ValueError("isolate relation candidate must have exactly one source case")
        case_id = candidate.source_context_ids[0]
        if case_id in case_candidates:
            raise ValueError("isolate relation candidates repeat a source case")
        candidate_cases[candidate.relation.relation_id] = case_id
        case_candidates[case_id] = candidate.relation.relation_id
    skipped = set(source_manifest.skipped_case_ids)
    if (
        len(candidate_cases) != source_manifest.reviewable_relation_count
        or set(candidate_cases.values()) | skipped != set(proposed_repairs)
        or set(candidate_cases.values()) & skipped
        or source_manifest.proposed_repair_count != len(proposed_repairs)
    ):
        raise ValueError("isolate relation review lacks exact repair coverage")
    reviews = {
        decision.candidate_id: decision
        for decision in relation_review.decisions
        if decision.candidate_kind is CandidateKind.RELATION
    }
    if len(reviews) != len(relation_review.decisions) or set(reviews) != set(candidate_cases):
        raise ValueError("isolate relation review lacks exact candidate coverage")

    overrides: list[IsolateAuditDecision] = []
    for decision in proposal.decisions:
        if decision.disposition is IsolateAuditDisposition.MISSING_ENTITY_ENDPOINT:
            reason = (
                "No approved canonical endpoint for this proposed edge in the locked corpus; "
                "retain direct Tree retrieval and record the endpoint gap. "
                f"Original audit: {decision.reason}"
            )
        elif decision.case_id in skipped:
            reason = (
                "The proposed edge failed role or identity validation before independent "
                "relation review; retain direct Tree retrieval. "
                f"Original audit: {decision.reason}"
            )
        elif decision.case_id in proposed_repairs:
            review = reviews[case_candidates[decision.case_id]]
            if review.decision is DecisionStatus.APPROVED:
                continue
            reason = (
                "Independent relation review rejected the proposed edge "
                f"({review.reason_code}): {review.reason}"
            )
        else:
            continue
        overrides.append(
            IsolateAuditDecision(
                case_id=decision.case_id,
                disposition=IsolateAuditDisposition.JUSTIFIED_RETRIEVAL_ONLY,
                reason=reason[:1_000],
                confidence=decision.confidence,
            )
        )
    return IsolateAuditOverrideSet(
        schema_version=proposal.schema_version,
        proposal_sha256=proposal_sha256,
        reviewer=reviewer,
        overrides=tuple(overrides),
    )


def finalize_isolate_relation_review(
    *,
    repository_root: Path,
    ownership_closure_manifest_path: Path,
    reviewer: str,
    confirmed: bool,
    relation_override_set_path: Path | None = None,
) -> tuple[GraphReviewManifest, IsolateAuditOverrideSet]:
    if not confirmed:
        raise ValueError("final isolate relation review requires explicit confirmation")
    sources = prepare_isolate_relation_review_sources(
        repository_root=repository_root,
        ownership_closure_manifest_path=ownership_closure_manifest_path,
    )
    closure_path, _, _, isolate_directory = _resolve_sources(
        repository_root=repository_root,
        ownership_closure_manifest_path=ownership_closure_manifest_path,
    )
    review_directory = isolate_directory / "relation-review"
    candidate_path = review_directory / "relation-candidates.json"
    proposal_path = isolate_directory / "proposal.json"
    source_path = review_directory / "source-manifest.json"
    canonical_path = closure_path.parents[2] / "canonical-entities-v5-reviewed.json"
    if (
        sources.relation_candidates_sha256 != _sha256(candidate_path)
        or sources.isolate_proposal_sha256 != _sha256(proposal_path)
        or sources.canonical_entities_sha256 != _sha256(canonical_path)
        or sources.ownership_closure_manifest_sha256 != _sha256(closure_path)
        or IsolateRelationReviewSourceManifest.model_validate_json(source_path.read_bytes())
        != sources
    ):
        raise ValueError("isolate relation review source hashes differ")
    pending_path = review_directory / "final-review.pending.json"
    if pending_path.exists():
        raise ValueError("isolate relation review has a stale pending artifact")
    try:
        final = finalize_graph_review(
            proposal_report_path=review_directory / "proposal-report.json",
            canonical_entity_set_path=canonical_path,
            relation_candidates_path=candidate_path,
            output_path=pending_path,
            reviewer=reviewer,
            confirmed=True,
            override_set_path=relation_override_set_path,
        )
        overrides = build_isolate_relation_review_overrides(
            proposal=IsolateAuditProposalSet.model_validate_json(proposal_path.read_bytes()),
            source_manifest=sources,
            candidates=RelationCandidateSet.model_validate_json(candidate_path.read_bytes()),
            relation_review=final,
            proposal_sha256=_sha256(proposal_path),
            reviewer=reviewer,
        )
        write_immutable(
            review_directory / "review-overrides-v5.json",
            json_bytes(overrides.model_dump(mode="json", by_alias=True)),
        )
        write_immutable(review_directory / "final-review.json", pending_path.read_bytes())
    finally:
        pending_path.unlink(missing_ok=True)
    return final, overrides


__all__ = [
    "IsolateRelationReviewSourceManifest",
    "build_isolate_relation_candidates",
    "build_isolate_relation_review_overrides",
    "finalize_isolate_relation_review",
    "prepare_isolate_relation_review_sources",
]
