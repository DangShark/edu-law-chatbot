"""Own-node quote catalogs cannot turn selected family text into new knowledge."""

import copy

import pytest
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod
from edu_law_rag.retrieval.sources import CitationMetadata
from edu_law_rag.workflow import source_catalog
from edu_law_rag.workflow.source_witness import bind_source_quote, find_quote_span

DOC = "synthetic-document"


def metadata(node="root", text="Root title.", **updates):
    return CitationMetadata(
        node_id=node, document_id=DOC, document_number="SYNTHETIC",
        document_title="Synthetic source", hierarchy_path=("Synthetic", node),
        excerpt=text, canonical_path="data/main_data/canonical/synthetic.pdf",
        canonical_page_start=7, canonical_page_end=7,
    ).model_copy(update=updates)


def evidence(text="Root title.", **updates):
    return Evidence(
        node_id="root", document_id=DOC, text=text, hierarchy_path=("Synthetic", "root"),
        page_start=7, page_end=7, retrieval_methods=(RetrievalMethod.TREE,), score=1,
    ).model_copy(update=updates)


class Sources:
    def __init__(self, entries):
        self.entries = entries

    def resolve(self, node):
        return self.entries[node]


def assert_owned_catalog(rows, shown, sources):
    for row in rows:
        assert set(row) == {"evidenceId", "nodeId", "documentId", "hierarchyPath", "ownExcerpt"}
        assert row["documentId"] == DOC
        span = row["ownExcerpt"]
        assert isinstance(span, str) and span.strip()
        bound = bind_source_quote(row["evidenceId"], row["nodeId"], span, shown, sources)
        assert bound.canonical is not None


def test_legacy_citable_source_list_keeps_exact_shape_order_and_canonical_excerpt():
    shown = evidence("Root title.\nChild rule.\nSecond rule.",
                     covered_node_ids=("root", "child", "second"))
    child = metadata("child", "Child rule.")
    second = metadata("second", "Second rule.")
    sources = Sources({"root": metadata(), "child": child, "second": second})
    assert source_catalog.citable_sources(shown, sources) == [
        {"nodeId": node, "hierarchyPath": source.hierarchy_path, "excerpt": source.excerpt}
        for node, source in (("child", child), ("second", second))
    ]


def test_family_catalog_separates_root_own_text_from_selected_child_body():
    shown = evidence("Root title.\nChild rule.", covered_node_ids=("child",))
    sources = Sources({"root": metadata(), "child": metadata("child", "Child rule.")})
    rows = source_catalog.quote_catalog((shown,), sources)
    assert {row["nodeId"] for row in rows} == {"root", "child"}
    assert_owned_catalog(rows, (shown,), sources)
    root = [row["ownExcerpt"] for row in rows if row["nodeId"] == "root"]
    child = [row["ownExcerpt"] for row in rows if row["nodeId"] == "child"]
    assert root == ["Root title."]
    assert child == ["Child rule."]


def test_primary_clipped_catalog_does_not_reveal_hidden_canonical_neighbors():
    shown = evidence("Visible middle.")
    sources = Sources({"root": metadata(
        text="Hidden earlier condition.\nVisible middle.\nHidden later exception.",
        canonical_page_start=6, canonical_page_end=8,
    )})
    rows = source_catalog.quote_catalog((shown,), sources)
    assert rows and all(row["nodeId"] == "root" for row in rows)
    assert "Visible middle." in [row["ownExcerpt"] for row in rows]
    assert "Hidden" not in str(rows)
    assert_owned_catalog(rows, (shown,), sources)


def test_parent_article_heading_is_not_advertised_as_child_own_excerpt():
    article = "node:synthetic:attached_regulation:article_17"
    child = article + ":clause_2"
    heading = "Điều 17. Canonical heading"
    shown = evidence(heading + "\nVisible body.", node_id=child, page_start=6)
    sources = Sources({
        child: metadata(child, "Visible body."),
        article: metadata(article, heading + "\nHidden sibling.",
                          source_fragments=(heading, "Hidden sibling."),
                          canonical_page_start=6, canonical_page_end=8),
    })
    rows = source_catalog.quote_catalog((shown,), sources)
    assert rows and {row["nodeId"] for row in rows} == {child}
    assert [row["ownExcerpt"] for row in rows] == ["Visible body."]
    assert_owned_catalog(rows, (shown,), sources)


