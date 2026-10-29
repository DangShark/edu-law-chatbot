import pytest
from edu_law_eval.gold_reference_f1 import _aggregate, score_gold_reference_f1
from edu_law_eval.retrieval_scoring import (
    CoveredExcerpt,
    EvidenceOption,
    EvidenceRequirementGroup,
    FinalContextUnit,
    score_retrieval_case,
)


def group(*options: tuple[str, ...]) -> EvidenceRequirementGroup:
    return EvidenceRequirementGroup(any_of=tuple(EvidenceOption(all_of=o) for o in options))


def unit(node: str) -> FinalContextUnit:
    return FinalContextUnit(node_id=node, text=node)


def test_gold_reference_f1_does_not_change_official_unjudged_precision() -> None:
    groups = (group(("A",)),)
    units = (unit("A"), unit("unknown"))
    result = score_gold_reference_f1(groups, units)
    assert result["goldReferencePrecisionAt5"] == 0.2
    assert result["groupRecallAt5"] == 1
    assert result["goldReferenceF1At5"] == pytest.approx(1 / 3)
    assert score_retrieval_case(groups, units).precision_status == "INCOMPLETE"


def test_duplicate_units_and_sixth_hit_do_not_inflate_scores() -> None:
    groups = (group(("A",)),)
    units = (unit("X"), unit("X"), *(unit(str(i)) for i in range(4)), unit("A"))
    result = score_gold_reference_f1(groups, units)
    assert result["unitCount"] == 5
    assert result["goldReferenceF1At5"] == 0


def test_all_of_and_alternative_groups_are_respected() -> None:
    groups = (group(("A", "B"), ("C",)),)
    partial = score_gold_reference_f1(groups, (unit("A"),))
    assert partial["goldReferencePrecisionAt5"] == 0.2
    assert partial["groupRecallAt5"] == 0
    assert partial["goldReferenceF1At5"] == 0
    complete = score_gold_reference_f1(groups, (unit("C"),))
    assert complete["groupRecallAt5"] == 1


def test_metadata_only_child_is_not_a_visible_gold_hit() -> None:
    parent = FinalContextUnit(
        node_id="article", text="unrelated", self_visible=False,
        covered_node_ids=("A",),
        covered_excerpts=(CoveredExcerpt(node_id="A", excerpt="required text"),),
    )
    assert score_gold_reference_f1((group(("A",)),), (parent,))["goldReferenceF1At5"] == 0
    visible = parent.model_copy(update={"text": "required text"})
    assert score_gold_reference_f1((group(("A",)),), (visible,))["groupRecallAt5"] == 1


def test_empty_grounded_context_is_zero_but_behavior_is_not_applicable() -> None:
    assert score_gold_reference_f1((group(("A",)),), ())["goldReferenceF1At5"] == 0
    assert score_gold_reference_f1((), (unit("A"),))["goldReferenceF1At5"] is None


def test_repeated_groups_and_one_parent_unit_follow_existing_group_recall() -> None:
    parent = FinalContextUnit(
        node_id="article", text="text A; text B", self_visible=False,
        covered_excerpts=(CoveredExcerpt(node_id="A", excerpt="text A"),
                          CoveredExcerpt(node_id="B", excerpt="text B")),
    )
    result = score_gold_reference_f1((group(("A",)), group(("B",))), (parent,))
    assert result["groupRecallAt5"] == 1
    assert result["goldReferencePrecisionAt5"] == 0.2
    assert result["goldReferenceF1At5"] == pytest.approx(1 / 3)


def test_macro_f1_is_mean_of_case_f1_and_excludes_behavior() -> None:
    scores = [score_gold_reference_f1((group(("A",)),), (unit("A"),)),
              score_gold_reference_f1((group(("A",)), group(("B",))), (unit("A"),)),
              score_gold_reference_f1((), ())]
    result = _aggregate(scores)
    assert result["scoredCases"] == 2
    assert result["notApplicableCases"] == 1
    assert result["goldReferenceF1At5"] == pytest.approx((1/3 + 2/7)/2)
    assert result["goldReferenceF1At5"] != result["harmonicOfMacroPrecisionRecall"]
