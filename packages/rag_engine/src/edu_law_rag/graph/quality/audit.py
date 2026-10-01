from __future__ import annotations

import hashlib
import json
import unicodedata
from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any, Literal

import networkx as nx
from pydantic import Field

from edu_law_rag.graph.models import (
    EntityGraph,
    EntityType,
    GraphEntity,
    GraphRelation,
    RelationLayer,
    RelationType,
    load_entity_graph,
    relation_layer,
)
from edu_law_rag.graph.publication.builder import GraphBuildManifest, TreeMappingArtifact
from edu_law_rag.graph.publication.gradient_publish import GradientV5PublicationManifest
from edu_law_rag.graph.publication.isolate_repair import IsolateRepairPublicationManifest
from edu_law_rag.graph.publication.ownership_repair import OwnershipRepairPublicationManifest
from edu_law_rag.graph.publication.review_patch import ReviewPatchManifest
from edu_law_rag.graph.publication.selective_cleanup import SelectiveIsolateCleanupManifest
from edu_law_rag.retrieval.contracts import ContractModel

QualityPublicationManifest = (
    GraphBuildManifest
    | IsolateRepairPublicationManifest
    | OwnershipRepairPublicationManifest
    | SelectiveIsolateCleanupManifest
    | ReviewPatchManifest
    | GradientV5PublicationManifest
)


class TreeQualitySummary(ContractModel):
    document_count: int = Field(ge=0)
    node_count: int = Field(ge=0)
    node_type_counts: dict[str, int]
    review_status_counts: dict[str, int]
    root_count: int = Field(ge=0)
    weak_component_count: int = Field(ge=0)
    component_size_distribution: tuple[int, ...]
    leaf_node_count: int = Field(ge=0)
    isolated_node_count: int = Field(ge=0)
    orphan_node_count: int = Field(ge=0)
    orphan_node_ids: tuple[str, ...]
    unreachable_node_count: int = Field(ge=0)
    unreachable_node_ids: tuple[str, ...]
    cycle_count: int = Field(ge=0)
    duplicate_node_id_count: int = Field(ge=0)
    empty_normalized_text_count: int = Field(ge=0)
    is_structurally_valid: bool


class AliasCollision(ContractModel):
    normalized_phrase: str = Field(min_length=1)
    entity_ids: tuple[str, ...] = Field(min_length=2)
    entity_types: tuple[str, ...] = Field(min_length=1)


class GraphQualitySummary(ContractModel):
    entity_count: int = Field(ge=0)
    relation_count: int = Field(ge=0)
    entity_type_counts: dict[str, int]
    relation_type_counts: dict[str, int]
    full_isolated_entity_count: int = Field(ge=0)
    full_isolated_entity_type_counts: dict[str, int]
    full_isolated_entity_ids: tuple[str, ...]
    semantic_isolated_entity_count: int = Field(ge=0)
    semantic_isolated_entity_type_counts: dict[str, int]
    semantic_isolated_entity_ids: tuple[str, ...]
    structural_only_entity_count: int = Field(ge=0)
    structural_only_entity_type_counts: dict[str, int]
    structural_only_entity_ids: tuple[str, ...]
    full_component_size_distribution: tuple[int, ...]
    semantic_component_size_distribution: tuple[int, ...]
    full_largest_component_share: float = Field(ge=0, le=1)
    semantic_largest_component_share: float = Field(ge=0, le=1)
    provision_count: int = Field(ge=0)
    mapped_provision_count: int = Field(ge=0)
    missing_mapped_to_provision_count: int = Field(ge=0)
    missing_mapped_to_provision_ids: tuple[str, ...]
    multiple_mapped_to_provision_count: int = Field(ge=0)
    multiple_mapped_to_provision_ids: tuple[str, ...]
    mismatched_mapped_to_provision_count: int = Field(ge=0)
    mismatched_mapped_to_provision_ids: tuple[str, ...]
    is_provision_ownership_complete: bool
    alias_collision_count: int = Field(ge=0)
    entities_in_alias_collisions: int = Field(ge=0)
    alias_collisions: tuple[AliasCollision, ...]


