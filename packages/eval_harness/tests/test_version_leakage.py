import pytest
from edu_law_eval.version_leakage import (
    ApplicabilitySource,
    ResolutionOutcome,
    ScopeGroup,
    applicable_documents,
    first_unique,
    leakage,
    resolution_outcome,
    scope_group,
    subquery_purity,
    unit_document,
)
from edu_law_rag.workflow.contracts import QuestionContext
from edu_law_rag.workflow.version_plan import resolve_version_plan

Q2010, Q2014, Q2022 = "vnu_qd_3079_2010", "vnu_qd_5115_2014", "vnu_qd_3626_2022"


def _case(years: list[int], cohort: int | None = None, gold: tuple[str, ...] = ()) -> dict:
    return {
        "caseId": "case-1",
        "applicability": {"requestedRegulationYears": years, "cohortYear": cohort},
        "evidence": [{"documentId": document} for document in gold],
    }


def test_requested_years_define_applicability_in_corpus_order() -> None:
    applicability = applicable_documents(_case([2022, 2010], gold=(Q2022,)))
    assert applicability is not None
    assert applicability.documents == (Q2010, Q2022)
    assert applicability.source is ApplicabilitySource.REQUESTED


def test_cohort_case_uses_gold_evidence_documents() -> None:
    applicability = applicable_documents(_case([], cohort=2015, gold=(Q2014, Q2014)))
    assert applicability is not None
    assert applicability.documents == (Q2014,)
    assert applicability.source is ApplicabilitySource.GOLD_EVIDENCE


def test_case_without_years_or_evidence_is_not_scored() -> None:
    assert applicable_documents(_case([])) is None


def test_unknown_regulation_year_is_rejected() -> None:
    with pytest.raises(ValueError, match="unknown regulation years"):
        applicable_documents(_case([2018]))


def test_scope_groups() -> None:
    assert scope_group(_case([2014])) is ScopeGroup.NAMED_ONE
    assert scope_group(_case([2014, 2022])) is ScopeGroup.NAMED_MANY
    assert scope_group(_case([], cohort=2019)) is ScopeGroup.COHORT_ONLY
    assert scope_group(_case([])) is ScopeGroup.NONE


def test_unit_document_reads_node_and_family_ids() -> None:
    assert unit_document("node:vnu_qd_3079_2010:attached_regulation:article_43:clause_8") == Q2010
    assert unit_document(f"family:{Q2022}:article_5") == Q2022
    assert unit_document("qd3079_quy_che_dieu42_diem_b_part002") == Q2010
    assert unit_document("qd5115_quy_che_dieu1") == Q2014
    with pytest.raises(ValueError, match="Cannot resolve"):
        unit_document("node:unknown:article_1")
    with pytest.raises(ValueError, match="Cannot resolve"):
        unit_document("xqd3079_quy_che")


def test_first_unique_matches_scorer_top_five() -> None:
    assert first_unique(["a", "b", "a", "c", "d", "e", "f"]) == ("a", "b", "c", "d", "e")


def test_leakage_is_share_outside_applicable_documents() -> None:
    assert leakage([Q2014, Q2022, Q2022, Q2010], [Q2014]) == 0.75
    assert leakage([Q2014], [Q2014, Q2022]) == 0.0
    assert leakage([], [Q2014]) is None


def test_subquery_purity_only_for_one_named_regulation() -> None:
    assert subquery_purity("Học phí theo quy chế 2014", [Q2014, Q2022, Q2014, Q2010]) == 0.5
    assert subquery_purity("So sánh quy chế 2014 và 2022", [Q2014]) is None
    assert subquery_purity("Học phí là bao nhiêu", [Q2014]) is None
    assert subquery_purity("Theo QĐ 3626", []) is None


def test_resolution_outcomes() -> None:
    def outcome(question: str, expected: tuple[str, ...]) -> ResolutionOutcome:
        return resolution_outcome(resolve_version_plan(question, QuestionContext()), expected)

    assert outcome("Theo quy chế 2014 thì sao?", (Q2014,)) is ResolutionOutcome.EXACT
    assert outcome("So sánh quy chế 2014 và 2022.", (Q2014,)) is ResolutionOutcome.SUPERSET
    assert outcome("Theo quy chế 2014 thì sao?", (Q2014, Q2022)) is ResolutionOutcome.SUBSET
    assert outcome("So sánh quy chế 2010 và 2014.", (Q2014, Q2022)) is ResolutionOutcome.PARTIAL
    assert outcome("Theo quy chế 2010 thì sao?", (Q2022,)) is ResolutionOutcome.DISJOINT
    assert outcome("Điểm nào được cải thiện?", (Q2022,)) is ResolutionOutcome.UNRESOLVED
