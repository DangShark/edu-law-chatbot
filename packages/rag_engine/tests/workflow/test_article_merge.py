"""ADR-0099 ARTICLE_MERGE_V1: short articles are presented whole, ranking unchanged."""

from __future__ import annotations

import asyncio
from pathlib import Path

import pytest
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod, RetrievalRequest
from edu_law_rag.retrieval.sources import CitationMetadata, SourceResolver
from edu_law_rag.workflow.article_merge import cap_context_bytes, merge_short_articles
from edu_law_rag.workflow.contracts import QuestionContext
from edu_law_rag.workflow.engine import AdaptiveWorkflow

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "pyproject.toml").is_file())
TREE = (
    ROOT
    / "data/indexes/hierarchical-rag-aiteamvn-2048-v1-full-reviewed-20261015/citation-tree.json"
)
DOC = "vnu_qd_3626_2022"
SHORT, LONG = "doc:article_1", "doc:article_2"
ARTICLES = {
    SHORT: ("Điều 1. Ngắn\n1. Khoản một.\n2. Khoản hai.", (SHORT, f"{SHORT}:c1", f"{SHORT}:c2")),
    LONG: ("Điều 2. Dài\n" + "x" * 400, (LONG, f"{LONG}:c1", f"{LONG}:c2")),
}


def _evidence(node: str, text: str = "t", doc: str = DOC) -> Evidence:
    return Evidence(node_id=node, document_id=doc, text=text, covered_node_ids=(node,),
                    hierarchy_path=(node,), page_start=1, page_end=1,
                    retrieval_methods=(RetrievalMethod.DENSE,), score=0.5)


class Sources:
    def article_for(self, node_id: str) -> str | None:
        return next((a for a, (_, nodes) in ARTICLES.items() if node_id in nodes), None)

    def resolve(self, node_id: str) -> CitationMetadata:
        text, covered = ARTICLES.get(node_id, ("t", (node_id,)))
        return CitationMetadata(
            node_id=node_id, document_id=DOC, document_number="3626/2022", document_title="Q",
            hierarchy_path=("Điều",), excerpt=text, canonical_path="data/main_data/canonical/x.pdf",
            canonical_page_start=2, canonical_page_end=3, covered_node_ids=covered,
        )


def test_short_article_replaces_first_unit_and_drops_later_siblings() -> None:
    units = (_evidence(f"{SHORT}:c2"), _evidence("other"), _evidence(f"{SHORT}:c1"))
    merged = merge_short_articles(units, Sources(), max_article_bytes=200)
    assert [u.node_id for u in merged] == [SHORT, "other"]
    assert merged[0].text == ARTICLES[SHORT][0]
    assert merged[0].covered_node_ids == ARTICLES[SHORT][1]
    assert (merged[0].page_start, merged[0].page_end, merged[0].score) == (2, 3, 0.5)


def test_long_article_keeps_clause_units() -> None:
    units = (_evidence(f"{LONG}:c1"), _evidence(f"{LONG}:c2"))
    assert merge_short_articles(units, Sources(), max_article_bytes=200) == units


def test_cross_document_article_is_rejected() -> None:
    with pytest.raises(ValueError, match="crosses"):
        merge_short_articles((_evidence(f"{SHORT}:c1", doc="other_doc"),), Sources(), 200)


def test_cap_keeps_order_and_skips_units_that_do_not_fit() -> None:
    units = (_evidence("a", "x" * 6), _evidence("b", "x" * 6), _evidence("c", "x" * 3))
    assert [u.node_id for u in cap_context_bytes(units, 10)] == ["a", "c"]


def test_source_resolver_maps_clause_and_point_to_their_article() -> None:
    resolver = SourceResolver(clean_tree_path=TREE, repository_root=ROOT)
    article = "node:vnu_qd_3626_2022:attached_regulation:article_22"
    clause = f"{article}:clause_1"
    assert resolver.article_for(clause) == article
    assert resolver.article_for(article) == article
    assert clause in resolver.resolve(article).covered_node_ids
    assert resolver.article_for("not-a-node") is None


class _Retriever:
    def __init__(self) -> None:
        self.units = (_evidence(f"{SHORT}:c1"), _evidence(f"{SHORT}:c2"), _evidence("other"))

    async def retrieve(self, request: RetrievalRequest) -> tuple[Evidence, ...]:
        return self.units


def _retrieve(merge: int | None, *, hybrid: bool) -> tuple[str, ...]:
    workflow = AdaptiveWorkflow(
        provider=FakeJsonChatProvider(model="fake", responses=()), retriever=_Retriever(),
        hybrid_retriever=_Retriever(), sources=Sources(),  # type: ignore[arg-type]
        article_merge_bytes=merge,
    )
    result = asyncio.run(workflow.retrieve(
        "Khoản một là gì?", QuestionContext(document_id=DOC), request_id="m",
        **({"hybrid_only": True} if hybrid else {"hierarchical_rag_only": True}),
    ))
    return tuple(item.node_id for item in result.evidence)


@pytest.mark.parametrize("hybrid", [True, False])
def test_workflow_applies_merge_to_both_branches_only_when_enabled(hybrid: bool) -> None:
    assert _retrieve(None, hybrid=hybrid) == (f"{SHORT}:c1", f"{SHORT}:c2", "other")
    assert _retrieve(200, hybrid=hybrid) == (SHORT, "other")


def test_invalid_merge_threshold_is_rejected() -> None:
    with pytest.raises(ValueError):
        AdaptiveWorkflow(provider=FakeJsonChatProvider(model="fake", responses=()),
                         retriever=_Retriever(), sources=Sources(),  # type: ignore[arg-type]
                         article_merge_bytes=0)


def test_head_window_limits_merging_but_still_drops_covered_tail_units() -> None:
    units = (_evidence("other"), _evidence(f"{SHORT}:c1"), _evidence(f"{SHORT}:c2"))
    head1 = merge_short_articles(units, Sources(), max_article_bytes=200, head_units=1)
    assert [u.node_id for u in head1] == ["other", f"{SHORT}:c1", f"{SHORT}:c2"]
    head2 = merge_short_articles(units, Sources(), max_article_bytes=200, head_units=2)
    assert [u.node_id for u in head2] == ["other", SHORT]


def test_settings_load_the_selected_dev_threshold() -> None:
    from edu_law_rag.workflow.article_merge import ArticleMergeSettings

    settings = ArticleMergeSettings.load(ROOT)
    assert (settings.max_article_bytes, settings.head_units) == (1800, 5)
