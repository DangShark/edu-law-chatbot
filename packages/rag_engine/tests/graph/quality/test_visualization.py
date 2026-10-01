import json
from pathlib import Path

from edu_law_rag.graph.models import (
    EntityGraph,
    EntityType,
    GraphEntity,
    ReviewStatus,
    SupportingEvidence,
    load_entity_graph,
)
from edu_law_rag.graph.publication.builder import (
    EntityTreeMapping,
    RelationTreeMapping,
    TreeMappingArtifact,
)
from edu_law_rag.graph.quality.visualization import (
    ConnectivityAssessment,
    analyze_entity_graph,
    build_graph_visualization,
    write_graph_visualization_html,
    write_topology_report,
)

FIXTURE = next(
    parent / "fixtures/entity-graph-v1.json"
    for parent in Path(__file__).resolve().parents
    if (parent / "fixtures").is_dir()
)


def _graph_with_isolated_concept() -> EntityGraph:
    payload = load_entity_graph(FIXTURE).model_dump(mode="json", by_alias=True)
    payload["entities"].append(
        {
            "entityId": "entity:legal-concept:isolated",
            "entityType": "LEGAL_CONCEPT",
            "canonicalName": "Khái niệm độc lập",
            "aliases": [],
            "evidence": [
                {
                    "nodeId": "node:vnu_qd_3626_2022:article_1",
                    "quote": "Khái niệm độc lập",
                }
            ],
            "confidence": 0.9,
            "reviewStatus": "APPROVED",
            "extractionMethod": "LLM",
            "modelName": "fixture-llm",
            "promptVersion": "fixture-v1",
        }
    )
    return EntityGraph.model_validate(payload)


def test_topology_report_quantifies_fragmentation_and_type_counts() -> None:
    report = analyze_entity_graph(_graph_with_isolated_concept())

    assert report.node_count == 3
    assert report.relation_count == 2
    assert report.weak_component_count == 2
    assert report.strong_component_count == 2
    assert report.largest_weak_component_size == 2
    assert report.largest_weak_component_share == 2 / 3
    assert report.isolated_node_count == 1
    assert report.component_size_distribution == (2, 1)
    assert report.entity_type_counts == {
        "DOCUMENT": 1,
        "LEGAL_CONCEPT": 1,
        "PROVISION": 1,
    }
    assert report.relation_type_counts == {"MAPPED_TO": 1, "REFERS_TO": 1}
    assert report.isolated_entity_type_counts == {"LEGAL_CONCEPT": 1}
    assert report.largest_component_entity_type_counts == {
        "DOCUMENT": 1,
        "PROVISION": 1,
    }
    assert [view.view_id for view in report.connectivity_views] == [
        "FULL",
        "SEMANTIC",
        "GROUNDING",
    ]
    assert report.connectivity_views[0].largest_component_size == 2
    assert report.connectivity_views[1].edge_count == 1
    assert report.connectivity_views[2].included_relation_types == (
        "MAPPED_TO",
        "REFERS_TO",
    )
    assert report.assessment is ConnectivityAssessment.PARTIALLY_FRAGMENTED
    assert report.assessment_is_heuristic is True
    assert report.hubs[0].total_degree == 2


def test_topology_report_and_html_are_deterministic_and_self_contained(
    tmp_path: Path,
) -> None:
    graph = _graph_with_isolated_concept()
    report = analyze_entity_graph(graph)
    report_path = tmp_path / "topology.json"
    html_path = tmp_path / "graph.html"

    write_topology_report(report_path, report)
    write_graph_visualization_html(html_path, graph, report)
    first_html = html_path.read_text(encoding="utf-8")
    write_graph_visualization_html(html_path, graph, report)

    assert json.loads(report_path.read_text(encoding="utf-8"))["nodeCount"] == 3
    assert html_path.read_text(encoding="utf-8") == first_html
    assert "entity:document:3626-2022" in first_html
    assert "entity:legal-concept:isolated" in first_html
    assert "relation:article-23:mapped-to:3626" in first_html
    assert "<canvas" in first_html
    assert "fetch(" not in first_html
    assert "XMLHttpRequest" not in first_html
    assert "WebSocket" not in first_html


