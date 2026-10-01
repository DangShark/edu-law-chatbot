from pathlib import Path

import pytest
from edu_law_eval.legacy_retrieval.hierarchical.graph_traversal import (
    GraphTraversalConfig,
    GraphTraverser,
    TraversalDirection,
    load_graph_traversal_config,
    load_graph_traverser,
)
from edu_law_rag.graph.models import EntityParticipationStatus, RelationType, load_entity_graph
from pydantic import ValidationError

FIXTURE = next(
    parent / "fixtures/graph-traversal-adversarial-v1.json"
    for parent in Path(__file__).resolve().parents
    if (parent / "fixtures").is_dir()
)


def _config(*, max_hops: int = 2, max_nodes: int = 20) -> GraphTraversalConfig:
    return GraphTraversalConfig(
        graph_path=Path("output/archives/legacy-processed/clean-graph.json"),
        allowed_relations=(RelationType.REFERS_TO,),
        direction=TraversalDirection.OUTGOING,
        max_hops=max_hops,
        max_nodes=max_nodes,
    )


def test_traversal_stops_on_cycle_and_preserves_explanation_path() -> None:
    traverser = GraphTraverser(load_entity_graph(FIXTURE), _config())

    result = traverser.traverse(("entity:provision:a",))

    assert result.visited_entity_ids == (
        "entity:provision:a",
        "entity:provision:b",
        "entity:provision:c",
    )
    assert result.was_truncated is False
    assert result.hits[2].hop == 2
    assert tuple(step.relation_id for step in result.hits[2].path) == (
        "relation:01:a-refers-b",
        "relation:02:b-refers-c",
    )
    assert result.hits[2].path[-1].supporting_node_ids == ("node:b",)


def test_traversal_skips_rejected_edges_entities_and_disallowed_relations() -> None:
    traverser = GraphTraverser(load_entity_graph(FIXTURE), _config(max_hops=1))

    result = traverser.traverse(("entity:provision:a",))

    assert result.visited_entity_ids == (
        "entity:provision:a",
        "entity:provision:b",
    )
    assert "entity:provision:d" not in result.visited_entity_ids
    assert "entity:provision:rejected" not in result.visited_entity_ids
    assert "entity:document:e" not in result.visited_entity_ids


def test_traversal_caps_fan_out_deterministically() -> None:
    graph = load_entity_graph(FIXTURE)
    config = GraphTraversalConfig(
        graph_path=Path("output/archives/legacy-processed/clean-graph.json"),
        allowed_relations=(RelationType.REFERS_TO, RelationType.MAPPED_TO),
        direction=TraversalDirection.OUTGOING,
        max_hops=1,
        max_nodes=2,
    )

    first = GraphTraverser(graph, config).traverse(("entity:provision:a",))
    second = GraphTraverser(graph, config).traverse(("entity:provision:a",))

    assert first == second
    assert first.visited_entity_ids == (
        "entity:provision:a",
        "entity:document:e",
    )
    assert first.was_truncated is True
    assert first.limit_reason == "NODE_LIMIT"


def test_traversal_can_follow_an_approved_edge_in_reverse_with_trace() -> None:
    config = _config(max_hops=1).model_copy(update={"direction": TraversalDirection.INCOMING})

    result = GraphTraverser(load_entity_graph(FIXTURE), config).traverse(("entity:provision:b",))

    assert result.visited_entity_ids == (
        "entity:provision:b",
        "entity:provision:a",
    )
    assert result.hits[1].path[0].direction is TraversalDirection.INCOMING
    assert result.hits[1].path[0].source_entity_id == "entity:provision:a"
    assert result.hits[1].path[0].target_entity_id == "entity:provision:b"


def test_traversal_rejects_unknown_or_unapproved_seed() -> None:
    traverser = GraphTraverser(load_entity_graph(FIXTURE), _config())

    with pytest.raises(ValueError, match="unknown graph entity"):
        traverser.traverse(("entity:missing",))
    with pytest.raises(ValueError, match="seed entity must be APPROVED"):
        traverser.traverse(("entity:provision:rejected",))


