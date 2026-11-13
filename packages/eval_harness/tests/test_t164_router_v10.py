"""F21.9: the V10 pilot's protocol: one budget, one prompt, the declared choice, one run."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from edu_law_eval import t164_router_v10 as v10
from edu_law_rag.workflow.contracts import ReasoningType, Route, RouteDecision, RouteReason

HIER, HYB, GEN = v10.HIERARCHICAL, v10.HYBRID, v10.GENERAL


def row(case: str, gold: str, route: str, *, final: str | None = "L1_LOOKUP",
        question: str | None = "L1_LOOKUP", calculation: bool = False, joined: bool = False,
        fallback: str | None = None, gold_type: str = "L1_LOOKUP") -> dict[str, Any]:
    return {"caseId": case, "expectedRoute": gold, "route": route, "finalType": final,
            "questionType": question, "needsCalculation": calculation,
            "neededArticlesJoined": joined, "fallbackCause": fallback, "seconds": 2.0,
            "reasoningTypeGold": gold_type}


def test_the_declared_limits() -> None:
    assert v10.QWEN_CAP == 388 == 123 + 123 + 122 + 20
    assert (v10.ADOPT_AT, v10.DISCUSS_AT) == (214, 206)
    assert v10.ARMS == ("fast", "deep")


def test_the_measured_environment_differs_from_the_research_profile_only_by_the_router() -> None:
    from edu_law_rag.workflow.runtime import RESEARCH_PROFILE_ENVIRONMENT

    assert {k for k, value in v10.ENVIRONMENT.items()
            if RESEARCH_PROFILE_ENVIRONMENT.get(k) != value} == {"ADAPTIVE_ROUTER_PROFILE"}
    assert RESEARCH_PROFILE_ENVIRONMENT["ADAPTIVE_ROUTER_PROFILE"] == "V10_1"  # V10 stays OFF


def test_the_verdict_follows_the_declared_bands() -> None:
    assert [v10.verdict(n) for n in (214, 213, 206, 205)] == [
        "ADOPT_V10", "USER_AND_MENTOR_DECIDE", "USER_AND_MENTOR_DECIDE", "KEEP_ANSWER_BASED"]


def test_the_arm_choice_is_accuracy_then_wrong_moves_then_no_thinking() -> None:
    good, bad = row("a", HIER, HIER), row("a", HIER, HYB)
    assert v10.choose_arm([bad], [good])["chosen"] == "deep"
    assert v10.choose_arm([good], [bad])["chosen"] == "fast"
    assert v10.choose_arm([good], [good])["chosen"] == "fast"
    wrong = row("b", HYB, HIER)
    other = row("b", HIER, HIER)
    picked = v10.choose_arm([good, wrong, bad], [good, other, row("c", HYB, HIER)])
    assert picked["chosen"] == "deep"


def _dev(output: Path, arm: str, rows: list[dict[str, Any]]) -> None:
    directory = output / f"{arm}-dev"
    directory.mkdir(parents=True)
    (directory / "rows.jsonl").write_text(
        "\n".join(json.dumps(r) for r in rows) + "\n", "utf-8")


def test_other_sides_wait_for_both_arms_and_run_only_on_the_chosen_one(tmp_path: Path) -> None:
    v10.check_side(tmp_path, "fast", "dev")
    with pytest.raises(SystemExit, match="finish dev"):
        v10.check_side(tmp_path, "deep", "heldout")
    _dev(tmp_path, "fast", [row("a", HIER, HYB)])
    with pytest.raises(SystemExit, match="finish dev"):
        v10.check_side(tmp_path, "fast", "heldout")
    _dev(tmp_path, "deep", [row("a", HIER, HIER)])
    v10.check_side(tmp_path, "deep", "heldout")
    v10.check_side(tmp_path, "deep", "outscope")
    with pytest.raises(SystemExit, match="dev chose: deep"):
        v10.check_side(tmp_path, "fast", "heldout")


def test_a_changed_prompt_cannot_resume(tmp_path: Path) -> None:
    directory = tmp_path / "fast-dev"
    directory.mkdir()
    (directory / "freeze.json").write_text(json.dumps({"promptSha256": "other"}), "utf-8")
    with pytest.raises(SystemExit, match="one prompt"):
        v10.check_side(tmp_path, "fast", "dev")


def test_the_cap_counts_every_arm_and_side(tmp_path: Path) -> None:
    for name, starts in (("fast-dev", 2), ("deep-heldout", 3)):
        journal = tmp_path / name / "budget-0" / "attempts.jsonl"
        journal.parent.mkdir(parents=True)
        journal.write_text("\n".join(['{"event": "START"}'] * starts + ['{"event": "FINISH"}']),
                           "utf-8")
    assert v10.spent(tmp_path) == 5


def test_score_reports_the_branch_the_signals_and_the_fallbacks() -> None:
    rows = [
        row("a", HIER, HIER, question="R3_MULTI_HOP_CHAIN"),
        row("b", HIER, HIER, final="R2_REFERENCE_EXCEPTION"),
        row("c", HIER, HIER, calculation=True),
        row("d", HIER, HIER, joined=True),
        row("e", HYB, HYB),
        row("f", HIER, HYB, final=None, question=None, fallback="ROUTER_UNSURE"),
        row("g", HYB, HIER, joined=True),
    ]
    v7 = {c: HYB for c in "abcdefg"}
    result = v10.score(rows, v7, {c: True for c in "abcdefg"})
    assert result["branchAccuracy"]["correct"] == 5
    assert result["wrongMoves"] == ["g"]
    assert result["missed"] == ["f"]
    assert result["fallbacks"] == {"ROUTER_UNSURE": 1}
    signals = result["signals"]
    assert signals["questionTypeOnly"]["correct"] == 3  # a, e, g
    assert signals["finalTypeOnly"]["correct"] == 3  # b, e, g
    assert signals["eitherType"]["correct"] == 4
    assert signals["eitherTypeCalculation"]["correct"] == 5
    assert signals["all"]["correct"] == 5  # d gained, g lost
    assert result["vsV7"]["v7"]["correct"] == 2  # e, g
    assert (result["vsV7"]["win"], result["vsV7"]["loss"]) == (4, 1)
    assert result["vsAnswerBased"]["answerBased"]["correct"] == 5
    assert result["toHierarchical"] == 5


def test_a_general_answer_on_a_grounded_case_is_wrong_and_listed() -> None:
    result = v10.score([row("a", HYB, GEN)], {"a": HYB})
    assert result["branchAccuracy"]["correct"] == 0
    assert result["sentGeneral"] == ["a"]


def test_a_decision_row_carries_what_the_report_reads() -> None:
    case = {"caseId": "x", "caseType": "DIRECT",
            "reasoning": {"type": "R2_REFERENCE_EXCEPTION", "expectedRoute": HIER}}
    decision = RouteDecision(route=Route.HIERARCHICAL_RAG, confidence=1,
                             reason=RouteReason.MULTI_PROVISION,
                             reasoning_type=ReasoningType.L1_LOOKUP,
                             question_reasoning_type=ReasoningType.R3_MULTI_HOP_CHAIN,
                             needed_article_count=2, needed_articles_joined=True,
                             needs_calculation=False)
    made = v10.decision_row(case, "dev", decision, 1, 1.234)
    assert (made["finalType"], made["questionType"]) == ("L1_LOOKUP", "R3_MULTI_HOP_CHAIN")
    assert (made["neededArticlesJoined"], made["seconds"]) == (True, 1.23)


def _output(*, certain: bool = False, out: bool = False, final: str = "L1_LOOKUP",
            needed: tuple[str, ...] = ("A1",)) -> str:
    return json.dumps({"outOfScope": out, "questionType": "L1_LOOKUP",
                       "neededArticles": list(needed), "needsCalculation": False,
                       "finalType": final, "certain": certain})


def _shown() -> list[dict[str, Any]]:
    return [{"id": f"A{n}", "document_id": "d", "location": f"p > Điều {n}", "text": "x"}
            for n in (1, 2, 3)]


def test_the_variant_replays_stored_outputs_through_the_same_rule_ignoring_certain() -> None:
    from edu_law_rag.workflow.router_evidence import ArticleLinks

    links = ArticleLinks([("node:d:attached_regulation:article_1",
                           "node:d:attached_regulation:article_2")])
    rows = {
        "a": row("a", HIER, HYB, final=None, question=None, fallback="ROUTER_UNSURE"),
        "b": row("b", HYB, HYB, final=None, question=None, fallback="ROUTER_UNSURE"),
        "c": row("c", HIER, HYB, final=None, question=None, fallback="ROUTER_UNSURE"),
        "d": row("d", HIER, HYB, final=None, question=None, fallback="ROUTER_FAILED"),
    }
    responses = {"a": _output(final="R3_MULTI_HOP_CHAIN"), "b": _output(),
                 "c": _output(needed=("A1", "A2"))}
    made = {r["caseId"]: r for r in v10.without_unsure(
        rows, responses, {c: _shown() for c in responses}, links)}
    assert made["a"]["route"] == HIER and made["a"]["fallbackCause"] is None
    assert made["b"]["route"] == HYB and made["b"]["fallbackCause"] is None
    assert made["c"]["route"] == HIER and made["c"]["neededArticlesJoined"] is True
    # No valid output: the case keeps the Hybrid branch it took.
    assert made["d"]["route"] == HYB and made["d"]["fallbackCause"] == "ROUTER_FAILED"


def test_the_variant_keeps_the_scope_decision_and_its_guard() -> None:
    from edu_law_rag.workflow.router_evidence import ArticleLinks

    rows = {"a": {**row("a", GEN, HYB, final=None, question=None, fallback="ROUTER_UNSURE"),
                  "question": "Thời tiết hôm nay thế nào?"},
            "b": {**row("b", GEN, HYB, final=None, question=None, fallback="ROUTER_UNSURE"),
                  "question": "Điều kiện tốt nghiệp theo quy chế 2022 là gì?"}}
    responses = {"a": _output(out=True), "b": _output(out=True)}
    made = {r["caseId"]: r["route"] for r in v10.without_unsure(
        rows, responses, {c: _shown() for c in responses}, ArticleLinks([]))}
    assert made == {"a": GEN, "b": HYB}


def test_a_stored_prompt_implies_the_article_handle() -> None:
    assert v10.journal_key({"id": "A1", "document_id": "d", "location": "p > Điều 12"}) == (
        "node:d:attached_regulation:article_12")
    assert v10.journal_key({"id": "A1", "document_id": "d", "location": "p"}) == "A1"


def test_gold_readable_needs_every_quote_in_its_own_article() -> None:
    key = "node:d:reg:article_1"
    case = {"evidence": [{"nodeId": key + ":clause_2", "quote": "Sinh viên  được nghỉ"},
                         {"nodeId": "node:d:reg:article_2", "quote": "phải nộp đơn"}]}
    shown = {key: "... sinh viên được nghỉ học ...", "node:d:reg:article_2": "phải nộp đơn trước"}
    assert v10.gold_readable(case, shown) is True
    assert v10.gold_readable(case, {key: shown[key]}) is False
