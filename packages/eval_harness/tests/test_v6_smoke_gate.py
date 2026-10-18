import copy
import hashlib
import json

import pytest
from edu_law_eval.common_baseline_workflow import COMMON_WORKFLOW_PROFILE
from edu_law_eval.diagnostic_protocol import METHODS, diagnostic_pairs
from edu_law_eval.v6_smoke_gate import review_v6_smoke


def packet():
    cases = [{"caseId": case_id} for case_id in ("pilot-002", "pilot-146", "pilot-019")]
    pairs = diagnostic_pairs(cases, "SMOKE")
    records, journal = [], []
    for slot in pairs:
        grounded = slot["caseId"] in {"pilot-002", "pilot-146"}
        records.append(dict(slot, status="COMPLETE",
                            caseType="DIRECT" if grounded else "CLARIFICATION",
                            finalContext=[{"text": "source"}] if grounded else [],
                            metricContext=[{"unitId": "source"}] if grounded else [],
                            preVerifier={"draft": {"answer": "draft"} if grounded else None},
                            postVerifier={"response": {"type": "ABSTENTION", "requestId": "r",
                                "route": "HYBRID_RAG", "reason": "Not verified", "trace": {}}}))
        if grounded:
            call = len(journal) // 2 + 1
            messages = [{"role": "user", "content": '{}'}]
            journal.extend([
                dict(event="START", call=call, caseId=slot["caseId"], method=slot["method"],
                     role="deep", schema={"properties": {"sections": {}}}, messages=messages,
                     inputSha256=hashlib.sha256(json.dumps(messages, ensure_ascii=False).encode())
                     .hexdigest()),
                dict(event="FINISH", call=call, status="RESPONSE", errorCode=None,
                     wireResponse={"model": "qwen3-5-4b"}),
            ])
    records[3]["webReceipt"] = {
        "exitCode": 0, "realApi": True, "postCount": 1, "done": True,
        "canonicalSource": {"nodeId": "n"}, "pageErrors": [],
    }
    manifest = {"commonWorkflowProfile": dict(COMMON_WORKFLOW_PROFILE), "methods": list(METHODS),
                "bridgeAudit": {"chunkCount": 512, "mappedChunkCount": 512, "unmappedChunkIds": []}}
    report = {"stopReason": None, "physicalCalls": 8, "priorPhysicalCalls": 0}
    return records, journal, manifest, report


def test_v6_keeps_semantic_rejections_and_behavior_mismatch_as_outcomes():
    result = review_v6_smoke(*packet())
    assert result["gate"] == "PASS_DIAGNOSTIC_ONLY"
    assert result["qualityAcceptance"] == "NOT_ESTABLISHED"
    assert result["groundedDraftMethods"] == list(METHODS)


def output_attempt():
    return {"stage": "generation", "attempt": 1, "schemaSha256": "a" * 64,
            "inputSha256": "b" * 64, "errorCode": "INVALID_SCHEMA"}


def test_v6_accepts_handled_output_error_but_retains_it_in_outcomes():
    records, journal, manifest, report = packet()
    records[4]["postVerifier"]["response"] = {
        "type": "ERROR", "requestId": "r", "code": "PROVIDER_OUTPUT_ERROR", "message": "failed",
        "trace": {"outputAttempts": [output_attempt()]},
    }
    records[4]["preVerifier"]["draft"] = None
    result = review_v6_smoke(records, journal, manifest, report)
    assert result["gate"] == "PASS_DIAGNOSTIC_ONLY"
    assert result["outputErrorRows"] == 1
    assert result["responseTypes"]["ERROR"] == 1