def test_traversal_preserves_deterministic_seed_priority() -> None:
    traverser = GraphTraverser(load_entity_graph(FIXTURE), _config(max_hops=1))

    result = traverser.traverse(("entity:provision:b", "entity:provision:a"))

    assert result.seed_entity_ids == ("entity:provision:b", "entity:provision:a")
    assert result.visited_entity_ids[:2] == result.seed_entity_ids


def test_retrieval_only_seed_maps_without_graph_expansion() -> None:
    graph = load_entity_graph(FIXTURE)
    graph = graph.model_copy(
        update={
            "entities": tuple(
                entity.model_copy(
                    update={"participation_status": (EntityParticipationStatus.RETRIEVAL_ONLY)}
                )
                if entity.entity_id == "entity:provision:a"
                else entity
                for entity in graph.entities
            )
        }
    )

    result = GraphTraverser(graph, _config(max_hops=1)).traverse(("entity:provision:a",))

    assert result.visited_entity_ids == ("entity:provision:a",)
    assert result.hits[0].path == ()


def test_traversal_config_enforces_spec_hard_limits_and_unique_allowlist() -> None:
    with pytest.raises(ValidationError, match="less than or equal to 2"):
        _config(max_hops=3)
    with pytest.raises(ValidationError, match="less than or equal to 20"):
        _config(max_nodes=21)
    with pytest.raises(ValidationError, match="must not contain duplicates"):
        GraphTraversalConfig(
            graph_path=Path("output/archives/legacy-processed/clean-graph.json"),
            allowed_relations=(RelationType.REFERS_TO, RelationType.REFERS_TO),
            direction=TraversalDirection.OUTGOING,
            max_hops=1,
            max_nodes=20,
        )


def test_graph_traversal_config_loads_camel_case_yaml(tmp_path: Path) -> None:
    config_path = tmp_path / "traversal.yaml"
    config_path.write_text(
        "\n".join(
            (
                'schemaVersion: "1.0"',
                "graphPath: output/archives/legacy-processed/clean-graph.json",
                "allowedRelations: [MAPPED_TO, DEFINED_IN, REFERS_TO]",
                "direction: BOTH",
                "maxHops: 1",
                "maxNodes: 20",
            )
        ),
        encoding="utf-8",
    )

    config = load_graph_traversal_config(config_path)

    assert config.max_hops == 1
    assert config.max_nodes == 20
    assert config.direction is TraversalDirection.BOTH


def test_graph_traversal_v2_uses_only_semantic_relation_allowlist() -> None:
    semantic_relations = (
        RelationType.DEFINED_IN,
        RelationType.REFERS_TO,
        RelationType.APPLIES_TO,
        RelationType.SUPERSEDES,
        RelationType.REGULATES,
    )

    config = GraphTraversalConfig(
        schema_version="2.0",
        graph_path=Path("output/archives/legacy-processed/clean-graph-v4.json"),
        allowed_relations=semantic_relations,
        direction=TraversalDirection.BOTH,
        max_hops=1,
        max_nodes=20,
    )

    assert config.allowed_relations == semantic_relations
    with pytest.raises(ValidationError, match="semantic relation allowlist"):
        GraphTraversalConfig(
            schema_version="2.0",
            graph_path=Path("output/archives/legacy-processed/clean-graph-v4.json"),
            allowed_relations=(RelationType.MAPPED_TO, *semantic_relations),
            direction=TraversalDirection.BOTH,
            max_hops=1,
            max_nodes=20,
        )


def test_graph_traverser_loader_resolves_only_repository_graph(tmp_path: Path) -> None:
    graph_path = tmp_path / "output/archives/legacy-processed/clean-graph.json"
    graph_path.parent.mkdir(parents=True)
    graph_path.write_bytes(FIXTURE.read_bytes())
    config_path = tmp_path / "configs/graph/traversal.yaml"
    config_path.parent.mkdir(parents=True)
    config_path.write_text(
        "\n".join(
            (
                "graphPath: output/archives/legacy-processed/clean-graph.json",
                "allowedRelations: [REFERS_TO]",
                "direction: OUTGOING",
                "maxHops: 1",
                "maxNodes: 20",
            )
        ),
        encoding="utf-8",
    )

    traverser = load_graph_traverser(
        config_path=config_path,
        repository_root=tmp_path,
    )

    assert traverser.traverse(("entity:provision:a",)).visited_entity_ids == (
        "entity:provision:a",
        "entity:provision:b",
    )