def test_build_visualization_only_writes_to_approved_artifact_roots(
    tmp_path: Path,
) -> None:
    graph_path = tmp_path / "output/archives/legacy-processed/clean-graph.json"
    graph_path.parent.mkdir(parents=True)
    graph_path.write_text(FIXTURE.read_text(encoding="utf-8"), encoding="utf-8")
    report_path = tmp_path / "data/reports/clean-graph-topology.json"
    html_path = tmp_path / "data/reports/clean-graph-visualization.html"

    report = build_graph_visualization(
        graph_path=graph_path,
        report_path=report_path,
        html_path=html_path,
        repository_root=tmp_path,
    )

    assert report.node_count == 2
    assert report_path.is_file()
    assert html_path.is_file()


def test_build_visualization_accepts_published_graph_v2_path(tmp_path: Path) -> None:
    graph_path = tmp_path / "output/archives/legacy-processed/clean-graph-v2.json"
    graph_path.parent.mkdir(parents=True)
    graph_path.write_text(FIXTURE.read_text(encoding="utf-8"), encoding="utf-8")

    report = build_graph_visualization(
        graph_path=graph_path,
        report_path=tmp_path / "data/reports/clean-graph-v2-topology.json",
        html_path=tmp_path / "data/reports/clean-graph-v2-visualization.html",
        repository_root=tmp_path,
    )

    assert report.node_count == 2


def test_build_visualization_accepts_published_graph_v4_final_path(
    tmp_path: Path,
) -> None:
    graph_path = tmp_path / "output/archives/legacy-processed/clean-graph-v4-final.json"
    graph_path.parent.mkdir(parents=True)
    graph_path.write_text(FIXTURE.read_text(encoding="utf-8"), encoding="utf-8")

    report = build_graph_visualization(
        graph_path=graph_path,
        report_path=tmp_path / "data/reports/clean-graph-v4-topology.json",
        html_path=tmp_path / "data/reports/clean-graph-v4-visualization.html",
        repository_root=tmp_path,
    )

    assert report.node_count == 2


def test_build_visualization_accepts_published_graph_v4_2_path(tmp_path: Path) -> None:
    graph_path = tmp_path / "data/processed/clean-graph-v4-2.json"
    graph_path.parent.mkdir(parents=True)
    graph_path.write_text(FIXTURE.read_text(encoding="utf-8"), encoding="utf-8")

    report = build_graph_visualization(
        graph_path=graph_path,
        report_path=tmp_path / "data/reports/clean-graph-v4-2-topology.json",
        html_path=tmp_path / "data/reports/clean-graph-v4-2-visualization.html",
        repository_root=tmp_path,
    )

    assert report.node_count == 2


def test_build_visualization_accepts_published_graph_v5_path(tmp_path: Path) -> None:
    graph_path = tmp_path / "data/processed/clean-graph-v5.json"
    graph_path.parent.mkdir(parents=True)
    graph_path.write_text(FIXTURE.read_text(encoding="utf-8"), encoding="utf-8")

    report = build_graph_visualization(
        graph_path=graph_path,
        report_path=tmp_path / "data/reports/clean-graph-v5-topology.json",
        html_path=tmp_path / "data/reports/clean-graph-v5-visualization.html",
        repository_root=tmp_path,
    )

    assert report.node_count == 2


