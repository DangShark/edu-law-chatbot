"""Regression cases for visible evidence split around nested legal provisions."""

import pytest
from edu_law_eval.retrieval_comparison import visible_context
from edu_law_eval.retrieval_scoring import (
    CoveredExcerpt,
    EvidenceOption,
    EvidenceRequirementGroup,
    FinalContextUnit,
    score_retrieval_case,
    summarize_retrieval,
)
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod
from edu_law_rag.retrieval.sources import CitationMetadata

LEAD = "The clause introduces these conditions."
CHILD = "a) A nested point appears between the clause fragments."
TAIL = "The clause ends with an additional threshold."
FULL_TEXT = f"{LEAD}\n{CHILD}\n{TAIL}"
CLAUSE_TEXT = f"{LEAD}\n{TAIL}"


def _group() -> tuple[EvidenceRequirementGroup, ...]:
    return (EvidenceRequirementGroup(any_of=(EvidenceOption(all_of=("clause",)),)),)


def _covered_clause() -> CoveredExcerpt:
    return CoveredExcerpt(node_id="clause", excerpt=CLAUSE_TEXT, source_fragments=(LEAD, TAIL))


@pytest.mark.parametrize("text,expected", ((FULL_TEXT, 1), (LEAD, 0)))
def test_empty_source_lines_are_not_required_content(text: str, expected: int) -> None:
    excerpt = CoveredExcerpt(
        node_id="clause", excerpt=CLAUSE_TEXT, source_fragments=(LEAD, "", "   ", TAIL)
    )
    unit = FinalContextUnit(node_id="article", text=text, covered_excerpts=(excerpt,))
    result = score_retrieval_case(_group(), (unit,))
    assert result.final_context_recall == expected
    assert result.recall_at_5 == expected


class FragmentSources:
    def resolve(self, node_id: str) -> CitationMetadata:
        assert node_id in {"article", "clause"}
        return CitationMetadata(
            node_id=node_id,
            document_id="doc",
            document_number="1",
            document_title="Test source",
            hierarchy_path=("Article", "Clause"),
            excerpt=FULL_TEXT if node_id == "article" else CLAUSE_TEXT,
            source_fragments=(LEAD, CHILD, TAIL) if node_id == "article" else (LEAD, TAIL),
            canonical_path="test.pdf",
            canonical_page_start=1,
            canonical_page_end=1,
        )


def _article(text: str) -> Evidence:
    return Evidence(
        node_id="article",
        document_id="doc",
        text=text,
        hierarchy_path=("Article",),
        page_start=1,
        page_end=1,
        score=1,
        retrieval_methods=(RetrievalMethod.DENSE,),
        covered_node_ids=("clause",),
    )


def test_all_interleaved_clause_fragments_count_for_top_five_and_full_context() -> None:
    unit = FinalContextUnit(
        node_id="article",
        text=FULL_TEXT,
        covered_excerpts=(_covered_clause(),),
        covered_node_ids=("clause",),
    )

    result = score_retrieval_case(_group(), (unit,))

    assert result.recall_at_5 == 1
    assert result.mrr_at_5 == 1
    assert result.final_context_recall == 1


@pytest.mark.parametrize("text", (LEAD, TAIL, f"{LEAD}\n{CHILD}"))
def test_every_required_source_fragment_must_survive_truncation(text: str) -> None:
    unit = FinalContextUnit(
        node_id="article",
        text=text,
        covered_excerpts=(_covered_clause(),),
        covered_node_ids=("clause",),
    )

    result = score_retrieval_case(_group(), (unit,))

    assert result.recall_at_5 == 0
    assert result.mrr_at_5 == 0
    assert result.final_context_recall == 0


def test_declared_covered_node_ids_cannot_grant_unseen_child_coverage() -> None:
    unit = FinalContextUnit(
        node_id="article",
        text="An unrelated provision is visible.",
        covered_node_ids=("clause",),
    )

    result = score_retrieval_case(_group(), (unit,))

    assert result.recall_at_5 == result.final_context_recall == 0


def test_missing_source_excerpt_cannot_grant_final_context_coverage() -> None:
    unit = FinalContextUnit(
        node_id="article",
        text="An unrelated provision is visible.",
        covered_excerpts=(CoveredExcerpt(node_id="clause", excerpt=CLAUSE_TEXT),),
        covered_node_ids=("clause",),
    )

    result = score_retrieval_case(_group(), (unit,))

    assert result.recall_at_5 == result.final_context_recall == 0


@pytest.mark.parametrize("text, expected", ((FULL_TEXT, 1), (f"{LEAD}\n{CHILD}", 0)))
def test_runtime_visible_context_propagates_canonical_fragments(text: str, expected: int) -> None:
    units = visible_context((_article(text),), FragmentSources())

    result = score_retrieval_case(_group(), units)

    assert result.recall_at_5 == result.final_context_recall == expected
    if expected:
        assert units[0].covered_excerpts[0].source_fragments == (LEAD, TAIL)
        assert units[0].covered_node_ids == ("clause",)
    else:
        assert units[0].covered_node_ids == ()


