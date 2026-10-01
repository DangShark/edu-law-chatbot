from __future__ import annotations

import hashlib
import json
from enum import StrEnum
from pathlib import Path
from typing import Any, Self

import yaml
from edu_law_rag.graph.models import EntityGraph, EntityType, RelationType, load_entity_graph
from edu_law_rag.graph.publication.builder import TreeMappingArtifact
from edu_law_rag.retrieval.contracts import ContractModel
from edu_law_rag.retrieval.legacy_paths import resolve_legacy_artifact
from pydantic import Field, model_validator

from edu_law_eval.legacy_retrieval.hierarchical.graph_traversal import (
    GraphTraversalConfig,
    GraphTraverser,
    TraversalDirection,
)


class TreeOperator(StrEnum):
    PARENT = "PARENT"
    CHILDREN = "CHILDREN"
    SIBLINGS = "SIBLINGS"
    REFERENCED_NODES = "REFERENCED_NODES"


class TreeExpansionLimitReason(StrEnum):
    NODE_LIMIT = "NODE_LIMIT"


class TreeExpansionConfig(ContractModel):
    schema_version: str = "1.0"
    clean_tree_path: Path
    graph_path: Path
    mapping_path: Path
    children_limit: int = Field(default=6, ge=1, le=20)
    siblings_limit: int = Field(default=4, ge=1, le=20)
    referenced_limit: int = Field(default=5, ge=1, le=19)
    max_expanded_nodes: int = Field(default=20, ge=1, le=20)

    @model_validator(mode="after")
    def validate_paths(self) -> Self:
        for path in (self.clean_tree_path, self.graph_path, self.mapping_path):
            if path.is_absolute() or ".." in path.parts:
                raise ValueError("tree expansion paths must be repository-relative")
            if path.suffix.casefold() != ".json":
                raise ValueError("tree expansion artifacts must be JSON files")
        return self


class TreeNodeRecord(ContractModel):
    node_id: str = Field(min_length=1)
    document_id: str = Field(min_length=1)
    node_type: str = Field(min_length=1)
    parent_node_id: str | None = None
    order: int = Field(ge=0)
    hierarchy_path: tuple[str, ...] = Field(min_length=1)
    text: str = Field(min_length=1)
    page_start: int = Field(ge=1)
    page_end: int = Field(ge=1)


class TreeExpansionTrace(ContractModel):
    operator: TreeOperator
    source_node_id: str = Field(min_length=1)
    reason: str = Field(min_length=1)
    relation_id: str | None = Field(default=None, min_length=1)
    source_entity_id: str | None = Field(default=None, min_length=1)
    target_entity_id: str | None = Field(default=None, min_length=1)
    supporting_node_ids: tuple[str, ...] = ()

    @model_validator(mode="after")
    def validate_reference_trace(self) -> Self:
        reference_fields = (
            self.relation_id,
            self.source_entity_id,
            self.target_entity_id,
        )
        if self.operator is TreeOperator.REFERENCED_NODES:
            if any(value is None for value in reference_fields) or not self.supporting_node_ids:
                raise ValueError("referenced-node trace requires relation provenance")
        elif any(value is not None for value in reference_fields) or self.supporting_node_ids:
            raise ValueError("structural tree trace cannot contain relation provenance")
        return self


class TreeExpansionHit(ContractModel):
    node_id: str = Field(min_length=1)
    traces: tuple[TreeExpansionTrace, ...] = Field(min_length=1)


class TreeExpansionResult(ContractModel):
    schema_version: str = "1.0"
    source_node_ids: tuple[str, ...] = Field(min_length=1)
    operators: tuple[TreeOperator, ...] = Field(min_length=1)
    expanded_node_ids: tuple[str, ...]
    hits: tuple[TreeExpansionHit, ...]
    max_expanded_nodes: int = Field(ge=1, le=20)
    was_truncated: bool = False
    limit_reason: TreeExpansionLimitReason | None = None

    @model_validator(mode="after")
    def validate_result(self) -> Self:
        if tuple(hit.node_id for hit in self.hits) != self.expanded_node_ids:
            raise ValueError("expandedNodeIds must match expansion hits")
        if self.was_truncated != (self.limit_reason is not None):
            raise ValueError("truncated expansion must include exactly one limitReason")
        return self


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _resolve(repository_root: Path, path: Path) -> Path:
    root = repository_root.resolve()
    candidate = (path if path.is_absolute() else root / path).resolve()
    try:
        candidate.relative_to(root)
    except ValueError as exc:
        raise ValueError("tree expansion path must stay inside repository root") from exc
    return resolve_legacy_artifact(root, candidate)


def load_tree_expansion_config(path: Path) -> TreeExpansionConfig:
    payload = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError("tree expansion config must be a YAML object")
    return TreeExpansionConfig.model_validate(payload)