def test_build_visualization_v3_adds_grounding_and_redirect_layers(
    tmp_path: Path,
) -> None:
    graph_path = tmp_path / "output/archives/legacy-processed/clean-graph-v3.json"
    graph_path.parent.mkdir(parents=True)
    graph = load_entity_graph(FIXTURE).model_copy(update={"schema_version": "3.0"})
    graph_path.write_text(graph.model_dump_json(by_alias=True), encoding="utf-8")
    tree_path = tmp_path / "output/archives/legacy-processed/clean-tree.json"
    tree_path.write_text(
        json.dumps(
            {
                "documents": [
                    {
                        "documentId": "vnu_qd_3626_2022",
                        "nodes": [
                            {
                                "nodeId": "node:vnu_qd_3626_2022",
                                "nodeType": "DOCUMENT",
                                "label": "3626/QĐ-ĐHQGHN",
                                "parentNodeId": None,
                            },
                            {
                                "nodeId": "node:vnu_qd_3626_2022:article_1",
                                "nodeType": "ARTICLE",
                                "label": "Điều 1",
                                "parentNodeId": "node:vnu_qd_3626_2022",
                            },
                        ],
                    }
                ]
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    mapping_path = tmp_path / "output/archives/legacy-processed/entity-tree-mapping-v3.json"
    mapping_path.write_text(
        TreeMappingArtifact(
            schema_version="3.0",
            clean_tree_sha256=graph.clean_tree_sha256,
            entity_mapping_count=2,
            relation_mapping_count=2,
            entity_mappings=(
                EntityTreeMapping(
                    entity_id="entity:document:3626-2022",
                    supporting_node_ids=("node:vnu_qd_3626_2022",),
                ),
                EntityTreeMapping(
                    entity_id="entity:provision:3626:article-23",
                    supporting_node_ids=("node:vnu_qd_3626_2022:article_1",),
                ),
            ),
            relation_mappings=tuple(
                RelationTreeMapping(
                    relation_id=relation.relation_id,
                    supporting_node_ids=("node:vnu_qd_3626_2022:article_1",),
                )
                for relation in graph.relations
            ),
        ).model_dump_json(by_alias=True),
        encoding="utf-8",
    )
    redirects_path = tmp_path / "data/graph_extraction/entity-redirects-v2.json"
    redirects_path.parent.mkdir(parents=True)
    redirects_path.write_text(
        json.dumps(
            {
                "schemaVersion": "2.0",
                "sourceGraphSha256": "a" * 64,
                "finalReviewSha256": "b" * 64,
                "redirects": [
                    {
                        "sourceEntityId": "entity:legal_concept:merged",
                        "targetEntityId": "entity:provision:3626:article-23",
                        "caseIds": ["identity-case:one"],
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    html_path = tmp_path / "data/reports/clean-graph-v3-visualization.html"

    report = build_graph_visualization(
        graph_path=graph_path,
        clean_tree_path=tree_path,
        mapping_path=mapping_path,
        redirects_path=redirects_path,
        report_path=tmp_path / "data/reports/clean-graph-v3-topology.json",
        html_path=html_path,
        repository_root=tmp_path,
    )

    html = html_path.read_text(encoding="utf-8")
    grounding = next(view for view in report.connectivity_views if view.view_id == "GROUNDING")
    assert grounding.node_count == 4
    assert grounding.virtual_edge_count == 3
    assert 'value="SEMANTIC"' in html
    assert 'value="GROUNDING"' in html
    assert "SUPPORTED_BY" in html
    assert "PARENT_OF" in html
    assert "entity:legal_concept:merged" in html


def test_build_visualization_rejects_output_outside_repository(tmp_path: Path) -> None:
    graph_path = tmp_path / "output/archives/legacy-processed/clean-graph.json"
    graph_path.parent.mkdir(parents=True)
    graph_path.write_text(FIXTURE.read_text(encoding="utf-8"), encoding="utf-8")

    try:
        build_graph_visualization(
            graph_path=graph_path,
            report_path=tmp_path.parent / "escaped.json",
            html_path=tmp_path / "data/reports/graph.html",
            repository_root=tmp_path,
        )
    except ValueError as exc:
        assert "approved artifact root" in str(exc)
    else:
        raise AssertionError("unsafe report path was accepted")


def test_html_renderer_handles_more_than_500_nodes_without_scipy(
    tmp_path: Path,
) -> None:
    entities = tuple(
        GraphEntity(
            entity_id=f"entity:legal-concept:{index}",
            entity_type=EntityType.LEGAL_CONCEPT,
            canonical_name=f"Khái niệm {index}",
            evidence=(
                SupportingEvidence(node_id=f"node:fixture:{index}", quote=f"Khái niệm {index}"),
            ),
            confidence=1,
            review_status=ReviewStatus.APPROVED,
            model_name="fixture-llm",
            prompt_version="fixture-v1",
        )
        for index in range(501)
    )
    graph = EntityGraph(
        clean_tree_sha256="a" * 64,
        entities=entities,
        relations=(),
    )
    report = analyze_entity_graph(graph)

    write_graph_visualization_html(tmp_path / "large.html", graph, report)

    assert (tmp_path / "large.html").is_file()
