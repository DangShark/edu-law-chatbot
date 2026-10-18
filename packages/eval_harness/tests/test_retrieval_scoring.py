import pytest
from edu_law_eval.retrieval_scoring import (
    CoveredExcerpt,
    EvidenceOption,
    EvidenceRequirementGroup,
    FinalContextUnit,
    RetrievalCaseScore,
    score_retrieval_case,
    summarize_retrieval,
)


def _group(*alternatives: tuple[str, ...]) -> EvidenceRequirementGroup:
    return EvidenceRequirementGroup(
        any_of=tuple(EvidenceOption(all_of=alternative) for alternative in alternatives)
    )


def _unit(node_id: str, text: str = "Nội dung") -> FinalContextUnit:
    return FinalContextUnit(node_id=node_id, text=text)


def test_group_recall_requires_one_complete_alternative_per_group() -> None:
    groups = (_group(("A",), ("B", "C")), _group(("D",)))

    assert score_retrieval_case(groups, (_unit("A"), _unit("D"))).recall_at_5 == 1
    partial = score_retrieval_case(groups, (_unit("B"), _unit("D")))
    assert partial.recall_at_5 == 0.5
    assert partial.met_group_count == 1


def test_aggregate_coverage_requires_the_excerpt_in_final_context() -> None:
    group = (_group(("clause-b",)),)
    full = FinalContextUnit(
        node_id="article",
        text="Khoản a. Điều kiện khác. Khoản b. Được học cải thiện.",
        covered_excerpts=(
            CoveredExcerpt(node_id="clause-a", excerpt="Khoản a. Điều kiện khác."),
            CoveredExcerpt(node_id="clause-b", excerpt="Khoản b. Được học cải thiện."),
        ),
    )
    truncated = full.model_copy(update={"text": "Khoản a. Điều kiện khác."})

    assert score_retrieval_case(group, (full,)).recall_at_5 == 1
    assert score_retrieval_case(group, (truncated,)).recall_at_5 == 0
    assert score_retrieval_case(group, (_unit("clause-a"),)).recall_at_5 == 0


def test_metadata_without_visible_excerpt_and_hits_beyond_five_do_not_count() -> None:
    article = FinalContextUnit(
        node_id="article",
        text="Chỉ có khoản a.",
        covered_excerpts=(CoveredExcerpt(node_id="clause-b", excerpt="Khoản b khác."),),
    )
    units = (article, _unit("1"), _unit("2"), _unit("3"), _unit("4"), _unit("clause-b"))

    result = score_retrieval_case((_group(("clause-b",)),), units)
    assert result.recall_at_5 == 0
    assert result.mrr_at_5 == 0
    assert result.unit_count == 5


def test_final_context_recall_reports_coverage_beyond_top_five_separately() -> None:
    units = tuple(_unit(str(index)) for index in range(1, 6)) + (
        FinalContextUnit(
            node_id="article",
            text="Tổng hợp Điều liên quan.",
            covered_node_ids=("required-child",),
            covered_excerpts=(CoveredExcerpt(node_id="required-child", excerpt="Điều liên quan."),),
        ),
    )

    result = score_retrieval_case((_group(("required-child",)),), units)

    assert result.recall_at_5 == 0
    assert result.final_context_recall == 1
    assert result.final_context_status == "SCORED"
    assert result.final_context_met_group_count == 1
    assert result.final_context_unit_count == 6


def test_legacy_case_score_without_final_context_fields_remains_readable() -> None:
    legacy = RetrievalCaseScore.model_validate(
        {
            "recallAt5": 1,
            "mrrAt5": 1,
            "contextPrecisionAt5": 0.2,
            "precisionStatus": "SCORED",
            "metGroupCount": 1,
            "requiredGroupCount": 1,
            "unitCount": 1,
        }
    )

    assert legacy.final_context_recall is None
    legacy_summary = summarize_retrieval((legacy,))
    assert legacy_summary.final_context_recall is None
    assert legacy_summary.final_context_status == "NOT_EVALUATED"


def test_dedup_keeps_first_unit_and_fixed_five_slots() -> None:
    groups = (_group(("D",)),)
    units = (_unit("other"), _unit("other"), _unit("D"))
    result = score_retrieval_case(
        groups,
        units,
        relevance_labels={"other": False},
    )

    assert result.recall_at_5 == 1
    assert result.mrr_at_5 == 0.5
    assert result.context_precision_at_5 == 0.2
    assert result.unit_count == 2


def test_acceptable_evidence_changes_mrr_not_required_group_recall() -> None:
    result = score_retrieval_case(
        (_group(("required",)),),
        (_unit("alternative"),),
        acceptable_node_ids=("alternative",),
    )

    assert result.recall_at_5 == 0
    assert result.mrr_at_5 == 1


def test_unjudged_precision_is_incomplete_not_zero() -> None:
    result = score_retrieval_case((_group(("A",)),), (_unit("unknown"),))

    assert result.recall_at_5 == 0
    assert result.mrr_at_5 == 0
    assert result.context_precision_at_5 is None
    assert result.precision_status == "INCOMPLETE"
    assert score_retrieval_case((_group(("A",)),), ()).context_precision_at_5 == 0


def test_no_required_groups_is_not_applicable_and_summary_uses_case_means() -> None:
    na = score_retrieval_case((), (_unit("A"),))
    hit = score_retrieval_case((_group(("A",)),), (_unit("A"),))
    miss = score_retrieval_case((_group(("A",)),), (_unit("X"),), relevance_labels={"X": False})
    summary = summarize_retrieval((na, hit, miss))

    assert na.recall_at_5 is None
    assert na.precision_status == "NOT_APPLICABLE"
    assert summary.evaluated_case_count == 2
    assert summary.metric_protocol_version == "2.2-fragment-visible-context"
    assert summary.recall_at_5 == 0.5
    assert summary.mrr_at_5 == 0.5
    assert summary.context_precision_at_5 == 0.1
    assert summary.final_context_recall == 0.5


def test_unjudged_case_prevents_publishing_aggregate_precision() -> None:
    judged = score_retrieval_case((_group(("A",)),), (_unit("A"),))
    unjudged = score_retrieval_case((_group(("A",)),), (_unit("X"),))
    summary = summarize_retrieval((judged, unjudged))

    assert summary.recall_at_5 == 0.5
    assert summary.context_precision_at_5 is None
    assert summary.precision_status == "INCOMPLETE"


def test_gold_relevance_cannot_be_overridden_by_negative_label() -> None:
    with pytest.raises(ValueError, match="conflicts"):
        score_retrieval_case((_group(("A",)),), (_unit("A"),), relevance_labels={"A": False})