class MappingQualitySummary(ContractModel):
    entity_mapping_count: int = Field(ge=0)
    relation_mapping_count: int = Field(ge=0)
    unmapped_entity_count: int = Field(ge=0)
    unmapped_entity_ids: tuple[str, ...]
    unmapped_relation_count: int = Field(ge=0)
    unmapped_relation_ids: tuple[str, ...]
    duplicate_mapping_count: int = Field(ge=0)
    duplicate_mapping_ids: tuple[str, ...]
    unknown_graph_identity_count: int = Field(ge=0)
    unknown_graph_identity_ids: tuple[str, ...]
    unknown_tree_node_count: int = Field(ge=0)
    unknown_tree_node_ids: tuple[str, ...]
    evidence_mismatch_count: int = Field(ge=0)
    evidence_mismatch_ids: tuple[str, ...]
    is_consistent: bool


class ProcessedArtifactHashes(ContractModel):
    clean_tree_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    graph_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    mapping_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    manifest_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


class ArtifactIntegritySummary(ContractModel):
    tree_hash_reference_mismatch_fields: tuple[str, ...]
    artifact_hash_mismatch_fields: tuple[str, ...]
    count_mismatch_fields: tuple[str, ...]
    document_ids_match: bool
    is_consistent: bool


class ProcessedArtifactQualityReport(ContractModel):
    schema_version: str = "1.0"
    status: Literal["PASS", "FAIL"]
    hashes: ProcessedArtifactHashes
    tree: TreeQualitySummary
    graph: GraphQualitySummary
    mapping: MappingQualitySummary
    integrity: ArtifactIntegritySummary


def _objects(value: object, *, field_name: str) -> tuple[Mapping[str, Any], ...]:
    if not isinstance(value, Sequence) or isinstance(value, (str, bytes)):
        raise ValueError(f"{field_name} must be a JSON array")
    if not all(isinstance(item, Mapping) for item in value):
        raise ValueError(f"{field_name} must contain JSON objects")
    return tuple(value)


def _required_text(item: Mapping[str, Any], field_name: str) -> str:
    value = item.get(field_name)
    if not isinstance(value, str) or not value:
        raise ValueError(f"{field_name} must be a non-empty string")
    return value


def analyze_clean_tree(payload: Mapping[str, Any]) -> TreeQualitySummary:
    documents = _objects(payload.get("documents"), field_name="documents")
    nodes = tuple(
        node
        for document in documents
        for node in _objects(document.get("nodes"), field_name="document.nodes")
    )
    node_ids = tuple(_required_text(node, "nodeId") for node in nodes)
    known_node_ids = set(node_ids)
    duplicate_node_id_count = len(node_ids) - len(known_node_ids)
    parent_by_node: dict[str, str | None] = {}
    for node, node_id in zip(nodes, node_ids, strict=True):
        parent = node.get("parentNodeId")
        if parent is not None and not isinstance(parent, str):
            raise ValueError("parentNodeId must be a string or null")
        parent_by_node[node_id] = parent

    roots = tuple(sorted(node_id for node_id, parent in parent_by_node.items() if parent is None))
    orphan_ids = tuple(
        sorted(
            node_id
            for node_id, parent in parent_by_node.items()
            if parent is not None and parent not in known_node_ids
        )
    )
    network = nx.DiGraph()
    network.add_nodes_from(known_node_ids)
    network.add_edges_from(
        (parent, node_id)
        for node_id, parent in parent_by_node.items()
        if parent is not None and parent in known_node_ids
    )
    reachable: set[str] = set()
    for root_id in roots:
        reachable.add(root_id)
        reachable.update(nx.descendants(network, root_id))
    unreachable_ids = tuple(sorted(known_node_ids - reachable))
    component_sizes = tuple(
        sorted(
            (len(component) for component in nx.weakly_connected_components(network)),
            reverse=True,
        )
    )
    cycle_count = sum(1 for _ in nx.simple_cycles(network))
    empty_text_count = sum(
        not isinstance(node.get("normalizedText"), str)
        or not str(node.get("normalizedText")).strip()
        for node in nodes
    )
    structurally_valid = not any(
        (
            duplicate_node_id_count,
            len(orphan_ids),
            len(unreachable_ids),
            cycle_count,
            empty_text_count,
        )
    )
    return TreeQualitySummary(
        document_count=len(documents),
        node_count=len(nodes),
        node_type_counts=dict(
            sorted(Counter(_required_text(node, "nodeType") for node in nodes).items())
        ),
        review_status_counts=dict(
            sorted(Counter(_required_text(node, "reviewStatus") for node in nodes).items())
        ),
        root_count=len(roots),
        weak_component_count=len(component_sizes),
        component_size_distribution=component_sizes,
        leaf_node_count=sum(network.out_degree(node_id) == 0 for node_id in network),
        isolated_node_count=nx.number_of_isolates(network),
        orphan_node_count=len(orphan_ids),
        orphan_node_ids=orphan_ids,
        unreachable_node_count=len(unreachable_ids),
        unreachable_node_ids=unreachable_ids,
        cycle_count=cycle_count,
        duplicate_node_id_count=duplicate_node_id_count,
        empty_normalized_text_count=empty_text_count,
        is_structurally_valid=structurally_valid,
    )


