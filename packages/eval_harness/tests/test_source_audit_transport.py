import asyncio
import json
from pathlib import Path

import pytest
from edu_law_eval import source_audit_transport as module


def test_utf8_bound_audit_waits_for_ready_then_returns_label(tmp_path):
    async def exercise():
        auditor = module.FileSourceAudit(tmp_path, "freeze-hash", timeout_seconds=1)
        row = {"slotIndex": 1, "question": "Điểm học cải thiện?", "run": {"answer": "Có"}}
        pending = asyncio.create_task(auditor(row))
        await asyncio.sleep(0.01)
        request = next(tmp_path.glob("*.request.json"))
        packet = json.loads(request.read_text(encoding="utf-8"))
        assert packet["payload"] == row and packet["freezeSha256"] == "freeze-hash"
        label = {"sourceCorrect": True, "unsupportedRelease": False, "reason": "Đã đọc nguồn."}
        module.submit_source_audit(request, label)
        result = await pending
        assert result.items() >= label.items()
        assert result["bindingSha256"] == packet["bindingSha256"]
        with pytest.raises(FileExistsError):
            module.submit_source_audit(request, label)
        assert len(auditor.artifact_hashes()) == 3

    asyncio.run(exercise())


def test_uncommitted_partial_response_is_not_parsed_and_times_out(tmp_path):
    async def exercise():
        auditor = module.FileSourceAudit(tmp_path, "freeze", timeout_seconds=0.05)
        pending = asyncio.create_task(auditor({"slotIndex": 1}))
        await asyncio.sleep(0.01)
        request = next(tmp_path.glob("*.request.json"))
        request.with_name(request.name.replace(".request.", ".response.")).write_text("{")
        with pytest.raises(TimeoutError):
            await pending

    asyncio.run(exercise())


@pytest.mark.parametrize("failure", ["binding", "blank", "tamper", "wrong_type", "stale"])
def test_invalid_or_stale_committed_audit_fails_closed(tmp_path, failure):
    async def exercise():
        auditor = module.FileSourceAudit(tmp_path, "freeze", timeout_seconds=1)
        pending = asyncio.create_task(auditor({"slotIndex": 1}))
        await asyncio.sleep(0.01)
        request = next(tmp_path.glob("*.request.json"))
        label = {"sourceCorrect": True, "unsupportedRelease": False, "reason": "Reviewed"}
        if failure == "wrong_type":
            label["sourceCorrect"] = 1
            with pytest.raises(ValueError):
                module.submit_source_audit(request, label)
            pending.cancel()
            with pytest.raises(asyncio.CancelledError):
                await pending
            return
        module.submit_source_audit(request, label)
        response = request.with_name(request.name.replace(".request.", ".response."))
        if failure == "binding":
            data = json.loads(response.read_text(encoding="utf-8"))
            data["bindingSha256"] = "different-slot"
            response.write_text(json.dumps(data), encoding="utf-8")
        elif failure == "blank":
            response.write_text("\r\n", encoding="utf-8")
        elif failure == "stale":
            data = json.loads(response.read_text(encoding="utf-8"))
            data["bindingSha256"] = "different-slot"
            response.write_text(json.dumps(data), encoding="utf-8")
            ready = request.with_name(request.name.replace(".request.", ".ready."))
            marker = json.loads(ready.read_text(encoding="utf-8"))
            marker["responseSha256"] = module._digest(response)
            ready.write_text(json.dumps(marker), encoding="utf-8")
        else:
            request.write_text("{}", encoding="utf-8")
        with pytest.raises(ValueError):
            await pending

    asyncio.run(exercise())


@pytest.mark.parametrize("line", ["", "\r\n", "\n"])
def test_historical_stdin_empty_line_reproduces_original_transport_failure(monkeypatch, line):
    from edu_law_eval.answer_led_experiment import _audit_stdin

    monkeypatch.setattr("builtins.input", lambda: line)
    row = dict.fromkeys(("caseId", "format", "profile", "question", "expected", "forbidden"))
    row["run"] = {"response": {}}
    with pytest.raises(json.JSONDecodeError):
        _audit_stdin(row)


def test_symlink_request_not_allowed(tmp_path):
    # A directory junction/symlink must never redirect a source-review receipt.
    with pytest.raises(ValueError):
        module.submit_source_audit(Path("missing.request.json"), {})


def test_historical_stdin_eof_is_not_a_valid_audit(monkeypatch):
    from edu_law_eval.answer_led_experiment import _audit_stdin

    def eof():
        raise EOFError

    monkeypatch.setattr("builtins.input", eof)
    row = dict.fromkeys(("caseId", "format", "profile", "question", "expected", "forbidden"))
    row["run"] = {"response": {}}
    with pytest.raises(EOFError):
        _audit_stdin(row)
