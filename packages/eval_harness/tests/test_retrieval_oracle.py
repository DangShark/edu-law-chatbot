from edu_law_eval.retrieval_oracle import oracle_top_five
from edu_law_eval.retrieval_scoring import (
    CoveredExcerpt,
    EvidenceOption,
    EvidenceRequirementGroup,
    FinalContextUnit,
)


def group(*nodes):
    return EvidenceRequirementGroup(any_of=(EvidenceOption(all_of=nodes),))


def unit(node, text="rule"):
    return FinalContextUnit(node_id=node, text=text, document_id="doc")


def test_finds_evidence_outside_original_five_without_changing_units():
    units = tuple(unit(f"n{i}") for i in range(9))
    result = oracle_top_five((group("n8"), group("n7")), units)
    assert result["lowerRecallAt5"] == result["upperRecallAt5"] == 1
    assert result["exact"]
    assert len(result["witnessUnitIds"]) <= 5
    assert "n8" in result["witnessUnitIds"]


def test_six_independent_proofs_have_exact_five_sixths_ceiling():
    units = tuple(unit(f"n{i}") for i in range(6))
    result = oracle_top_five(tuple(group(f"n{i}") for i in range(6)), units)
    assert result["exact"]
    assert result["lowerRecallAt5"] == result["upperRecallAt5"] == 5 / 6


def test_all_of_and_any_of_require_complete_alternative():
    groups = (
        EvidenceRequirementGroup(
            any_of=(
                EvidenceOption(all_of=("a", "b")),
                EvidenceOption(all_of=("c",)),
            )
        ),
    )
    result = oracle_top_five(groups, (unit("a"), unit("c")))
    assert result["exact"] and result["lowerRecallAt5"] == 1


def test_fragments_can_be_covered_across_same_document_units():
    excerpt = CoveredExcerpt(
        node_id="parent", excerpt="alpha beta", source_fragments=("alpha", "beta")
    )
    units = (
        FinalContextUnit(node_id="a", text="alpha", document_id="doc", own_excerpt=excerpt),
        unit("b", "beta"),
    )
    assert oracle_top_five((group("parent"),), units)["lowerRecallAt5"] == 1


def test_limited_search_reports_bounds_instead_of_claiming_exact():
    units = tuple(unit(f"n{i}") for i in range(7))
    result = oracle_top_five(tuple(group(f"n{i}") for i in range(7)), units, max_subsets=1)
    assert not result["exact"]
    assert result["upperRecallAt5"] == 1
    assert result["lowerRecallAt5"] == 5 / 7


def test_non_grounded_and_duplicate_units():
    assert oracle_top_five((), (unit("a"),))["lowerRecallAt5"] is None
    result = oracle_top_five((group("a"),), (unit("a"), unit("a")))
    assert result["unitCount"] == 1 and result["exact"]
