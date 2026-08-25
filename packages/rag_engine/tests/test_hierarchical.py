from __future__ import annotations

import asyncio
from pathlib import Path

from edu_law_rag.contracts import Evidence, RetrievalMethod, RetrievalRequest
from edu_law_rag.graph import EntityType, load_entity_graph
from edu_law_rag.hierarchical import (
    EntityAliasResolver,
    load_hierarchical_retriever,
)

REPO_ROOT = Path(__file__).resolve().parents[3]
CONFIG_PATH = Path("configs/retrieval/hierarchical-v1.yaml")


class FixedStandardRetriever:
    def __init__(self) -> None:
        self.requests: list[RetrievalRequest] = []

    async def retrieve(self, request: RetrievalRequest) -> tuple[Evidence, ...]:
        self.requests.append(request)
        return (
            Evidence(
                node_id=(
                    "node:vnu_qd_3626_2022:attached_regulation:article_29"
                ),
                document_id="vnu_qd_3626_2022",
                text="Điều 29. Chuyển trường",
                hierarchy_path=("Quy chế", "Chương IV", "Điều 29"),
                page_start=28,
                page_end=29,
                retrieval_methods=(RetrievalMethod.LEXICAL,),
                score=1.0,
            ),
        )


def test_hierarchical_retriever_uses_configured_standard_candidate_pool() -> None:
    standard = FixedStandardRetriever()
    retriever = load_hierarchical_retriever(
        repository_root=REPO_ROOT,
        config_path=CONFIG_PATH,
        standard_retriever=standard,
    )

    evidence = asyncio.run(
        retriever.retrieve(RetrievalRequest(question="Chuyển trường", top_k=3))
    )

    assert standard.requests[0].top_k == 10
    assert len(evidence) <= 3


def test_alias_resolver_returns_typed_approved_entity_with_match_trace() -> None:
    graph = load_entity_graph(REPO_ROOT / "data/processed/clean-graph.json")
    resolver = EntityAliasResolver(graph)

    matches = resolver.resolve("Sinh viên cần làm gì để được chuyển trường?", limit=5)

    assert matches
    assert any(
        match.entity_type is EntityType.LEGAL_CONCEPT
        and match.matched_phrase.casefold() == "chuyển trường"
        for match in matches
    )
    assert all(match.score > 0 for match in matches)


def test_alias_resolver_bridges_reviewed_regulatory_term_equivalences() -> None:
    graph = load_entity_graph(REPO_ROOT / "data/processed/clean-graph.json")
    resolver = EntityAliasResolver(graph)

    dual_program = resolver.resolve(
        "Việc học đồng thời hai chương trình được quy định thế nào?", limit=20
    )
    withdrawal = resolver.resolve(
        "Quy định rút học phần thay đổi ra sao?", limit=20
    )

    assert {
        "entity:legal_concept:895ac84898f59dcf1de9a60e",
        "entity:legal_concept:97cebc2c11766c4cdfd4b9dc",
        "entity:legal_concept:2ba8675c4e453928f75ab8a1",
    }.issubset({match.entity_id for match in dual_program})
    assert {
        "entity:legal_concept:31bf3dbe50b6a67215b467cc",
        "entity:legal_concept:798737b05ec9d9e7f9324c17",
    }.issubset({match.entity_id for match in withdrawal})


def test_hierarchical_retriever_maps_reference_to_real_tree_evidence() -> None:
    retriever = load_hierarchical_retriever(
        repository_root=REPO_ROOT,
        config_path=CONFIG_PATH,
        standard_retriever=FixedStandardRetriever(),
    )

    evidence = asyncio.run(
        retriever.retrieve(
            RetrievalRequest(
                question="Điều kiện chuyển trường có tham chiếu đến quy định nào?",
                top_k=20,
            )
        )
    )

    ids = tuple(item.node_id for item in evidence)
    assert "node:vnu_qd_3626_2022:attached_regulation:article_24" in ids
    referenced = next(
        item
        for item in evidence
        if item.node_id == "node:vnu_qd_3626_2022:attached_regulation:article_24"
    )
    assert RetrievalMethod.TREE in referenced.retrieval_methods
    assert any(
        step.method is RetrievalMethod.TREE
        and "relation:refers_to:31c7a8d4a37a3c3cc4725c5b" in (step.reason or "")
        and "point_b" in (step.reason or "")
        for step in referenced.trace
    )


def test_projected_children_do_not_self_boost_the_source_article() -> None:
    retriever = load_hierarchical_retriever(
        repository_root=REPO_ROOT,
        config_path=CONFIG_PATH,
        standard_retriever=FixedStandardRetriever(),
    )

    evidence = asyncio.run(
        retriever.retrieve(RetrievalRequest(question="Chuyển trường", top_k=20))
    )
    source = next(
        item
        for item in evidence
        if item.node_id == "node:vnu_qd_3626_2022:attached_regulation:article_29"
    )

    assert not any(
        step.method is RetrievalMethod.TREE
        and "operator=CHILDREN" in (step.reason or "")
        and "sourceNode=node:vnu_qd_3626_2022:attached_regulation:article_29;"
        in (step.reason or "")
        for step in source.trace
    )


def test_hierarchical_output_is_bounded_traced_and_structurally_ordered() -> None:
    retriever = load_hierarchical_retriever(
        repository_root=REPO_ROOT,
        config_path=CONFIG_PATH,
        standard_retriever=FixedStandardRetriever(),
    )

    evidence = asyncio.run(
        retriever.retrieve(
            RetrievalRequest(question="Các quy định về chuyển trường", top_k=8)
        )
    )

    assert 1 <= len(evidence) <= 8
    assert all(item.trace for item in evidence)
    structural_keys = tuple(retriever.structural_key(item.node_id) for item in evidence)
    assert structural_keys == tuple(sorted(structural_keys))
    assert all(retriever.has_supporting_tree_node(item.node_id) for item in evidence)
