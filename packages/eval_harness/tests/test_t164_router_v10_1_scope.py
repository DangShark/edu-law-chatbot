"""F21.13: the out-of-scope check of router V10.1 stays one small, capped, unjudged run."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from edu_law_eval import t164_router_v10_1_scope as scope


def row(case: str, route: str, fallback: str | None = None) -> dict[str, Any]:
    return {"caseId": case, "route": route, "fallbackCause": fallback}


def journal(path: Path, *events: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(json.dumps(e) for e in events) + "\n", "utf-8")


def test_the_limits_are_the_approved_ones() -> None:
    assert scope.QWEN_CAP == scope.CASES == 20
    assert scope.CASE_CALLS == 1


def test_the_check_ran_on_the_promoted_profile() -> None:
    from edu_law_rag.workflow.runtime import RESEARCH_PROFILE_ENVIRONMENT

    assert dict(RESEARCH_PROFILE_ENVIRONMENT) == scope.ENVIRONMENT
    assert scope.ENVIRONMENT["ADAPTIVE_ROUTER_PROFILE"] == "V10_1"


def test_the_cap_counts_the_journals_this_check_writes(tmp_path: Path) -> None:
    for name, starts in (("budget-0", 2), ("budget-1", 3)):
        journal(tmp_path / name / "attempts.jsonl",
                *([{"event": "START"}] * starts), {"event": "FINISH"})
    assert scope.spent(tmp_path) == 5


def test_a_resumed_run_refuses_when_the_journal_already_spent_the_cap(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(scope, "cases_for", lambda root, side: [
        {"caseId": f"c{n}"} for n in range(scope.CASES)])
    journal(tmp_path / scope.OUTPUT / "budget-0" / "attempts.jsonl", {"event": "START"})
    with pytest.raises(SystemExit, match="nothing was sent"):
        scope.run(tmp_path, {})


def test_the_llm_answer_is_read_from_the_journal_and_a_bad_output_stays_unknown(
        tmp_path: Path) -> None:
    journal(tmp_path / "budget-0" / "attempts.jsonl",
            {"event": "START", "call": 1, "caseId": "a"},
            {"event": "FINISH", "call": 1, "responseText": '{"outOfScope": true}'},
            {"event": "START", "call": 2, "caseId": "b"},
            {"event": "FINISH", "call": 2, "responseText": '{"outOfScope": false}'},
            {"event": "START", "call": 3, "caseId": "c"},
            {"event": "FINISH", "call": 3, "responseText": "not json"},
            {"event": "START", "call": 4, "caseId": "d"},
            {"event": "FINISH", "call": 4, "responseText": None})
    assert scope.said_out_of_scope(tmp_path) == {"a": True, "b": False, "c": None, "d": None}


def test_the_summary_separates_the_llm_the_guard_and_a_failure() -> None:
    rows = [row("a", scope.GENERAL), row("b", "HYBRID_RAG"), row("c", "HIERARCHICAL_RAG"),
            row("d", "HYBRID_RAG", "ROUTER_FAILED")]
    made = scope.summarize(rows, {"a": True, "b": True, "c": False, "d": None})
    assert (made["cases"], made["general"]) == (4, 1)
    assert made["kept"] == ["b", "c", "d"]
    assert made["llmSaidOutOfScope"] == 2
    assert made["reopenedByGuard"] == ["b"]
    assert made["fallbacks"] == {"ROUTER_FAILED": 1}
    assert made["branches"] == {scope.GENERAL: 1, "HYBRID_RAG": 2, "HIERARCHICAL_RAG": 1}


def test_a_changed_prompt_cannot_resume(tmp_path: Path) -> None:
    (tmp_path / scope.OUTPUT).mkdir(parents=True)
    (tmp_path / scope.OUTPUT / "freeze.json").write_text('{"promptSha256": "other"}', "utf-8")
    with pytest.raises(SystemExit, match="one prompt"):
        scope.run(tmp_path, {})


def test_nothing_is_sent_unless_exactly_the_twenty_cases_exist(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(scope, "cases_for", lambda root, side: [{"caseId": "only"}])
    with pytest.raises(SystemExit, match="nothing sent"):
        scope.run(tmp_path, {})
    assert not (tmp_path / scope.OUTPUT / "freeze.json").exists()


def test_a_spent_budget_refuses_before_any_provider_is_built(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    cases = [{"caseId": f"c{n}"} for n in range(scope.CASES)]
    monkeypatch.setattr(scope, "cases_for", lambda root, side: cases)
    monkeypatch.setattr(scope, "spent", lambda output: 1)

    def built(*_: Any, **__: Any) -> Any:
        raise AssertionError("no provider may be built")

    monkeypatch.setattr(scope, "build_query_providers", built)
    with pytest.raises(SystemExit, match="nothing was sent"):
        scope.run(tmp_path, {})


def test_the_real_dataset_has_the_twenty_cases() -> None:
    root = Path(__file__).resolve().parents[3]
    cases = scope.cases_for(root, "outscope")
    assert len(cases) == scope.CASES
    assert {c["caseType"] for c in cases} == {"OUT_OF_SCOPE"}
