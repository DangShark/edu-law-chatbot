import asyncio
import hashlib
import json

import pytest
from edu_law_eval import saved_verdict_audit
from edu_law_eval.saved_verdict_audit import (
    ReplayProvider,
    audit_saved_verdicts,
    core_verdict_counts,
)
from edu_law_rag.providers.chat import ChatMessage
from edu_law_rag.providers.output_schema import output_schema


def test_counts_keep_wrong_pass_and_correct_fail_separate():
    rows = [
        {"coreSupported": True, "verifierStatus": "PASS"},
        {"coreSupported": False, "verifierStatus": "PASS"},
        {"coreSupported": True, "verifierStatus": "FAIL"},
        {"coreSupported": False, "verifierStatus": "FAIL"},
    ]
    assert core_verdict_counts(rows) == {
        "trueAccept": 1, "falseAccept": 1, "falseReject": 1, "trueReject": 1,
    }


@pytest.mark.parametrize("value", ["false", 0, None])
def test_counts_reject_coerced_review_labels(value):
    with pytest.raises(ValueError, match="boolean"):
        core_verdict_counts([{"coreSupported": value, "verifierStatus": "PASS"}])


def test_counts_reject_unknown_verdict_instead_of_treating_it_as_fail():
    with pytest.raises(ValueError, match="verdict"):
        core_verdict_counts([{"coreSupported": True, "verifierStatus": "ERROR"}])


def packet():
    messages = [ChatMessage(role="user", content='{"question":"q"}')]
    schema = {"type": "object"}
    return messages, schema, {"messages": [m.model_dump() for m in messages], "schema": schema}


def test_replay_returns_saved_response_only_after_exact_input_check():
    messages, schema, start = packet()
    provider = ReplayProvider([start], ['{"supported":true}'])
    with output_schema(schema):
        assert asyncio.run(provider.complete_json(messages)) == '{"supported":true}'
    provider.assert_consumed()


@pytest.mark.parametrize("drift", ["message", "schema"])
def test_replay_rejects_prompt_or_schema_drift(drift):
    messages, schema, start = packet()
    if drift == "message":
        messages = [ChatMessage(role="user", content='{"question":"other"}')]
    else:
        schema = {"type": "array"}
    provider = ReplayProvider([start], [json.dumps({"supported": True})])
    with output_schema(schema), pytest.raises(ValueError, match="INPUT_DRIFT"):
        asyncio.run(provider.complete_json(messages))


def test_replay_rejects_missing_response_or_unconsumed_call():
    _, _, start = packet()
    with pytest.raises(ValueError, match="lineage"):
        ReplayProvider([start], [])
    with pytest.raises(ValueError, match="Unconsumed"):
        ReplayProvider([start], ['{}']).assert_consumed()


def test_replay_does_not_generate_an_extra_response():
    provider = ReplayProvider([], [])
    with pytest.raises(ValueError, match="Unexpected"):
        asyncio.run(provider.complete_json([]))


@pytest.mark.parametrize("failure", [
    "hash", "duplicate_label", "missing_label", "coerced_label", "duplicate_row",
    "missing_finish", "duplicate_start", "unknown_event", "provenance",
])
def test_audit_rejects_invalid_packet_before_source_loading(tmp_path, monkeypatch, failure):
    source = tmp_path / "saved"
    source.mkdir()
    freeze = tmp_path / "freeze.json"
    freeze.write_text('{}', encoding="utf8")
    row = {"caseId": "q1", "profile": "LEGACY_ORDER", "status": "COMPLETE"}
    label = {"caseId": "q1", "profile": "LEGACY_ORDER", "coreSupported": True, "reason": "r"}
    _, _, request = packet()
    start = dict(request, event="START", call=1, caseId="q1", method="LEGACY_ORDER",
                 inputSha256=hashlib.sha256(json.dumps(
                     request["messages"], ensure_ascii=False).encode()).hexdigest())
    journal = [start, {"event": "FINISH", "call": 1, "status": "RESPONSE"}]
    rows, labels = [row], [label]
    if failure == "duplicate_label":
        labels.append(dict(label))
    elif failure == "missing_label":
        labels = []
    elif failure == "coerced_label":
        label["coreSupported"] = "true"
    elif failure == "duplicate_row":
        rows.append(dict(row))
    elif failure == "missing_finish":
        journal.pop()
    elif failure == "duplicate_start":
        journal.append(dict(start))
    elif failure == "unknown_event":
        journal.append({"event": "OTHER"})
    files = {"freeze": freeze, "cases": source / "cases.jsonl",
             "attempts": source / "attempts.jsonl", "review": source / "source-review.json"}
    files["cases"].write_text('\n'.join(map(json.dumps, rows)), encoding="utf8")
    files["attempts"].write_text('\n'.join(map(json.dumps, journal)), encoding="utf8")
    files["review"].write_text('{}', encoding="utf8")
    definition = {
        "inputHashes": {key: hashlib.sha256(path.read_bytes()).hexdigest()
                        for key, path in files.items()},
        "reviewProvenance": "AI_SOURCE_REVIEW_NOT_HUMAN_CERTIFIED", "labels": labels,
    }
    if failure == "hash":
        definition["inputHashes"]["cases"] = "bad"
    elif failure == "provenance":
        definition["reviewProvenance"] = "HUMAN_CERTIFIED"
    label_path = tmp_path / "labels.json"
    label_path.write_text(json.dumps(definition), encoding="utf8")
    monkeypatch.setattr(saved_verdict_audit, "validate_presentation_freeze", lambda *args: {
        "pairs": [row], "cases": [{"caseId": "q1", "stage": "GENERATION"}],
    })

    def forbidden(*args):
        raise AssertionError("Invalid packet must be rejected before loading sources")

    monkeypatch.setattr(saved_verdict_audit, "bookrag_sources", forbidden)
    with pytest.raises(ValueError):
        asyncio.run(audit_saved_verdicts(tmp_path, freeze, source, label_path))
