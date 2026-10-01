from __future__ import annotations

import json

import pytest
from edu_law_rag.graph.entities.gradient_journal import CallJournal, write_immutable
from edu_law_rag.providers.chat import ChatMessage, ProviderRequestError


class Provider:
    model = "DeepSeek-V4-Flash"

    def __init__(self, responses):
        self.responses = iter(responses)
        self.calls = 0

    def complete_json(self, messages):
        self.calls += 1
        result = next(self.responses)
        if isinstance(result, Exception):
            raise result
        return result


MESSAGES = (ChatMessage(role="user", content="Source fixture"),)


def test_response_resume_avoids_second_api_call(tmp_path):
    provider = Provider(['{"valid": true}'])
    journal = CallJournal(tmp_path, provider)
    assert journal.complete(MESSAGES, json.loads) == {"valid": True}
    assert journal.complete(MESSAGES, json.loads) == {"valid": True}
    assert provider.calls == 1


def test_invalid_response_is_retained_and_retried_not_repaired(tmp_path):
    provider = Provider(["bad json", '{"valid": true}'])
    journal = CallJournal(tmp_path, provider)
    assert journal.complete(MESSAGES, json.loads) == {"valid": True}
    assert provider.calls == 2
    assert len(list(tmp_path.glob("*.response.json"))) == 2


def test_response_hash_corruption_blocks_reuse(tmp_path):
    provider = Provider(["{}"])
    journal = CallJournal(tmp_path, provider)
    journal.complete(MESSAGES, json.loads)
    path = next(tmp_path.glob("*.response.json"))
    payload = json.loads(path.read_text())
    payload["response"] = '{"tampered":true}'
    path.write_text(json.dumps(payload))
    with pytest.raises(ValueError, match="hash"):
        journal.complete(MESSAGES, json.loads)
    assert provider.calls == 1


def test_provider_failure_does_not_become_empty_success(tmp_path):
    provider = Provider([ProviderRequestError("private transport detail")])
    journal = CallJournal(tmp_path, provider, attempts=1)
    with pytest.raises(RuntimeError, match="exhausted"):
        journal.complete(MESSAGES, json.loads)
    text = "".join(p.read_text() for p in tmp_path.iterdir())
    assert "private transport detail" not in text
    assert "ProviderRequestError" in text


def test_request_limit_blocks_before_network(tmp_path):
    provider = Provider(["{}"])
    journal = CallJournal(tmp_path, provider, max_calls=0)
    with pytest.raises(RuntimeError, match="call limit"):
        journal.complete(MESSAGES, json.loads)
    assert provider.calls == 0


def test_interrupted_atomic_commit_does_not_leave_a_truncated_final_json(tmp_path, monkeypatch):
    import os

    def interrupted(*args, **kwargs):
        raise OSError("simulated commit interruption")

    monkeypatch.setattr(os, "link", interrupted)
    target = tmp_path / "result.json"
    with pytest.raises(OSError, match="interruption"):
        write_immutable(target, b'{"complete":true}')
    assert not target.exists()
