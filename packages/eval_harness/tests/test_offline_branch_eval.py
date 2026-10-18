import json
from pathlib import Path

import pytest
from edu_law_eval.evaluation_split import write_split
from edu_law_eval.offline_branch_eval import (
    DATASET,
    OfflineChatClient,
    development_cases,
    summarize,
)


def test_development_cases_exclude_held_out_and_behavior_cases(tmp_path: Path) -> None:
    cases = [
        {"caseId": "a", "caseType": "DIRECT", "question": "q"},
        {"caseId": "b", "caseType": "DIRECT", "question": "q"},
        {"caseId": "c", "caseType": "CLARIFICATION", "question": "q"},
        {"caseId": "d", "caseType": "CLARIFICATION", "question": "q"},
    ]
    dataset = tmp_path / DATASET
    dataset.parent.mkdir(parents=True)
    dataset.write_text(json.dumps(cases), encoding="utf-8")
    analysed = tmp_path / "analysed.json"
    analysed.write_text(json.dumps({"caseIds": ["a", "c"]}), encoding="utf-8")
    split = tmp_path / "split.json"
    write_split(dataset, [analysed], split, seed=1, exposure_note="test")
    assert [case["caseId"] for case in development_cases(tmp_path, split)] == ["a"]


def test_offline_provider_refuses_llm_calls() -> None:
    with pytest.raises(RuntimeError, match="LLM"):
        OfflineChatClient().complete_json(())


def test_summary_objective_is_the_mean_of_three_metrics() -> None:
    rows = [{"recallAt5": 1.0, "mrrAt5": 0.5, "finalContextRecall": 0.0},
            {"recallAt5": 0.0, "mrrAt5": 0.5, "finalContextRecall": None}]
    summary = summarize(rows)
    assert summary["recallAt5"] == 0.5 and summary["finalContextRecall"] == 0.0
    assert summary["objective"] == pytest.approx((0.5 + 0.5 + 0.0) / 3)