def test_interleaved_fragments_are_individually_owned_not_a_joined_literal_quote():
    shown = evidence("Root title.\nIntro.\nNested rule.\nTail.",
                     covered_node_ids=("child", "nested"))
    sources = Sources({
        "root": metadata(),
        "child": metadata("child", "Intro.\nTail.", source_fragments=("Intro.", "Tail.")),
        "nested": metadata("nested", "Nested rule."),
    })
    rows = source_catalog.quote_catalog((shown,), sources)
    child_rows = [row["ownExcerpt"] for row in rows if row["nodeId"] == "child"]
    assert child_rows == ["Intro.", "Tail."]
    assert "Intro. Tail." not in child_rows
    assert_owned_catalog(rows, (shown,), sources)


@pytest.mark.parametrize("defect", ["foreign", "identity", "unknown", "page", "hidden",
                                    "missing_fragment", "uncovered"])
def test_untrustworthy_secondary_node_is_not_advertised_by_either_catalog(defect):
    shown = evidence("Root title.\nIntro.", covered_node_ids=("child",))
    child = metadata("child", "Intro.")
    if defect == "foreign":
        child = child.model_copy(update={"document_id": "foreign-document"})
    elif defect == "identity":
        child = child.model_copy(update={"node_id": "other-node"})
    elif defect == "page":
        child = child.model_copy(update={"canonical_page_end": 8})
    elif defect == "hidden":
        child = child.model_copy(update={"excerpt": "Hidden rule."})
    elif defect == "missing_fragment":
        child = child.model_copy(update={"excerpt": "Intro.\nHidden exception.",
                                         "source_fragments": ("Intro.", "Hidden exception.")})
    elif defect == "uncovered":
        shown = evidence("Root title.")
    entries = {"root": metadata()}
    if defect != "unknown":
        entries["child"] = child
    sources = Sources(entries)
    assert source_catalog.citable_sources(shown, sources) == []
    rows = source_catalog.quote_catalog((shown,), sources)
    assert not any(row["nodeId"] == "child" for row in rows)
    assert "Hidden" not in str(rows)
    assert_owned_catalog(rows, (shown,), sources)


@pytest.mark.parametrize("defect", ["foreign", "identity", "page", "fabricated_frame"])
def test_invalid_primary_binding_has_no_own_quote_catalog_entry(defect):
    shown = evidence()
    own = metadata()
    if defect == "foreign":
        own = own.model_copy(update={"document_id": "other"})
    elif defect == "identity":
        own = own.model_copy(update={"node_id": "wrong-node"})
    elif defect == "page":
        own = own.model_copy(update={"canonical_page_start": 8, "canonical_page_end": 8})
    else:
        shown = evidence("Fabricated body.")
    assert source_catalog.quote_catalog((shown,), Sources({"root": own})) == []


def test_whitespace_variants_keep_original_source_spans_and_evidence_labels():
    first = evidence("Root\n title.")
    second = evidence("Child\t rule.", node_id="child")
    sources = Sources({"root": metadata(), "child": metadata("child", "Child rule.")})
    rows = source_catalog.quote_catalog((first, second), sources)
    assert {(row["evidenceId"], row["nodeId"]) for row in rows} == {
        ("E1", "root"), ("E2", "child"),
    }
    assert_owned_catalog(rows, (first, second), sources)
    for row in rows:
        assert find_quote_span(sources.resolve(row["nodeId"]).excerpt, row["ownExcerpt"])


def test_catalog_building_does_not_mutate_or_inject_source_or_selected_evidence():
    shown = evidence("Root title.\nChild rule.", covered_node_ids=("child",))
    sources = Sources({"root": metadata(), "child": metadata("child", "Child rule.")})
    before_evidence = shown.model_dump()
    before_sources = copy.deepcopy({
        key: value.model_dump() for key, value in sources.entries.items()
    })
    first = source_catalog.quote_catalog((shown,), sources)
    source_catalog.citable_sources(shown, sources)
    assert source_catalog.quote_catalog((shown,), sources) == first
    assert shown.model_dump() == before_evidence
    assert {key: value.model_dump() for key, value in sources.entries.items()} == before_sources
    assert_owned_catalog(first, (shown,), sources)


def test_empty_evidence_has_no_quote_candidates():
    assert source_catalog.quote_catalog((), Sources({})) == []
