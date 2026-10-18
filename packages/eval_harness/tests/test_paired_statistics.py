import pytest
from edu_law_eval.paired_statistics import paired_family_comparison


def rows(values, method="ADAPTIVE"):
    return [{"caseId": f"c{i}", "familyId": f"f{i // 2}",
             "method": method, "value": value} for i, value in enumerate(values)]


def test_paired_zero_and_known_difference_are_repeatable():
    data = rows([1, 1, 1, 1]) + rows([0, 0, 0, 0], "B2_HYBRID")
    result = paired_family_comparison(data, "B2_HYBRID")
    assert result == paired_family_comparison(data, "B2_HYBRID")
    assert result["delta"] == 1
    assert result["ci95"] == [1, 1]
    assert result["ciAdjusted"] == [1, 1]
    assert result["familyCount"] == 2 and result["pairCount"] == 4
    assert result["bootstrapSamples"] == 10000
    same = rows([1, 0, 1, 0]) + rows([1, 0, 1, 0], "B2_HYBRID")
    assert paired_family_comparison(same, "B2_HYBRID")["ci95"] == [0, 0]


def test_resamples_whole_families_and_preserves_case_weighting():
    data = rows([1, 1, 0, 0]) + rows([0, 0, 0, 0], "B1_DENSE")
    result = paired_family_comparison(data, "B1_DENSE")
    assert result["delta"] == .5
    assert result["ci95"] == [0, 1]


@pytest.mark.parametrize("mutation", ["missing", "unknown", "duplicate", "family"])
def test_missing_judge_pairs_and_invalid_lineage_cannot_be_dropped(mutation):
    data = rows([1, 0]) + rows([1, 0], "B3_GRAPH")
    if mutation == "missing":
        data.pop()
    elif mutation == "unknown":
        data[-1]["value"] = None
    elif mutation == "duplicate":
        data.append(dict(data[0]))
    else:
        data[-1]["familyId"] = "wrong"
    if mutation == "duplicate":
        with pytest.raises(ValueError, match="Duplicate"):
            paired_family_comparison(data, "B3_GRAPH")
    else:
        result = paired_family_comparison(data, "B3_GRAPH")
        assert result["status"] == "INCOMPLETE"
        assert result["ci95"] is None


def test_empty_denominator_is_not_an_accuracy():
    assert paired_family_comparison([], "B1_DENSE")["status"] == "NOT_APPLICABLE"


def test_out_of_range_and_nonfinite_scores_are_rejected():
    for value in (float("nan"), 1.1, -.1):
        with pytest.raises(ValueError, match="finite"):
            paired_family_comparison(rows([value]) + rows([0], "B1_DENSE"), "B1_DENSE")


def test_named_branch_contrasts_reuse_identical_family_bootstrap_without_graph_alias():
    from edu_law_eval.paired_statistics import paired_method_comparison

    legacy = rows([1, 0, 1, 0]) + rows([0, 0, 1, 1], "B2_HYBRID")
    actual = rows([1, 0, 1, 0], "A_ADAPTIVE") + rows([0, 0, 1, 1], "T_HIERARCHY")
    expected = paired_family_comparison(legacy, "B2_HYBRID") | {"baseline": "T_HIERARCHY"}
    assert paired_method_comparison(actual, "A_ADAPTIVE", "T_HIERARCHY") == expected
    actual[-1]["value"] = None
    assert paired_method_comparison(actual, "A_ADAPTIVE", "T_HIERARCHY")["status"] == "INCOMPLETE"
