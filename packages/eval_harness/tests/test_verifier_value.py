"""T164-R: which answers the Verifier changed, and how a first-draft judgment is tallied."""

from __future__ import annotations

from edu_law_eval.verifier_value import changed, outcome, report


def row(kind: str, *, repaired: bool = False, final: str = "PASS") -> dict:
    return {"workflowResponse": {"type": kind, "trace": {"repairAttempted": repaired,
                                                         "finalVerification": final}},
            "verificationAudit": {"initialDraft": {"claims": []},
                                  **({"repairedDraft": {"claims": []}} if repaired else {})}}


def test_only_a_shown_repair_or_an_abstention_counts_as_a_verifier_change() -> None:
    assert outcome(row("ANSWER")) is None  # first draft passed
    assert outcome(row("ANSWER", repaired=True)) == "REPAIRED"
    assert outcome(row("ANSWER", repaired=True, final="FAIL")) is None  # fell back to the draft
    assert outcome(row("ABSTENTION", repaired=True, final="FAIL")) == "BLOCKED"
    rows = [row("ANSWER"), row("ANSWER", repaired=True), row("ABSTENTION")]
    assert len(changed(rows)) == 2 and len(changed(rows, "BLOCKED")) == 1


def test_the_report_counts_answers_the_verifier_fixed_and_broke() -> None:
    summary = report([("REPAIRED", 0, 1), ("REPAIRED", 1, 0), ("REPAIRED", 1, 1),
                      ("BLOCKED", 1, 0)])
    assert summary["gained"] == 1 and summary["lost"] == 2 and summary["net"] == -1
    assert summary["moves"]["BLOCKED:right->wrong"] == 1
