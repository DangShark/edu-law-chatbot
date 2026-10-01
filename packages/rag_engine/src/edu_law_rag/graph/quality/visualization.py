# ruff: noqa: E501
from __future__ import annotations

import json
import math
from enum import StrEnum
from pathlib import Path
from typing import Any

import networkx as nx
from pydantic import Field

from edu_law_rag.graph.models import (
    EntityGraph,
    RelationLayer,
    load_entity_graph,
    relation_layer,
    to_networkx,
)
from edu_law_rag.graph.publication.builder import TreeMappingArtifact
from edu_law_rag.retrieval.contracts import ContractModel


class ConnectivityAssessment(StrEnum):
    CONVERGENT = "CONVERGENT"
    PARTIALLY_FRAGMENTED = "PARTIALLY_FRAGMENTED"
    FRAGMENTED = "FRAGMENTED"


class GraphHub(ContractModel):
    entity_id: str = Field(min_length=1)
    canonical_name: str = Field(min_length=1)
    entity_type: str = Field(min_length=1)
    total_degree: int = Field(ge=0)
    in_degree: int = Field(ge=0)
    out_degree: int = Field(ge=0)


class ConnectivityView(ContractModel):
    view_id: str = Field(min_length=1)
    included_relation_types: tuple[str, ...]
    node_count: int = Field(ge=0)
    edge_count: int = Field(ge=0)
    virtual_edge_count: int = Field(default=0, ge=0)
    component_count: int = Field(ge=0)
    largest_component_size: int = Field(ge=0)
    largest_component_share: float = Field(ge=0, le=1)
    isolated_node_count: int = Field(ge=0)
    isolated_node_share: float = Field(ge=0, le=1)


class GraphTopologyReport(ContractModel):
    schema_version: str = "1.0"
    clean_tree_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    node_count: int = Field(ge=0)
    relation_count: int = Field(ge=0)
    entity_type_counts: dict[str, int]
    relation_type_counts: dict[str, int]
    isolated_entity_type_counts: dict[str, int]
    largest_component_entity_type_counts: dict[str, int]
    connectivity_views: tuple[ConnectivityView, ...]
    weak_component_count: int = Field(ge=0)
    strong_component_count: int = Field(ge=0)
    component_size_distribution: tuple[int, ...]
    largest_weak_component_size: int = Field(ge=0)
    largest_weak_component_share: float = Field(ge=0, le=1)
    isolated_node_count: int = Field(ge=0)
    isolated_node_share: float = Field(ge=0, le=1)
    directed_density: float = Field(ge=0)
    average_total_degree: float = Field(ge=0)
    assessment: ConnectivityAssessment
    assessment_is_heuristic: bool = True
    assessment_rule: str = Field(min_length=1)
    hubs: tuple[GraphHub, ...]


_ASSESSMENT_RULE = (
    "CONVERGENT khi thành phần liên thông yếu lớn nhất >= 80% và node cô lập <= 5%; "
    "PARTIALLY_FRAGMENTED khi thành phần lớn nhất >= 50%; ngược lại FRAGMENTED. "
    "Đây là heuristic topology, không phải metric chất lượng pháp lý."
)