class TreeExpander:
    def __init__(
        self,
        *,
        nodes: tuple[TreeNodeRecord, ...],
        graph: EntityGraph,
        mapping: TreeMappingArtifact,
        config: TreeExpansionConfig,
    ) -> None:
        self._config = config
        self._nodes = {node.node_id: node for node in nodes}
        self._children: dict[str, list[str]] = {}
        for node in nodes:
            if node.parent_node_id is not None:
                self._children.setdefault(node.parent_node_id, []).append(node.node_id)
        for child_ids in self._children.values():
            child_ids.sort(key=lambda node_id: (self._nodes[node_id].order, node_id))
        self._graph = graph
        self._entities = {entity.entity_id: entity for entity in graph.entities}
        self._entity_nodes = {
            item.entity_id: item.supporting_node_ids for item in mapping.entity_mappings
        }
        reference_config = GraphTraversalConfig(
            graph_path=config.graph_path,
            allowed_relations=(RelationType.REFERS_TO,),
            direction=TraversalDirection.OUTGOING,
            max_hops=1,
            max_nodes=20,
        )
        self._reference_traverser = GraphTraverser(graph, reference_config)

    def node(self, node_id: str) -> TreeNodeRecord:
        try:
            return self._nodes[node_id]
        except KeyError as exc:
            raise KeyError(f"unknown clean Tree node ID: {node_id}") from exc

    def article_ancestor_id(self, node_id: str) -> str | None:
        current = self.node(node_id)
        while True:
            if current.node_type == "ARTICLE":
                return current.node_id
            if current.parent_node_id is None:
                return None
            current = self.node(current.parent_node_id)

    def mapped_entity_ids(
        self,
        node_ids: tuple[str, ...],
        *,
        limit: int,
        document_ids: tuple[str, ...] = (),
    ) -> tuple[str, ...]:
        if limit < 1:
            raise ValueError("entity mapping limit must be positive")
        for node_id in node_ids:
            self.node(node_id)
        selected: list[str] = []
        for source in node_ids:
            candidates: list[tuple[int, str]] = []
            for entity_id, supporting in self._entity_nodes.items():
                if (
                    entity_id in selected
                    or self._entities[entity_id].entity_type is EntityType.DOCUMENT
                ):
                    continue
                ranks = [
                    0 if source == mapped else 1 if self._is_ancestor(source, mapped) else 2
                    for mapped in supporting
                    if self._nodes_are_related(source, mapped)
                    and (not document_ids or self.node(mapped).document_id in document_ids)
                ]
                if ranks:
                    candidates.append((min(ranks), entity_id))
            for _, entity_id in sorted(candidates):
                selected.append(entity_id)
                if len(selected) == limit:
                    return tuple(selected)
        return tuple(selected)

    def supporting_node_ids(self, entity_id: str) -> tuple[str, ...]:
        try:
            return self._entity_nodes[entity_id]
        except KeyError as exc:
            raise KeyError(f"entity has no tree mapping: {entity_id}") from exc

    def expand(
        self,
        source_node_ids: tuple[str, ...],
        operators: tuple[TreeOperator, ...],
        *,
        article_only: bool = False,
        document_ids: tuple[str, ...] = (),
    ) -> TreeExpansionResult:
        if not source_node_ids or len(source_node_ids) != len(set(source_node_ids)):
            raise ValueError("tree expansion source nodes must be non-empty and unique")
        if not operators or len(operators) != len(set(operators)):
            raise ValueError("tree expansion operators must be non-empty and unique")
        # Input order carries retrieval priority; callers already provide a stable order.
        sources = source_node_ids
        for node_id in sources:
            if node_id not in self._nodes:
                raise ValueError(f"unknown clean Tree node: {node_id}")

        traces_by_node: dict[str, list[TreeExpansionTrace]] = {}
        ordered_nodes: list[str] = []
        was_truncated = False
        operator_order = tuple(operator for operator in TreeOperator if operator in operators)
        excluded = set(sources)
        if article_only:
            excluded.update(
                article
                for source in sources
                if (article := self.article_ancestor_id(source)) is not None
            )
        steps = [(source, operator) for source in sources for operator in operator_order]
        if article_only:
            steps.sort(key=lambda step: step[1] is not TreeOperator.REFERENCED_NODES)
        for source_node_id, operator in steps:
            candidates, operator_truncated = self._candidates(
                source_node_id,
                operator,
                article_only=article_only,
                document_ids=document_ids,
                excluded=excluded,
            )
            was_truncated = was_truncated or operator_truncated
            for node_id, trace in candidates:
                if node_id not in traces_by_node:
                    if len(ordered_nodes) >= self._config.max_expanded_nodes:
                        was_truncated = True
                        continue
                    ordered_nodes.append(node_id)
                    traces_by_node[node_id] = []
                if trace not in traces_by_node[node_id]:
                    traces_by_node[node_id].append(trace)
        hits = tuple(
            TreeExpansionHit(node_id=node_id, traces=tuple(traces_by_node[node_id]))
            for node_id in ordered_nodes
        )
        return TreeExpansionResult(
            source_node_ids=sources,
            operators=operator_order,
            expanded_node_ids=tuple(ordered_nodes),
            hits=hits,
            max_expanded_nodes=self._config.max_expanded_nodes,
            was_truncated=was_truncated,
            limit_reason=(TreeExpansionLimitReason.NODE_LIMIT if was_truncated else None),
        )

    def _candidates(
        self,
        source_node_id: str,
        operator: TreeOperator,
        *,
        article_only: bool = False,
        document_ids: tuple[str, ...] = (),
        excluded: set[str] | None = None,
    ) -> tuple[tuple[tuple[str, TreeExpansionTrace], ...], bool]:
        source = self._nodes[source_node_id]
        node_ids: tuple[str, ...]
        if operator is TreeOperator.PARENT:
            node_ids = () if source.parent_node_id is None else (source.parent_node_id,)
            limit = 1
        elif operator is TreeOperator.CHILDREN:
            node_ids = tuple(self._children.get(source_node_id, ()))
            limit = self._config.children_limit
        elif operator is TreeOperator.SIBLINGS:
            node_ids = (
                ()
                if source.parent_node_id is None
                else tuple(
                    node_id
                    for node_id in self._children.get(source.parent_node_id, ())
                    if node_id != source_node_id
                )
            )
            siblings = self._children.get(source.parent_node_id or "", [])
            positions = {node_id: index for index, node_id in enumerate(siblings)}
            position = positions.get(source_node_id, 0)
            node_ids = tuple(
                sorted(
                    node_ids,
                    key=lambda node_id: (
                        abs(positions[node_id] - position),
                        positions[node_id],
                        node_id,
                    ),
                )
            )
            limit = self._config.siblings_limit
        else:
            references, traversal_truncated = self._reference_candidates(
                source_node_id,
                document_ids=document_ids,
            )
            projected = self._project_candidates(
                references,
                article_only=article_only,
                document_ids=document_ids,
                excluded=excluded,
            )
            return self._select_candidates(projected, self._config.referenced_limit), (
                traversal_truncated
                or len({item[0] for item in projected}) > self._config.referenced_limit
            )
        candidates = tuple(
            (
                node_id,
                TreeExpansionTrace(
                    operator=operator,
                    source_node_id=source_node_id,
                    reason=f"{operator.value} derived from clean Tree structure",
                ),
            )
            for node_id in node_ids
        )
        projected = self._project_candidates(
            candidates,
            article_only=article_only,
            document_ids=document_ids,
            excluded=excluded,
        )
        return self._select_candidates(projected, limit), len(
            {item[0] for item in projected}
        ) > limit

    def _project_candidates(
        self,
        candidates: tuple[tuple[str, TreeExpansionTrace], ...],
        *,
        article_only: bool = False,
        document_ids: tuple[str, ...] = (),
        excluded: set[str] | None = None,
    ) -> tuple[tuple[str, TreeExpansionTrace], ...]:
        result: list[tuple[str, TreeExpansionTrace]] = []
        for original_id, trace in candidates:
            node_id = self.article_ancestor_id(original_id) if article_only else original_id
            if node_id is None or node_id in (excluded or set()):
                continue
            if document_ids and self.node(node_id).document_id not in document_ids:
                continue
            if node_id != original_id:
                trace = trace.model_copy(
                    update={"reason": f"{trace.reason}; mappedNode={original_id}"}
                )
            result.append((node_id, trace))
        return tuple(result)

    def _select_candidates(
        self,
        candidates: tuple[tuple[str, TreeExpansionTrace], ...],
        limit: int,
    ) -> tuple[tuple[str, TreeExpansionTrace], ...]:
        selected = set(list(dict.fromkeys(node_id for node_id, _ in candidates))[:limit])
        return tuple(item for item in candidates if item[0] in selected)

    def _reference_candidates(
        self,
        source_node_id: str,
        *,
        document_ids: tuple[str, ...] = (),
    ) -> tuple[tuple[tuple[str, TreeExpansionTrace], ...], bool]:
        source_entities = tuple(
            entity_id
            for entity_id in self.mapped_entity_ids(
                (source_node_id,),
                limit=max(1, len(self._entities)),
                document_ids=document_ids,
            )
            if self._entities[entity_id].entity_type is EntityType.PROVISION
        )
        candidates: list[tuple[str, TreeExpansionTrace]] = []
        was_truncated = False
        for source_entity_id in source_entities:
            traversal = self._reference_traverser.traverse(
                (source_entity_id,), document_ids=document_ids
            )
            was_truncated = was_truncated or traversal.was_truncated
            for hit in traversal.hits:
                if hit.hop != 1:
                    continue
                step = hit.path[-1]
                for node_id in self._entity_nodes.get(hit.entity_id, ()):
                    candidates.append(
                        (
                            node_id,
                            TreeExpansionTrace(
                                operator=TreeOperator.REFERENCED_NODES,
                                source_node_id=source_node_id,
                                reason="Target resolved through an approved REFERS_TO edge",
                                relation_id=step.relation_id,
                                source_entity_id=step.source_entity_id,
                                target_entity_id=step.target_entity_id,
                                supporting_node_ids=step.supporting_node_ids,
                            ),
                        )
                    )
        return tuple(
            sorted(candidates, key=lambda item: (item[1].relation_id or "", item[0]))
        ), was_truncated

    def _nodes_are_related(self, left: str, right: str) -> bool:
        return left == right or self._is_ancestor(left, right) or self._is_ancestor(right, left)

    def _is_ancestor(self, ancestor: str, descendant: str) -> bool:
        current = self._nodes[descendant]
        while current.parent_node_id is not None:
            if current.parent_node_id == ancestor:
                return True
            current = self._nodes[current.parent_node_id]
        return False


