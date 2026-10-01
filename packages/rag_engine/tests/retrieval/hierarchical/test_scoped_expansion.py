from __future__ import annotations

import asyncio
from pathlib import Path

from edu_law_eval.legacy_retrieval.hierarchical.graph_traversal import (
    GraphTraversalConfig,
    GraphTraverser,
)
from edu_law_eval.legacy_retrieval.hierarchical.retriever import (
    EntityAliasResolver,
    HierarchicalRetrievalConfig,
    HierarchicalRetriever,
)
from edu_law_eval.legacy_retrieval.hierarchical.tree_expansion import (
    TreeExpander,
    TreeExpansionConfig,
    TreeNodeRecord,
    TreeOperator,
)
from edu_law_rag.graph.models import (
    EntityGraph,
    EntityType,
    GraphEntity,
    GraphRelation,
    RelationType,
    ReviewStatus,
    SupportingEvidence,
)
from edu_law_rag.graph.publication.builder import (
    EntityTreeMapping,
    RelationTreeMapping,
    TreeMappingArtifact,
)
from edu_law_rag.retrieval.content import ContentUnit
from edu_law_rag.retrieval.contracts import Evidence, RetrievalRequest


def _node(doc: str, label: str, kind: str, parent: str | None, order: int) -> TreeNodeRecord:
    return TreeNodeRecord(
        node_id=f"node:{doc}:{label}",
        document_id=doc,
        node_type=kind,
        parent_node_id=parent,
        order=order,
        hierarchy_path=(doc, label),
        text=label,
        page_start=1,
        page_end=1,
    )


def _entity(
    identifier: str, name: str, *nodes: str, kind: EntityType = EntityType.LEGAL_CONCEPT
) -> GraphEntity:
    return GraphEntity(
        entity_id=identifier,
        entity_type=kind,
        canonical_name=name,
        evidence=tuple(SupportingEvidence(node_id=n, quote=name) for n in nodes),
        confidence=0.9,
        review_status=ReviewStatus.APPROVED,
        model_name="synthetic",
        prompt_version="synthetic",
    )


def _relation(
    identifier: str,
    source: str,
    target: str,
    node: str,
    kind: RelationType = RelationType.REGULATES,
    quote: str = "rule",
) -> GraphRelation:
    return GraphRelation(
        relation_id=identifier,
        relation_type=kind,
        source_entity_id=source,
        target_entity_id=target,
        evidence=(SupportingEvidence(node_id=node, quote=quote),),
        confidence=0.9,
        review_status=ReviewStatus.APPROVED,
        model_name="synthetic",
        prompt_version="synthetic",
    )


def _tree(
    nodes: tuple[TreeNodeRecord, ...], graph: EntityGraph, *, budget: int = 20, siblings: int = 4
) -> TreeExpander:
    mapping = TreeMappingArtifact(
        clean_tree_sha256=graph.clean_tree_sha256,
        entity_mapping_count=len(graph.entities),
        relation_mapping_count=len(graph.relations),
        entity_mappings=tuple(
            EntityTreeMapping(
                entity_id=e.entity_id, supporting_node_ids=tuple(x.node_id for x in e.evidence)
            )
            for e in graph.entities
        ),
        relation_mappings=tuple(
            RelationTreeMapping(
                relation_id=r.relation_id, supporting_node_ids=tuple(x.node_id for x in r.evidence)
            )
            for r in graph.relations
        ),
    )
    return TreeExpander(
        nodes=nodes,
        graph=graph,
        mapping=mapping,
        config=TreeExpansionConfig(
            clean_tree_path=Path("tree.json"),
            graph_path=Path("graph.json"),
            mapping_path=Path("mapping.json"),
            max_expanded_nodes=budget,
            siblings_limit=siblings,
        ),
    )


def test_mapped_seeds_follow_source_rank_and_exclude_document_ancestors() -> None:
    root = _node("alpha", "root", "DOCUMENT", None, 0)
    first = _node("alpha", "first", "ARTICLE", root.node_id, 1)
    second = _node("alpha", "second", "ARTICLE", root.node_id, 2)
    graph = EntityGraph(
        clean_tree_sha256="a" * 64,
        entities=(
            _entity("entity:document", "Document", root.node_id, kind=EntityType.DOCUMENT),
            _entity("entity:a", "Second concept", second.node_id),
            _entity("entity:z", "First concept", first.node_id),
        ),
    )
    tree = _tree((root, first, second), graph)

    assert tree.mapped_entity_ids((first.node_id, second.node_id), limit=1) == ("entity:z",)
    assert tree.mapped_entity_ids((second.node_id, first.node_id), limit=1) == ("entity:a",)