def _component_sizes(network: nx.Graph) -> tuple[int, ...]:
    return tuple(
        sorted((len(component) for component in nx.connected_components(network)), reverse=True)
    )


def _entity_type_counts(graph: EntityGraph, entity_ids: Sequence[str]) -> dict[str, int]:
    entity_type_by_id = {entity.entity_id: entity.entity_type.value for entity in graph.entities}
    return dict(sorted(Counter(entity_type_by_id[entity_id] for entity_id in entity_ids).items()))


def _normalize_resolver_phrase(value: str) -> str:
    return " ".join(unicodedata.normalize("NFC", value).casefold().split())


def _find_alias_collisions(graph: EntityGraph) -> tuple[AliasCollision, ...]:
    entity_ids_by_phrase: defaultdict[str, set[str]] = defaultdict(set)
    entity_type_by_id = {entity.entity_id: entity.entity_type.value for entity in graph.entities}
    for entity in graph.entities:
        for phrase in {entity.canonical_name, *entity.aliases}:
            normalized = _normalize_resolver_phrase(phrase)
            if normalized:
                entity_ids_by_phrase[normalized].add(entity.entity_id)

    return tuple(
        AliasCollision(
            normalized_phrase=phrase,
            entity_ids=tuple(sorted(entity_ids)),
            entity_types=tuple(sorted({entity_type_by_id[entity_id] for entity_id in entity_ids})),
        )
        for phrase, entity_ids in sorted(entity_ids_by_phrase.items())
        if len(entity_ids) > 1
    )


def _evidence_document_ids(entity: GraphEntity) -> set[str]:
    document_ids: set[str] = set()
    for evidence in entity.evidence:
        parts = evidence.node_id.split(":", 2)
        if len(parts) >= 2 and parts[0] == "node" and parts[1]:
            document_ids.add(parts[1])
    return document_ids


