"""Real canonical ownership stays distinct from legacy article aggregation."""

from pathlib import Path

import pytest
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod
from edu_law_rag.retrieval.sources import SourceResolver
from edu_law_rag.workflow.source_catalog import quote_catalog
from edu_law_rag.workflow.source_witness import find_quote_span

ROOT = next(parent for parent in Path(__file__).resolve().parents
            if (parent / "pyproject.toml").is_file())
TREE = ROOT / "data/indexes/hierarchical-rag-aiteamvn-2048-v1/citation-tree.json"
ARTICLE = "node:vnu_qd_3079_2010:attached_regulation:article_43"
CHILD = ARTICLE + ":clause_8"


@pytest.fixture(scope="module")
def resolvers():
    return (
        SourceResolver(clean_tree_path=TREE, repository_root=ROOT, aggregate_articles=True),
        SourceResolver(clean_tree_path=TREE, repository_root=ROOT, aggregate_articles=False),
    )


def selected_article(resolver: SourceResolver, *, include_children: bool = True) -> Evidence:
    source = resolver.resolve(ARTICLE)
    return Evidence(
        node_id=source.node_id, document_id=source.document_id, text=source.excerpt,
        hierarchy_path=source.hierarchy_path, page_start=source.canonical_page_start,
        page_end=source.canonical_page_end,
        covered_node_ids=source.covered_node_ids if include_children else (),
        retrieval_methods=(RetrievalMethod.TREE,), score=1,
    )


@pytest.mark.parametrize("node", [
    ARTICLE,
    "node:vnu_qd_3626_2022:attached_regulation:article_22",
])
def test_resolve_own_preserves_intrinsic_text_fragments_pages_without_changing_legacy(
    resolvers, node,
):
    aggregated, intrinsic = resolvers
    legacy_before = aggregated.resolve(node)
    expected_own = intrinsic.resolve(node)
    assert legacy_before.excerpt != expected_own.excerpt  # Genuine aggregate fixture.

    actual_own = aggregated.resolve_own(node)

    assert actual_own == expected_own
    assert actual_own.source_fragments == expected_own.source_fragments
    assert actual_own.canonical_page_start == expected_own.canonical_page_start
    assert actual_own.canonical_page_end == expected_own.canonical_page_end
    assert aggregated.resolve(node) == legacy_before


def test_catalog_maps_every_quote_to_intrinsic_owner_not_aggregate_article(resolvers):
    aggregated, intrinsic = resolvers
    rows = quote_catalog((selected_article(aggregated),), aggregated)
    assert rows
    assert any(row["nodeId"] == ARTICLE for row in rows)
    assert any(row["nodeId"] == CHILD for row in rows)
    for row in rows:
        owner = intrinsic.resolve(row["nodeId"])
        assert find_quote_span(owner.excerpt, row["ownExcerpt"]) is not None
    child_text = intrinsic.resolve(CHILD).excerpt
    assert any(row["nodeId"] == CHILD and row["ownExcerpt"] == child_text for row in rows)
    assert all(child_text not in row["ownExcerpt"]
               for row in rows if row["nodeId"] == ARTICLE)


def test_catalog_cannot_borrow_unlisted_child_body_for_primary_article(resolvers):
    aggregated, intrinsic = resolvers
    rows = quote_catalog((selected_article(aggregated, include_children=False),), aggregated)
    assert rows and {row["nodeId"] for row in rows} == {ARTICLE}
    for row in rows:
        assert find_quote_span(intrinsic.resolve(ARTICLE).excerpt, row["ownExcerpt"]) is not None
    assert aggregated.resolve(ARTICLE).excerpt != intrinsic.resolve(ARTICLE).excerpt


def test_resolve_own_unknown_node_keeps_explicit_lookup_failure(resolvers):
    aggregated, _ = resolvers
    with pytest.raises(KeyError):
        aggregated.resolve_own("node:missing")
