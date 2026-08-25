from pathlib import Path

import networkx as nx
import pytest
from edu_law_rag.graph import EntityGraph, load_entity_graph, to_networkx, write_entity_graph

FIXTURE = Path(__file__).parent / "fixtures/entity-graph-v1.json"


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