def test_scoped_traversal_excludes_foreign_edges_before_node_budget() -> None:
    local = "node:alpha:article_1"
    foreign = "node:beta:article_1"
    graph = EntityGraph(
        clean_tree_sha256="a" * 64,
        entities=(
            _entity("entity:seed", "Shared concept", local, foreign),
            _entity("entity:foreign", "Foreign provision", foreign, kind=EntityType.PROVISION),
            _entity("entity:local", "Local provision", local, kind=EntityType.PROVISION),
        ),
        relations=(
            _relation("relation:a", "entity:foreign", "entity:seed", foreign),
            _relation("relation:z", "entity:local", "entity:seed", local),
        ),
    )
    traverser = GraphTraverser(
        graph,
        GraphTraversalConfig(
            graph_path=Path("graph.json"),
            allowed_relations=(RelationType.REGULATES,),
            max_nodes=2,
        ),
    )

    result = traverser.traverse(("entity:seed",), document_ids=("alpha",))

    assert result.visited_entity_ids == ("entity:seed", "entity:local")
    assert not result.was_truncated
    assert result.hits[1].path[0].supporting_node_ids == (local,)


def test_neighbor_relevance_precedes_relation_id_when_budget_is_full() -> None:
    node = "node:alpha:article_1"
    graph = EntityGraph(
        clean_tree_sha256="a" * 64,
        entities=(
            _entity("entity:seed", "Student rules", node),
            _entity("entity:irrelevant", "Attendance", node, kind=EntityType.PROVISION),
            _entity("entity:relevant", "Tuition waiver", node, kind=EntityType.PROVISION),
        ),
        relations=(
            _relation("relation:a", "entity:irrelevant", "entity:seed", node, quote="Attendance"),
            _relation("relation:z", "entity:relevant", "entity:seed", node, quote="Tuition waiver"),
        ),
    )
    traverser = GraphTraverser(
        graph,
        GraphTraversalConfig(
            graph_path=Path("graph.json"),
            allowed_relations=(RelationType.REGULATES,),
            max_nodes=2,
        ),
    )

    result = traverser.traverse(("entity:seed",), question="Tuition waiver")

    assert result.visited_entity_ids == ("entity:seed", "entity:relevant")
    assert result.was_truncated


class EmptyRetriever:
    async def retrieve(self, request: RetrievalRequest) -> tuple[Evidence, ...]:
        return ()


def test_document_mapping_is_filtered_before_final_fusion_quota() -> None:
    foreign = _node("beta", "article_1", "ARTICLE", None, 0)
    local = _node("alpha", "article_1", "ARTICLE", None, 0)
    graph = EntityGraph(
        clean_tree_sha256="a" * 64,
        entities=(_entity("entity:seed", "Tuition waiver", foreign.node_id, local.node_id),),
    )
    tree = _tree((foreign, local), graph)
    units = tuple(
        ContentUnit(
            node_id=n.node_id,
            document_id=n.document_id,
            node_type="ARTICLE",
            text=n.text,
            hierarchy_path=n.hierarchy_path,
            page_start=1,
            page_end=1,
            canonical_path="source.pdf",
        )
        for n in (foreign, local)
    )
    config = HierarchicalRetrievalConfig(
        clean_tree_path=Path("tree.json"),
        graph_path=Path("graph.json"),
        mapping_path=Path("mapping.json"),
        traversal_config_path=Path("traversal.yaml"),
        tree_expansion_config_path=Path("expansion.yaml"),
        standard_config_path=Path("standard.yaml"),
        tree_operators=(TreeOperator.SIBLINGS,),
        final_candidate_limit=1,
    )
    retriever = HierarchicalRetriever(
        standard_retriever=EmptyRetriever(),
        tree_expander=tree,
        entity_resolver=EntityAliasResolver(graph),
        content_units=units,
        config=config,
        graph_traverser=GraphTraverser(
            graph,
            GraphTraversalConfig(
                graph_path=Path("graph.json"),
                allowed_relations=(RelationType.REGULATES,),
            ),
        ),
    )

    result = asyncio.run(
        retriever.retrieve(
            RetrievalRequest(
                question="Tuition waiver",
                document_ids=("alpha",),
                top_k=1,
            )
        )
    )

    assert tuple(e.node_id for e in result) == (local.node_id,)