def analyze_entity_graph_quality(graph: EntityGraph) -> GraphQualitySummary:
    full_network = nx.Graph()
    semantic_network = nx.Graph()
    entity_ids = tuple(entity.entity_id for entity in graph.entities)
    full_network.add_nodes_from(entity_ids)
    semantic_network.add_nodes_from(entity_ids)

    for relation in graph.relations:
        endpoints = (relation.source_entity_id, relation.target_entity_id)
        full_network.add_edge(*endpoints)
        if relation_layer(relation.relation_type) is RelationLayer.SEMANTIC:
            semantic_network.add_edge(*endpoints)

    full_isolated_ids = tuple(sorted(nx.isolates(full_network)))
    semantic_isolated_ids = tuple(sorted(nx.isolates(semantic_network)))
    structural_only_ids = tuple(sorted(set(semantic_isolated_ids) - set(full_isolated_ids)))
    full_component_sizes = _component_sizes(full_network)
    semantic_component_sizes = _component_sizes(semantic_network)
    alias_collisions = _find_alias_collisions(graph)
    colliding_entity_ids = {
        entity_id for collision in alias_collisions for entity_id in collision.entity_ids
    }
    entities_by_id = {entity.entity_id: entity for entity in graph.entities}
    provisions = tuple(
        entity for entity in graph.entities if entity.entity_type is EntityType.PROVISION
    )
    mapped_to_by_provision: dict[str, list[GraphRelation]] = defaultdict(list)
    for relation in graph.relations:
        if relation.relation_type is RelationType.MAPPED_TO:
            mapped_to_by_provision[relation.source_entity_id].append(relation)
    missing_mapped_to_ids = tuple(
        sorted(
            provision.entity_id
            for provision in provisions
            if not mapped_to_by_provision[provision.entity_id]
        )
    )
    multiple_mapped_to_ids = tuple(
        sorted(
            provision.entity_id
            for provision in provisions
            if len(mapped_to_by_provision[provision.entity_id]) > 1
        )
    )
    mismatched_mapped_to_ids: list[str] = []
    for provision in provisions:
        relations = mapped_to_by_provision[provision.entity_id]
        if len(relations) != 1:
            continue
        target = entities_by_id[relations[0].target_entity_id]
        if _evidence_document_ids(provision).isdisjoint(_evidence_document_ids(target)):
            mismatched_mapped_to_ids.append(provision.entity_id)
    mismatched_mapped_to = tuple(sorted(mismatched_mapped_to_ids))
    entity_count = len(graph.entities)

    return GraphQualitySummary(
        entity_count=entity_count,
        relation_count=len(graph.relations),
        entity_type_counts=dict(
            sorted(Counter(entity.entity_type.value for entity in graph.entities).items())
        ),
        relation_type_counts=dict(
            sorted(Counter(relation.relation_type.value for relation in graph.relations).items())
        ),
        full_isolated_entity_count=len(full_isolated_ids),
        full_isolated_entity_type_counts=_entity_type_counts(graph, full_isolated_ids),
        full_isolated_entity_ids=full_isolated_ids,
        semantic_isolated_entity_count=len(semantic_isolated_ids),
        semantic_isolated_entity_type_counts=_entity_type_counts(graph, semantic_isolated_ids),
        semantic_isolated_entity_ids=semantic_isolated_ids,
        structural_only_entity_count=len(structural_only_ids),
        structural_only_entity_type_counts=_entity_type_counts(graph, structural_only_ids),
        structural_only_entity_ids=structural_only_ids,
        full_component_size_distribution=full_component_sizes,
        semantic_component_size_distribution=semantic_component_sizes,
        full_largest_component_share=(
            full_component_sizes[0] / entity_count if entity_count else 0
        ),
        semantic_largest_component_share=(
            semantic_component_sizes[0] / entity_count if entity_count else 0
        ),
        provision_count=len(provisions),
        mapped_provision_count=sum(
            len(mapped_to_by_provision[provision.entity_id]) == 1 for provision in provisions
        ),
        missing_mapped_to_provision_count=len(missing_mapped_to_ids),
        missing_mapped_to_provision_ids=missing_mapped_to_ids,
        multiple_mapped_to_provision_count=len(multiple_mapped_to_ids),
        multiple_mapped_to_provision_ids=multiple_mapped_to_ids,
        mismatched_mapped_to_provision_count=len(mismatched_mapped_to),
        mismatched_mapped_to_provision_ids=mismatched_mapped_to,
        is_provision_ownership_complete=not (
            missing_mapped_to_ids or multiple_mapped_to_ids or mismatched_mapped_to
        ),
        alias_collision_count=len(alias_collisions),
        entities_in_alias_collisions=len(colliding_entity_ids),
        alias_collisions=alias_collisions,
    )


def _duplicate_ids(values: Sequence[str]) -> tuple[str, ...]:
    counts = Counter(values)
    return tuple(sorted(value for value, count in counts.items() if count > 1))


