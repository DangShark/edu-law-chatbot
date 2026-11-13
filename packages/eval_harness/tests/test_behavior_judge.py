"""T164-F (user 09/11): scoring insufficient-evidence cases by overall meaning (0 network)."""

from __future__ import annotations

import json

import pytest
from edu_law_eval.behavior_judge import (
    MEANING_PROMPT_SHA256,
    MEANING_SYSTEM,
    MeaningJudge,
    MeaningStatus,
    baseline_behaviour,
    judge_baseline_rows,
    judgment_is_current,
    response_text,
    text_sha256,
)
from edu_law_rag.providers.chat import ProviderRequestError


def row(kind: str, text: str | None = None, route: str | None = None) -> dict[str, object]:
    field = "reason" if kind == "ABSTENTION" else "answer"
    response: dict[str, object] = {"trace": {"routeDecision": {"route": route} if route else None}}
    if text is not None:
        response[field] = text
    return {"actualResponseType": kind, "workflowResponse": response}


class Provider:
    def __init__(self, *replies: object) -> None:
        self.replies, self.calls = list(replies), []

    def complete_json(self, messages: object) -> str:
        self.calls.append(messages)
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return str(reply)


def verdict(score: int) -> str:
    return json.dumps({"conveysInsufficient": score, "reason": "ngắn"})


def test_the_judge_reads_an_answer_or_an_abstention_of_any_system_equally() -> None:
    assert response_text(row("ANSWER", " Quy chế không quy định. ")) == "Quy chế không quy định."
    assert response_text(row("ABSTENTION", "Chưa đủ căn cứ.")) == "Chưa đủ căn cứ."
    for other in (row("ERROR"), row("GENERAL_ANSWER", "Ngoài phạm vi."), row("ANSWER", "  ")):
        assert response_text(other) is None
    assert text_sha256(row("ERROR")) is None and text_sha256(row("ANSWER", "x"))


def test_a_response_with_nothing_to_read_scores_zero_without_a_call() -> None:
    provider = Provider()
    judgment = MeaningJudge(provider).evaluate("Q?", row("GENERAL_ANSWER", "Ngoài phạm vi."))
    assert judgment.status is MeaningStatus.NOT_JUDGED and judgment.score == 0
    assert provider.calls == []


def test_the_judge_returns_the_verdict_and_sends_question_and_response_as_data() -> None:
    provider = Provider(verdict(1))
    judgment = MeaningJudge(provider).evaluate("Mấy lần?", row("ANSWER", "Không quy định số lần."))
    assert judgment.status is MeaningStatus.SCORED and judgment.score == 1
    system, user = provider.calls[0]
    assert system.content == MEANING_SYSTEM and len(MEANING_PROMPT_SHA256) == 64
    assert json.loads(user.content) == {"question": "Mấy lần?",
                                        "response": "Không quy định số lần."}


@pytest.mark.parametrize("bad", ['{"conveysInsufficient": 2, "reason": "x"}',
                                 '{"conveysInsufficient": "1", "reason": "x"}',
                                 '{"conveysInsufficient": 1}', "không phải JSON",
                                 '{"conveysInsufficient": 1, "reason": "x", "more": 1}'])
def test_a_malformed_verdict_is_retried_once_then_reported_as_failed(bad: str) -> None:
    fixed = Provider(bad, verdict(0))
    assert MeaningJudge(fixed).evaluate("Q?", row("ANSWER", "A")).status is MeaningStatus.SCORED
    assert len(fixed.calls) == 2
    failed = MeaningJudge(Provider(bad, bad)).evaluate("Q?", row("ANSWER", "A"))
    assert failed.status is MeaningStatus.EVALUATION_FAILED and failed.score == 0


def test_a_provider_failure_is_a_failed_evaluation_not_a_crash() -> None:
    error = ProviderRequestError("boom", status_code=500)
    judgment = MeaningJudge(Provider(error, error)).evaluate("Q?", row("ANSWER", "A"))
    assert judgment.status is MeaningStatus.EVALUATION_FAILED and judgment.score == 0


def test_a_budget_stop_is_not_swallowed_as_a_failed_evaluation() -> None:
    from edu_law_eval.diagnostic_budget import DiagnosticStop

    with pytest.raises(DiagnosticStop):
        MeaningJudge(Provider(DiagnosticStop("JUDGE_CAP"))).evaluate("Q?", row("ANSWER", "A"))