def test_article_expansion_does_not_spend_budget_on_parent_or_covered_children() -> None:
    root = _node("alpha", "root", "DOCUMENT", None, 0)
    chapter = _node("alpha", "chapter", "CHAPTER", root.node_id, 1)
    source = _node("alpha", "article_1", "ARTICLE", chapter.node_id, 2)
    target = _node("alpha", "article_2", "ARTICLE", chapter.node_id, 3)
    child = _node("alpha", "clause", "CLAUSE", source.node_id, 4)
    tree = _tree(
        (root, chapter, source, target, child), EntityGraph(clean_tree_sha256="a" * 64), budget=1
    )

    result = tree.expand((source.node_id,), tuple(TreeOperator), article_only=True)

    assert result.expanded_node_ids == (target.node_id,)
    assert not result.was_truncated


def test_article_expansion_prefers_reference_over_sibling_and_keeps_provenance() -> None:
    chapter = _node("alpha", "chapter", "CHAPTER", None, 0)
    source = _node("alpha", "article_1", "ARTICLE", chapter.node_id, 1)
    sibling = _node("alpha", "article_2", "ARTICLE", chapter.node_id, 2)
    target = _node("alpha", "article_3", "ARTICLE", None, 3)
    graph = EntityGraph(
        clean_tree_sha256="a" * 64,
        entities=(
            _entity("entity:source", "Source", source.node_id, kind=EntityType.PROVISION),
            _entity("entity:target", "Target", target.node_id, kind=EntityType.PROVISION),
        ),
        relations=(
            _relation(
                "relation:reference",
                "entity:source",
                "entity:target",
                source.node_id,
                kind=RelationType.REFERS_TO,
            ),
        ),
    )
    tree = _tree((chapter, source, sibling, target), graph, budget=1)

    result = tree.expand((source.node_id,), tuple(TreeOperator), article_only=True)

    assert result.expanded_node_ids == (target.node_id,)
    assert result.hits[0].traces[0].relation_id == "relation:reference"
    assert result.hits[0].traces[0].supporting_node_ids == (source.node_id,)
    assert result.was_truncated


def test_sibling_expansion_selects_nearest_sibling_instead_of_first_in_chapter() -> None:
    chapter = _node("alpha", "chapter", "CHAPTER", None, 0)
    articles = tuple(
        _node("alpha", f"article_{i}", "ARTICLE", chapter.node_id, i) for i in range(1, 9)
    )
    tree = _tree((chapter, *articles), EntityGraph(clean_tree_sha256="a" * 64), siblings=2)

    result = tree.expand((articles[5].node_id,), (TreeOperator.SIBLINGS,))

    assert result.expanded_node_ids == (articles[4].node_id, articles[6].node_id)


def test_reference_projection_deduplicates_and_scopes_before_operator_quota() -> None:
    source = _node("alpha", "source", "ARTICLE", None, 0)
    foreign = _node("beta", "foreign", "ARTICLE", None, 0)
    target = _node("alpha", "target", "ARTICLE", None, 1)
    last = _node("alpha", "last", "ARTICLE", None, 2)
    children = tuple(_node("alpha", f"clause_{i}", "CLAUSE", target.node_id, i) for i in range(6))
    graph = EntityGraph(
        clean_tree_sha256="a" * 64,
        entities=(
            _entity("entity:source", "Source", source.node_id, kind=EntityType.PROVISION),
            _entity(
                "entity:target",
                "Target",
                foreign.node_id,
                *(n.node_id for n in children),
                last.node_id,
                kind=EntityType.PROVISION,
            ),
        ),
        relations=(
            _relation(
                "relation:reference",
                "entity:source",
                "entity:target",
                source.node_id,
                kind=RelationType.REFERS_TO,
            ),
        ),
    )
    tree = _tree((source, foreign, target, last, *children), graph)

    result = tree.expand(
        (source.node_id,),
        (TreeOperator.REFERENCED_NODES,),
        article_only=True,
        document_ids=("alpha",),
    )

    assert result.expanded_node_ids == (target.node_id, last.node_id)
    assert not result.was_truncated
    assert len(result.hits[0].traces) == 6
    assert all("mappedNode=node:alpha:clause_" in t.reason for t in result.hits[0].traces)


def test_scoped_traversal_rejects_edge_with_only_foreign_support_even_if_endpoint_is_local() -> (
    None
):
    local, foreign = "node:alpha:article_1", "node:beta:article_1"
    graph = EntityGraph(
        clean_tree_sha256="a" * 64,
        entities=(
            _entity("entity:seed", "Shared", local, foreign),
            _entity("entity:target", "Local", local),
        ),
        relations=(_relation("relation:foreign", "entity:target", "entity:seed", foreign),),
    )
    traverser = GraphTraverser(
        graph,
        GraphTraversalConfig(
            graph_path=Path("graph.json"), allowed_relations=(RelationType.REGULATES,)
        ),
    )
    assert traverser.traverse(("entity:seed",), document_ids=("alpha",)).visited_entity_ids == (
        "entity:seed",
    )
