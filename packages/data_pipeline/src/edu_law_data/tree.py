from __future__ import annotations

from collections import defaultdict

from edu_law_data.schemas import CleanDocument, NodeType


class TreeValidationError(ValueError):
    """Raised when a candidate legal tree violates the deterministic contract."""


_ALLOWED_PARENTS: dict[NodeType, frozenset[NodeType]] = {
    NodeType.DOCUMENT_PART: frozenset({NodeType.DOCUMENT}),
    NodeType.CHAPTER: frozenset({NodeType.DOCUMENT_PART}),
    NodeType.SECTION: frozenset({NodeType.CHAPTER, NodeType.DOCUMENT_PART}),
    NodeType.ARTICLE: frozenset(
        {NodeType.SECTION, NodeType.CHAPTER, NodeType.DOCUMENT_PART}
    ),
    NodeType.CLAUSE: frozenset({NodeType.ARTICLE}),
    NodeType.POINT: frozenset({NodeType.CLAUSE, NodeType.ARTICLE}),
}


def validate_tree(document: CleanDocument) -> None:
    """Validate parentage, acyclicity, hierarchy paths, and sibling ordering."""
    nodes_by_id = {node.node_id: node for node in document.nodes}
    if len(nodes_by_id) != len(document.nodes):
        raise TreeValidationError("duplicate node ID")

    for node in document.nodes:
        if node.node_type is NodeType.DOCUMENT:
            continue
        parent_id = node.parent_node_id
        if parent_id not in nodes_by_id:
            raise TreeValidationError(f"orphan node: {node.node_id}")

    visiting: set[str] = set()
    visited: set[str] = set()

    def visit(node_id: str) -> None:
        if node_id in visiting:
            raise TreeValidationError(f"cycle detected at {node_id}")
        if node_id in visited:
            return
        visiting.add(node_id)
        parent_id = nodes_by_id[node_id].parent_node_id
        if parent_id is not None:
            visit(parent_id)
        visiting.remove(node_id)
        visited.add(node_id)

    for node_id in nodes_by_id:
        visit(node_id)

    sibling_orders: dict[tuple[str, NodeType], list[int]] = defaultdict(list)
    for node in document.nodes:
        if node.node_type is NodeType.DOCUMENT:
            continue
        parent_id = node.parent_node_id
        assert parent_id is not None
        parent = nodes_by_id[parent_id]
        if parent.node_type not in _ALLOWED_PARENTS[node.node_type]:
            raise TreeValidationError(
                f"invalid parent type for {node.node_id}: {parent.node_type}"
            )
        if node.hierarchy_path != (*parent.hierarchy_path, node.label):
            raise TreeValidationError(f"invalid hierarchy path: {node.node_id}")
        sibling_orders[(parent_id, node.node_type)].append(node.order)

    for (parent_id, node_type), orders in sibling_orders.items():
        if len(orders) != len(set(orders)):
            raise TreeValidationError(
                f"duplicate sibling order under {parent_id} for {node_type}"
            )
        if orders != sorted(orders):
            raise TreeValidationError(
                f"non-monotonic sibling order under {parent_id} for {node_type}"
            )


__all__ = ["TreeValidationError", "validate_tree"]
