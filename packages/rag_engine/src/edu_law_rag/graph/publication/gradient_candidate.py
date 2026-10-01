"""BOOKRAG_V5_EXPERIMENT: materialize a reviewed candidate before final gates.

The output of this module is deliberately not a clean publication. Ownership,
REGULATES precision, and isolate-disposition gates remain separate and mandatory.
"""

from __future__ import annotations

import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Literal, Self

from pydantic import Field, model_validator

from edu_law_rag.graph.entities.canonicalization import (
    AmbiguousEntityPhrase,
    CanonicalEntitySet,
    EntityRedirectMap,
)
from edu_law_rag.graph.entities.contracts import EntityCandidateSet
from edu_law_rag.graph.entities.gradient_journal import json_bytes, write_immutable
from edu_law_rag.graph.entities.resolution import normalize_resolver_phrase
from edu_law_rag.graph.models import (
    EntityGraph,
    EntityParticipationStatus,
    EntityType,
    GraphEntity,
    GraphRelation,
    RelationType,
    ReviewStatus,
    is_traversable_relation,
    relation_endpoint_types,
)
from edu_law_rag.graph.publication.builder import (
    EXPECTED_DOCUMENT_IDS,
    CandidateKind,
    DecisionStatus,
    GraphReviewManifest,
    GraphUnresolvedReport,
    TreeMappingArtifact,
    UnresolvedCandidate,
    validate_review_coverage,
)
from edu_law_rag.graph.relations.candidates import RelationCandidateSet
from edu_law_rag.retrieval.contracts import ContractModel


class GradientReviewedCandidateManifest(ContractModel):
    schema_version: Literal["5.0"] = "5.0"
    status: Literal["REVIEWED_CANDIDATE"] = "REVIEWED_CANDIDATE"
    clean_tree_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    candidate_manifest_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    source_graph_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    source_mapping_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    entity_candidates_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    relation_candidates_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    final_review_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    graph_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    mapping_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    redirects_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    canonical_entities_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    projected_relation_candidates_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    projected_relation_review_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    unresolved_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    document_ids: tuple[str, ...] = Field(min_length=3, max_length=3)
    entity_candidate_count: int = Field(ge=0)
    relation_candidate_count: int = Field(ge=0)
    approved_entity_count: int = Field(ge=0)
    approved_relation_count: int = Field(ge=0)
    rejected_entity_count: int = Field(ge=0)
    rejected_relation_count: int = Field(ge=0)
    unresolved_count: int = Field(ge=0)
    semantic_connected_entity_count: int = Field(ge=0)
    retrieval_only_entity_count: int = Field(ge=0)
    ownership_gap_entity_ids: tuple[str, ...] = ()

    @model_validator(mode="after")
    def validate_counts(self) -> Self:
        if self.document_ids != EXPECTED_DOCUMENT_IDS:
            raise ValueError("reviewed v5 candidate must contain the locked corpus")
        if self.approved_entity_count + self.rejected_entity_count != self.entity_candidate_count:
            raise ValueError("v5 reviewed entity counts do not cover candidates")
        if self.approved_relation_count + self.rejected_relation_count != (
            self.relation_candidate_count
        ):
            raise ValueError("v5 reviewed relation counts do not cover candidates")
        if (
            self.semantic_connected_entity_count + self.retrieval_only_entity_count
            != self.approved_entity_count
        ):
            raise ValueError("v5 participation counts do not cover approved entities")
        if self.unresolved_count != self.rejected_entity_count + self.rejected_relation_count:
            raise ValueError("v5 unresolved count differs from rejected candidates")
        if self.ownership_gap_entity_ids != tuple(sorted(set(self.ownership_gap_entity_ids))):
            raise ValueError("v5 ownership gaps must be unique and sorted")
        return self


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _tree_nodes(path: Path) -> tuple[dict[str, dict[str, object]], tuple[str, ...]]:
    payload = json.loads(path.read_bytes())
    if payload.get("status") != "PUBLISHED_CLEAN":
        raise ValueError("v5 materialization requires a published clean Tree")
    nodes: dict[str, dict[str, object]] = {}
    document_ids: list[str] = []
    for document in payload.get("documents", []):
        document_id = document.get("documentId")
        if not isinstance(document_id, str):
            raise ValueError("clean Tree document is missing documentId")
        document_ids.append(document_id)
        for node in document.get("nodes", []):
            node_id = node.get("nodeId")
            if not isinstance(node_id, str) or node_id in nodes:
                raise ValueError("clean Tree node IDs must be present and unique")
            nodes[node_id] = node
    locked_ids = tuple(sorted(document_ids))
    if locked_ids != EXPECTED_DOCUMENT_IDS:
        raise ValueError("v5 materialization requires the locked corpus")
    return nodes, locked_ids


