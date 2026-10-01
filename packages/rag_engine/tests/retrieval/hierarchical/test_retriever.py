from __future__ import annotations

import asyncio
from pathlib import Path

import pytest
import yaml
from edu_law_eval.legacy_retrieval.hierarchical.retriever import (
    EntityAliasResolver,
    HierarchicalRetrievalConfig,
    _select_comparative_document_coverage,
    load_hierarchical_config,
    load_hierarchical_retriever,
)
from edu_law_rag.graph.entities.canonicalization import EntityRedirect, EntityRedirectMap
from edu_law_rag.graph.models import (
    EntityGraph,
    EntityType,
    GraphEntity,
    ReviewStatus,
    SupportingEvidence,
    load_entity_graph,
)
from edu_law_rag.retrieval.content import ContentUnit
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod, RetrievalRequest
from edu_law_rag.retrieval.ranking import FusedHit

REPO_ROOT = next(
    parent for parent in Path(__file__).resolve().parents if (parent / "pyproject.toml").is_file()
)
CONFIG_PATH = Path("configs/retrieval/hierarchical-v1.yaml")


@pytest.mark.parametrize("weight", [0.0, 0.15])
def test_reranker_can_be_disabled_without_normalizing_fusion_scores(
    tmp_path: Path, weight: float
) -> None:
    payload = yaml.safe_load((REPO_ROOT / CONFIG_PATH).read_text(encoding="utf-8"))
    payload["tokenOverlapWeight"] = weight
    config_path = tmp_path / "hierarchical.yaml"
    config_path.write_text(yaml.safe_dump(payload), encoding="utf-8")
    retriever = load_hierarchical_retriever(
        repository_root=REPO_ROOT,
        config_path=config_path,
        standard_retriever=FixedStandardRetriever(),
    )

    evidence = asyncio.run(
        retriever.retrieve(RetrievalRequest(question="Chuyển trường", top_k=5))
    )

    assert evidence
    assert all(
        (RetrievalMethod.RERANK in item.retrieval_methods) == (weight > 0)
        for item in evidence
    )
    assert all(
        any(step.method is RetrievalMethod.RERANK for step in item.trace) == (weight > 0)
        for item in evidence
    )
    if weight == 0:
        assert all(0 < item.score < 0.1 for item in evidence)
    else:
        assert max(item.score for item in evidence) >= 0.85


def test_matched_config_changes_only_overlap_weight() -> None:
    original = load_hierarchical_config(REPO_ROOT / "configs/retrieval/hierarchical-v4-2.yaml")
    matched = load_hierarchical_config(
        REPO_ROOT / "configs/retrieval/hierarchical-v4-2-matched.yaml"
    )
    assert matched.token_overlap_weight == 0
    assert original.model_dump(exclude={"token_overlap_weight"}) == matched.model_dump(
        exclude={"token_overlap_weight"}
    )