def analyze_tree_mapping_quality(
    graph: EntityGraph,
    mapping: TreeMappingArtifact,
    *,
    known_tree_node_ids: set[str],
) -> MappingQualitySummary:
    graph_entity_ids = {entity.entity_id for entity in graph.entities}
    graph_relation_ids = {relation.relation_id for relation in graph.relations}
    mapped_entity_ids = tuple(item.entity_id for item in mapping.entity_mappings)
    mapped_relation_ids = tuple(item.relation_id for item in mapping.relation_mappings)
    mapped_entity_id_set = set(mapped_entity_ids)
    mapped_relation_id_set = set(mapped_relation_ids)

    duplicate_ids = tuple(
        [f"ENTITY:{value}" for value in _duplicate_ids(mapped_entity_ids)]
        + [f"RELATION:{value}" for value in _duplicate_ids(mapped_relation_ids)]
    )
    unknown_identity_ids = tuple(
        sorted(
            [f"ENTITY:{value}" for value in mapped_entity_id_set - graph_entity_ids]
            + [f"RELATION:{value}" for value in mapped_relation_id_set - graph_relation_ids]
        )
    )
    referenced_tree_node_ids = {
        node_id for item in mapping.entity_mappings for node_id in item.supporting_node_ids
    } | {node_id for item in mapping.relation_mappings for node_id in item.supporting_node_ids}
    unknown_tree_node_ids = tuple(sorted(referenced_tree_node_ids - known_tree_node_ids))
    expected_entity_evidence = {
        entity.entity_id: {evidence.node_id for evidence in entity.evidence}
        for entity in graph.entities
    }
    expected_relation_evidence = {
        relation.relation_id: {evidence.node_id for evidence in relation.evidence}
        for relation in graph.relations
    }
    evidence_mismatch_ids = tuple(
        sorted(
            {
                item.entity_id
                for item in mapping.entity_mappings
                if item.entity_id in expected_entity_evidence
                and set(item.supporting_node_ids) != expected_entity_evidence[item.entity_id]
            }
            | {
                item.relation_id
                for item in mapping.relation_mappings
                if item.relation_id in expected_relation_evidence
                and set(item.supporting_node_ids) != expected_relation_evidence[item.relation_id]
            }
        )
    )
    unmapped_entity_ids = tuple(sorted(graph_entity_ids - mapped_entity_id_set))
    unmapped_relation_ids = tuple(sorted(graph_relation_ids - mapped_relation_id_set))
    is_consistent = not any(
        (
            len(unmapped_entity_ids),
            len(unmapped_relation_ids),
            len(duplicate_ids),
            len(unknown_identity_ids),
            len(unknown_tree_node_ids),
            len(evidence_mismatch_ids),
        )
    )

    return MappingQualitySummary(
        entity_mapping_count=len(mapping.entity_mappings),
        relation_mapping_count=len(mapping.relation_mappings),
        unmapped_entity_count=len(unmapped_entity_ids),
        unmapped_entity_ids=unmapped_entity_ids,
        unmapped_relation_count=len(unmapped_relation_ids),
        unmapped_relation_ids=unmapped_relation_ids,
        duplicate_mapping_count=len(duplicate_ids),
        duplicate_mapping_ids=duplicate_ids,
        unknown_graph_identity_count=len(unknown_identity_ids),
        unknown_graph_identity_ids=unknown_identity_ids,
        unknown_tree_node_count=len(unknown_tree_node_ids),
        unknown_tree_node_ids=unknown_tree_node_ids,
        evidence_mismatch_count=len(evidence_mismatch_ids),
        evidence_mismatch_ids=evidence_mismatch_ids,
        is_consistent=is_consistent,
    )


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _assert_processed_artifact_paths(
    *,
    repository_root: Path,
    clean_tree_path: Path,
    graph_path: Path,
    mapping_path: Path,
    manifest_path: Path,
    output_path: Path,
) -> None:
    processed_root = repository_root / "data/processed"
    legacy_root = repository_root / "output/archives/legacy-processed"
    expected_sources = {
        (
            processed_root / "clean-tree-v1-1.json",
            processed_root / "clean-graph-v4-2.json",
            processed_root / "entity-tree-mapping-v4-2.json",
            processed_root / "review-correction-v4-2.manifest.json",
        ),
        (
            legacy_root / "clean-tree.json",
            legacy_root / "clean-graph.json",
            legacy_root / "entity-tree-mapping.json",
            legacy_root / "clean-graph.manifest.json",
        ),
        (
            legacy_root / "clean-tree.json",
            legacy_root / "clean-graph-v2.json",
            legacy_root / "entity-tree-mapping-v2.json",
            legacy_root / "clean-graph-v2.manifest.json",
        ),
        (
            legacy_root / "clean-tree.json",
            legacy_root / "clean-graph-v3.json",
            legacy_root / "entity-tree-mapping-v3.json",
            legacy_root / "clean-graph-v3.manifest.json",
        ),
        (
            legacy_root / "clean-tree.json",
            legacy_root / "clean-graph-v4-repaired.json",
            legacy_root / "entity-tree-mapping-v4-repaired.json",
            legacy_root / "isolate-repair-v4.manifest.json",
        ),
        (
            legacy_root / "clean-tree.json",
            legacy_root / "clean-graph-v4-final.json",
            legacy_root / "entity-tree-mapping-v4-final.json",
            legacy_root / "clean-graph-v4-final.manifest.json",
        ),
        (
            legacy_root / "clean-tree.json",
            legacy_root / "clean-graph-v4-1.json",
            legacy_root / "entity-tree-mapping-v4-1.json",
            legacy_root / "selective-isolate-cleanup-v4-1.manifest.json",
        ),
        (
            processed_root / "clean-tree-v1-1.json",
            processed_root / "clean-graph-v5.json",
            processed_root / "entity-tree-mapping-v5.json",
            processed_root / "graph-build-v5.manifest.json",
        ),
    }
    actual_sources = (
        clean_tree_path,
        graph_path,
        mapping_path,
        manifest_path,
    )
    if actual_sources not in expected_sources:
        raise ValueError(
            "quality audit requires a complete published v1, v2, v3, repaired v4, "
            "final v4, selective v4.1, or final v5 set"
        )
    reports_root = repository_root / "data/reports"
    temporary_root = repository_root / "tmp"
    if not (output_path.is_relative_to(reports_root) or output_path.is_relative_to(temporary_root)):
        raise ValueError("quality audit output must be written to data/reports or tmp")


