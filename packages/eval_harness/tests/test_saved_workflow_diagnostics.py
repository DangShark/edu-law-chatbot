"""Diagnostic accounting must not turn workflow errors into retrieval failures."""

import pytest
from edu_law_eval.saved_workflow_diagnostics import audit_saved_workflows


def row(kind="ERROR"):
    return {
        "caseId": "c1",
        "method": "M",
        "physicalCalls": 1,
        "rawRetrievalScore": {"finalContextRecall": 1.0},
        "retrievalScore": {"finalContextRecall": 0.0},
        "preVerifier": {"draft": None},
        "postVerifier": {
            "response": {
                "type": kind,
                "trace": {
                    "providerCalls": [{"stage": "clarification_grounding"}],
                    "outputAttempts": [
                        {
                            "stage": "clarification_grounding",
                            "attempt": 1,
                            "errorCode": "INVALID_SCHEMA",
                            "fieldPaths": ["requirements"],
                        }
                    ],
                },
            }
        },
    }


def journal():
    return [
        {"event": "START", "call": 1, "caseId": "c1", "method": "M", "role": "decision"},
        {"event": "FINISH", "call": 1, "responseText": '{"required":true}'},
    ]


def test_error_keeps_raw_coverage_and_actual_stage_and_json_syntax():
    result = audit_saved_workflows([row()], journal())
    assert result["responseTypes"] == {"ERROR": 1}
    item = result["cases"][0]
    assert item["rawContextRecall"] == 1
    assert item["finalContextRecall"] == 0
    assert item["groundingAttempts"][0]["syntaxValid"] is True
    assert item["groundingAttempts"][0]["call"] == 1
    assert item["outputAttempts"][0]["fieldPaths"] == ["requirements"]


def test_duplicate_case_or_missing_finish_fails_instead_of_silent_overwrite():
    with pytest.raises(ValueError, match="Duplicate"):
        audit_saved_workflows([row(), row()], journal())
    with pytest.raises(ValueError, match="lineage"):
        audit_saved_workflows([row()], journal()[:1])


def test_physical_call_stage_mismatch_cannot_be_inferred():
    broken = row()
    broken["physicalCalls"] = 2
    with pytest.raises(ValueError, match="stage"):
        audit_saved_workflows([broken], journal())


def test_json_array_is_valid_syntax_even_when_object_schema_is_wrong():
    calls = journal()
    calls[1]["responseText"] = "[]"
    observed = audit_saved_workflows([row()], calls)["cases"][0]["groundingAttempts"][0]
    assert observed["syntaxValid"] is True
    assert observed["objectRoot"] is False
