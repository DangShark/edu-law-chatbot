"""BOOKRAG_V5_EXPERIMENT: adapt an ER candidate to the existing review engine."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from pydantic import Field

from edu_law_rag.graph.entities.contracts import (
    ConsolidatedEntityCandidate,
    EntityCandidateSet,
)
from edu_law_rag.graph.entities.gradient_contracts import RawExtractionArtifact
from edu_law_rag.graph.entities.gradient_journal import json_bytes, write_immutable
from edu_law_rag.graph.entities.gradient_state import GradientState
from edu_law_rag.graph.models import EntityGraph, ReviewStatus
from edu_law_rag.graph.relations.candidates import (
    ConsolidatedRelationCandidate,
    RelationCandidateSet,
)
from edu_law_rag.retrieval.contracts import ContractModel


class GradientReviewSources(ContractModel):
    schema_version: str = "5.0"
    candidate_manifest_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    raw_input_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    entity_candidates_path: Path
    entity_candidates_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    relation_candidates_path: Path
    relation_candidates_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def prepare_gradient_review_sources(
    *, repository_root: Path, candidate_manifest_path: Path
) -> GradientReviewSources:
    root = repository_root.resolve()
    manifest_path = candidate_manifest_path.resolve()
    experiment = (root / "data/graph_extraction/bookrag-v5").resolve()
    if not manifest_path.is_relative_to(experiment):
        raise ValueError("candidate manifest must stay in the v5 experiment directory")
    manifest = json.loads(manifest_path.read_bytes())
    if (
        manifest.get("status") != "CANDIDATE_READY_FOR_REVIEW"
        or manifest.get("reviewStatus") != "UNREVIEWED"
    ):
        raise ValueError("review adapter requires an unreviewed completed candidate")
    directory = manifest_path.parent
    graph_path = directory / "graph-v5-candidate.json"
    state_path = directory / "er-state.json"
    lineage_path = directory / "relation-lineage.json"
    raw_path = experiment / "raw-extraction.json"
    expected = manifest.get("artifactSha256", {})
    for name, path in (
        ("graph-v5-candidate.json", graph_path),
        ("er-state.json", state_path),
        ("relation-lineage.json", lineage_path),
    ):
        if expected.get(name) != _sha256(path):
            raise ValueError(f"candidate artifact hash mismatch: {name}")
    if manifest.get("rawInputSha256") != _sha256(raw_path):
        raise ValueError("candidate raw input hash mismatch")

    graph = EntityGraph.model_validate_json(graph_path.read_bytes())
    state = GradientState.model_validate_json(state_path.read_bytes())
    raw = RawExtractionArtifact.model_validate_json(raw_path.read_bytes())
    if (
        graph.clean_tree_sha256 != raw.clean_tree_sha256
        or state.completed_context_ids != tuple(unit.context_id for unit in raw.units)
        or any(entity.review_status is not ReviewStatus.UNREVIEWED for entity in graph.entities)
        or any(
            relation.review_status is not ReviewStatus.UNREVIEWED for relation in graph.relations
        )
    ):
        raise ValueError("candidate graph/state/raw provenance is inconsistent")

    mention_context = {
        mention.mention_id: unit.context_id for unit in raw.units for mention in unit.entities
    }
    entity_contexts = {
        entity.entity_id: tuple(
            sorted({mention_context[mention_id] for mention_id in entity.mention_ids})
        )
        for entity in state.entities
    }
    graph_entity_ids = {entity.entity_id for entity in graph.entities}
    if graph_entity_ids != set(entity_contexts):
        raise ValueError("candidate graph entity coverage differs from ER state")
    raw_hash = _sha256(raw_path)
    entity_set = EntityCandidateSet(
        schema_version="1.0",
        clean_tree_sha256=graph.clean_tree_sha256,
        extraction_report_sha256=raw_hash,
        model_name=raw.model_name,
        prompt_version=raw.prompt_version + "+gradient-er-v5",
        source_context_count=len(raw.units),
        raw_candidate_count=sum(len(unit.entities) for unit in raw.units),
        candidate_count=len(graph.entities),
        candidates=tuple(
            ConsolidatedEntityCandidate(
                entity=entity,
                source_context_ids=entity_contexts[entity.entity_id],
            )
            for entity in sorted(graph.entities, key=lambda item: item.entity_id)
        ),
    )
    review_directory = directory / "review"
    entity_path = review_directory / "entity-candidates.json"
    entity_bytes = (entity_set.model_dump_json(indent=2, by_alias=True) + "\n").encode("utf-8")
    write_immutable(entity_path, entity_bytes)
    entity_hash = hashlib.sha256(entity_bytes).hexdigest()

    raw_relation_context = {
        relation.relation_id: unit.context_id for unit in raw.units for relation in unit.relations
    }
    lineage = json.loads(lineage_path.read_bytes())
    relation_contexts: dict[str, set[str]] = {
        relation.relation_id: set() for relation in graph.relations
    }
    for record in lineage:
        canonical_id = record.get("canonicalRelationId")
        raw_id = record.get("rawRelationId")
        if canonical_id is not None:
            if canonical_id not in relation_contexts or raw_id not in raw_relation_context:
                raise ValueError("relation lineage references an unknown relation")
            relation_contexts[canonical_id].add(raw_relation_context[raw_id])
    if any(not contexts for contexts in relation_contexts.values()):
        raise ValueError("candidate relation lacks raw source lineage")
    relation_set = RelationCandidateSet(
        schema_version="1.0",
        clean_tree_sha256=graph.clean_tree_sha256,
        entity_candidates_sha256=entity_hash,
        extraction_report_sha256=raw_hash,
        model_name=raw.model_name,
        prompt_version=raw.prompt_version,
        source_context_count=len(raw.units),
        raw_candidate_count=sum(len(unit.relations) for unit in raw.units),
        candidate_count=len(graph.relations),
        candidates=tuple(
            ConsolidatedRelationCandidate(
                relation=relation,
                source_context_ids=tuple(sorted(relation_contexts[relation.relation_id])),
            )
            for relation in sorted(graph.relations, key=lambda item: item.relation_id)
        ),
    )
    relation_path = review_directory / "relation-candidates.json"
    relation_bytes = (relation_set.model_dump_json(indent=2, by_alias=True) + "\n").encode("utf-8")
    write_immutable(relation_path, relation_bytes)
    result = GradientReviewSources(
        candidate_manifest_sha256=_sha256(manifest_path),
        raw_input_sha256=raw_hash,
        entity_candidates_path=entity_path,
        entity_candidates_sha256=entity_hash,
        relation_candidates_path=relation_path,
        relation_candidates_sha256=hashlib.sha256(relation_bytes).hexdigest(),
    )
    write_immutable(
        review_directory / "review-sources.json",
        json_bytes(result.model_dump(mode="json", by_alias=True)),
    )
    return result


__all__ = ["GradientReviewSources", "prepare_gradient_review_sources"]
