"""Saved judge scores must replay exactly without network or credentials."""

import json
from types import SimpleNamespace

import pytest
from edu_law_eval.v6_judgment import judge_saved_inputs


class Fake:
    model = "deepseek-flash"
    temperature = 0
    max_tokens = 2048
    thinking = "disabled"

    def complete_json(self, messages):
        raise AssertionError("Local no-answer must not call a provider")


def artifacts(tmp_path):
    source = tmp_path / "inputs.jsonl"
    entries = [{"caseId": "a", "method": "A_ADAPTIVE", "stage": "POST_VERIFIER",
                "input": {"caseId": "a", "stage": "POST_VERIFIER", "question": "question",
                          "expectedBehavior": "GROUNDED_ANSWER"}}]
    source.write_text(json.dumps(entries[0]), encoding="utf-8")
    report = judge_saved_inputs(source=source, output=tmp_path / "judge",
        reservation=tmp_path / "reservation.json", provider=Fake(), sources=SimpleNamespace(),
        batch="DEVELOPMENT", deadline_epoch=10**12, confirm_live_api=True)
    rows = [json.loads(line) for line in
            (tmp_path / "judge/results.jsonl").read_text(encoding="utf-8").splitlines()]
    return entries, rows, report


def test_local_judge_result_audits_without_physical_calls(tmp_path):
    from edu_law_eval.branch_judge_audit import audit_judge_records

    entries, rows, report = artifacts(tmp_path)
    assert audit_judge_records(entries, rows, [], report, SimpleNamespace()) == "COMPLETE"


@pytest.mark.parametrize("drift", ["score", "identity", "status", "counter", "missing"])
def test_saved_judge_score_or_lineage_drift_rejected(tmp_path, drift):
    from edu_law_eval.branch_judge_audit import audit_judge_records

    entries, rows, report = artifacts(tmp_path)
    if drift == "score":
        rows[0]["result"]["strictSuccess"] = 1
    elif drift == "identity":
        rows[0]["identity"] = "unbound"
    elif drift == "status":
        report["status"] = "INCOMPLETE"
    elif drift == "counter":
        report["physicalCalls"] = 1
    else:
        rows.clear()
    with pytest.raises(ValueError):
        audit_judge_records(entries, rows, [], report, SimpleNamespace())


@pytest.mark.parametrize("drift", [None, "score", "prompt", "model", "attempt"])
def test_physical_judge_response_is_replayed_not_trusted_as_score(tmp_path, drift):
    from edu_law_eval.branch_judge_audit import audit_judge_records

    class Response(Fake):
        def complete_json(self, messages):
            return json.dumps({"citationScore": 1, "reasoningScore": 1, "conclusionScore": 1,
                "citationReason": "source", "reasoningReason": "rule", "conclusionReason": "yes",
                "errorType": None})

    entries = [{"caseId": "a", "method": "A_ADAPTIVE", "stage": "POST_VERIFIER", "input": {
        "caseId": "a", "stage": "POST_VERIFIER", "question": "question",
        "expectedBehavior": "GROUNDED_ANSWER", "answer": "answer", "referenceAnswer": "gold",
        "goldEvidence": [{"nodeId": "n", "documentId": "d", "text": "rule"}]}}]
    source = tmp_path / "inputs.jsonl"
    source.write_text(json.dumps(entries[0]), encoding="utf-8")
    report = judge_saved_inputs(source=source, output=tmp_path / "judge",
        reservation=tmp_path / "reservation.json", provider=Response(), sources=SimpleNamespace(),
        batch="DEVELOPMENT", deadline_epoch=10**12, confirm_live_api=True)
    rows = [json.loads(line) for line in (tmp_path / "judge/results.jsonl").read_text(
        encoding="utf-8").splitlines()]
    journal = [json.loads(line) for line in (tmp_path / "judge/attempts.jsonl").read_text(
        encoding="utf-8").splitlines()]
    journal[1]["wireResponse"] = {"model": "deepseek-flash"}
    if drift == "score":
        rows[0]["result"]["conclusionScore"] = 0
    elif drift == "prompt":
        journal[0]["messages"][1]["content"] = "altered"
    elif drift == "model":
        journal[1]["wireResponse"]["model"] = "another-model"
    elif drift == "attempt":
        journal[0]["attempt"] = 2
    if drift:
        with pytest.raises(ValueError):
            audit_judge_records(entries, rows, journal, report, SimpleNamespace())
    else:
        assert audit_judge_records(entries, rows, journal, report, SimpleNamespace()) == "COMPLETE"
