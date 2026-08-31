from __future__ import annotations

import hashlib
import unicodedata
from pathlib import Path
from typing import Self

from pydantic import Field, model_validator

from edu_law_rag.graph.entities.candidates import ClosedEntityDispositionSet
from edu_law_rag.graph.entities.canonicalization import CanonicalEntitySet
from edu_law_rag.graph.entities.contracts import EntityCandidateSet
from edu_law_rag.graph.entities.disposition_review import (
    DispositionReviewDecision,
    DispositionReviewManifest,
    EntityDispositionFinalReviewSet,
)
from edu_law_rag.graph.entities.extraction import EntityDispositionDecision
from edu_law_rag.graph.models import (
    EntityGraph,
    EntityType,
    GraphEntity,
    ReviewStatus,
    SupportingEvidence,
    write_entity_graph,
)
from edu_law_rag.graph.publication.builder import (
    CandidateKind,
    DecisionStatus,
    GraphReviewManifest,
    validate_review_coverage,
)
from edu_law_rag.retrieval.contracts import ContractModel


class EntityIdentitySourceManifestV4(ContractModel):
    schema_version: str = "4.0"
    clean_tree_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    base_canonical_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    candidate_set_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    disposition_set_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    semantic_review_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    disposition_review_manifest_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    disposition_final_review_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    output_graph_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    base_entity_count: int = Field(ge=0)
    retained_base_entity_count: int = Field(ge=0)
    retired_base_entity_count: int = Field(ge=0)
    approved_candidate_count: int = Field(ge=0)
    rejected_candidate_count: int = Field(ge=0)
    exact_id_merge_count: int = Field(ge=0)
    output_entity_count: int = Field(ge=0)
    unresolved_disposition_count: int = Field(ge=0)
    resolved_disposition_review_count: int = Field(default=0, ge=0)
    rejected_candidate_ids: tuple[str, ...] = ()

    @model_validator(mode="after")
    def validate_counts(self) -> Self:
        if self.rejected_candidate_count != len(self.rejected_candidate_ids):
            raise ValueError("v4 rejected candidate count does not match IDs")
        expected = (
            self.retained_base_entity_count
            + self.approved_candidate_count
            - self.exact_id_merge_count
        )
        if self.output_entity_count != expected:
            raise ValueError("v4 identity source entity counts are inconsistent")
        if (
            self.retained_base_entity_count + self.retired_base_entity_count
            != self.base_entity_count
        ):
            raise ValueError("v4 retained and retired base counts are inconsistent")
        has_manifest = self.disposition_review_manifest_sha256 is not None
        has_final = self.disposition_final_review_sha256 is not None
        if has_manifest != has_final:
            raise ValueError("v4 disposition review provenance must be complete")
        if not has_manifest and self.resolved_disposition_review_count:
            raise ValueError("v4 resolved disposition count requires review provenance")
        return self


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _normalized(value: str) -> str:
    return " ".join(unicodedata.normalize("NFC", value).casefold().split())


def _assert_paths(
    *,
    repository_root: Path,
    inputs: tuple[Path, ...],
    outputs: tuple[Path, ...],
) -> None:
    if any(not path.is_relative_to(repository_root) for path in (*inputs, *outputs)):
        raise ValueError("v4 identity source paths must remain inside repository")
    allowed_outputs = (
        (repository_root / "data/graph_extraction").resolve(),
        (repository_root / "tmp").resolve(),
    )
    if any(not any(path.is_relative_to(root) for root in allowed_outputs) for path in outputs):
        raise ValueError("v4 identity source outputs must use graph_extraction or tmp")
    if len(set(outputs)) != len(outputs) or set(inputs).intersection(outputs):
        raise ValueError("v4 identity source inputs and outputs must be distinct")


def _merge_exact_id(base: GraphEntity, candidate: GraphEntity) -> GraphEntity:
    if base.entity_type is not candidate.entity_type or _normalized(
        base.canonical_name
    ) != _normalized(candidate.canonical_name):
        raise ValueError("v4 exact entity ID collision has incompatible identity")
    aliases: dict[str, str] = {}
    for alias in (*base.aliases, *candidate.aliases):
        key = _normalized(alias)
        if key == _normalized(base.canonical_name):
            continue
        current = aliases.get(key)
        if current is None or (alias.casefold(), alias) < (
            current.casefold(),
            current,
        ):
            aliases[key] = alias
    evidence: dict[tuple[str, str], SupportingEvidence] = {
        (item.node_id, item.quote): item for item in (*base.evidence, *candidate.evidence)
    }
    return base.model_copy(
        update={
            "aliases": tuple(aliases[key] for key in sorted(aliases)),
            "evidence": tuple(evidence[key] for key in sorted(evidence)),
            "confidence": min(base.confidence, candidate.confidence),
            "review_status": ReviewStatus.APPROVED,
        }
    )


def _write_contract(path: Path, value: ContractModel) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(value.model_dump_json(indent=2, by_alias=True) + "\n", encoding="utf-8")
    temporary.replace(path)