def _load_json_object(path: Path) -> Mapping[str, Any]:
    value: object = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, Mapping):
        raise ValueError(f"{path.name} must contain a JSON object")
    return value


def _tree_identity(
    payload: Mapping[str, Any],
) -> tuple[set[str], tuple[str, ...]]:
    documents = _objects(payload.get("documents"), field_name="documents")
    document_ids = tuple(sorted(_required_text(document, "documentId") for document in documents))
    node_ids = {
        _required_text(node, "nodeId")
        for document in documents
        for node in _objects(document.get("nodes"), field_name="document.nodes")
    }
    return node_ids, document_ids


def _analyze_artifact_integrity(
    *,
    hashes: ProcessedArtifactHashes,
    graph: EntityGraph,
    mapping: TreeMappingArtifact,
    manifest: QualityPublicationManifest,
    document_ids: tuple[str, ...],
) -> ArtifactIntegritySummary:
    tree_hash_mismatches = tuple(
        field_name
        for field_name, value in (
            ("graph.cleanTreeSha256", graph.clean_tree_sha256),
            ("mapping.cleanTreeSha256", mapping.clean_tree_sha256),
            ("manifest.cleanTreeSha256", manifest.clean_tree_sha256),
        )
        if value != hashes.clean_tree_sha256
    )
    artifact_hash_mismatches = tuple(
        field_name
        for field_name, expected, actual in (
            ("manifest.graphSha256", manifest.graph_sha256, hashes.graph_sha256),
            (
                "manifest.mappingSha256",
                manifest.mapping_sha256,
                hashes.mapping_sha256,
            ),
        )
        if expected != actual
    )
    expected_entity_count = (
        manifest.approved_entity_count
        if isinstance(manifest, (GraphBuildManifest, GradientV5PublicationManifest))
        else manifest.entity_count
    )
    expected_relation_count = (
        manifest.approved_relation_count
        if isinstance(manifest, (GraphBuildManifest, GradientV5PublicationManifest))
        else manifest.relation_count
    )
    count_mismatches = tuple(
        field_name
        for field_name, expected, actual in (
            (
                "approvedEntityCount",
                expected_entity_count,
                len(graph.entities),
            ),
            (
                "approvedRelationCount",
                expected_relation_count,
                len(graph.relations),
            ),
            (
                "entityMappingCount",
                mapping.entity_mapping_count,
                len(graph.entities),
            ),
            (
                "relationMappingCount",
                mapping.relation_mapping_count,
                len(graph.relations),
            ),
        )
        if expected != actual
    )
    document_ids_match = manifest.document_ids == document_ids
    return ArtifactIntegritySummary(
        tree_hash_reference_mismatch_fields=tree_hash_mismatches,
        artifact_hash_mismatch_fields=artifact_hash_mismatches,
        count_mismatch_fields=count_mismatches,
        document_ids_match=document_ids_match,
        is_consistent=not any(
            (
                len(tree_hash_mismatches),
                len(artifact_hash_mismatches),
                len(count_mismatches),
                not document_ids_match,
            )
        ),
    )


