import json
from pathlib import Path

import pytest
from edu_law_eval.diagnostic_budget import DiagnosticStop
from edu_law_eval.t140_dev_answer import (
    AnswerBudget,
    CountedJudgeProvider,
    load_resume,
    summarize,
)


def _row(kind: str, scores: tuple[int, int, int] | None) -> dict[str, object]:
    judge = None if scores is None else dict(
        zip(("citationScore", "reasoningScore", "conclusionScore"), scores, strict=True))
    return {"actualResponseType": kind, "judgeScore": judge}


def test_strict_success_requires_all_three_scores_and_counts_missing_rows() -> None:
    stats = summarize([_row("ANSWER", (1, 1, 1)), _row("ANSWER", (1, 0, 1)),
                       _row("ABSTENTION", None)], 4)
    assert stats["strictAnswerSuccess"] == pytest.approx(0.25)
    assert stats["citationScore"] == pytest.approx(0.5)
    assert stats["responseTypes"] == {"ANSWER": 2, "ABSTENTION": 1}


class _Provider:
    model = "judge"

    def complete_json(self, messages: object) -> str:
        return "{}"


def test_judge_provider_cap_is_enforced() -> None:
    provider = CountedJudgeProvider(_Provider(), cap=1)  # type: ignore[arg-type]
    assert provider.complete_json(()) == "{}"
    with pytest.raises(DiagnosticStop):
        provider.complete_json(())


def test_behavior_rows_are_reported_separately_from_grounded_scores() -> None:
    rows = [{**_row("ANSWER", (1, 1, 1)), "expectedBehavior": "GROUNDED_ANSWER"},
            {**_row("CLARIFICATION", None), "expectedBehavior": "CLARIFICATION",
             "behaviorMatched": True}]
    stats = summarize(rows, 1)
    assert stats["strictAnswerSuccess"] == 1.0
    assert (stats["behaviorCases"], stats["behaviorMatched"]) == (1, 1)


def _interrupted(directory: Path) -> Path:
    (directory / "budget").mkdir(parents=True)
    (directory / "cases.jsonl").write_text(
        json.dumps({"method": "M", "caseId": "a"}) + "\n", encoding="utf8")
    events = [{"event": "START", "call": 1}, {"event": "FINISH", "call": 1},
              {"event": "START", "call": 2}]
    (directory / "budget" / "attempts.jsonl").write_text(
        "".join(json.dumps(e) + "\n" for e in events), encoding="utf8")
    return directory


def test_resume_carries_spent_calls_and_skips_only_written_rows(tmp_path: Path) -> None:
    state = load_resume(_interrupted(tmp_path / "run"))
    assert (state.qwen_calls, state.judge_calls) == (2, 1)
    assert state.completed == {("M", "a")}
    assert set(state.hashes) == {"cases.jsonl", "attempts.jsonl"}


def test_resume_refuses_a_completed_run(tmp_path: Path) -> None:
    directory = _interrupted(tmp_path / "run")
    (directory / "summary.json").write_text("{}", encoding="utf8")
    with pytest.raises(ValueError, match="summary"):
        load_resume(directory)


def test_resumed_budget_counts_from_prior_calls(tmp_path: Path) -> None:
    budget = AnswerBudget(tmp_path / "budget", prior_calls=479)
    assert (budget.calls, budget.cap, budget.workflow_limit) == (479, 3000, 20)