def _load_nodes(path: Path) -> tuple[TreeNodeRecord, ...]:
    payload: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    if payload.get("status") != "PUBLISHED_CLEAN":
        raise ValueError("tree expansion requires a PUBLISHED_CLEAN tree")
    return tuple(
        TreeNodeRecord(
            node_id=node["nodeId"],
            document_id=node["documentId"],
            node_type=node["nodeType"],
            parent_node_id=node.get("parentNodeId"),
            order=node["order"],
            hierarchy_path=tuple(node["hierarchyPath"]),
            text=node["normalizedText"],
            page_start=node["provenance"]["canonicalPageStart"],
            page_end=node["provenance"]["canonicalPageEnd"],
        )
        for document in payload.get("documents", ())
        for node in document.get("nodes", ())
    )


def load_tree_expander(
    *,
    repository_root: Path,
    config_path: Path | None = None,
    config: TreeExpansionConfig | None = None,
) -> TreeExpander:
    if (config_path is None) == (config is None):
        raise ValueError("provide exactly one tree expansion config source")
    active = (
        load_tree_expansion_config(_resolve(repository_root, config_path))
        if config_path is not None
        else config
    )
    assert active is not None
    clean_tree_path = _resolve(repository_root, active.clean_tree_path)
    graph_path = _resolve(repository_root, active.graph_path)
    mapping_path = _resolve(repository_root, active.mapping_path)
    graph = load_entity_graph(graph_path)
    mapping = TreeMappingArtifact.model_validate_json(mapping_path.read_text(encoding="utf-8"))
    tree_hash = _sha256(clean_tree_path)
    if graph.clean_tree_sha256 != tree_hash or mapping.clean_tree_sha256 != tree_hash:
        raise ValueError("Tree, graph and entity mapping hashes do not match")
    nodes = _load_nodes(clean_tree_path)
    known_node_ids = {node.node_id for node in nodes}
    known_entity_ids = {entity.entity_id for entity in graph.entities}
    known_relation_ids = {relation.relation_id for relation in graph.relations}
    mapped_entity_ids = [item.entity_id for item in mapping.entity_mappings]
    mapped_relation_ids = [item.relation_id for item in mapping.relation_mappings]
    if (
        len(mapped_entity_ids) != len(set(mapped_entity_ids))
        or set(mapped_entity_ids) != known_entity_ids
    ):
        raise ValueError("entity-tree mapping must cover every clean graph entity exactly")
    if (
        len(mapped_relation_ids) != len(set(mapped_relation_ids))
        or set(mapped_relation_ids) != known_relation_ids
    ):
        raise ValueError("relation-tree mapping must cover every clean graph relation exactly")
    if any(
        item.entity_id not in known_entity_ids
        or not set(item.supporting_node_ids).issubset(known_node_ids)
        for item in mapping.entity_mappings
    ):
        raise ValueError("entity-tree mapping references unknown graph or Tree IDs")
    return TreeExpander(nodes=nodes, graph=graph, mapping=mapping, config=active)


__all__ = [
    "TreeExpander",
    "TreeExpansionConfig",
    "TreeExpansionHit",
    "TreeExpansionResult",
    "TreeExpansionTrace",
    "TreeNodeRecord",
    "TreeOperator",
    "load_tree_expander",
    "load_tree_expansion_config",
]
