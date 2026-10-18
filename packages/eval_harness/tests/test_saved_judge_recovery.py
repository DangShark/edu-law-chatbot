"""Saved judge recovery must preserve received scores and bounded attempts."""

import json
import os
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import pytest
from edu_law_rag.providers.chat import ChatMessage
from test_saved_answer_judgment import (
    ChangingProvider,
    _case,
    _dependencies,
    _response,
    _run,
    _write_source,
)


def _events(root: Path) -> list[dict[str, Any]]:
    return [
        json.loads(line)
        for line in (root / "tmp/judgment-v3/judge-attempts.jsonl").read_text("utf-8").splitlines()
    ]


@pytest.mark.parametrize("invalid", [False, True])
def test_resume_replays_received_results_without_new_calls(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, invalid: bool
) -> None:
    source, _ = _write_source(tmp_path, [_case("synthetic-1")])
    replies = ["invalid JSON", "still invalid JSON"] if invalid else [_response(0)]
    provider = ChangingProvider(*replies, _response(1))
    module = _dependencies(monkeypatch, provider)
    append = module._append

    def interrupt_group(path: Path, record: dict[str, Any]) -> None:
        if path.name == "groups.jsonl":
            raise KeyboardInterrupt("Interrupted after durable judge receipts")
        append(path, record)

    monkeypatch.setattr(module, "_append", interrupt_group)
    with pytest.raises(KeyboardInterrupt):
        _run(module, tmp_path, source)
    expected_calls = 2 if invalid else 1
    assert len(provider.calls) == expected_calls
    events = _events(tmp_path)
    for event_name in ("START", "FINISH"):
        selected = [event for event in events if event.get("event") == event_name]
        assert [event["attemptId"] for event in selected] == list(range(1, expected_calls + 1))
        assert len({event["groupIdentity"] for event in selected}) == 1
    monkeypatch.setattr(module, "_append", append)
    report = _run(module, tmp_path, source)
    assert len(provider.calls) == expected_calls
    assert report["judgeAttemptCount"] == expected_calls
    score = report["groups"][0]["judgeScore"]
    assert score["status"] == ("EVALUATION_FAILED" if invalid else "SCORED")
    assert score["conclusionScore"] == (None if invalid else 0)


@pytest.mark.parametrize("prior_failure", [False, True])
def test_interrupted_inflight_request_consumes_its_attempt_budget(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, prior_failure: bool
) -> None:
    source, _ = _write_source(tmp_path, [_case("synthetic-1")])

    class InterruptedProvider(ChangingProvider):
        def complete_json(self, messages: Sequence[ChatMessage]) -> str:
            self.calls.append(tuple(messages))
            if prior_failure and len(self.calls) == 1:
                return "invalid JSON"
            if len(self.calls) == (2 if prior_failure else 1):
                raise KeyboardInterrupt("Request outcome unknown")
            return _response(1)

    provider = InterruptedProvider()
    module = _dependencies(monkeypatch, provider)
    with pytest.raises(KeyboardInterrupt):
        _run(module, tmp_path, source)
    # A durable START exists even for a request that never returns a receipt.
    events = _events(tmp_path)
    starts = [event for event in events if event.get("event") == "START"]
    assert [event["attemptId"] for event in starts] == ([1, 2] if prior_failure else [1])
    assert len({event["groupIdentity"] for event in starts}) == 1
    report = _run(module, tmp_path, source)
    assert len(provider.calls) == 2
    assert report["judgeAttemptCount"] == 2
    score = report["groups"][0]["judgeScore"]
    assert score["status"] == ("EVALUATION_FAILED" if prior_failure else "SCORED")
    assert score["conclusionScore"] == (None if prior_failure else 1)
    assert [event["attemptId"] for event in _events(tmp_path) if event.get("event") == "START"] == [
        1,
        2,
    ]


ARTIFACT_NAMES = (
    "judge-attempts.jsonl",
    "groups.jsonl",
    "manifest.json",
    "manifest.json.tmp",
    "cases.jsonl",
    "cases.jsonl.tmp",
    "report.json",
    "report.json.tmp",
)


@pytest.mark.parametrize("name", ARTIFACT_NAMES)
@pytest.mark.parametrize("kind", ["hardlink", "directory"])
def test_unsafe_output_files_are_rejected_before_calls_or_source_changes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, name: str, kind: str
) -> None:
    source, _ = _write_source(tmp_path, [_case("synthetic-1")])
    original = {name: (source / name).read_bytes() for name in ("manifest.json", "cases.jsonl")}
    output = tmp_path / "tmp/judgment-v3"
    output.mkdir()
    unsafe = output / name
    if kind == "hardlink":
        os.link(source / "cases.jsonl", unsafe)
    else:
        unsafe.mkdir()
    provider = ChangingProvider(_response(1))
    module = _dependencies(monkeypatch, provider)
    with pytest.raises(ValueError):
        _run(module, tmp_path, source)
    assert provider.calls == []
    assert {name: (source / name).read_bytes() for name in original} == original


def test_output_symlink_is_rejected_when_supported(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source, _ = _write_source(tmp_path, [_case("synthetic-1")])
    original = (source / "cases.jsonl").read_bytes()
    output = tmp_path / "tmp/judgment-v3"
    output.mkdir()
    try:
        (output / "judge-attempts.jsonl").symlink_to(source / "cases.jsonl")
    except OSError:
        # Hardlinks and directories above cover the required guard on Windows
        # accounts without symlink privileges.
        return
    provider = ChangingProvider(_response(1))
    module = _dependencies(monkeypatch, provider)
    with pytest.raises(ValueError):
        _run(module, tmp_path, source)
    assert provider.calls == []
    assert (source / "cases.jsonl").read_bytes() == original


def test_cached_group_score_must_match_the_durable_judge_receipt(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source, _ = _write_source(tmp_path, [_case("synthetic-1")])
    provider = ChangingProvider(_response(0), _response(1))
    module = _dependencies(monkeypatch, provider)
    _run(module, tmp_path, source)
    journal = tmp_path / "tmp/judgment-v3/groups.jsonl"
    record = json.loads(journal.read_text("utf-8"))
    record["judgeScore"]["conclusionScore"] = 1
    journal.write_text(json.dumps(record) + "\n", encoding="utf-8")

    with pytest.raises(ValueError):
        _run(module, tmp_path, source)
    assert len(provider.calls) == 1


@pytest.mark.parametrize("change_evaluator", [False, True])
def test_missing_manifest_cannot_rebind_existing_checkpoint_lineage(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, change_evaluator: bool
) -> None:
    source, _ = _write_source(tmp_path, [_case("synthetic-1")])
    provider = ChangingProvider(_response(0), _response(1))
    module = _dependencies(monkeypatch, provider)
    _run(module, tmp_path, source)
    (tmp_path / "tmp/judgment-v3/manifest.json").unlink()
    if change_evaluator:
        (tmp_path / "packages/eval_harness/src/synthetic_evaluator.py").write_text(
            "CHANGED_AFTER_MANIFEST_LOSS = True\n", encoding="utf-8"
        )

    with pytest.raises(ValueError):
        _run(module, tmp_path, source)
    assert len(provider.calls) == 1
