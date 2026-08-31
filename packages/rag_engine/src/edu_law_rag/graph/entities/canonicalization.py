from __future__ import annotations

import hashlib
from collections import defaultdict
from pathlib import Path
from typing import Self

from pydantic import Field, model_validator

from edu_law_rag.graph.entities.resolution import (
    EntityIdentityManifest,
    EntityMergeProposal,
    EntityResolutionDecision,
    normalize_resolver_phrase,
    validate_entity_resolution_decision,
)
from edu_law_rag.graph.entities.resolution_runner import (
    EntityResolutionRunReport,
    validate_entity_resolution_coverage,
)
from edu_law_rag.graph.models import GraphEntity, SupportingEvidence, load_entity_graph
from edu_law_rag.retrieval.contracts import ContractModel

ENTITY_RESOLUTION_REVIEW_POLICY_VERSION = "entity-resolution-review-v1"


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _write_contract(path: Path, value: ContractModel) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = path.with_suffix(path.suffix + ".tmp")
    temporary_path.write_text(
        value.model_dump_json(indent=2, by_alias=True) + "\n", encoding="utf-8"
    )
    temporary_path.replace(path)


class EntityRejection(ContractModel):
    entity_id: str = Field(min_length=1)
    reason_code: str = Field(pattern=r"^[A-Z][A-Z0-9_]{2,79}$")
    reason: str = Field(min_length=1, max_length=1_000)
    evidence: tuple[SupportingEvidence, ...] = Field(min_length=1)


class ReviewedAliasSuppression(ContractModel):
    entity_id: str = Field(min_length=1)
    alias: str = Field(min_length=1)
    reason_code: str = Field(pattern=r"^[A-Z][A-Z0-9_]{2,79}$")
    reason: str = Field(min_length=1, max_length=1_000)
    evidence: tuple[SupportingEvidence, ...] = Field(min_length=1)


class EntityResolutionOverrideSet(ContractModel):
    schema_version: str = "1.0"
    assistant_report_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    reviewer: str = Field(min_length=1)
    decision_overrides: tuple[EntityResolutionDecision, ...] = ()
    rejected_entities: tuple[EntityRejection, ...] = ()
    additional_alias_suppressions: tuple[ReviewedAliasSuppression, ...] = ()

    @model_validator(mode="after")
    def validate_unique_sorted_identities(self) -> Self:
        decision_ids = [decision.case_id for decision in self.decision_overrides]
        rejection_ids = [rejection.entity_id for rejection in self.rejected_entities]
        alias_ids = [
            (suppression.entity_id, suppression.alias.casefold())
            for suppression in self.additional_alias_suppressions
        ]
        if decision_ids != sorted(decision_ids) or len(decision_ids) != len(set(decision_ids)):
            raise ValueError("entity-resolution overrides must have unique sorted case IDs")
        if rejection_ids != sorted(rejection_ids) or len(rejection_ids) != len(set(rejection_ids)):
            raise ValueError("entity rejections must have unique sorted entity IDs")
        if alias_ids != sorted(alias_ids) or len(alias_ids) != len(set(alias_ids)):
            raise ValueError("reviewed alias suppressions must be unique and sorted")
        return self


