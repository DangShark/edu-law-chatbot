from edu_law_eval import t161_judge_drift as drift


def _row(case_type: str, strict: bool) -> dict:
    value = 1 if strict else 0
    return {"caseType": case_type, "judgeScore": {
        "status": "SCORED", "citationScore": 1, "reasoningScore": 1, "conclusionScore": value}}


def test_sample_is_seeded_stratified_and_skips_unscored_rows() -> None:
    rows = {f"c{i:03d}": _row("DIRECT" if i % 3 else "SCENARIO_CALCULATION", i % 4 != 0)
            for i in range(120)}
    rows["failed"] = {"caseType": "DIRECT", "judgeScore": {"status": "EVALUATION_FAILED"}}
    sample = drift.drift_sample(rows, size=20)
    assert len(sample) == 20 and "failed" not in sample
    assert sample == drift.drift_sample(rows, size=20)
    types = {rows[i]["caseType"] for i in sample}
    assert types == {"DIRECT", "SCENARIO_CALCULATION"}


def _score(conclusion: int, status: str = "SCORED") -> dict:
    return {"status": status, "citationScore": 1, "reasoningScore": 1,
            "conclusionScore": conclusion}


def test_agreement_decision_threshold() -> None:
    same = [(_score(1), _score(1))] * 9 + [(_score(0), _score(0))]
    assert drift.agreement(same)["decision"] == "USE_STORED_BASELINE"
    drifted = [(_score(1), _score(1))] * 8 + [(_score(1), _score(0))] * 2
    report = drift.agreement(drifted)
    assert report["strictAgreement"] == 0.8 and report["decision"] == "REJUDGE_BASELINE"


def test_failed_judgments_are_excluded_and_counted() -> None:
    pairs = [(_score(1), _score(1)), (_score(1), _score(0, "EVALUATION_FAILED"))]
    report = drift.agreement(pairs)
    assert report["scoredBoth"] == 1 and report["failed"] == 1
    assert report["strictAgreement"] == 1.0
