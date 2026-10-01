from pathlib import Path

from edu_law_rag.retrieval.content import ContentStrategy, ContentUnit, load_content_units
from edu_law_rag.retrieval.ranking import (
    Bm25Index,
    DenseIndex,
    reciprocal_rank_fusion,
    token_overlap_rerank,
)

REPO_ROOT = next(
    parent for parent in Path(__file__).resolve().parents if (parent / "pyproject.toml").is_file()
)


def _unit(node_id: str, text: str) -> ContentUnit:
    return ContentUnit(
        node_id=node_id,
        document_id="vnu_qd_3626_2022",
        node_type="ARTICLE",
        text=text,
        hierarchy_path=("3626/QĐ-ĐHQGHN", text),
        page_start=1,
        page_end=1,
        canonical_path="data/main_data/canonical/example.pdf",
    )


def test_bm25_prioritizes_the_matching_legal_content() -> None:
    index = Bm25Index(
        (
            _unit("node:withdraw", "Rút bớt học phần đã đăng ký"),
            _unit("node:graduate", "Điều kiện công nhận tốt nghiệp"),
        )
    )

    ranked = index.search("Khi nào được rút học phần?", limit=2)

    assert ranked[0].node_id == "node:withdraw"
    assert ranked[0].rank == 1


def test_rrf_is_deterministic_and_records_all_contributing_methods() -> None:
    fused = reciprocal_rank_fusion(
        {
            "DENSE": ("node:a", "node:b"),
            "LEXICAL": ("node:b", "node:c"),
        },
        limit=3,
        rank_constant=60,
    )

    assert [item.node_id for item in fused] == ["node:b", "node:a", "node:c"]
    assert fused[0].methods == ("DENSE", "LEXICAL")


def test_weighted_rrf_can_prioritize_the_stronger_lexical_signal() -> None:
    fused = reciprocal_rank_fusion(
        {
            "DENSE": ("node:dense", "node:target"),
            "LEXICAL": ("node:target", "node:lexical"),
        },
        method_weights={"DENSE": 1.0, "LEXICAL": 2.0},
        limit=3,
    )

    assert fused[0].node_id == "node:target"


def test_content_loader_uses_only_published_legal_nodes() -> None:
    articles = load_content_units(
        REPO_ROOT / "output/archives/legacy-processed/clean-tree.json", ContentStrategy.ARTICLE_ONLY
    )
    legal_content = load_content_units(
        REPO_ROOT / "output/archives/legacy-processed/clean-tree.json",
        ContentStrategy.LEGAL_CONTENT,
    )

    assert len(articles) == 164
    assert len(legal_content) > len(articles)
    assert {unit.document_id for unit in legal_content} == {
        "vnu_qd_3079_2010",
        "vnu_qd_5115_2014",
        "vnu_qd_3626_2022",
    }
    assert all(unit.node_type in {"ARTICLE", "CLAUSE", "POINT"} for unit in legal_content)
    article_23 = next(
        unit
        for unit in articles
        if unit.node_id == "node:vnu_qd_3626_2022:attached_regulation:article_23"
    )
    assert "2 tuần kể từ đầu học kỳ chính" in article_23.text
    assert article_23.page_end >= article_23.page_start


def test_dense_index_uses_cosine_similarity_with_stable_ties() -> None:
    units = (_unit("node:a", "A"), _unit("node:b", "B"))
    index = DenseIndex(units, ((1.0, 0.0), (0.0, 1.0)))

    ranked = index.search((0.9, 0.1), limit=2)

    assert [item.node_id for item in ranked] == ["node:a", "node:b"]


def test_token_overlap_reranker_only_reorders_supplied_candidates() -> None:
    units = (
        _unit("node:graduate", "Điều kiện tốt nghiệp"),
        _unit("node:withdraw", "Rút bớt học phần"),
    )
    fused = reciprocal_rank_fusion({"DENSE": ("node:graduate", "node:withdraw")}, limit=2)

    reranked = token_overlap_rerank(
        "Khi nào được rút học phần?", fused, units, limit=2, overlap_weight=0.8
    )

    assert [item.node_id for item in reranked] == ["node:withdraw", "node:graduate"]
