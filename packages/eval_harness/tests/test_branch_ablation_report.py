"""Synthetic paired summaries preserve denominators, uncertainty and branch identity."""

import copy

import pytest
from edu_law_eval import branch_ablation_report

VARIANTS = ("N_NATIVE_HYBRID", "H_INTERNAL_HYBRID", "T_HIERARCHY", "A_ADAPTIVE")


def materials():
    cases = [{"caseId": f"case-{index}", "questionFamilyId": f"family-{index}",
              "caseType": "DIRECT"} for index in range(4)]
    # both correct / only Hybrid / only Hierarchy / both wrong.
    outcomes = {
        "N_NATIVE_HYBRID": [1, 1, 0, 0],
        "H_INTERNAL_HYBRID": [1, 1, 0, 0],
        "T_HIERARCHY": [1, 0, 1, 0],
        "A_ADAPTIVE": [1, 0, 1, 0],
    }
    records, judgments = [], []
    for case in cases:
        index = int(case["caseId"].split("-")[-1])
        for position, method in enumerate(VARIANTS, 1):
            records.append({
                "caseId": case["caseId"], "method": method, "status": "COMPLETE",
                "finalContext": [], "preVerifier": {"draft": {"claims": []}},
                "postVerifier": {"response": {"type": "ANSWER"}},
                "retrievalScore": {"recallAt5": position / 4, "mrrAt5": position / 4,
                                   "finalContextRecall": 1},
            })
            value = outcomes[method][index]
            judgments.append({
                "caseId": case["caseId"], "method": method, "stage": "POST_VERIFIER",
                "result": {"status": "SCORED", "strictSuccess": value,
                           "citationScore": value, "reasoningScore": value,
                           "conclusionScore": value},
            })
    return cases, records, judgments


def test_branch_summary_keeps_four_distinct_methods_and_fixed_qualification():
    cases, records, judgments = materials()
    report = branch_ablation_report.summarize_branch_results(cases, records, judgments)
    assert set(report["methods"]) == set(VARIANTS)
    for index, method in enumerate(VARIANTS, 1):
        assert report["methods"][method]["groundedDenominator"] == 4
        assert report["methods"][method]["strictPost"] == .5
        assert report["methods"][method]["recallAt5"] == index / 4
        assert report["methods"][method]["judgeMissingPost"] == 0
    assert report["judgeQualification"] == "PROVISIONAL_UNCALIBRATED"
    assert report["heldOut"] is False


def test_branch_contribution_counts_complementarity_without_promoting_oracle_to_policy():
    report = branch_ablation_report.summarize_branch_results(*materials())
    assert report["contribution"] == {
        "bothCorrect": 1, "hybridOnlyCorrect": 1, "hierarchyOnlyCorrect": 1,
        "bothWrong": 1, "unknown": 0, "adaptiveMissedOpportunity": 1,
        "oracleStrictCount": 3,
    }
    assert report["methods"]["A_ADAPTIVE"]["strictPost"] == .5


def test_predeclared_paired_contrasts_preserve_shared_statistics_recipe():
    report = branch_ablation_report.summarize_branch_results(*materials())
    assert set(report["paired"]) == {"Strict", "Recall@5"}
    for metric in ("Strict", "Recall@5"):
        assert set(report["paired"][metric]) == set(VARIANTS[:3])
        for method in VARIANTS[:3]:
            pair = report["paired"][metric][method]
            assert pair["status"] == "COMPLETE"
            assert pair["pairCount"] == pair["familyCount"] == 4
            assert pair["bootstrapSamples"] == 10000
            assert pair["seed"] == 20261010
            assert pair["primaryContrasts"] == 6
            assert pair["adjustedCoverage"] == pytest.approx(1 - .05 / 6)
            assert pair["delta"] == pytest.approx(
                0 if metric == "Strict" else 1 - (VARIANTS.index(method) + 1) / 4,
            )


def test_missing_answer_judgment_stays_unknown_and_blocks_paired_conclusion():
    cases, records, judgments = materials()
    judgments = [row for row in judgments
                 if (row["caseId"], row["method"]) != ("case-1", "H_INTERNAL_HYBRID")]
    report = branch_ablation_report.summarize_branch_results(cases, records, judgments)
    assert report["methods"]["H_INTERNAL_HYBRID"]["strictPost"] is None
    assert report["methods"]["H_INTERNAL_HYBRID"]["judgeMissingPost"] == 1
    assert report["paired"]["Strict"]["H_INTERNAL_HYBRID"]["status"] == "INCOMPLETE"
    assert report["contribution"]["unknown"] == 1
    assert report["contribution"]["hybridOnlyCorrect"] == 0


def test_missing_adaptive_score_is_not_reported_as_no_router_error():
    cases, records, judgments = materials()
    judgments = [row for row in judgments
                 if (row["caseId"], row["method"]) != ("case-1", "A_ADAPTIVE")]
    report = branch_ablation_report.summarize_branch_results(cases, records, judgments)
    assert report["adaptiveDiagnosticUnknown"] == 1
    row = report["caseDiagnostics"][1]
    assert row["selectedWinningBranchButFailed"] is None
    assert row["selectedLosingBranchWithAlternative"] is None


@pytest.mark.parametrize("response_type", ["ERROR", "ABSTENTION", "CLARIFICATION"])
def test_completed_nonanswer_counts_as_zero_without_excluding_workflow(response_type):
    cases, records, judgments = materials()
    for row in records:
        if (row["caseId"], row["method"]) == ("case-0", "A_ADAPTIVE"):
            row["postVerifier"]["response"] = {"type": response_type}
    judgments = [row for row in judgments
                 if (row["caseId"], row["method"]) != ("case-0", "A_ADAPTIVE")]
    report = branch_ablation_report.summarize_branch_results(cases, records, judgments)
    summary = report["methods"]["A_ADAPTIVE"]
    assert summary["groundedDenominator"] == 4
    assert summary["strictPost"] == .25
    assert summary["judgeMissingPost"] == 0
    assert report["paired"]["Strict"]["N_NATIVE_HYBRID"]["status"] == "COMPLETE"


def test_judge_failure_is_not_a_legal_zero_or_a_removed_pair():
    cases, records, judgments = materials()
    failed = judgments[1]
    failed["result"] = {"status": "ERROR", "strictSuccess": None}
    report = branch_ablation_report.summarize_branch_results(cases, records, judgments)
    method = failed["method"]
    assert report["methods"][method]["groundedDenominator"] == 4
    assert report["methods"][method]["strictPost"] is None
    assert report["methods"][method]["judgeMissingPost"] == 1
    assert report["paired"]["Strict"][method]["status"] == "INCOMPLETE"


@pytest.mark.parametrize("duplicate", ["record", "judge_stage"])
def test_duplicate_measurement_or_judge_stage_is_rejected(duplicate):
    cases, records, judgments = materials()
    if duplicate == "record":
        records.append(copy.deepcopy(records[0]))
    else:
        judgments.append(copy.deepcopy(judgments[0]))
    with pytest.raises(ValueError):
        branch_ablation_report.summarize_branch_results(cases, records, judgments)
