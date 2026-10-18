"""Explicit AI delegation must never masquerade as human review."""

from edu_law_eval.answer_judge import AnswerStage, JudgeInput
from edu_law_eval.contracts import Behavior
from edu_law_eval.judge_calibration import CalibrationReview, _input_hash, calibration_readiness


def records():
    item = JudgeInput(
        case_id="cal-001", stage=AnswerStage.PRE_VERIFIER,
        expected_behavior=Behavior.GROUNDED_ANSWER, question="Question",
        reference_answer="Reference", answer="Answer",
        gold_evidence=({"nodeId": "node", "documentId": "doc", "text": "Rule"},),
    )
    row = {
        "caseId": item.case_id, "familyId": "family", "tags": ["DIRECT"],
        "inputSha256": _input_hash(item), "status": "AI_REVIEWED",
        "sourceReviewed": True, "reviewer": "Delegated AI reviewer",
        "reviewerKind": "USER_DELEGATED_AI", "delegationSha256": "a" * 64,
        "citationScore": 1, "reasoningScore": 1, "conclusionScore": 1,
        "referenceAnswer": "Reference",
    }
    return item, row


def test_delegated_ai_is_default_denied_not_human_reviewed():
    item, row = records()
    typed = CalibrationReview.model_validate(row)
    assert typed.status == "AI_REVIEWED"
    state = calibration_readiness([item], [row], tolerances_approved=True)
    assert state["ready"] is False and state["approvedCount"] == 0
    assert state["humanApprovedCount"] == 0


def test_ai_requires_hash_bound_authorization_and_explicit_opt_in():
    item, row = records()
    state = calibration_readiness(
        [item], [row], tolerances_approved=True, delegated_ai_authorization_sha256="a" * 64,
    )
    assert state["ready"] is True and state["approvedCount"] == 1
    assert state["humanApprovedCount"] == 0 and state["delegatedAIApprovedCount"] == 1
    assert calibration_readiness(
        [item], [row], tolerances_approved=True, delegated_ai_authorization_sha256="b" * 64,
    )["ready"] is False


def test_ai_cannot_claim_human_status_or_omit_authority():
    item, row = records()
    for update in ({"status": "HUMAN_REVIEWED"}, {"reviewerKind": "HUMAN"},
                   {"delegationSha256": None}, {"sourceReviewed": False}):
        changed = {**row, **update}
        assert calibration_readiness(
            [item], [changed], tolerances_approved=True,
            delegated_ai_authorization_sha256="a" * 64,
        )["ready"] is False


def test_calibration_cli_without_live_flag_cannot_read_credentials(monkeypatch):
    import pytest
    from edu_law_eval.cli import main

    def forbidden(*args, **kwargs):
        pytest.fail("Credentials or client access before live opt-in")

    monkeypatch.setattr("dotenv.load_dotenv", forbidden)
    monkeypatch.setattr("httpx.Client", forbidden)
    monkeypatch.setattr("sys.argv", [
        "edu-law-eval", "judge-calibration-run", "--frozen-dir", "missing",
        "--output-dir", "tmp/run", "--allow-delegated-ai",
    ])
    with pytest.raises(ValueError, match="confirm-live-api"):
        main()