class FixedStandardRetriever:
    def __init__(self) -> None:
        self.requests: list[RetrievalRequest] = []

    async def retrieve(self, request: RetrievalRequest) -> tuple[Evidence, ...]:
        self.requests.append(request)
        return (
            Evidence(
                node_id=("node:vnu_qd_3626_2022:attached_regulation:article_29"),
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

    evidence = asyncio.run(retriever.retrieve(RetrievalRequest(question="Chuyển trường", top_k=3)))

    assert standard.requests[0].top_k == 10
    assert len(evidence) <= 3


def test_alias_resolver_returns_typed_approved_entity_with_match_trace() -> None:
    graph = load_entity_graph(REPO_ROOT / "output/archives/legacy-processed/clean-graph.json")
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
    graph = load_entity_graph(REPO_ROOT / "output/archives/legacy-processed/clean-graph.json")
    resolver = EntityAliasResolver(graph)

    dual_program = resolver.resolve(
        "Việc học đồng thời hai chương trình được quy định thế nào?", limit=20
    )
    withdrawal = resolver.resolve("Quy định rút học phần thay đổi ra sao?", limit=20)

    assert {
        "entity:legal_concept:895ac84898f59dcf1de9a60e",
        "entity:legal_concept:97cebc2c11766c4cdfd4b9dc",
        "entity:legal_concept:2ba8675c4e453928f75ab8a1",
    }.issubset({match.entity_id for match in dual_program})
    assert {
        "entity:legal_concept:31bf3dbe50b6a67215b467cc",
        "entity:legal_concept:798737b05ec9d9e7f9324c17",
    }.issubset({match.entity_id for match in withdrawal})


def test_alias_resolver_uses_short_legal_heading_from_specific_provision_label() -> None:
    graph = load_entity_graph(
        REPO_ROOT / "output/archives/legacy-processed/clean-graph-v4-final.json"
    )

    matches = EntityAliasResolver(graph).resolve(
        "Khóa học được định nghĩa trong điều nào của quy chế 2022?",
        limit=8,
    )

    assert "entity:provision:18b41f4004529f6e28af2cb3" in {match.entity_id for match in matches}


def test_comparative_selection_covers_each_explicit_corpus_year() -> None:
    units = tuple(
        ContentUnit(
            node_id=f"node:vnu_qd_{year}_{year}:article_{rank}",
            document_id=f"vnu_qd_{year}_{year}",
            node_type="ARTICLE",
            text=f"Quy định {year}",
            hierarchy_path=(str(year),),
            page_start=1,
            page_end=1,
            canonical_path=f"data/main_data/{year}.pdf",
        )
        for rank, year in enumerate((2014, 2022, 2014, 2022, 2014, 2010), 1)
    )
    candidates = tuple(
        FusedHit(
            node_id=unit.node_id,
            score=1 / rank,
            methods=("STANDARD", "RERANK") if rank == 6 else ("GRAPH", "RERANK"),
        )
        for rank, unit in enumerate(units, 1)
    )

    selected = _select_comparative_document_coverage(
        "So sánh quy chế 2010, 2014 và 2022",
        candidates,
        {unit.node_id: unit for unit in units},
        limit=5,
    )

    selected_node_ids = {hit.node_id for hit in selected}
    selected_years = {unit.document_id[-4:] for unit in units if unit.node_id in selected_node_ids}
    assert selected_years == {
        "2010",
        "2014",
        "2022",
    }
    assert candidates[5] in selected
    assert candidates[4] not in selected


def test_non_comparative_selection_keeps_original_relevance_order() -> None:
    units = tuple(
        ContentUnit(
            node_id=f"node:vnu_qd_{year}_{year}:article_1",
            document_id=f"vnu_qd_{year}_{year}",
            node_type="ARTICLE",
            text=f"Quy định {year}",
            hierarchy_path=(str(year),),
            page_start=1,
            page_end=1,
            canonical_path=f"data/main_data/{year}.pdf",
        )
        for year in (2014, 2022, 2010)
    )
    candidates = tuple(
        FusedHit(node_id=unit.node_id, score=1 / rank, methods=("GRAPH", "RERANK"))
        for rank, unit in enumerate(units, 1)
    )

    selected = _select_comparative_document_coverage(
        "Quy chế 2022 quy định thế nào?",
        candidates,
        {unit.node_id: unit for unit in units},
        limit=2,
    )

    assert selected == candidates[:2]


def test_alias_resolver_exposes_ambiguity_group_without_tie_breaking() -> None:
    entity_ids = (
        "entity:legal_concept:credit-a",
        "entity:legal_concept:credit-b",
    )
    graph = EntityGraph(
        schema_version="4.0",
        clean_tree_sha256="a" * 64,
        entities=tuple(
            GraphEntity(
                entity_id=entity_id,
                entity_type=EntityType.LEGAL_CONCEPT,
                canonical_name=f"Khái niệm {index}",
                aliases=("tín chỉ",),
                evidence=(SupportingEvidence(node_id=f"node:{index}", quote="tín chỉ"),),
                confidence=0.9,
                review_status=ReviewStatus.APPROVED,
                model_name="DeepSeek-V4-Flash",
                prompt_version="entity-extraction-v4-closed-coverage-deepseek-json",
            )
            for index, entity_id in enumerate(entity_ids, 1)
        ),
    )

    matches = EntityAliasResolver(graph).resolve("Quy định về tín chỉ", limit=2)

    assert {match.entity_id for match in matches} == set(entity_ids)
    assert all(match.ambiguity_entity_ids == entity_ids for match in matches)


def test_alias_resolver_canonicalizes_redirected_seed_ids() -> None:
    canonical_id = "entity:legal_concept:canonical"
    redirected_id = "entity:legal_concept:merged"
    graph = EntityGraph(
        schema_version="4.0",
        clean_tree_sha256="a" * 64,
        entities=(
            GraphEntity(
                entity_id=canonical_id,
                entity_type=EntityType.LEGAL_CONCEPT,
                canonical_name="Học cải thiện",
                evidence=(SupportingEvidence(node_id="node:article", quote="học cải thiện"),),
                confidence=0.9,
                review_status=ReviewStatus.APPROVED,
                model_name="DeepSeek-V4-Flash",
                prompt_version="entity-extraction-v4-closed-coverage-deepseek-json",
            ),
        ),
    )
    redirects = EntityRedirectMap(
        source_graph_sha256="b" * 64,
        final_review_sha256="c" * 64,
        redirects=(
            EntityRedirect(
                source_entity_id=redirected_id,
                target_entity_id=canonical_id,
                case_ids=("case:1",),
            ),
        ),
    )

    resolver = EntityAliasResolver(graph, redirect_map=redirects)

    assert resolver.canonicalize_entity_ids((redirected_id, canonical_id)) == (canonical_id,)


def test_hierarchical_v2_config_requires_redirect_map() -> None:
    config = HierarchicalRetrievalConfig.model_validate(
        {
            "schemaVersion": "2.0",
            "cleanTreePath": "output/archives/legacy-processed/clean-tree.json",
            "graphPath": "output/archives/legacy-processed/clean-graph-v4.json",
            "mappingPath": "output/archives/legacy-processed/entity-tree-mapping-v4.json",
            "entityRedirectsPath": "data/graph_extraction/entity-redirects-v4.json",
            "traversalConfigPath": "configs/graph/traversal-v4.yaml",
            "treeExpansionConfigPath": "configs/retrieval/tree-expansion-v4.yaml",
            "standardConfigPath": "configs/retrieval/standard-v1.yaml",
            "treeOperators": [
                "PARENT",
                "CHILDREN",
                "SIBLINGS",
                "REFERENCED_NODES",
            ],
        }
    )

    assert config.entity_redirects_path == Path("data/graph_extraction/entity-redirects-v4.json")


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

    evidence = asyncio.run(retriever.retrieve(RetrievalRequest(question="Chuyển trường", top_k=20)))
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
        retriever.retrieve(RetrievalRequest(question="Các quy định về chuyển trường", top_k=8))
    )

    assert 1 <= len(evidence) <= 8
    assert all(item.trace for item in evidence)
    graph_expansion_steps = [
        step
        for item in evidence
        for step in item.trace
        if step.method is RetrievalMethod.GRAPH and "relationPath=" in (step.reason or "")
    ]
    assert graph_expansion_steps
    assert all("relationTypes=" in (step.reason or "") for step in graph_expansion_steps)
    structural_keys = tuple(retriever.structural_key(item.node_id) for item in evidence)
    assert structural_keys == tuple(sorted(structural_keys))
    assert all(retriever.has_supporting_tree_node(item.node_id) for item in evidence)
