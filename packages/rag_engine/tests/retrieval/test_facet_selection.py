"""Facet packing preserves whole legal proofs; ranks are only a coverage proxy."""

import pytest
from edu_law_rag.retrieval.hierarchical_rag.families import EvidenceFamilyIndex
from edu_law_rag.retrieval.hierarchical_rag.profile import QueryProfile
from edu_law_rag.retrieval.hierarchical_rag.selection import (
    CoverageAwareSelector,
    FacetRanking,
    FamilyCandidate,
    SelectionPolicy,
)


def fixture():
    records = {}
    for name, kind, parent, text, doc in (
        ("heading", "ARTICLE", None, "Topic heading", "d1"),
        ("a", "CLAUSE", "heading", "Rule A.", "d1"),
        ("point", "POINT", "a", "Exception.", "d1"),
        ("b", "CLAUSE", None, "Rule B.", "d2"),
        ("c", "CLAUSE", "heading", "Rule C.", "d1"),
    ):
        records[name] = {
            "node_id": name,
            "node_type": kind,
            "parent_node_id": parent,
            "source_text": text,
            "document_id": doc,
            "hierarchy_path": [name],
            "order": len(records),
            "provenance": {},
        }
    index = EvidenceFamilyIndex(records, set(records))
    selector = CoverageAwareSelector(records, index)
    candidates = [
        FamilyCandidate(n, records[n]["document_id"], 4 - i, i, None, (n,))
        for i, n in enumerate(("a", "b", "c", "heading"))
    ]
    return selector, candidates


def run(policy=SelectionPolicy.FACET_COVERAGE, *, budget=1000, facets=None, targets=()):
    selector, candidates = fixture()
    return selector.select(
        candidates,
        QueryProfile(targets, False, False, False, False),
        "request",
        budget,
        policy=policy,
        facets=facets
        if facets is not None
        else (
            FacetRanking("first intent", ("a", "b", "c")),
            FacetRanking("second intent", ("c", "b", "a")),
        ),
    )


def test_complementary_family_precedes_redundant_high_fused_score():
    result = run()
    assert result["selectionTrace"]["selectedFamilies"] == ["a", "c", "b", "heading"]
    assert run(SelectionPolicy.FUSED)["selectionTrace"]["selectedFamilies"] == [
        "a",
        "b",
        "c",
        "heading",
    ]
    assert {x["nodeId"] for x in result["context"]} == {"a", "point", "b", "c", "heading"}


def test_budget_does_not_split_family_or_count_deferred_as_covered():
    result = run(budget=len(b"Rule A.Exception.Rule C."))
    assert result["selectionTrace"]["selectedFamilies"] == ["a", "c"]
    assert {x["nodeId"] for x in result["context"]} == {"a", "point", "c"}
    assert result["contextBytes"] == len(b"Rule A.Exception.Rule C.")
    assert result["selectionTrace"]["facetCoverageProxy"] == [1, 1]
    assert result["selectionTrace"]["partialFamilies"] == []


def test_unaffordable_best_family_never_inflates_coverage():
    result = run(budget=len(b"Rule B.Rule C."))
    assert "a" not in result["selectionTrace"]["selectedFamilies"]
    assert result["selectionTrace"]["facetCoverageProxy"][0] == 0.5
    assert "point" not in {x["nodeId"] for x in result["context"]}


@pytest.mark.parametrize("facets", [(), (FacetRanking("only", ("c", "b", "a")),)])
def test_missing_or_one_facet_keeps_fused_context(facets):
    assert run(facets=facets)["context"] == run(SelectionPolicy.FUSED)["context"]


def test_required_documents_and_stable_ties_are_preserved():
    assert run(targets=("d1", "d2"))["selectionTrace"]["selectedFamilies"][:2] == ["a", "b"]
    assert run() == run()


def test_bad_ranking_references_fail_explicitly():
    with pytest.raises(ValueError, match="ranking"):
        run(facets=(FacetRanking("first", ("a", "a")), FacetRanking("second", ("c",))))
    with pytest.raises(ValueError, match="ranking"):
        run(facets=(FacetRanking("first", ("unknown",)), FacetRanking("second", ("c",))))