def build_entity_identity_source_v4(
    *,
    clean_tree_path: Path,
    base_canonical_path: Path,
    candidate_set_path: Path,
    disposition_set_path: Path,
    semantic_review_path: Path,
    graph_output_path: Path,
    manifest_output_path: Path,
    repository_root: Path,
    disposition_review_manifest_path: Path | None = None,
    disposition_final_review_path: Path | None = None,
) -> EntityIdentitySourceManifestV4:
    repository_root = repository_root.resolve()
    clean_tree_path = clean_tree_path.resolve()
    base_canonical_path = base_canonical_path.resolve()
    candidate_set_path = candidate_set_path.resolve()
    disposition_set_path = disposition_set_path.resolve()
    semantic_review_path = semantic_review_path.resolve()
    graph_output_path = graph_output_path.resolve()
    manifest_output_path = manifest_output_path.resolve()
    if (disposition_review_manifest_path is None) != (disposition_final_review_path is None):
        raise ValueError("v4 disposition review requires both manifest and final review")
    if disposition_review_manifest_path is not None:
        disposition_review_manifest_path = disposition_review_manifest_path.resolve()
    if disposition_final_review_path is not None:
        disposition_final_review_path = disposition_final_review_path.resolve()
    _assert_paths(
        repository_root=repository_root,
        inputs=(
            clean_tree_path,
            base_canonical_path,
            candidate_set_path,
            disposition_set_path,
            semantic_review_path,
            *(
                (disposition_review_manifest_path, disposition_final_review_path)
                if disposition_review_manifest_path is not None
                and disposition_final_review_path is not None
                else ()
            ),
        ),
        outputs=(graph_output_path, manifest_output_path),
    )
    tree_hash = _sha256(clean_tree_path)
    base = CanonicalEntitySet.model_validate_json(base_canonical_path.read_text(encoding="utf-8"))
    candidates = EntityCandidateSet.model_validate_json(
        candidate_set_path.read_text(encoding="utf-8")
    )
    dispositions = ClosedEntityDispositionSet.model_validate_json(
        disposition_set_path.read_text(encoding="utf-8")
    )
    review = GraphReviewManifest.model_validate_json(
        semantic_review_path.read_text(encoding="utf-8")
    )
    candidate_hash = _sha256(candidate_set_path)
    if (
        base.clean_tree_sha256 != tree_hash
        or candidates.clean_tree_sha256 != tree_hash
        or dispositions.clean_tree_sha256 != tree_hash
        or dispositions.extraction_report_sha256 != candidates.extraction_report_sha256
        or review.clean_tree_sha256 != tree_hash
        or review.entity_candidates_sha256 != candidate_hash
    ):
        raise ValueError("v4 identity source inputs do not share provenance")
    if any(entity.review_status is not ReviewStatus.APPROVED for entity in base.entities):
        raise ValueError("v4 base canonical entities must already be approved")
    candidate_by_id = {
        candidate.entity.entity_id: candidate.entity for candidate in candidates.candidates
    }
    validate_review_coverage(
        review,
        entity_candidate_ids=set(candidate_by_id),
        relation_candidate_ids=set(),
    )
    decisions = {
        decision.candidate_id: decision
        for decision in review.decisions
        if decision.candidate_kind is CandidateKind.ENTITY
    }
    approved_ids = {
        entity_id
        for entity_id, decision in decisions.items()
        if decision.decision is DecisionStatus.APPROVED
    }
    rejected_ids = tuple(
        sorted(
            entity_id
            for entity_id, decision in decisions.items()
            if decision.decision is DecisionStatus.REJECTED
        )
    )
    review_decisions_by_case = {}
    evidence_additions: dict[str, list[SupportingEvidence]] = {}
    reviewed_disposition_count = 0
    if disposition_review_manifest_path is not None and disposition_final_review_path is not None:
        disposition_review_manifest = DispositionReviewManifest.model_validate_json(
            disposition_review_manifest_path.read_text(encoding="utf-8")
        )
        disposition_final_review = EntityDispositionFinalReviewSet.model_validate_json(
            disposition_final_review_path.read_text(encoding="utf-8")
        )
        if (
            disposition_review_manifest.clean_tree_sha256 != tree_hash
            or disposition_review_manifest.candidate_set_sha256 != candidate_hash
            or disposition_review_manifest.disposition_set_sha256 != _sha256(disposition_set_path)
            or disposition_review_manifest.semantic_review_sha256 != _sha256(semantic_review_path)
            or disposition_final_review.clean_tree_sha256 != tree_hash
            or disposition_final_review.review_manifest_sha256
            != _sha256(disposition_review_manifest_path)
        ):
            raise ValueError("v4 disposition final review does not match catalog inputs")
        review_cases = {case.case_id: case for case in disposition_review_manifest.cases}
        review_decisions_by_case = {
            item.case_id: item for item in disposition_final_review.decisions
        }
        if set(review_decisions_by_case) != set(review_cases):
            raise ValueError("v4 disposition final review lacks exact case coverage")
        for item in disposition_final_review.decisions:
            for addition in item.evidence_additions:
                evidence_additions.setdefault(addition.entity_id, []).append(
                    SupportingEvidence(node_id=addition.node_id, quote=addition.quote)
                )
        reviewed_disposition_count = len(review_decisions_by_case)
    base_by_id = {entity.entity_id: entity for entity in base.entities}
    effective_entity_ids_by_disposition: dict[tuple[str, str], tuple[str, ...]] = {}
    unresolved_disposition_count = 0
    for disposition in dispositions.dispositions:
        identity = (f"{disposition.extraction_pass.value}\0{disposition.target_node_id}").encode()
        case_id = f"entity-disposition-review:{hashlib.sha256(identity).hexdigest()[:24]}"
        reviewed = review_decisions_by_case.get(case_id)
        originally_unresolved = (
            disposition.decision is EntityDispositionDecision.ENTITY_REVIEW
            or bool(set(disposition.entity_ids).intersection(rejected_ids))
        )
        if reviewed is None:
            effective_ids = tuple(
                entity_id for entity_id in disposition.entity_ids if entity_id not in rejected_ids
            )
            unresolved_disposition_count += originally_unresolved
        elif reviewed.decision is DispositionReviewDecision.COVERED_BY_ENTITY:
            effective_ids = reviewed.selected_entity_ids
        elif reviewed.decision is DispositionReviewDecision.NO_ENTITY_REQUIRED:
            effective_ids = ()
        else:
            effective_ids = ()
            unresolved_disposition_count += 1
        effective_entity_ids_by_disposition[
            (disposition.extraction_pass.value, disposition.target_node_id)
        ] = effective_ids
    disposition_entity_ids = {
        entity_id
        for entity_ids in effective_entity_ids_by_disposition.values()
        for entity_id in entity_ids
    }
    unknown_disposition_ids = disposition_entity_ids.difference({*base_by_id, *candidate_by_id})
    if unknown_disposition_ids:
        raise ValueError("v4 disposition references an unknown entity")
    retained_base_ids = {
        entity.entity_id for entity in base.entities if entity.entity_type is EntityType.DOCUMENT
    }
    retained_base_ids.update(disposition_entity_ids.intersection(base_by_id))
    retained_base_ids.update(approved_ids.intersection(base_by_id))
    output_entities = {entity_id: base_by_id[entity_id] for entity_id in retained_base_ids}
    exact_id_merge_count = 0
    for entity_id in sorted(approved_ids):
        approved = candidate_by_id[entity_id].model_copy(
            update={"review_status": ReviewStatus.APPROVED}
        )
        existing = output_entities.get(entity_id)
        if existing is None:
            output_entities[entity_id] = approved
            continue
        output_entities[entity_id] = _merge_exact_id(existing, approved)
        exact_id_merge_count += 1
    unknown_evidence_entity_ids = set(evidence_additions).difference(output_entities)
    if unknown_evidence_entity_ids:
        raise ValueError("v4 disposition evidence references an unpublished entity")
    for entity_id, additions in sorted(evidence_additions.items()):
        entity = output_entities[entity_id]
        evidence = {(item.node_id, item.quote): item for item in (*entity.evidence, *additions)}
        output_entities[entity_id] = entity.model_copy(
            update={"evidence": tuple(evidence[key] for key in sorted(evidence))}
        )
    graph = EntityGraph(
        schema_version="4.0",
        clean_tree_sha256=tree_hash,
        entities=tuple(output_entities[key] for key in sorted(output_entities)),
    )
    write_entity_graph(graph_output_path, graph)
    manifest = EntityIdentitySourceManifestV4(
        clean_tree_sha256=tree_hash,
        base_canonical_sha256=_sha256(base_canonical_path),
        candidate_set_sha256=candidate_hash,
        disposition_set_sha256=_sha256(disposition_set_path),
        semantic_review_sha256=_sha256(semantic_review_path),
        disposition_review_manifest_sha256=(
            _sha256(disposition_review_manifest_path)
            if disposition_review_manifest_path is not None
            else None
        ),
        disposition_final_review_sha256=(
            _sha256(disposition_final_review_path)
            if disposition_final_review_path is not None
            else None
        ),
        output_graph_sha256=_sha256(graph_output_path),
        base_entity_count=len(base.entities),
        retained_base_entity_count=len(retained_base_ids),
        retired_base_entity_count=len(base.entities) - len(retained_base_ids),
        approved_candidate_count=len(approved_ids),
        rejected_candidate_count=len(rejected_ids),
        exact_id_merge_count=exact_id_merge_count,
        output_entity_count=len(graph.entities),
        unresolved_disposition_count=unresolved_disposition_count,
        resolved_disposition_review_count=reviewed_disposition_count,
        rejected_candidate_ids=rejected_ids,
    )
    _write_contract(manifest_output_path, manifest)
    return manifest


__all__ = [
    "EntityIdentitySourceManifestV4",
    "build_entity_identity_source_v4",
]