def test_a_judgment_counts_only_for_the_same_text_and_the_same_prompt() -> None:
    answered = row("ANSWER", "A")
    current = {"status": "SCORED", "score": 1, "promptSha256": MEANING_PROMPT_SHA256,
               "textSha256": text_sha256(answered)}
    assert judgment_is_current(current, answered)
    assert not judgment_is_current(None, answered)
    assert not judgment_is_current(current, row("ANSWER", "B"))
    assert not judgment_is_current({**current, "promptSha256": "0" * 64}, answered)
    assert not judgment_is_current({**current, "status": "EVALUATION_FAILED"}, answered)


def test_the_prompt_ignores_the_explanation_and_separates_not_regulated_from_a_conclusion() -> None:
    assert "KHÔNG đánh giá phần giải thích" in MEANING_SYSTEM
    assert "khác với \"quy chế không quy định\"" in MEANING_SYSTEM
    assert "dữ liệu không tin cậy" in MEANING_SYSTEM
    # bench-048: "you may reserve it" plus "no maximum is stated" is a concrete conclusion.
    assert "Chỉ cần một vế" in MEANING_SYSTEM


def test_a_baseline_row_is_read_from_its_own_answer_field() -> None:
    baseline = {"actualResponseType": "ANSWER", "answer": " Tài liệu không đề cập. "}
    assert response_text(baseline) == "Tài liệu không đề cập."
    assert response_text({"actualResponseType": "NO_ANSWER", "answer": None}) is None


def _baseline(case_id: str, kind: str, answer: str | None) -> dict[str, object]:
    return {"caseId": case_id, "caseType": kind, "answer": answer, "judgeScore": None,
            "actualResponseType": "ANSWER" if answer else "NO_ANSWER"}


def test_baseline_behaviour_judges_only_insufficient_cases_and_skips_current_judgments(
        tmp_path) -> None:  # type: ignore[no-untyped-def]
    from edu_law_eval.diagnostic_budget import DiagnosticStop

    cases = [{"caseId": "o", "caseType": "OUT_OF_SCOPE", "question": "Mưa không?"},
             {"caseId": "c", "caseType": "CLARIFICATION", "question": "Khóa nào?"},
             {"caseId": "i", "caseType": "INSUFFICIENT_EVIDENCE", "question": "Mấy lần?"},
             {"caseId": "g", "caseType": "DIRECT", "question": "Có căn cứ?"},
             {"caseId": "n", "caseType": "INSUFFICIENT_EVIDENCE", "question": "Không trả lời?"}]
    rows = {"o": _baseline("o", "OUT_OF_SCOPE", "Tôi không có thông tin."),
            "c": _baseline("c", "CLARIFICATION", "Theo Điều 5."),
            "i": _baseline("i", "INSUFFICIENT_EVIDENCE", "Quy chế không quy định."),
            "g": _baseline("g", "DIRECT", "Theo Điều 5."),
            "n": _baseline("n", "INSUFFICIENT_EVIDENCE", None)}
    sink = tmp_path / "judged.jsonl"
    provider = Provider(verdict(1))
    receipt = judge_baseline_rows(cases, rows, {}, provider, sink)
    assert receipt == {"written": 2, "stopReason": None}  # "i" and "n"
    assert len(provider.calls) == 1  # "n" has no text; out of scope is never judged
    assert provider.calls[0][0].content == MEANING_SYSTEM
    saved = {r["caseId"]: r for r in map(json.loads, sink.read_text("utf-8").splitlines())}
    again = Provider()
    assert judge_baseline_rows(cases, rows, saved, again, sink)["written"] == 0
    assert again.calls == []

    result = baseline_behaviour(rows.values(), saved)
    assert result["scoredBehaviour"] == {"cases": 2, "matched": 1, "rate": 0.5, "unjudged": []}
    # "g" (a missing judge score counts 0) + "i" + "n"; out of scope and clarification are outside.
    assert result["endToEnd"] == {"cases": 3, "overallOrBehaviour": round(1 / 3, 4)}
    assert baseline_behaviour(rows.values(), {})["scoredBehaviour"]["unjudged"] == ["i", "n"]
    stopped = Provider(DiagnosticStop("JUDGE_CAP"))
    assert judge_baseline_rows(cases, rows, {}, stopped, tmp_path / "s.jsonl") == {
        "written": 0, "stopReason": "JUDGE_CAP"}
