"""F21.2: the router V9 measurement: its population, its one budget, its once-only held-out."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from edu_law_eval import t164_router_v9 as v9
from edu_law_rag.workflow.contracts import ReasoningType, Route, RouteDecision, RouteReason
from edu_law_rag.workflow.routing import RouterProfile, router_prompt_sha256

ROOT = Path(__file__).resolve().parents[3]
HIER, HYB, GEN = v9.HIERARCHICAL, v9.HYBRID, v9.GENERAL


def row(case: str, gold: str, route: str | None, kind: str | None = "L1_LOOKUP", articles: int = 1,
        calculation: bool = False, fallback: str | None = None, error: str | None = None,
        gold_type: str = "L1_LOOKUP") -> dict[str, Any]:
    return {"caseId": case, "expectedRoute": gold, "route": route, "reasoningType": kind,
            "neededArticleCount": articles, "needsCalculation": calculation,
            "fallbackCause": fallback, "error": error, "reasoningTypeGold": gold_type}


def test_the_population_is_the_grounded_split_and_the_out_of_scope_check() -> None:
    dev, heldout = v9.cases_for(ROOT, "dev"), v9.cases_for(ROOT, "heldout")
    assert (len(dev), len(heldout)) == (123, 122)
    assert not {c["caseId"] for c in dev} & {c["caseId"] for c in heldout}
    outside = v9.cases_for(ROOT, "outscope")
    assert len(outside) == 20 and {c["caseType"] for c in outside} == {"OUT_OF_SCOPE"}


def test_the_measured_environment_is_the_research_profile_with_only_the_router_changed() -> None:
    from edu_law_rag.workflow.runtime import RESEARCH_PROFILE_ENVIRONMENT

    changed = {k for k, value in v9.ENVIRONMENT.items()
               if RESEARCH_PROFILE_ENVIRONMENT.get(k) != value}
    assert changed == {"ADAPTIVE_ROUTER_PROFILE"}
    assert RESEARCH_PROFILE_ENVIRONMENT["ADAPTIVE_ROUTER_PROFILE"] == "V10_1"  # V9 stays OFF


def test_score_counts_errors_as_wrong_and_pairs_with_v7() -> None:
    rows = [row("a", HYB, HYB), row("b", HIER, HIER, "L1_LOOKUP", 2),
            row("c", HIER, HYB), row("d", HIER, None, None, error="ProviderTimeoutError")]
    result = v9.score(rows, {"a": HYB, "b": HYB, "c": HIER, "d": HIER})
    assert result["branchAccuracy"] == {"correct": 2, "cases": 4, "rate": 0.5}
    assert result["vsV7"]["v7"]["correct"] == 3
    assert (result["vsV7"]["win"], result["vsV7"]["loss"]) == (1, 2)
    assert result["errors"] == ["d"]


def test_score_shows_what_each_signal_adds() -> None:
    rows = [row("a", HIER, HIER, "L1_LOOKUP", 2),
            row("b", HIER, HIER, "L2_LIGHT_REASONING", 1, True),
            row("c", HIER, HIER, "R3_MULTI_HOP_CHAIN", 1),
            row("d", HYB, HIER, "L1_LOOKUP", 3)]
    signals = v9.score(rows)["signals"]
    assert signals["typeOnly"]["correct"] == 2  # c, and d stays Hybrid
    assert signals["typeAndArticles"]["correct"] == 2  # a gained, d lost
    assert signals["typeAndCalculation"]["correct"] == 3
    assert signals["all"]["correct"] == 3


def test_a_fallback_keeps_its_branch_in_every_signal_view() -> None:
    rows = [row("a", HYB, HYB, None, None, fallback="INVALID_SCHEMA")]
    assert v9.score(rows)["signals"]["typeOnly"]["correct"] == 1
    assert v9.score(rows)["fallbacks"] == {"INVALID_SCHEMA": 1}


def test_a_grounded_case_sent_to_general_is_wrong_and_reported() -> None:
    result = v9.score([row("a", HYB, GEN, "OUT_OF_SCOPE")])
    assert result["branchAccuracy"]["correct"] == 0
    assert result["sentGeneral"] == ["a"]


def _freeze(output: Path, name: str, sha: str) -> None:
    (output / name).mkdir(parents=True)
    (output / name / "freeze.json").write_text(json.dumps({"promptSha256": sha}), "utf-8")


def test_held_out_needs_the_same_prompt_on_dev_first(tmp_path: Path) -> None:
    with pytest.raises(SystemExit, match="dev first"):
        v9.check_side(tmp_path, "v1", "heldout", "abc")
    _freeze(tmp_path, "v1-dev", "other")
    with pytest.raises(SystemExit, match="dev first"):
        v9.check_side(tmp_path, "v1", "heldout", "abc")


def test_held_out_runs_once_but_may_resume_its_own_tag(tmp_path: Path) -> None:
    _freeze(tmp_path, "v1-dev", "abc")
    _freeze(tmp_path, "v1-heldout", "abc")
    v9.check_side(tmp_path, "v1", "heldout", "abc")
    _freeze(tmp_path, "v2-dev", "def")
    with pytest.raises(SystemExit, match="runs once"):
        v9.check_side(tmp_path, "v2", "heldout", "def")


def test_a_changed_prompt_needs_a_new_tag(tmp_path: Path) -> None:
    _freeze(tmp_path, "v1-dev", "abc")
    with pytest.raises(SystemExit, match="new tag"):
        v9.check_side(tmp_path, "v1", "dev", "def")


def test_the_qwen_cap_is_one_budget_across_tags(tmp_path: Path) -> None:
    for name, starts in (("v1-dev", 3), ("v2-dev", 2)):
        journal = tmp_path / name / "budget-0" / "attempts.jsonl"
        journal.parent.mkdir(parents=True)
        lines = ['{"event": "START"}'] * starts + ['{"event": "END"}']
        journal.write_text("\n".join(lines), "utf-8")
    assert v9.spent(tmp_path) == 5


def test_a_decision_row_carries_what_the_report_reads() -> None:
    case = {"caseId": "x", "caseType": "DIRECT",
            "reasoning": {"type": "R2_REFERENCE_EXCEPTION", "expectedRoute": HIER}}
    decision = RouteDecision(route=Route.HIERARCHICAL_RAG, confidence=0.9,
                             reason=RouteReason.MULTI_PROVISION,
                             reasoning_type=ReasoningType.L1_LOOKUP, needed_article_count=2,
                             needs_calculation=False)
    made = v9.decision_row(case, "dev", decision, None, 1)
    assert (made["route"], made["reasoningType"], made["neededArticleCount"]) == (
        HIER, "L1_LOOKUP", 2)
    failed = v9.decision_row(case, "dev", None, "ProviderTimeoutError", 1)
    assert failed["route"] is None and failed["error"] == "ProviderTimeoutError"


def test_the_prompt_hash_identifies_the_v9_prompt() -> None:
    assert router_prompt_sha256(RouterProfile.V9) != router_prompt_sha256(RouterProfile.V7)
    assert len(router_prompt_sha256("V9")) == 64
