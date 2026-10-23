from __future__ import annotations

import json
from pathlib import Path

import pytest
from edu_law_eval import t153_g3_offline as g3
from edu_law_rag.providers.chat import ChatMessage
from edu_law_rag.providers.output_schema import output_schema

MESSAGES = [{"role": "system", "content": "route"}, {"role": "user", "content": "q"}]
SCHEMA = {"type": "object"}


def test_replay_answers_only_recorded_requests_with_the_same_schema(tmp_path: Path) -> None:
    journal = tmp_path / "attempts.jsonl"
    journal.write_text("\n".join(json.dumps(e) for e in (
        {"event": "START", "call": 1, "messages": MESSAGES, "schema": SCHEMA},
        {"event": "FINISH", "call": 1, "status": "RESPONSE", "responseText": "{\"ok\": 1}"},
        {"event": "START", "call": 2, "messages": MESSAGES, "schema": None},
        {"event": "FINISH", "call": 2, "status": "ERROR", "responseText": "bad"},
    )), encoding="utf-8")
    client = g3.ReplayClient(g3.load_responses([journal]))
    messages = [ChatMessage(**m) for m in MESSAGES]
    with output_schema(SCHEMA):
        assert client.complete_json(messages) == "{\"ok\": 1}"
    with pytest.raises(RuntimeError, match="not recorded"):
        client.complete_json(messages)  # no schema: a different request, and its call failed
    assert client.misses == 1


def test_pairing_excludes_missing_replays_from_both_arms() -> None:
    v4 = [{"caseId": "a", "replayMissing": False}, {"caseId": "b", "replayMissing": False}]
    v5 = [{"caseId": "a", "replayMissing": False}, {"caseId": "b", "replayMissing": True}]
    base, cand, missing = g3.paired(v4, v5)
    assert [r["caseId"] for r in base] == ["a"] == [r["caseId"] for r in cand]
    assert missing == ["b"]


def test_g3_needs_dev_no_loss_and_pilot_not_lower() -> None:
    def arm(recall: float, fcr: float = 1.0) -> dict[str, float]:
        return {"recallAt5": recall, "mrrAt5": recall, "finalContextRecall": fcr}

    dev = {g3.V4: arm(0.95), g3.V5: arm(0.948)}
    assert g3.gate_g3(dev, {g3.V4: arm(0.7), g3.V5: arm(0.9)})["pass"] is True
    lower = g3.gate_g3(dev, {g3.V4: arm(0.7), g3.V5: arm(0.9, fcr=0.9)})
    assert lower["checks"]["pilotNotLower"] is False
    assert g3.gate_g3({g3.V4: arm(0.95), g3.V5: arm(0.93)},
                      {g3.V4: arm(0.7), g3.V5: arm(0.9)})["checks"]["devRecallAt5"] is False