def write_canonical_target_overrides(
    *,
    case_manifest_path: Path,
    proposal_report_path: Path,
    output_path: Path,
    reviewer: str,
    canonical_targets: dict[str, str],
) -> EntityResolutionOverrideSet:
    if not canonical_targets:
        raise ValueError("canonical target overrides cannot be empty")
    manifest = EntityIdentityManifest.model_validate_json(
        case_manifest_path.read_text(encoding="utf-8")
    )
    report = EntityResolutionRunReport.model_validate_json(
        proposal_report_path.read_text(encoding="utf-8")
    )
    validate_entity_resolution_coverage(manifest, report)
    if report.case_manifest_sha256 != _sha256(case_manifest_path):
        raise ValueError("canonical target overrides do not match case manifest")
    cases = {case.case_id: case for case in manifest.cases}
    proposals = {
        decision.case_id: decision for result in report.results for decision in result.decisions
    }
    decisions: list[EntityResolutionDecision] = []
    for case_id, target_id in sorted(canonical_targets.items()):
        case = cases.get(case_id)
        if case is None:
            raise ValueError("canonical target override references an unknown case")
        entity_ids = tuple(entity.entity_id for entity in case.entities)
        if target_id not in entity_ids:
            raise ValueError("canonical target override references an unknown entity")
        target_type = next(
            entity.entity_type for entity in case.entities if entity.entity_id == target_id
        )
        merged_ids = tuple(
            entity.entity_id
            for entity in case.entities
            if entity.entity_type is target_type and entity.entity_id != target_id
        )
        if not merged_ids:
            raise ValueError("canonical target override requires a same-type merge peer")
        keep_ids = tuple(
            entity.entity_id for entity in case.entities if entity.entity_type is not target_type
        )
        proposal = proposals[case_id]
        decision = EntityResolutionDecision(
            case_id=case_id,
            merge_groups=(
                EntityMergeProposal(
                    canonical_entity_id=target_id,
                    merged_entity_ids=merged_ids,
                ),
            ),
            keep_separate_entity_ids=keep_ids,
            reason_code="REVIEW_PROXY_REDIRECT_CYCLE",
            reason=(
                "Reviewer selected one evidence-backed canonical target to resolve "
                "conflicting redirect directions across identity cases."
            ),
            confidence=proposal.confidence,
            evidence=proposal.evidence,
        )
        validate_entity_resolution_decision(decision, case)
        decisions.append(decision)
    overrides = EntityResolutionOverrideSet(
        assistant_report_sha256=_sha256(proposal_report_path),
        reviewer=reviewer,
        decision_overrides=tuple(decisions),
    )
    _write_contract(output_path, overrides)
    return overrides


class EntityResolutionReviewManifest(ContractModel):
    schema_version: str = "1.0"
    clean_tree_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    source_graph_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    case_manifest_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    assistant_report_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    review_overrides_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    assistant_model_name: str = Field(min_length=1)
    assistant_prompt_version: str = Field(min_length=1)
    review_policy_version: str = ENTITY_RESOLUTION_REVIEW_POLICY_VERSION
    reviewer: str = Field(min_length=1)
    decisions: tuple[EntityResolutionDecision, ...] = ()
    rejected_entities: tuple[EntityRejection, ...] = ()
    additional_alias_suppressions: tuple[ReviewedAliasSuppression, ...] = ()

    @model_validator(mode="after")
    def validate_unique_sorted_identities(self) -> Self:
        decision_ids = [decision.case_id for decision in self.decisions]
        rejection_ids = [rejection.entity_id for rejection in self.rejected_entities]
        suppression_ids = [
            (suppression.entity_id, suppression.alias.casefold())
            for suppression in self.additional_alias_suppressions
        ]
        if decision_ids != sorted(decision_ids) or len(decision_ids) != len(set(decision_ids)):
            raise ValueError("final entity-resolution decisions must be unique and sorted")
        if rejection_ids != sorted(rejection_ids) or len(rejection_ids) != len(set(rejection_ids)):
            raise ValueError("final entity rejections must be unique and sorted")
        if suppression_ids != sorted(suppression_ids) or len(suppression_ids) != len(
            set(suppression_ids)
        ):
            raise ValueError("final alias suppressions must be unique and sorted")
        return self