def build_processed_artifact_quality_report(
    *,
    clean_tree_path: Path,
    graph_path: Path,
    mapping_path: Path,
    manifest_path: Path,
    output_path: Path,
    repository_root: Path,
) -> ProcessedArtifactQualityReport:
    repository_root = repository_root.resolve()
    clean_tree_path = clean_tree_path.resolve()
    graph_path = graph_path.resolve()
    mapping_path = mapping_path.resolve()
    manifest_path = manifest_path.resolve()
    output_path = output_path.resolve()
    _assert_processed_artifact_paths(
        repository_root=repository_root,
        clean_tree_path=clean_tree_path,
        graph_path=graph_path,
        mapping_path=mapping_path,
        manifest_path=manifest_path,
        output_path=output_path,
    )
    tree_payload = _load_json_object(clean_tree_path)
    graph = load_entity_graph(graph_path)
    mapping = TreeMappingArtifact.model_validate_json(mapping_path.read_text(encoding="utf-8"))
    manifest_payload = manifest_path.read_text(encoding="utf-8")
    manifest_object = _load_json_object(manifest_path)
    manifest: QualityPublicationManifest
    if "reviewPatchSha256" in manifest_object:
        manifest = ReviewPatchManifest.model_validate_json(manifest_payload)
    elif "ownershipClosureManifestSha256" in manifest_object:
        manifest = GradientV5PublicationManifest.model_validate_json(manifest_payload)
    elif "cleanupPlanSha256" in manifest_object:
        manifest = SelectiveIsolateCleanupManifest.model_validate_json(manifest_payload)
    elif "ownershipCandidatesSha256" in manifest_object:
        manifest = OwnershipRepairPublicationManifest.model_validate_json(manifest_payload)
    elif "isolateAuditSha256" in manifest_object:
        manifest = IsolateRepairPublicationManifest.model_validate_json(manifest_payload)
    else:
        manifest = GraphBuildManifest.model_validate_json(manifest_payload)
    known_tree_node_ids, document_ids = _tree_identity(tree_payload)
    hashes = ProcessedArtifactHashes(
        clean_tree_sha256=_sha256(clean_tree_path),
        graph_sha256=_sha256(graph_path),
        mapping_sha256=_sha256(mapping_path),
        manifest_sha256=_sha256(manifest_path),
    )
    tree_summary = analyze_clean_tree(tree_payload)
    graph_summary = analyze_entity_graph_quality(graph)
    mapping_summary = analyze_tree_mapping_quality(
        graph, mapping, known_tree_node_ids=known_tree_node_ids
    )
    integrity_summary = _analyze_artifact_integrity(
        hashes=hashes,
        graph=graph,
        mapping=mapping,
        manifest=manifest,
        document_ids=document_ids,
    )
    passed = (
        tree_summary.is_structurally_valid
        and graph_summary.is_provision_ownership_complete
        and mapping_summary.is_consistent
        and integrity_summary.is_consistent
    )
    report = ProcessedArtifactQualityReport(
        status="PASS" if passed else "FAIL",
        hashes=hashes,
        tree=tree_summary,
        graph=graph_summary,
        mapping=mapping_summary,
        integrity=integrity_summary,
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = output_path.with_suffix(output_path.suffix + ".tmp")
    temporary_path.write_text(
        report.model_dump_json(indent=2, by_alias=True) + "\n", encoding="utf-8"
    )
    temporary_path.replace(output_path)
    return report


__all__ = [
    "AliasCollision",
    "ArtifactIntegritySummary",
    "GraphQualitySummary",
    "MappingQualitySummary",
    "ProcessedArtifactHashes",
    "ProcessedArtifactQualityReport",
    "TreeQualitySummary",
    "analyze_clean_tree",
    "analyze_entity_graph_quality",
    "analyze_tree_mapping_quality",
    "build_processed_artifact_quality_report",
]