def _evidence_nodes(
    candidate: GraphEntity | GraphRelation,
    nodes: dict[str, dict[str, object]],
) -> tuple[str, ...]:
    result: set[str] = set()
    for evidence in candidate.evidence:
        node = nodes.get(evidence.node_id)
        text = None if node is None else node.get("normalizedText")
        if not isinstance(text, str) or evidence.quote not in text:
            raise ValueError("v5 reviewed candidate evidence is not verbatim in clean Tree")
        result.add(evidence.node_id)
    return tuple(sorted(result))


def _node_document(node_id: str, nodes: dict[str, dict[str, object]]) -> str:
    node = nodes[node_id]
    document_id = node.get("documentId")
    if not isinstance(document_id, str):
        parts = node_id.split(":", 2)
        if len(parts) < 2 or parts[0] != "node":
            raise ValueError("v5 evidence node has no document provenance")
        document_id = parts[1]
    return document_id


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


def _candidate_paths(
    repository_root: Path, candidate_manifest_path: Path
) -> tuple[Path, Path, Path, Path, Path]:
    root = repository_root.resolve()
    manifest_path = candidate_manifest_path.resolve()
    runs = (root / "data/graph_extraction/bookrag-v5/er-runs").resolve()
    if manifest_path.name != "candidate-manifest.json" or manifest_path.parent.parent != runs:
        raise ValueError("v5 candidate manifest must be a direct experiment run artifact")
    run = manifest_path.parent
    review = run / "review"
    return (
        manifest_path,
        run / "graph-v5-candidate.json",
        run / "entity-tree-mapping-v5-candidate.json",
        review / "entity-candidates.json",
        review / "relation-candidates.json",
    )