def _count_values(values: list[str]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for value in values:
        counts[value] = counts.get(value, 0) + 1
    return dict(sorted(counts.items()))


def _assess_connectivity(
    largest_component_share: float, isolated_node_share: float
) -> ConnectivityAssessment:
    if largest_component_share >= 0.8 and isolated_node_share <= 0.05:
        return ConnectivityAssessment.CONVERGENT
    if largest_component_share >= 0.5:
        return ConnectivityAssessment.PARTIALLY_FRAGMENTED
    return ConnectivityAssessment.FRAGMENTED


def _build_connectivity_view(
    graph: EntityGraph,
    *,
    view_id: str,
    included_relation_types: set[str],
) -> ConnectivityView:
    network = nx.Graph()
    network.add_nodes_from(entity.entity_id for entity in graph.entities)
    included_relations = [
        relation
        for relation in graph.relations
        if relation.relation_type.value in included_relation_types
    ]
    network.add_edges_from(
        (relation.source_entity_id, relation.target_entity_id) for relation in included_relations
    )
    component_sizes = sorted(
        (len(component) for component in nx.connected_components(network)), reverse=True
    )
    node_count = network.number_of_nodes()
    largest_size = component_sizes[0] if component_sizes else 0
    isolated_count = nx.number_of_isolates(network)
    present_relation_types = tuple(
        sorted({relation.relation_type.value for relation in included_relations})
    )
    return ConnectivityView(
        view_id=view_id,
        included_relation_types=present_relation_types,
        node_count=node_count,
        edge_count=len(included_relations),
        component_count=len(component_sizes),
        largest_component_size=largest_size,
        largest_component_share=largest_size / node_count if node_count else 0,
        isolated_node_count=isolated_count,
        isolated_node_share=isolated_count / node_count if node_count else 0,
    )


def _connectivity_view_from_network(
    network: nx.Graph[Any],
    *,
    view_id: str,
    included_relation_types: tuple[str, ...],
    physical_edge_count: int,
    virtual_edge_count: int,
) -> ConnectivityView:
    component_sizes = sorted(
        (len(component) for component in nx.connected_components(network)), reverse=True
    )
    node_count = network.number_of_nodes()
    largest_size = component_sizes[0] if component_sizes else 0
    isolated_count = nx.number_of_isolates(network)
    return ConnectivityView(
        view_id=view_id,
        included_relation_types=included_relation_types,
        node_count=node_count,
        edge_count=physical_edge_count + virtual_edge_count,
        virtual_edge_count=virtual_edge_count,
        component_count=len(component_sizes),
        largest_component_size=largest_size,
        largest_component_share=largest_size / node_count if node_count else 0,
        isolated_node_count=isolated_count,
        isolated_node_share=isolated_count / node_count if node_count else 0,
    )


def analyze_entity_graph(
    graph: EntityGraph,
    *,
    hub_limit: int = 20,
    grounding_network: nx.Graph[Any] | None = None,
    grounding_virtual_edge_count: int = 0,
) -> GraphTopologyReport:
    if hub_limit < 1:
        raise ValueError("hub_limit must be at least 1")
    network = to_networkx(graph)
    node_count = network.number_of_nodes()
    relation_count = network.number_of_edges()
    undirected = nx.Graph(network)
    weak_components = sorted(
        nx.connected_components(undirected),
        key=lambda component: (-len(component), min(component, default="")),
    )
    component_sizes = tuple(len(component) for component in weak_components)
    largest_component = weak_components[0] if weak_components else set()
    largest_size = component_sizes[0] if component_sizes else 0
    isolated_entities = tuple(nx.isolates(undirected))
    isolated_count = len(isolated_entities)
    largest_share = largest_size / node_count if node_count else 0.0
    isolated_share = isolated_count / node_count if node_count else 0.0
    strongly_connected_count = nx.number_strongly_connected_components(network) if node_count else 0
    entities_by_id = {entity.entity_id: entity for entity in graph.entities}
    all_relation_types = {relation.relation_type.value for relation in graph.relations}
    full_view = _build_connectivity_view(
        graph, view_id="FULL", included_relation_types=all_relation_types
    )
    semantic_types = {
        relation.relation_type.value
        for relation in graph.relations
        if relation_layer(relation.relation_type) is RelationLayer.SEMANTIC
    }
    semantic_view = _build_connectivity_view(
        graph,
        view_id="SEMANTIC",
        included_relation_types=semantic_types,
    )
    grounding_view = (
        _connectivity_view_from_network(
            grounding_network,
            view_id="GROUNDING",
            included_relation_types=tuple(sorted(all_relation_types)),
            physical_edge_count=len(graph.relations),
            virtual_edge_count=grounding_virtual_edge_count,
        )
        if grounding_network is not None
        else full_view.model_copy(update={"view_id": "GROUNDING"})
    )
    connectivity_views = (
        full_view,
        semantic_view,
        grounding_view,
    )
    ranked_ids = sorted(
        network.nodes,
        key=lambda entity_id: (
            -int(network.degree(entity_id)),
            entity_id,
        ),
    )[:hub_limit]
    hubs = tuple(
        GraphHub(
            entity_id=entity_id,
            canonical_name=entities_by_id[entity_id].canonical_name,
            entity_type=entities_by_id[entity_id].entity_type.value,
            total_degree=int(network.degree(entity_id)),
            in_degree=int(network.in_degree(entity_id)),
            out_degree=int(network.out_degree(entity_id)),
        )
        for entity_id in ranked_ids
    )
    return GraphTopologyReport(
        clean_tree_sha256=graph.clean_tree_sha256,
        node_count=node_count,
        relation_count=relation_count,
        entity_type_counts=_count_values([entity.entity_type.value for entity in graph.entities]),
        relation_type_counts=_count_values(
            [relation.relation_type.value for relation in graph.relations]
        ),
        isolated_entity_type_counts=_count_values(
            [entities_by_id[entity_id].entity_type.value for entity_id in isolated_entities]
        ),
        largest_component_entity_type_counts=_count_values(
            [entities_by_id[entity_id].entity_type.value for entity_id in largest_component]
        ),
        connectivity_views=connectivity_views,
        weak_component_count=len(weak_components),
        strong_component_count=strongly_connected_count,
        component_size_distribution=component_sizes,
        largest_weak_component_size=largest_size,
        largest_weak_component_share=largest_share,
        isolated_node_count=isolated_count,
        isolated_node_share=isolated_share,
        directed_density=float(nx.density(network)) if node_count > 1 else 0.0,
        average_total_degree=(2 * relation_count / node_count if node_count else 0.0),
        assessment=_assess_connectivity(largest_share, isolated_share),
        assessment_rule=_ASSESSMENT_RULE,
        hubs=hubs,
    )


def write_topology_report(path: Path, report: GraphTopologyReport) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = path.with_suffix(path.suffix + ".tmp")
    temporary_path.write_text(
        report.model_dump_json(indent=2, by_alias=True) + "\n", encoding="utf-8"
    )
    temporary_path.replace(path)


def _component_index(network: nx.Graph[Any]) -> dict[str, int]:
    components = sorted(
        nx.connected_components(network),
        key=lambda component: (-len(component), min(component, default="")),
    )
    return {
        entity_id: index
        for index, component in enumerate(components, start=1)
        for entity_id in component
    }


def _deterministic_layout(network: nx.Graph[Any]) -> dict[str, tuple[float, float]]:
    if not network:
        return {}
    components = sorted(
        nx.connected_components(network),
        key=lambda component: (-len(component), min(component, default="")),
    )
    nontrivial_components = [component for component in components if len(component) > 1]
    isolated_entities = [next(iter(component)) for component in components if len(component) == 1]
    raw_positions: dict[str, tuple[float, float]] = {}
    largest_size = len(nontrivial_components[0]) if nontrivial_components else 1
    for component_index, component in enumerate(nontrivial_components):
        subgraph = network.subgraph(component)
        if component_index == 0:
            center_x, center_y = 0.0, 0.0
        else:
            angle = 2 * math.pi * (component_index - 1) / max(1, len(nontrivial_components) - 1)
            center_x, center_y = 2.2 * math.cos(angle), 2.2 * math.sin(angle)
        component_radius = max(0.18, math.sqrt(len(component) / largest_size))
        root = min(
            component,
            key=lambda entity_id: (-int(subgraph.degree(entity_id)), entity_id),
        )
        distances = nx.single_source_shortest_path_length(subgraph, root)
        shells: dict[int, list[str]] = {}
        for entity_id, distance in distances.items():
            shells.setdefault(distance, []).append(entity_id)
        max_distance = max(shells, default=0)
        raw_positions[root] = (center_x, center_y)
        for distance in range(1, max_distance + 1):
            shell = sorted(
                shells[distance],
                key=lambda entity_id: (-int(subgraph.degree(entity_id)), entity_id),
            )
            radius = component_radius * distance / max_distance
            phase = distance * 0.37
            for item_index, entity_id in enumerate(shell):
                angle = phase + 2 * math.pi * item_index / len(shell)
                raw_positions[entity_id] = (
                    center_x + radius * math.cos(angle),
                    center_y + radius * math.sin(angle),
                )
    isolate_radius = 3.4 if nontrivial_components else 1.0
    for index, entity_id in enumerate(sorted(isolated_entities)):
        angle = 2 * math.pi * index / max(1, len(isolated_entities))
        raw_positions[entity_id] = (
            isolate_radius * math.cos(angle),
            isolate_radius * math.sin(angle),
        )
    x_values = [float(position[0]) for position in raw_positions.values()]
    y_values = [float(position[1]) for position in raw_positions.values()]
    x_min, x_max = min(x_values), max(x_values)
    y_min, y_max = min(y_values), max(y_values)
    x_span = x_max - x_min or 1.0
    y_span = y_max - y_min or 1.0
    return {
        entity_id: (
            round((float(position[0]) - x_min) / x_span, 6),
            round((float(position[1]) - y_min) / y_span, 6),
        )
        for entity_id, position in raw_positions.items()
    }


def _load_grounding_sources(
    *, clean_tree_path: Path, mapping_path: Path
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], nx.Graph[Any], int]:
    tree_payload = json.loads(clean_tree_path.read_text(encoding="utf-8"))
    mapping = TreeMappingArtifact.model_validate_json(mapping_path.read_text(encoding="utf-8"))
    tree_nodes = [
        node for document in tree_payload.get("documents", []) for node in document["nodes"]
    ]
    network: nx.Graph[Any] = nx.Graph()
    tree_node_ids = {str(node["nodeId"]) for node in tree_nodes}
    network.add_nodes_from(tree_node_ids)
    virtual_edges: list[dict[str, Any]] = []
    for node in tree_nodes:
        parent_id = node.get("parentNodeId")
        if parent_id:
            edge_id = f"tree-parent:{parent_id}:{node['nodeId']}"
            network.add_edge(parent_id, node["nodeId"])
            virtual_edges.append(
                {
                    "id": edge_id,
                    "source": parent_id,
                    "target": node["nodeId"],
                    "type": "PARENT_OF",
                    "layer": "GROUNDING",
                    "confidence": 1.0,
                    "evidenceNodeIds": [node["nodeId"]],
                }
            )
    for entity_mapping in mapping.entity_mappings:
        for node_id in entity_mapping.supporting_node_ids:
            if node_id not in tree_node_ids:
                raise ValueError("grounding mapping references an unknown Tree node")
            edge_id = f"supported-by:{entity_mapping.entity_id}:{node_id}"
            network.add_edge(entity_mapping.entity_id, node_id)
            virtual_edges.append(
                {
                    "id": edge_id,
                    "source": entity_mapping.entity_id,
                    "target": node_id,
                    "type": "SUPPORTED_BY",
                    "layer": "GROUNDING",
                    "confidence": 1.0,
                    "evidenceNodeIds": [node_id],
                }
            )
    return tree_nodes, virtual_edges, network, len(virtual_edges)