class EntityRedirect(ContractModel):
    source_entity_id: str = Field(min_length=1)
    target_entity_id: str = Field(min_length=1)
    case_ids: tuple[str, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_redirect(self) -> Self:
        if self.source_entity_id == self.target_entity_id:
            raise ValueError("entity redirect cannot target itself")
        if self.case_ids != tuple(sorted(set(self.case_ids))):
            raise ValueError("entity redirect case IDs must be unique and sorted")
        return self


class EntityRedirectMap(ContractModel):
    schema_version: str = "2.0"
    source_graph_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    final_review_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    redirects: tuple[EntityRedirect, ...] = ()

    @model_validator(mode="after")
    def validate_redirects(self) -> Self:
        source_ids = [redirect.source_entity_id for redirect in self.redirects]
        if source_ids != sorted(source_ids) or len(source_ids) != len(set(source_ids)):
            raise ValueError("entity redirects must have unique sorted source IDs")
        return self


class AmbiguousEntityPhrase(ContractModel):
    normalized_phrase: str = Field(min_length=1)
    entity_ids: tuple[str, ...] = Field(min_length=2)


class CanonicalEntitySet(ContractModel):
    schema_version: str = "2.0"
    clean_tree_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    source_graph_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    final_review_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    entities: tuple[GraphEntity, ...] = ()
    rejected_entity_ids: tuple[str, ...] = ()
    ambiguous_phrases: tuple[AmbiguousEntityPhrase, ...] = ()

    @model_validator(mode="after")
    def validate_entities(self) -> Self:
        entity_ids = [entity.entity_id for entity in self.entities]
        if entity_ids != sorted(entity_ids) or len(entity_ids) != len(set(entity_ids)):
            raise ValueError("canonical entities must have unique sorted IDs")
        if self.rejected_entity_ids != tuple(sorted(set(self.rejected_entity_ids))):
            raise ValueError("rejected entity IDs must be unique and sorted")
        phrases = [item.normalized_phrase for item in self.ambiguous_phrases]
        if phrases != sorted(phrases) or len(phrases) != len(set(phrases)):
            raise ValueError("ambiguous entity phrases must be unique and sorted")
        return self


def _validate_grounded_rejection(
    rejection: EntityRejection, entities: dict[str, GraphEntity]
) -> None:
    entity = entities.get(rejection.entity_id)
    if entity is None:
        raise ValueError("entity rejection references an unknown entity")
    allowed = {(evidence.node_id, evidence.quote) for evidence in entity.evidence}
    if any((evidence.node_id, evidence.quote) not in allowed for evidence in rejection.evidence):
        raise ValueError("entity rejection evidence must come from the rejected entity")


def _validate_grounded_alias_suppression(
    suppression: ReviewedAliasSuppression, entities: dict[str, GraphEntity]
) -> None:
    entity = entities.get(suppression.entity_id)
    if entity is None or suppression.alias not in entity.aliases:
        raise ValueError("reviewed alias suppression must reference an existing alias")
    allowed = {(evidence.node_id, evidence.quote) for evidence in entity.evidence}
    if any((evidence.node_id, evidence.quote) not in allowed for evidence in suppression.evidence):
        raise ValueError("reviewed alias suppression evidence must come from its entity")


def _collect_direct_redirects(
    decisions: tuple[EntityResolutionDecision, ...],
) -> tuple[dict[str, str], dict[tuple[str, str], set[str]]]:
    direct: dict[str, str] = {}
    cases_by_pair: defaultdict[tuple[str, str], set[str]] = defaultdict(set)
    for decision in decisions:
        for group in decision.merge_groups:
            for source_id in group.merged_entity_ids:
                previous = direct.get(source_id)
                if previous is not None and previous != group.canonical_entity_id:
                    raise ValueError("one entity cannot redirect to multiple canonical IDs")
                direct[source_id] = group.canonical_entity_id
                cases_by_pair[(source_id, group.canonical_entity_id)].add(decision.case_id)
    return direct, cases_by_pair


def _flatten_redirects(direct: dict[str, str]) -> dict[str, str]:
    flattened: dict[str, str] = {}
    for source_id in sorted(direct):
        seen = {source_id}
        target_id = direct[source_id]
        while target_id in direct:
            if target_id in seen:
                raise ValueError("entity redirects must not contain a cycle")
            seen.add(target_id)
            target_id = direct[target_id]
        if target_id == source_id:
            raise ValueError("entity redirect cannot resolve to itself")
        flattened[source_id] = target_id
    return flattened


def finalize_entity_resolution_review(
    *,
    source_graph_path: Path,
    case_manifest_path: Path,
    proposal_report_path: Path,
    output_path: Path,
    reviewer: str,
    confirmed: bool,
    override_set_path: Path | None = None,
) -> EntityResolutionReviewManifest:
    if not confirmed:
        raise ValueError("final entity-resolution review requires explicit confirmation")
    graph = load_entity_graph(source_graph_path)
    manifest = EntityIdentityManifest.model_validate_json(
        case_manifest_path.read_text(encoding="utf-8")
    )
    report = EntityResolutionRunReport.model_validate_json(
        proposal_report_path.read_text(encoding="utf-8")
    )
    validate_entity_resolution_coverage(manifest, report)
    if (
        manifest.source_graph_sha256 != _sha256(source_graph_path)
        or report.source_graph_sha256 != manifest.source_graph_sha256
        or report.case_manifest_sha256 != _sha256(case_manifest_path)
        or graph.clean_tree_sha256 != manifest.clean_tree_sha256
    ):
        raise ValueError("entity-resolution review inputs do not share provenance")

    decisions = {
        decision.case_id: decision for result in report.results for decision in result.decisions
    }
    cases = {case.case_id: case for case in manifest.cases}
    rejected_entities: tuple[EntityRejection, ...] = ()
    additional_alias_suppressions: tuple[ReviewedAliasSuppression, ...] = ()
    review_overrides_sha256: str | None = None
    if override_set_path is not None:
        override_set = EntityResolutionOverrideSet.model_validate_json(
            override_set_path.read_text(encoding="utf-8")
        )
        if override_set.assistant_report_sha256 != _sha256(proposal_report_path):
            raise ValueError("entity-resolution overrides do not match assistant report")
        if override_set.reviewer != reviewer:
            raise ValueError("entity-resolution override reviewer does not match")
        for override in override_set.decision_overrides:
            if override.case_id not in cases:
                raise ValueError("entity-resolution override references an unknown case")
            validate_entity_resolution_decision(override, cases[override.case_id])
            decisions[override.case_id] = override
        rejected_entities = override_set.rejected_entities
        additional_alias_suppressions = override_set.additional_alias_suppressions
        review_overrides_sha256 = _sha256(override_set_path)

    ordered_decisions = tuple(decisions[case.case_id] for case in manifest.cases)
    for case, decision in zip(manifest.cases, ordered_decisions, strict=True):
        validate_entity_resolution_decision(decision, case)
    entities = {entity.entity_id: entity for entity in graph.entities}
    for rejection in rejected_entities:
        _validate_grounded_rejection(rejection, entities)
    for suppression in additional_alias_suppressions:
        _validate_grounded_alias_suppression(suppression, entities)

    rejected_ids = {rejection.entity_id for rejection in rejected_entities}
    direct_redirects, _ = _collect_direct_redirects(ordered_decisions)
    if rejected_ids.intersection({*direct_redirects, *direct_redirects.values()}):
        raise ValueError("rejected entity cannot participate in merge")
    _flatten_redirects(direct_redirects)

    review = EntityResolutionReviewManifest(
        clean_tree_sha256=manifest.clean_tree_sha256,
        source_graph_sha256=manifest.source_graph_sha256,
        case_manifest_sha256=_sha256(case_manifest_path),
        assistant_report_sha256=_sha256(proposal_report_path),
        review_overrides_sha256=review_overrides_sha256,
        assistant_model_name=report.model_name,
        assistant_prompt_version=report.prompt_version,
        reviewer=reviewer,
        decisions=ordered_decisions,
        rejected_entities=rejected_entities,
        additional_alias_suppressions=additional_alias_suppressions,
    )
    _write_contract(output_path, review)
    return review


def _ambiguous_phrases(entities: tuple[GraphEntity, ...]) -> tuple[AmbiguousEntityPhrase, ...]:
    owners: defaultdict[str, set[str]] = defaultdict(set)
    for entity in entities:
        for phrase in {entity.canonical_name, *entity.aliases}:
            normalized = normalize_resolver_phrase(phrase)
            if normalized:
                owners[normalized].add(entity.entity_id)
    return tuple(
        AmbiguousEntityPhrase(
            normalized_phrase=phrase,
            entity_ids=tuple(sorted(entity_ids)),
        )
        for phrase, entity_ids in sorted(owners.items())
        if len(entity_ids) > 1
    )


def publish_canonical_entity_set(
    *,
    source_graph_path: Path,
    case_manifest_path: Path,
    final_review_path: Path,
    canonical_output_path: Path,
    redirect_output_path: Path,
) -> tuple[CanonicalEntitySet, EntityRedirectMap]:
    graph = load_entity_graph(source_graph_path)
    manifest = EntityIdentityManifest.model_validate_json(
        case_manifest_path.read_text(encoding="utf-8")
    )
    review = EntityResolutionReviewManifest.model_validate_json(
        final_review_path.read_text(encoding="utf-8")
    )
    if (
        review.source_graph_sha256 != _sha256(source_graph_path)
        or review.clean_tree_sha256 != graph.clean_tree_sha256
        or review.case_manifest_sha256 != _sha256(case_manifest_path)
        or manifest.source_graph_sha256 != review.source_graph_sha256
        or manifest.clean_tree_sha256 != review.clean_tree_sha256
    ):
        raise ValueError("canonical publisher inputs do not share provenance")
    decisions_by_case = {decision.case_id: decision for decision in review.decisions}
    if set(decisions_by_case) != {case.case_id for case in manifest.cases}:
        raise ValueError("canonical publisher requires exact identity-case coverage")
    for case in manifest.cases:
        validate_entity_resolution_decision(decisions_by_case[case.case_id], case)

    source_entities = {entity.entity_id: entity for entity in graph.entities}
    for rejection in review.rejected_entities:
        _validate_grounded_rejection(rejection, source_entities)
    for suppression in review.additional_alias_suppressions:
        _validate_grounded_alias_suppression(suppression, source_entities)

    direct, cases_by_pair = _collect_direct_redirects(review.decisions)
    flattened = _flatten_redirects(direct)
    rejected_ids = {rejection.entity_id for rejection in review.rejected_entities}
    suppressed = {
        (suppression.entity_id, suppression.alias)
        for decision in review.decisions
        for suppression in decision.alias_suppressions
    }
    suppressed.update(
        (suppression.entity_id, suppression.alias)
        for suppression in review.additional_alias_suppressions
    )
    members_by_target: defaultdict[str, list[GraphEntity]] = defaultdict(list)
    for entity in graph.entities:
        if entity.entity_id in rejected_ids:
            continue
        target_id = flattened.get(entity.entity_id, entity.entity_id)
        members_by_target[target_id].append(entity)

    canonical_entities: list[GraphEntity] = []
    for target_id in sorted(members_by_target):
        target = source_entities[target_id]
        members = members_by_target[target_id]
        alias_by_normalized: dict[str, str] = {}
        evidence_by_identity: dict[tuple[str, str], SupportingEvidence] = {}
        for member in members:
            phrases = (*member.aliases,)
            if member.entity_id != target_id:
                phrases = (member.canonical_name, *phrases)
            for alias in phrases:
                if (member.entity_id, alias) in suppressed:
                    continue
                normalized = normalize_resolver_phrase(alias)
                if normalized == normalize_resolver_phrase(target.canonical_name):
                    continue
                current = alias_by_normalized.get(normalized)
                if current is None or (alias.casefold(), alias) < (
                    current.casefold(),
                    current,
                ):
                    alias_by_normalized[normalized] = alias
            for evidence in member.evidence:
                evidence_by_identity[(evidence.node_id, evidence.quote)] = evidence
        canonical_entities.append(
            target.model_copy(
                update={
                    "aliases": tuple(
                        alias_by_normalized[key] for key in sorted(alias_by_normalized)
                    ),
                    "evidence": tuple(
                        evidence_by_identity[key] for key in sorted(evidence_by_identity)
                    ),
                }
            )
        )

    final_review_sha256 = _sha256(final_review_path)
    canonical_tuple = tuple(canonical_entities)
    canonical = CanonicalEntitySet(
        clean_tree_sha256=graph.clean_tree_sha256,
        source_graph_sha256=_sha256(source_graph_path),
        final_review_sha256=final_review_sha256,
        entities=canonical_tuple,
        rejected_entity_ids=tuple(sorted(rejected_ids)),
        ambiguous_phrases=_ambiguous_phrases(canonical_tuple),
    )
    redirects = EntityRedirectMap(
        source_graph_sha256=_sha256(source_graph_path),
        final_review_sha256=final_review_sha256,
        redirects=tuple(
            EntityRedirect(
                source_entity_id=source_id,
                target_entity_id=target_id,
                case_ids=tuple(
                    sorted(
                        case_id
                        for (pair_source, pair_target), case_ids in cases_by_pair.items()
                        if pair_source == source_id
                        and flattened.get(pair_source, pair_target) == target_id
                        for case_id in case_ids
                    )
                ),
            )
            for source_id, target_id in sorted(flattened.items())
        ),
    )
    _write_contract(canonical_output_path, canonical)
    _write_contract(redirect_output_path, redirects)
    return canonical, redirects


__all__ = [
    "ENTITY_RESOLUTION_REVIEW_POLICY_VERSION",
    "AmbiguousEntityPhrase",
    "CanonicalEntitySet",
    "EntityRedirect",
    "EntityRedirectMap",
    "EntityRejection",
    "EntityResolutionOverrideSet",
    "EntityResolutionReviewManifest",
    "ReviewedAliasSuppression",
    "finalize_entity_resolution_review",
    "publish_canonical_entity_set",
    "write_canonical_target_overrides",
]
