from pathlib import Path

import networkx as nx
import pytest
from edu_law_rag.graph.models import (
    EntityGraph,
    EntityParticipationStatus,
    EntityType,
    GraphEntity,
    RelationLayer,
    RelationType,
    ReviewStatus,
    SupportingEvidence,
    VirtualRelationType,
    is_traversable_relation,
    load_entity_graph,
    relation_endpoint_types,
    relation_layer,
    to_networkx,
    write_entity_graph,
)

FIXTURE = next(
    parent / "fixtures/entity-graph-v1.json"
    for parent in Path(__file__).resolve().parents
    if (parent / "fixtures").is_dir()
)


def test_graph_fixture_loads_and_networkx_preserves_cycles() -> None:
    graph = load_entity_graph(FIXTURE)
    network = to_networkx(graph)

    assert isinstance(network, nx.MultiDiGraph)
    assert network.number_of_nodes() == 2
    assert network.number_of_edges() == 2
    assert list(nx.simple_cycles(network))
    assert all(entity.extraction_method == "LLM" for entity in graph.entities)
    assert all(relation.extraction_method == "LLM" for relation in graph.relations)


def test_graph_json_round_trip_is_lossless(tmp_path: Path) -> None:
    expected = load_entity_graph(FIXTURE)
    output = tmp_path / "graph.json"

    write_entity_graph(output, expected)

    assert load_entity_graph(output) == expected


def test_graph_rejects_relation_with_unknown_endpoint() -> None:
    payload = load_entity_graph(FIXTURE).model_dump(mode="json")
    payload["relations"][0]["target_entity_id"] = "entity:missing"

    with pytest.raises(ValueError, match="known entity"):
        EntityGraph.model_validate(payload)


def test_graph_v2_locks_relation_layers_endpoints_and_traversal() -> None:
    assert relation_endpoint_types(RelationType.REGULATES) == (
        EntityType.PROVISION,
        EntityType.LEGAL_CONCEPT,
    )
    assert relation_layer(RelationType.MAPPED_TO) is RelationLayer.STRUCTURAL
    assert relation_layer(RelationType.REGULATES) is RelationLayer.SEMANTIC
    assert is_traversable_relation(RelationType.MAPPED_TO) is False
    assert is_traversable_relation(RelationType.REGULATES) is True
    assert VirtualRelationType.SUPPORTED_BY.value == "SUPPORTED_BY"


def test_active_graph_entity_accepts_v2_participation_status() -> None:
    entity = GraphEntity(
        entity_id="entity:concept:retrieval-only",
        entity_type=EntityType.LEGAL_CONCEPT,
        canonical_name="KhÃ¡i niá»‡m chá»‰ dÃ¹ng truy xuáº¥t",
        evidence=(SupportingEvidence(node_id="node:fixture", quote="Báº±ng chá»©ng"),),
        confidence=1,
        review_status=ReviewStatus.APPROVED,
        model_name="fixture-model",
        prompt_version="fixture-v2",
        participation_status=EntityParticipationStatus.RETRIEVAL_ONLY,
    )

    assert entity.participation_status is EntityParticipationStatus.RETRIEVAL_ONLY