def _visualization_payload(
    graph: EntityGraph,
    report: GraphTopologyReport,
    *,
    tree_nodes: list[dict[str, Any]] | None = None,
    virtual_edges: list[dict[str, Any]] | None = None,
    redirects: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    directed = to_networkx(graph)
    physical_network = nx.Graph(directed)
    display_network = physical_network.copy()
    for node in tree_nodes or []:
        display_network.add_node(str(node["nodeId"]))
    for edge in virtual_edges or []:
        display_network.add_edge(edge["source"], edge["target"])
    positions = _deterministic_layout(display_network)
    component_by_entity = _component_index(physical_network)
    redirected_from: dict[str, list[str]] = {}
    for redirect in redirects or []:
        redirected_from.setdefault(str(redirect["targetEntityId"]), []).append(
            str(redirect["sourceEntityId"])
        )
    nodes = []
    for entity in sorted(graph.entities, key=lambda item: item.entity_id):
        x, y = positions[entity.entity_id]
        nodes.append(
            {
                "id": entity.entity_id,
                "label": entity.canonical_name,
                "type": entity.entity_type.value,
                "kind": "ENTITY",
                "aliases": list(entity.aliases),
                "component": component_by_entity[entity.entity_id],
                "degree": int(directed.degree(entity.entity_id)),
                "inDegree": int(directed.in_degree(entity.entity_id)),
                "outDegree": int(directed.out_degree(entity.entity_id)),
                "confidence": entity.confidence,
                "evidenceNodeIds": [item.node_id for item in entity.evidence],
                "participationStatus": (
                    entity.participation_status.value
                    if entity.participation_status is not None
                    else None
                ),
                "redirectedFrom": sorted(redirected_from.get(entity.entity_id, [])),
                "x": x,
                "y": y,
            }
        )
    for node in sorted(tree_nodes or [], key=lambda item: str(item["nodeId"])):
        node_id = str(node["nodeId"])
        x, y = positions[node_id]
        nodes.append(
            {
                "id": node_id,
                "label": str(node.get("label") or node_id),
                "type": str(node.get("nodeType") or "TREE_NODE"),
                "kind": "TREE",
                "aliases": [],
                "component": 0,
                "degree": int(display_network.degree(node_id)),
                "inDegree": 0,
                "outDegree": 0,
                "confidence": 1.0,
                "evidenceNodeIds": [node_id],
                "participationStatus": None,
                "redirectedFrom": [],
                "x": x,
                "y": y,
            }
        )
    edges = [
        {
            "id": relation.relation_id,
            "source": relation.source_entity_id,
            "target": relation.target_entity_id,
            "type": relation.relation_type.value,
            "layer": relation_layer(relation.relation_type).value,
            "confidence": relation.confidence,
            "evidenceNodeIds": [item.node_id for item in relation.evidence],
        }
        for relation in sorted(graph.relations, key=lambda item: item.relation_id)
    ]
    edges.extend(virtual_edges or [])
    return {
        "report": report.model_dump(mode="json", by_alias=True),
        "nodes": nodes,
        "edges": edges,
        "redirects": redirects or [],
    }


_HTML_TEMPLATE = r"""<!doctype html>
<html lang="vi">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Edu-Law Clean Graph</title>
<style>
:root{color-scheme:light dark;--bg:#f8fafc;--fg:#172033;--muted:#5d687b;--panel:#fff;--border:#ccd4e0;--edge:#8792a5;--accent:#175cd3;--doc:#e45756;--provision:#4c78a8;--concept:#54a24b;--cohort:#f2a541;--tree:#9b6bcc}
@media(prefers-color-scheme:dark){:root{--bg:#111827;--fg:#e5e7eb;--muted:#a9b1bf;--panel:#182235;--border:#3a4659;--edge:#68758b;--accent:#70a5ff;--doc:#ff7b72;--provision:#79b8ff;--concept:#7ee787;--cohort:#f2cc60}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font:14px/1.45 system-ui,sans-serif}.app{display:grid;grid-template-rows:auto auto minmax(560px,1fr) auto;min-height:100vh}.summary,.controls,.details{padding:12px 16px;border-bottom:1px solid var(--border);background:var(--panel)}.summary{display:flex;gap:20px;flex-wrap:wrap;align-items:baseline}.summary strong{font-size:18px}.summary .assessment{color:var(--accent)}.controls{display:flex;gap:12px;flex-wrap:wrap;align-items:end}.field{display:grid;gap:4px}.field label{color:var(--muted);font-size:12px}.field input,.field select,button{font:inherit;color:inherit;background:var(--bg);border:1px solid var(--border);border-radius:6px;padding:7px 9px}button{cursor:pointer}.canvas-wrap{position:relative;min-height:560px;overflow:hidden}.canvas-wrap canvas{display:block;width:100%;height:100%;min-height:560px;cursor:grab}.canvas-wrap canvas.dragging{cursor:grabbing}.legend{position:absolute;left:12px;bottom:12px;padding:8px 10px;background:color-mix(in srgb,var(--panel) 92%,transparent);border:1px solid var(--border);border-radius:6px;display:flex;gap:10px;flex-wrap:wrap}.legend span{display:flex;gap:5px;align-items:center;font-size:12px}.dot{width:10px;height:10px;border-radius:50%}.details{border-top:1px solid var(--border);border-bottom:0;min-height:70px}.muted{color:var(--muted)}code{word-break:break-all}.warn{color:var(--doc)}@media(max-width:640px){.app{grid-template-rows:auto auto 560px auto}.controls .field{width:100%}.controls input,.controls select{width:100%}}
</style>
</head>
<body>
<main class="app">
  <section class="summary" aria-label="Tóm tắt topology">
    <span><strong id="node-count"></strong> entity</span>
    <span><strong id="edge-count"></strong> relation</span>
    <span><strong id="component-count"></strong> thành phần</span>
    <span><strong id="largest-share"></strong> trong thành phần lớn nhất</span>
    <span><strong id="isolated-count"></strong> node cô lập</span>
    <span class="assessment" id="assessment"></span>
    <div style="flex-basis:100%;overflow:auto"><table id="connectivity-views" style="border-collapse:collapse;width:100%"></table></div>
  </section>
  <section class="controls" aria-label="Bộ lọc đồ thị">
    <div class="field"><label for="graph-view">Lớp hiển thị</label><select id="graph-view"><option value="FULL">Full</option><option value="SEMANTIC">Semantic</option><option value="GROUNDING">Grounding</option></select></div>
    <div class="field"><label for="search">Tìm entity</label><input id="search" type="search" placeholder="Tên hoặc ID"></div>
    <div class="field"><label for="entity-type">Loại entity</label><select id="entity-type"><option value="ALL">Tất cả</option></select></div>
    <div class="field"><label for="relation-type">Loại relation</label><select id="relation-type"><option value="ALL">Tất cả</option></select></div>
    <div class="field"><label for="component">Thành phần liên thông</label><select id="component"><option value="ALL">Tất cả</option></select></div>
    <button id="fit" type="button">Căn vừa</button>
    <button id="reset" type="button">Xóa bộ lọc</button>
    <span id="view-count" class="muted" aria-live="polite"></span>
  </section>
  <section class="canvas-wrap">
    <canvas id="graph" role="img" aria-label="Đồ thị toàn bộ entity và relation; kéo để di chuyển, cuộn để thu phóng"></canvas>
    <div class="legend" aria-label="Chú giải">
      <span><i class="dot" style="background:var(--doc)"></i>DOCUMENT</span>
      <span><i class="dot" style="background:var(--provision)"></i>PROVISION</span>
      <span><i class="dot" style="background:var(--concept)"></i>LEGAL_CONCEPT</span>
      <span><i class="dot" style="background:var(--cohort)"></i>COHORT_PERIOD</span>
      <span><i class="dot" style="background:var(--tree)"></i>TREE NODE (Grounding)</span>
    </div>
  </section>
  <section class="details" id="details" aria-live="polite"><span class="muted">Chọn một node để xem degree, component và node bằng chứng.</span></section>
</main>
<script id="graph-data" type="application/json">__GRAPH_DATA__</script>
<script>
(()=>{
const data=JSON.parse(document.getElementById('graph-data').textContent);const report=data.report;
const canvas=document.getElementById('graph'),ctx=canvas.getContext('2d');const wrap=canvas.parentElement;
const graphView=document.getElementById('graph-view'),search=document.getElementById('search'),entityType=document.getElementById('entity-type'),relationType=document.getElementById('relation-type'),component=document.getElementById('component'),details=document.getElementById('details');
const css=getComputedStyle(document.documentElement);const colors={DOCUMENT:css.getPropertyValue('--doc').trim(),PROVISION:css.getPropertyValue('--provision').trim(),LEGAL_CONCEPT:css.getPropertyValue('--concept').trim(),COHORT_PERIOD:css.getPropertyValue('--cohort').trim()};
const nodeById=new Map(data.nodes.map(n=>[n.id,n]));let view={scale:1,dx:0,dy:0},drag=null,selected=null,visibleNodes=[],visibleEdges=[];
function addOptions(select,values,label){values.forEach(v=>{const o=document.createElement('option');o.value=v;o.textContent=label(v);select.appendChild(o)})}
addOptions(entityType,[...new Set(data.nodes.map(n=>n.type))].sort(),v=>v);addOptions(relationType,[...new Set(data.edges.map(e=>e.type))].sort(),v=>v);addOptions(component,report.componentSizeDistribution.map((_,i)=>String(i+1)),v=>`#${v} (${report.componentSizeDistribution[Number(v)-1]} node)`);
document.getElementById('node-count').textContent=report.nodeCount;document.getElementById('edge-count').textContent=report.relationCount;document.getElementById('component-count').textContent=report.weakComponentCount;document.getElementById('largest-share').textContent=(report.largestWeakComponentShare*100).toFixed(1)+'%';document.getElementById('isolated-count').textContent=report.isolatedNodeCount;document.getElementById('assessment').textContent=report.assessment+' (heuristic)';
document.getElementById('connectivity-views').innerHTML='<thead><tr><th align="left">Góc nhìn</th><th align="right">Node</th><th align="right">Cạnh</th><th align="right">Cạnh ảo</th><th align="right">Thành phần</th><th align="right">Cụm lớn nhất</th><th align="right">Cô lập</th></tr></thead><tbody>'+report.connectivityViews.map(v=>`<tr><td>${v.viewId}</td><td align="right">${v.nodeCount}</td><td align="right">${v.edgeCount}</td><td align="right">${v.virtualEdgeCount}</td><td align="right">${v.componentCount}</td><td align="right">${v.largestComponentSize} (${(v.largestComponentShare*100).toFixed(1)}%)</td><td align="right">${v.isolatedNodeCount}</td></tr>`).join('')+'</tbody>';
function inViewNode(n){return graphView.value==='GROUNDING'||n.kind==='ENTITY'}function inViewEdge(e){if(graphView.value==='GROUNDING')return true;if(graphView.value==='SEMANTIC')return e.layer==='SEMANTIC';return e.layer!=='GROUNDING'}
function filter(){const q=search.value.trim().toLocaleLowerCase('vi');visibleNodes=data.nodes.filter(n=>inViewNode(n)&&(entityType.value==='ALL'||n.type===entityType.value)&&(component.value==='ALL'||String(n.component)===component.value)&&(!q||n.label.toLocaleLowerCase('vi').includes(q)||n.id.toLowerCase().includes(q)||n.aliases.some(a=>a.toLocaleLowerCase('vi').includes(q))));const ids=new Set(visibleNodes.map(n=>n.id));visibleEdges=data.edges.filter(e=>inViewEdge(e)&&ids.has(e.source)&&ids.has(e.target)&&(relationType.value==='ALL'||e.type===relationType.value));document.getElementById('view-count').textContent=`${visibleNodes.length} node · ${visibleEdges.length} cạnh đang hiển thị`;if(selected&&!ids.has(selected.id)){selected=null;showDetails(null)}fit();draw()}
function resize(){const r=wrap.getBoundingClientRect(),dpr=window.devicePixelRatio||1;canvas.width=Math.max(1,Math.floor(r.width*dpr));canvas.height=Math.max(1,Math.floor(r.height*dpr));ctx.setTransform(dpr,0,0,dpr,0,0);fit();draw()}
function bounds(){if(!visibleNodes.length)return{x0:0,y0:0,x1:1,y1:1};return{x0:Math.min(...visibleNodes.map(n=>n.x)),y0:Math.min(...visibleNodes.map(n=>n.y)),x1:Math.max(...visibleNodes.map(n=>n.x)),y1:Math.max(...visibleNodes.map(n=>n.y))}}
function fit(){const r=canvas.getBoundingClientRect(),b=bounds(),pad=50,w=Math.max(.01,b.x1-b.x0),h=Math.max(.01,b.y1-b.y0);view.scale=Math.max(40,Math.min((r.width-pad*2)/w,(r.height-pad*2)/h));view.dx=(r.width-view.scale*(b.x0+b.x1))/2;view.dy=(r.height-view.scale*(b.y0+b.y1))/2}
function screen(n){return{x:n.x*view.scale+view.dx,y:n.y*view.scale+view.dy}}
function draw(){const r=canvas.getBoundingClientRect();ctx.clearRect(0,0,r.width,r.height);ctx.lineWidth=.65;ctx.strokeStyle=css.getPropertyValue('--edge').trim();ctx.globalAlpha=.34;for(const e of visibleEdges){const a=nodeById.get(e.source),b=nodeById.get(e.target),p=screen(a),q=screen(b);ctx.setLineDash(e.layer==='GROUNDING'?[4,3]:[]);ctx.beginPath();ctx.moveTo(p.x,p.y);ctx.lineTo(q.x,q.y);ctx.stroke()}ctx.setLineDash([]);ctx.globalAlpha=1;for(const n of visibleNodes){const p=screen(n),radius=Math.min(10,2.8+Math.log2(n.degree+1));ctx.beginPath();ctx.arc(p.x,p.y,radius,0,Math.PI*2);ctx.fillStyle=n.kind==='TREE'?css.getPropertyValue('--tree').trim():(colors[n.type]||css.getPropertyValue('--muted').trim());ctx.fill();if(selected===n){ctx.lineWidth=2.5;ctx.strokeStyle=css.getPropertyValue('--accent').trim();ctx.stroke()}if(selected===n||view.scale>1100){ctx.font='12px system-ui';ctx.fillStyle=css.getPropertyValue('--fg').trim();ctx.fillText(n.label,p.x+radius+3,p.y-3)}}}
function pick(x,y){let best=null,distance=14;for(const n of visibleNodes){const p=screen(n),d=Math.hypot(p.x-x,p.y-y);if(d<distance){best=n;distance=d}}return best}
function showDetails(n){if(!n){details.innerHTML='<span class="muted">Chọn một node để xem degree, trạng thái tham gia, redirect và node bằng chứng.</span>';return}const evidence=n.evidenceNodeIds.map(id=>`<code>${escapeHtml(id)}</code>`).join(', '),redirects=n.redirectedFrom.length?` · redirected from: ${n.redirectedFrom.map(escapeHtml).join(', ')}`:'';details.innerHTML=`<strong>${escapeHtml(n.label)}</strong> · ${n.kind}/${n.type} · ${n.participationStatus||'N/A'} · degree ${n.degree} (in ${n.inDegree}, out ${n.outDegree})${redirects}<br><span class="muted"><code>${escapeHtml(n.id)}</code> · evidence: ${evidence}</span>`}
function escapeHtml(v){return String(v).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))}
canvas.addEventListener('pointerdown',e=>{drag={x:e.clientX,y:e.clientY,dx:view.dx,dy:view.dy,moved:false};canvas.setPointerCapture(e.pointerId);canvas.classList.add('dragging')});canvas.addEventListener('pointermove',e=>{if(!drag)return;const x=e.clientX-drag.x,y=e.clientY-drag.y;if(Math.abs(x)+Math.abs(y)>3)drag.moved=true;view.dx=drag.dx+x;view.dy=drag.dy+y;draw()});canvas.addEventListener('pointerup',e=>{if(drag&&!drag.moved){const r=canvas.getBoundingClientRect();selected=pick(e.clientX-r.left,e.clientY-r.top);showDetails(selected);draw()}drag=null;canvas.classList.remove('dragging')});canvas.addEventListener('wheel',e=>{e.preventDefault();const r=canvas.getBoundingClientRect(),x=e.clientX-r.left,y=e.clientY-r.top,factor=e.deltaY<0?1.15:.87,newScale=Math.max(25,Math.min(5000,view.scale*factor));view.dx=x-(x-view.dx)*(newScale/view.scale);view.dy=y-(y-view.dy)*(newScale/view.scale);view.scale=newScale;draw()},{passive:false});
[graphView,search,entityType,relationType,component].forEach(el=>el.addEventListener('input',filter));document.getElementById('fit').addEventListener('click',()=>{fit();draw()});document.getElementById('reset').addEventListener('click',()=>{graphView.value='FULL';search.value='';entityType.value='ALL';relationType.value='ALL';component.value='ALL';selected=null;showDetails(null);filter()});new ResizeObserver(resize).observe(wrap);filter();
})();
</script>
</body>
</html>
"""


def write_graph_visualization_html(
    path: Path,
    graph: EntityGraph,
    report: GraphTopologyReport,
    *,
    tree_nodes: list[dict[str, Any]] | None = None,
    virtual_edges: list[dict[str, Any]] | None = None,
    redirects: list[dict[str, Any]] | None = None,
) -> None:
    if report.clean_tree_sha256 != graph.clean_tree_sha256:
        raise ValueError("topology report does not belong to the supplied graph")
    payload = json.dumps(
        _visualization_payload(
            graph,
            report,
            tree_nodes=tree_nodes,
            virtual_edges=virtual_edges,
            redirects=redirects,
        ),
        ensure_ascii=False,
        separators=(",", ":"),
    ).replace("</", "<\\/")
    html = _HTML_TEMPLATE.replace("__GRAPH_DATA__", payload)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = path.with_suffix(path.suffix + ".tmp")
    temporary_path.write_text(html, encoding="utf-8")
    temporary_path.replace(path)


def build_graph_visualization(
    *,
    graph_path: Path,
    clean_tree_path: Path | None = None,
    mapping_path: Path | None = None,
    redirects_path: Path | None = None,
    report_path: Path,
    html_path: Path,
    repository_root: Path,
) -> GraphTopologyReport:
    repository_root = repository_root.resolve()
    graph_path = graph_path.resolve()
    report_path = report_path.resolve()
    html_path = html_path.resolve()
    clean_tree_path = clean_tree_path.resolve() if clean_tree_path is not None else None
    mapping_path = mapping_path.resolve() if mapping_path is not None else None
    redirects_path = redirects_path.resolve() if redirects_path is not None else None
    expected_graph_paths = {
        (repository_root / "output/archives/legacy-processed/clean-graph.json").resolve(),
        (repository_root / "output/archives/legacy-processed/clean-graph-v2.json").resolve(),
        (repository_root / "output/archives/legacy-processed/clean-graph-v3.json").resolve(),
        (repository_root / "output/archives/legacy-processed/clean-graph-v4-repaired.json").resolve(),
        (repository_root / "output/archives/legacy-processed/clean-graph-v4-final.json").resolve(),
        (repository_root / "output/archives/legacy-processed/clean-graph-v4-1.json").resolve(),
        (repository_root / "data/processed/clean-graph-v4-2.json").resolve(),
        (repository_root / "data/processed/clean-graph-v5.json").resolve(),
    }
    if graph_path not in expected_graph_paths:
        raise ValueError("graph path must be a published clean Graph v1-v5")
    grounding_paths = (clean_tree_path, mapping_path)
    if (clean_tree_path is None) != (mapping_path is None):
        raise ValueError("grounding visualization requires both clean Tree and mapping")
    if clean_tree_path is not None:
        expected_trees = {
            (repository_root / "output/archives/legacy-processed/clean-tree.json").resolve(),
            (repository_root / "data/processed/clean-tree-v1-1.json").resolve(),
        }
        expected_mappings = {
            (repository_root / "output/archives/legacy-processed/entity-tree-mapping.json").resolve(),
            (repository_root / "output/archives/legacy-processed/entity-tree-mapping-v2.json").resolve(),
            (repository_root / "output/archives/legacy-processed/entity-tree-mapping-v3.json").resolve(),
            (repository_root / "output/archives/legacy-processed/entity-tree-mapping-v4-repaired.json").resolve(),
            (repository_root / "output/archives/legacy-processed/entity-tree-mapping-v4-final.json").resolve(),
            (repository_root / "output/archives/legacy-processed/entity-tree-mapping-v4-1.json").resolve(),
            (repository_root / "data/processed/entity-tree-mapping-v4-2.json").resolve(),
            (repository_root / "data/processed/entity-tree-mapping-v5.json").resolve(),
        }
        if clean_tree_path not in expected_trees or mapping_path not in expected_mappings:
            raise ValueError("grounding visualization requires published Tree/mapping")
    expected_redirects = {
        (repository_root / "data/graph_extraction/entity-redirects-v2.json").resolve(),
        (repository_root / "data/graph_extraction/entity-redirects-v4.json").resolve(),
        (repository_root / "data/graph_extraction/entity-redirects-v4-1.json").resolve(),
        (repository_root / "data/processed/entity-redirects-v5.json").resolve(),
        (repository_root / "data/graph_extraction/entity-redirects-v5.json").resolve(),
    }
    if redirects_path is not None and redirects_path not in expected_redirects:
        raise ValueError("visualization redirects must use a published redirect artifact")
    approved_output_roots = (
        (repository_root / "data/reports").resolve(),
        (repository_root / "tmp").resolve(),
    )
    for output_path in (report_path, html_path):
        if not any(output_path.is_relative_to(root) for root in approved_output_roots):
            raise ValueError("visualization output must stay in an approved artifact root")
    if report_path == html_path:
        raise ValueError("report path and HTML path must be different")
    graph = load_entity_graph(graph_path)
    tree_nodes: list[dict[str, Any]] = []
    virtual_edges: list[dict[str, Any]] = []
    grounding_network: nx.Graph[Any] | None = None
    virtual_edge_count = 0
    if all(path is not None for path in grounding_paths):
        if clean_tree_path is None or mapping_path is None:
            raise AssertionError("validated grounding paths are missing")
        tree_nodes, virtual_edges, grounding_network, virtual_edge_count = _load_grounding_sources(
            clean_tree_path=clean_tree_path, mapping_path=mapping_path
        )
        grounding_network.add_nodes_from(entity.entity_id for entity in graph.entities)
        grounding_network.add_edges_from(
            (relation.source_entity_id, relation.target_entity_id) for relation in graph.relations
        )
    redirects: list[dict[str, Any]] = []
    if redirects_path is not None:
        redirect_payload = json.loads(redirects_path.read_text(encoding="utf-8"))
        redirects = list(redirect_payload.get("redirects", []))
    report = analyze_entity_graph(
        graph,
        grounding_network=grounding_network,
        grounding_virtual_edge_count=virtual_edge_count,
    )
    write_topology_report(report_path, report)
    write_graph_visualization_html(
        html_path,
        graph,
        report,
        tree_nodes=tree_nodes,
        virtual_edges=virtual_edges,
        redirects=redirects,
    )
    return report


__all__ = [
    "ConnectivityView",
    "ConnectivityAssessment",
    "GraphHub",
    "GraphTopologyReport",
    "analyze_entity_graph",
    "build_graph_visualization",
    "write_graph_visualization_html",
    "write_topology_report",
]