def test_v6_accepts_typed_output_failure_trace_with_guard_diagnostic():
    records, journal, manifest, report = packet()
    records[4]["postVerifier"]["response"]["trace"] = {
        "outputAttempts": [output_attempt()],
        "failures": [{"stage": "generation", "errorCode": "PROVIDER_OUTPUT_ERROR",
                      "responseCode": "INVALID_JSON", "statusCode": None}],
    }
    assert review_v6_smoke(records, journal, manifest, report)["gate"] == "PASS_DIAGNOSTIC_ONLY"


@pytest.mark.parametrize("failure", [
    "missing_row", "duplicate_row", "not_run", "missing_finish", "duplicate_call",
    "model", "role", "binding", "input_hash", "http", "envelope", "stop",
    "counter", "prior_counter", "missing_method_draft", "empty_draft", "missing_context",
    "budget", "parity", "bridge", "web", "unknown_error", "unguarded_output_error",
    "http_trace", "response_with_error", "envelope_trace", "null_wire",
])
def test_v6_blocks_infrastructure_unknown_errors_and_missing_readiness(failure):
    records, journal, manifest, report = copy.deepcopy(packet())
    if failure == "missing_row":
        records.pop()
    elif failure == "duplicate_row":
        records[-1] = copy.deepcopy(records[0])
    elif failure == "not_run":
        records[-1]["status"] = "NOT_RUN"
    elif failure == "missing_finish":
        journal.pop()
    elif failure == "duplicate_call":
        journal[-1]["call"] = 1
    elif failure == "model":
        journal[1]["wireResponse"]["model"] = "other"
    elif failure == "null_wire":
        journal[1]["wireResponse"] = None
    elif failure == "role":
        journal[0]["role"] = "support"
    elif failure == "binding":
        journal[0]["caseId"] = "other"
    elif failure == "input_hash":
        journal[0]["inputSha256"] = "other"
    elif failure == "http":
        journal[1].update(status="ERROR", errorCode="PROVIDER_REQUEST_ERROR")
    elif failure == "response_with_error":
        journal[1]["errorCode"] = "PROVIDER_REQUEST_ERROR"
    elif failure in {"http_trace", "envelope_trace"}:
        records[0]["postVerifier"]["response"]["trace"] = {
            "outputAttempts": [output_attempt()],
            "failures": [{"stage": "generation", "errorCode": "PROVIDER_OUTPUT_ERROR",
                          "statusCode": 400 if failure == "http_trace" else None,
                          "responseCode": "INVALID_ENVELOPE" if failure == "envelope_trace"
                          else "INVALID_JSON"}],
        }
    elif failure == "envelope":
        records[0]["postVerifier"]["response"]["trace"]["outputAttempts"] = [
            dict(output_attempt(), errorCode="INVALID_ENVELOPE")]
    elif failure == "stop":
        report["stopReason"] = "INPUT_DRIFT"
    elif failure == "counter":
        report["physicalCalls"] = 9
    elif failure == "prior_counter":
        report["priorPhysicalCalls"] = 1
    elif failure in {"missing_method_draft", "empty_draft"}:
        for index in (0, 4):
            records[index]["preVerifier"]["draft"] = None if failure.startswith("missing") else {}
    elif failure == "missing_context":
        for index in (0, 4):
            records[index]["finalContext"] = []
    elif failure == "budget":
        records[0]["finalContext"] = [{"text": "a" * 36001}]
    elif failure == "parity":
        manifest["commonWorkflowProfile"]["generationMaxTokens"] = 1
    elif failure == "bridge":
        manifest["bridgeAudit"]["unmappedChunkIds"] = ["n"]
    elif failure == "web":
        records[3]["webReceipt"]["postCount"] = 2
    elif failure in {"unknown_error", "unguarded_output_error"}:
        records[4]["postVerifier"]["response"] = {
            "type": "ERROR", "requestId": "r", "message": "failed", "trace": {},
            "code": "INTERNAL_ERROR" if failure == "unknown_error" else "PROVIDER_OUTPUT_ERROR",
        }
    assert review_v6_smoke(records, journal, manifest, report)["gate"] == "FAIL"
