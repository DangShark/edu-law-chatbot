from edu_law_eval.v6_report import summarize_development


def test_errors_remain_in_denominator_and_missing_judge_blocks_ci():
    cases = [{"caseId": "x", "questionFamilyId": "f", "caseType": "DIRECT"}]
    records = [{"caseId": "x", "method": m, "status": "NOT_RUN"}
               for m in ("B1_DENSE", "B2_HYBRID", "B3_GRAPH", "ADAPTIVE")]
    report = summarize_development(cases, records, [])
    assert report["methods"]["ADAPTIVE"]["groundedDenominator"] == 1
    assert report["methods"]["ADAPTIVE"]["strictPost"] is None
    assert report["paired"]["Strict"]["B1_DENSE"]["status"] == "INCOMPLETE"


def test_no_answer_is_zero_but_judge_failure_is_unknown():
    cases = [{"caseId": "x", "questionFamilyId": "f", "caseType": "DIRECT"}]
    records = [{"caseId": "x", "method": m, "status": "COMPLETE",
                "postVerifier": {"response": {"type": "ABSTENTION"}},
                "preVerifier": {"draft": None}, "retrievalScore": {"recallAt5": 1}}
               for m in ("B1_DENSE", "B2_HYBRID", "B3_GRAPH", "ADAPTIVE")]
    report = summarize_development(cases, records, [])
    assert report["methods"]["ADAPTIVE"]["strictPost"] == 0
    assert report["paired"]["Strict"]["B1_DENSE"]["ci95"] == [0, 0]
    records[-1]["postVerifier"]["response"]["type"] = "ANSWER"
    report = summarize_development(cases, records, [])
    assert report["methods"]["ADAPTIVE"]["strictPost"] is None