def test_fragment_coverage_beyond_top_five_is_reported_only_in_full_context() -> None:
    earlier = tuple(
        FinalContextUnit(node_id=f"other-{index}", text="An unrelated provision.")
        for index in range(5)
    )
    aggregate = FinalContextUnit(
        node_id="article",
        text=FULL_TEXT,
        covered_excerpts=(_covered_clause(),),
        covered_node_ids=("clause",),
    )

    result = score_retrieval_case(_group(), (*earlier, aggregate))

    assert result.recall_at_5 == result.mrr_at_5 == 0
    assert result.final_context_recall == 1
    assert result.final_context_unit_count == 6


def test_fragment_visible_policy_has_distinct_metric_protocol() -> None:
    result = score_retrieval_case(_group(), ())

    assert summarize_retrieval((result,)).metric_protocol_version == "2.2-fragment-visible-context"


def test_complete_canonical_excerpt_survives_cross_fragment_line_join_normalization() -> None:
    unit = FinalContextUnit(
        node_id="article",
        text="The necessary condition applies.",
        covered_excerpts=(
            CoveredExcerpt(
                node_id="clause",
                excerpt="The necessary condition applies.",
                source_fragments=("The neces-", "sary condition applies."),
            ),
        ),
    )
    result = score_retrieval_case(_group(), (unit,))
    assert result.recall_at_5 == result.final_context_recall == 1


@pytest.mark.parametrize("include_tail, expected", [(True, 1), (False, 0)])
def test_parent_evidence_may_be_complete_across_selected_units(include_tail, expected) -> None:
    root = FinalContextUnit(
        node_id="article",
        text=LEAD,
        self_visible=False,
        own_excerpt=CoveredExcerpt(
            node_id="article",
            excerpt=FULL_TEXT,
            source_fragments=(LEAD, CHILD, TAIL),
        ),
    )
    units = (root, FinalContextUnit(node_id="child", text=CHILD))
    if include_tail:
        units += (FinalContextUnit(node_id="tail", text=TAIL),)
    result = score_retrieval_case(
        (EvidenceRequirementGroup(any_of=(EvidenceOption(all_of=("article",)),)),),
        units,
    )
    assert result.recall_at_5 == result.final_context_recall == expected


def test_cannot_complete_parent_with_fragments_from_another_document() -> None:
    root = FinalContextUnit(
        node_id="article",
        document_id="doc-a",
        text=LEAD,
        self_visible=False,
        own_excerpt=CoveredExcerpt(
            node_id="article", excerpt=FULL_TEXT, source_fragments=(LEAD, CHILD, TAIL)
        ),
    )
    foreign = FinalContextUnit(node_id="foreign", document_id="doc-b", text=f"{CHILD}\n{TAIL}")
    result = score_retrieval_case(
        (EvidenceRequirementGroup(any_of=(EvidenceOption(all_of=("article",)),)),),
        (root, foreign),
    )
    assert result.recall_at_5 == result.final_context_recall == 0


class ArticleSources:
    def resolve(self, node_id: str) -> CitationMetadata:
        assert node_id == "article"
        return CitationMetadata(
            node_id=node_id,
            document_id="doc",
            document_number="1",
            document_title="Test source",
            hierarchy_path=("Article",),
            excerpt=FULL_TEXT,
            source_fragments=(LEAD, CHILD, TAIL),
            canonical_path="test.pdf",
            canonical_page_start=1,
            canonical_page_end=1,
        )


@pytest.mark.parametrize("text, expected", ((LEAD, 0), (f"{LEAD}\n{CHILD}", 0), (FULL_TEXT, 1)))
def test_article_identity_requires_complete_canonical_text(text: str, expected: int) -> None:
    item = _article(text).model_copy(update={"covered_node_ids": ()})
    units = visible_context((item,), ArticleSources())
    groups = (EvidenceRequirementGroup(any_of=(EvidenceOption(all_of=("article",)),)),)

    result = score_retrieval_case(groups, units)

    assert result.recall_at_5 == result.final_context_recall == expected
    assert result.mrr_at_5 == expected
    assert units[0].self_visible is bool(expected)


def test_incomplete_own_article_does_not_hide_its_complete_child_excerpt() -> None:
    unit = FinalContextUnit(
        node_id="article",
        text=CLAUSE_TEXT,
        self_visible=False,
        covered_excerpts=(_covered_clause(),),
        covered_node_ids=("clause",),
    )
    own = (EvidenceRequirementGroup(any_of=(EvidenceOption(all_of=("article",)),)),)

    article_result = score_retrieval_case(own, (unit,))
    child_result = score_retrieval_case(_group(), (unit,))

    assert article_result.recall_at_5 == article_result.final_context_recall == 0
    assert child_result.recall_at_5 == child_result.final_context_recall == 1