def materialize_gradient_reviewed_candidate(
    *,
    repository_root: Path,
    candidate_manifest_path: Path,
) -> GradientReviewedCandidateManifest:
    root = repository_root.resolve()
    tree_path = root / "data/processed/clean-tree-v1-1.json"
    manifest_path, graph_path, mapping_path, entity_path, relation_path = _candidate_paths(
        root, candidate_manifest_path
    )
    review_directory = manifest_path.parent / "review"
    final_review_path = review_directory / "final-review.json"
    required = (
        tree_path,
        manifest_path,
        graph_path,
        mapping_path,
        entity_path,
        relation_path,
        final_review_path,
    )
    if any(not path.is_file() for path in required):
        raise ValueError("v5 reviewed materialization is missing a required source artifact")

    candidate_manifest = json.loads(manifest_path.read_bytes())
    expected_hashes = candidate_manifest.get("artifactSha256")
    if (
        candidate_manifest.get("status") != "CANDIDATE_READY_FOR_REVIEW"
        or candidate_manifest.get("reviewStatus") != "UNREVIEWED"
        or not isinstance(expected_hashes, dict)
        or expected_hashes.get(graph_path.name) != _sha256(graph_path)
        or expected_hashes.get(mapping_path.name) != _sha256(mapping_path)
    ):
        raise ValueError("v5 candidate manifest provenance is inconsistent")

    nodes, document_ids = _tree_nodes(tree_path)
    tree_hash = _sha256(tree_path)
    source_graph = EntityGraph.model_validate_json(graph_path.read_bytes())
    source_mapping = TreeMappingArtifact.model_validate_json(mapping_path.read_bytes())
    entity_set = EntityCandidateSet.model_validate_json(entity_path.read_bytes())
    relation_set = RelationCandidateSet.model_validate_json(relation_path.read_bytes())
    review = GraphReviewManifest.model_validate_json(final_review_path.read_bytes())
    if (
        source_graph.schema_version != "5.0"
        or source_mapping.schema_version != "5.0"
        or source_graph.clean_tree_sha256 != tree_hash
        or source_mapping.clean_tree_sha256 != tree_hash
        or entity_set.clean_tree_sha256 != tree_hash
        or relation_set.clean_tree_sha256 != tree_hash
        or review.clean_tree_sha256 != tree_hash
        or relation_set.entity_candidates_sha256 != _sha256(entity_path)
        or review.entity_candidates_sha256 != _sha256(entity_path)
        or review.relation_candidates_sha256 != _sha256(relation_path)
    ):
        raise ValueError("v5 review sources do not share exact provenance")

    graph_entities = {entity.entity_id: entity for entity in source_graph.entities}
    candidate_entities = {
        candidate.entity.entity_id: candidate.entity for candidate in entity_set.candidates
    }
    graph_relations = {relation.relation_id: relation for relation in source_graph.relations}
    candidate_relations = {
        candidate.relation.relation_id: candidate.relation
        for candidate in relation_set.candidates
    }
    if graph_entities != candidate_entities or graph_relations != candidate_relations:
        raise ValueError("v5 review sources differ from the candidate graph")
    validate_review_coverage(
        review,
        entity_candidate_ids=set(graph_entities),
        relation_candidate_ids=set(graph_relations),
    )
    decisions = {
        (decision.candidate_kind, decision.candidate_id): decision
        for decision in review.decisions
    }

    entity_mapping = {item.entity_id: item for item in source_mapping.entity_mappings}
    relation_mapping = {item.relation_id: item for item in source_mapping.relation_mappings}
    if (
        len(entity_mapping) != len(source_mapping.entity_mappings)
        or set(entity_mapping) != set(graph_entities)
        or len(relation_mapping) != len(source_mapping.relation_mappings)
        or set(relation_mapping) != set(graph_relations)
    ):
        raise ValueError("v5 candidate mapping does not exactly cover the graph")

    approved_entities: dict[str, GraphEntity] = {}
    unresolved: list[UnresolvedCandidate] = []
    entity_documents: dict[str, str] = {}
    rejected_entity_count = 0
    for entity_id, entity in sorted(graph_entities.items()):
        evidence_nodes = _evidence_nodes(entity, nodes)
        if set(entity_mapping[entity_id].supporting_node_ids) != set(evidence_nodes):
            raise ValueError("v5 entity mapping differs from evidence provenance")
        evidence_documents = {_node_document(node_id, nodes) for node_id in evidence_nodes}
        if len(evidence_documents) != 1:
            raise ValueError("v5 entity evidence crosses logical documents")
        entity_documents[entity_id] = next(iter(evidence_documents))
        decision = decisions[(CandidateKind.ENTITY, entity_id)]
        if decision.decision is DecisionStatus.REJECTED:
            rejected_entity_count += 1
            unresolved.append(
                UnresolvedCandidate(
                    candidate_kind=CandidateKind.ENTITY,
                    candidate_id=entity_id,
                    reason_code=decision.reason_code,
                    reason=decision.reason,
                )
            )
            continue
        approved_entities[entity_id] = entity.model_copy(
            update={"review_status": ReviewStatus.APPROVED}
        )

    approved_document_ids = {
        entity_documents[entity_id]
        for entity_id, entity in approved_entities.items()
        if entity.entity_type is EntityType.DOCUMENT
    }
    if tuple(sorted(approved_document_ids)) != EXPECTED_DOCUMENT_IDS or sum(
        entity.entity_type is EntityType.DOCUMENT for entity in approved_entities.values()
    ) != len(EXPECTED_DOCUMENT_IDS):
        raise ValueError("v5 review must approve exactly one DOCUMENT per locked source")
    required_provision_nodes = {
        node_id
        for node_id, node in nodes.items()
        if node.get("nodeType") in {"ARTICLE", "CLAUSE", "POINT"}
    }
    approved_provision_nodes: Counter[str] = Counter()
    for entity in approved_entities.values():
        if entity.entity_type is not EntityType.PROVISION:
            continue
        evidence_nodes = _evidence_nodes(entity, nodes)
        if len(evidence_nodes) != 1:
            raise ValueError("v5 review requires one approved PROVISION per legal Tree node")
        approved_provision_nodes[evidence_nodes[0]] += 1
    if set(approved_provision_nodes) != required_provision_nodes or any(
        count != 1 for count in approved_provision_nodes.values()
    ):
        raise ValueError("v5 review requires one approved PROVISION per legal Tree node")

    approved_relations: list[GraphRelation] = []
    rejected_relation_count = 0
    ownership_counts: Counter[str] = Counter()
    for relation_id, relation in sorted(graph_relations.items()):
        evidence_nodes = _evidence_nodes(relation, nodes)
        if set(relation_mapping[relation_id].supporting_node_ids) != set(evidence_nodes):
            raise ValueError("v5 relation mapping differs from evidence provenance")
        decision = decisions[(CandidateKind.RELATION, relation_id)]
        if decision.decision is DecisionStatus.REJECTED:
            rejected_relation_count += 1
            unresolved.append(
                UnresolvedCandidate(
                    candidate_kind=CandidateKind.RELATION,
                    candidate_id=relation_id,
                    reason_code=decision.reason_code,
                    reason=decision.reason,
                )
            )
            continue
        if (
            relation.source_entity_id not in approved_entities
            or relation.target_entity_id not in approved_entities
        ):
            raise ValueError("approved relation has a rejected endpoint")
        source = approved_entities[relation.source_entity_id]
        target = approved_entities[relation.target_entity_id]
        if (source.entity_type, target.entity_type) != relation_endpoint_types(
            relation.relation_type
        ):
            raise ValueError("v5 approved relation violates endpoint types")
        if relation.relation_type is RelationType.MAPPED_TO:
            if entity_documents[source.entity_id] != entity_documents[target.entity_id]:
                raise ValueError("v5 approved ownership crosses logical documents")
            ownership_counts[source.entity_id] += 1
        approved_relations.append(
            relation.model_copy(update={"review_status": ReviewStatus.APPROVED})
        )
    if any(count != 1 for count in ownership_counts.values()):
        raise ValueError("v5 reviewed candidate has duplicate ownership")

    connected_ids = {
        endpoint
        for relation in approved_relations
        if is_traversable_relation(relation.relation_type)
        for endpoint in (relation.source_entity_id, relation.target_entity_id)
    }
    final_entities = tuple(
        entity.model_copy(
            update={
                "participation_status": (
                    EntityParticipationStatus.SEMANTIC_CONNECTED
                    if entity_id in connected_ids
                    else EntityParticipationStatus.RETRIEVAL_ONLY
                )
            }
        )
        for entity_id, entity in sorted(approved_entities.items())
    )
    final_relations = tuple(sorted(approved_relations, key=lambda item: item.relation_id))
    reviewed_graph = EntityGraph(
        schema_version="5.0",
        clean_tree_sha256=tree_hash,
        entities=final_entities,
        relations=final_relations,
    )
    reviewed_mapping = TreeMappingArtifact(
        schema_version="5.0",
        clean_tree_sha256=tree_hash,
        entity_mapping_count=len(final_entities),
        relation_mapping_count=len(final_relations),
        entity_mappings=tuple(entity_mapping[entity.entity_id] for entity in final_entities),
        relation_mappings=tuple(
            relation_mapping[relation.relation_id] for relation in final_relations
        ),
    )
    final_review_hash = _sha256(final_review_path)
    redirects = EntityRedirectMap(
        schema_version="5.0",
        source_graph_sha256=_sha256(graph_path),
        final_review_sha256=final_review_hash,
        redirects=(),
    )
    canonical_entities = CanonicalEntitySet(
        schema_version="5.0",
        clean_tree_sha256=tree_hash,
        source_graph_sha256=_sha256(graph_path),
        final_review_sha256=final_review_hash,
        entities=final_entities,
        rejected_entity_ids=tuple(sorted(set(graph_entities) - set(approved_entities))),
        ambiguous_phrases=_ambiguous_phrases(final_entities),
    )
    unresolved_report = GraphUnresolvedReport(
        schema_version="5.0",
        clean_tree_sha256=tree_hash,
        unresolved_count=len(unresolved),
        items=tuple(
            sorted(unresolved, key=lambda item: (item.candidate_kind.value, item.candidate_id))
        ),
    )
    output_values: dict[str, ContractModel] = {
        "reviewed-graph-v5.json": reviewed_graph,
        "reviewed-mapping-v5.json": reviewed_mapping,
        "entity-redirects-v5.json": redirects,
        "canonical-entities-v5-reviewed.json": canonical_entities,
        "review-unresolved-v5.json": unresolved_report,
    }
    output_hashes: dict[str, str] = {}
    for name, value in output_values.items():
        content = json_bytes(value.model_dump(mode="json", by_alias=True))
        output_path = review_directory / name
        write_immutable(output_path, content)
        output_hashes[name] = hashlib.sha256(content).hexdigest()

    projected_relation_set = RelationCandidateSet(
        schema_version="2.0",
        clean_tree_sha256=relation_set.clean_tree_sha256,
        canonical_entity_set_sha256=output_hashes["canonical-entities-v5-reviewed.json"],
        extraction_report_sha256=relation_set.extraction_report_sha256,
        model_name=relation_set.model_name,
        prompt_version=relation_set.prompt_version,
        source_context_count=relation_set.source_context_count,
        raw_candidate_count=relation_set.raw_candidate_count,
        candidate_count=relation_set.candidate_count,
        candidates=relation_set.candidates,
    )
    projected_relation_bytes = json_bytes(
        projected_relation_set.model_dump(mode="json", by_alias=True)
    )
    projected_relation_path = review_directory / "relation-candidates-v5-reviewed-entities.json"
    write_immutable(projected_relation_path, projected_relation_bytes)
    projected_relation_hash = hashlib.sha256(projected_relation_bytes).hexdigest()
    projected_relation_review = GraphReviewManifest(
        schema_version="2.0",
        clean_tree_sha256=review.clean_tree_sha256,
        canonical_entity_set_sha256=output_hashes["canonical-entities-v5-reviewed.json"],
        relation_candidates_sha256=projected_relation_hash,
        assistant_report_sha256=review.assistant_report_sha256,
        review_overrides_sha256=review.review_overrides_sha256,
        assistant_model_names=review.assistant_model_names,
        assistant_prompt_version=review.assistant_prompt_version,
        review_method=review.review_method,
        review_policy_version="graph-review-v5-relation-projection",
        reviewer=review.reviewer,
        decisions=tuple(
            decision
            for decision in review.decisions
            if decision.candidate_kind is CandidateKind.RELATION
        ),
    )
    projected_review_bytes = json_bytes(
        projected_relation_review.model_dump(mode="json", by_alias=True)
    )
    projected_review_path = review_directory / "relation-review-v5-projection.json"
    write_immutable(projected_review_path, projected_review_bytes)
    projected_review_hash = hashlib.sha256(projected_review_bytes).hexdigest()

    provisions = {
        entity.entity_id for entity in final_entities if entity.entity_type is EntityType.PROVISION
    }
    ownership_gaps = tuple(sorted(provisions - set(ownership_counts)))
    manifest = GradientReviewedCandidateManifest(
        clean_tree_sha256=tree_hash,
        candidate_manifest_sha256=_sha256(manifest_path),
        source_graph_sha256=_sha256(graph_path),
        source_mapping_sha256=_sha256(mapping_path),
        entity_candidates_sha256=_sha256(entity_path),
        relation_candidates_sha256=_sha256(relation_path),
        final_review_sha256=final_review_hash,
        graph_sha256=output_hashes["reviewed-graph-v5.json"],
        mapping_sha256=output_hashes["reviewed-mapping-v5.json"],
        redirects_sha256=output_hashes["entity-redirects-v5.json"],
        canonical_entities_sha256=output_hashes["canonical-entities-v5-reviewed.json"],
        projected_relation_candidates_sha256=projected_relation_hash,
        projected_relation_review_sha256=projected_review_hash,
        unresolved_sha256=output_hashes["review-unresolved-v5.json"],
        document_ids=document_ids,
        entity_candidate_count=len(graph_entities),
        relation_candidate_count=len(graph_relations),
        approved_entity_count=len(final_entities),
        approved_relation_count=len(final_relations),
        rejected_entity_count=rejected_entity_count,
        rejected_relation_count=rejected_relation_count,
        unresolved_count=len(unresolved),
        semantic_connected_entity_count=len(connected_ids),
        retrieval_only_entity_count=len(final_entities) - len(connected_ids),
        ownership_gap_entity_ids=ownership_gaps,
    )
    write_immutable(
        review_directory / "reviewed-candidate.manifest.json",
        json_bytes(manifest.model_dump(mode="json", by_alias=True)),
    )
    return manifest


__all__ = [
    "GradientReviewedCandidateManifest",
    "materialize_gradient_reviewed_candidate",
]
