import json

import pytest
from edu_law_eval.diagnostic_budget import DiagnosticBudget, DiagnosticStop
from edu_law_rag.providers.chat import ProviderRequestError, ProviderTimeoutError


def test_workflow_and_batch_caps_are_reserved_before_transport(tmp_path):
    budget = DiagnosticBudget(tmp_path / "calls", "SMOKE")
    budget.begin("case", "ADAPTIVE")
    for _ in range(32):
        call = budget.reserve("deep", [])
        budget.finish(call, response="{}")
    with pytest.raises(DiagnosticStop, match="WORKFLOW_CAP"):
        budget.reserve("deep", [])
    assert budget.calls == 32
    assert budget.stop_reason == "WORKFLOW_CAP"
    budget = DiagnosticBudget(tmp_path / "batch", "SMOKE")
    for index in range(10):
        budget.begin(f"other-{index}", "ADAPTIVE")
        for _ in range(32):
            call = budget.reserve("decision", [])
            budget.finish(call, response="{}")
        budget.end()
    budget.begin("extra", "ADAPTIVE")
    with pytest.raises(DiagnosticStop, match="BATCH_CAP"):
        budget.reserve("deep", [])
    rows = [json.loads(line) for line in
            (tmp_path / "batch/attempts.jsonl").read_text().splitlines()]
    assert budget.calls == 320
    assert len([row for row in rows if row["event"] == "START"]) == 320
    assert len([row for row in rows if row["event"] == "FINISH"]) == 320


def test_three_transport_errors_halt_even_across_workflows(tmp_path):
    budget = DiagnosticBudget(tmp_path / "calls", "SMOKE")
    for index in range(3):
        budget.begin(str(index), "ADAPTIVE")
        call = budget.reserve("deep", [])
        budget.finish(call, error=ProviderTimeoutError("private"))
        budget.end()
    assert budget.stop_reason == "TRANSPORT_STREAK"
    with pytest.raises(DiagnosticStop):
        budget.begin("next", "ADAPTIVE")
    assert "private" not in (tmp_path / "calls/attempts.jsonl").read_text()


def test_shared_contract_controls_have_128_total_and_32_per_case(tmp_path):
    budget = DiagnosticBudget(tmp_path / "controls", "SHARED_CONTRACT")
    assert budget.cap == 128
    for case in range(4):
        budget.begin(str(case), "ADAPTIVE")
        for _ in range(32):
            call = budget.reserve("decision", [])
            budget.finish(call, response="{}")
        budget.end()
    budget.begin("extra", "ADAPTIVE")
    with pytest.raises(DiagnosticStop, match="BATCH_CAP"):
        budget.reserve("decision", [])
    assert budget.calls == 128


def test_presentation_budget_caps_each_stage_before_network(tmp_path):
    budget = DiagnosticBudget(tmp_path / "presentation", "PRESENTATION")
    assert budget.cap == 80
    budget.begin("clarification", "SOURCES_FIRST", max_calls=2)
    for _ in range(2):
        budget.finish(budget.reserve("decision", []), response="{}")
    with pytest.raises(DiagnosticStop, match="WORKFLOW_CAP"):
        budget.reserve("decision", [])
    assert budget.calls == 2
    another = DiagnosticBudget(tmp_path / "another", "PRESENTATION")
    with pytest.raises(ValueError):
        another.begin("generation", "LEGACY", max_calls=7)
    old = DiagnosticBudget(tmp_path / "old", "SMOKE")
    with pytest.raises(ValueError):
        old.begin("case", "ADAPTIVE", max_calls=100)


def test_success_resets_streak_and_auth_stops_immediately(tmp_path):
    budget = DiagnosticBudget(tmp_path / "calls", "SMOKE")
    budget.begin("one", "ADAPTIVE")
    call = budget.reserve("deep", [])
    budget.finish(call, error=ProviderTimeoutError("hidden"))
    call = budget.reserve("deep", [])
    budget.finish(call, response="{}")
    assert budget.transport_streak == 0
    call = budget.reserve("deep", [])
    budget.finish(call, error=ProviderRequestError("hidden", status_code=401))
    assert budget.stop_reason == "AUTH_FAILURE"


def test_deadline_existing_output_and_no_active_request_are_rejected(tmp_path):
    clock = [0.0]
    budget = DiagnosticBudget(tmp_path / "calls", "SMOKE", clock=lambda: clock[0])
    with pytest.raises(DiagnosticStop, match="NO_ACTIVE"):
        budget.reserve("deep", [])
    budget.begin("case", "ADAPTIVE")
    clock[0] = 28800
    with pytest.raises(DiagnosticStop, match="DEADLINE"):
        budget.reserve("deep", [])
    assert budget.calls == 0
    with pytest.raises(FileExistsError):
        DiagnosticBudget(tmp_path / "calls", "SMOKE")


def test_invalid_envelope_is_fatal_not_a_legal_abstention(tmp_path):
    from edu_law_rag.providers.chat import ProviderResponseError

    budget = DiagnosticBudget(tmp_path / "calls", "SMOKE")
    budget.begin("one", "ADAPTIVE")
    call = budget.reserve("decision", [])
    budget.finish(call, error=ProviderResponseError("private unexpected model"))
    assert budget.stop_reason == "RESPONSE_CONTRACT_DRIFT"


def test_real_client_adapter_journals_wire_output_even_if_json_is_rejected(tmp_path):
    import httpx
    from edu_law_eval.diagnostic_budget import _DiagnosticClient
    from edu_law_rag.providers.chat import ChatMessage, ProviderResponseError
    from edu_law_rag.providers.empiriolabs import EmpirioLabsChatClient, EmpirioLabsChatSettings

    sent = []

    def transport(request):
        sent.append(json.loads(request.content))
        return httpx.Response(200, json={
            "model": "qwen3-5-4b", "choices": [{
                "message": {"content": "not JSON"}, "finish_reason": "stop",
            }], "usage": {"total_tokens": 42},
        })

    budget = DiagnosticBudget(tmp_path / "calls", "SMOKE")
    budget.begin("one", "ADAPTIVE")
    settings = EmpirioLabsChatSettings.from_mapping({"EMPIRIOLABS_API_KEY": "private-key"})
    with httpx.Client(transport=httpx.MockTransport(transport)) as http:
        original = EmpirioLabsChatClient(settings, http)
        client = _DiagnosticClient(original, budget, "deep")
        with pytest.raises(ProviderResponseError):
            client.complete_json([ChatMessage(role="user", content="Return JSON")])
        assert http.event_hooks["response"] == []
    rows = [json.loads(line) for line in budget.journal.read_text().splitlines()]
    assert len(sent) == budget.calls == 1
    assert rows[-1]["wireResponse"]["assistantContent"] == "not JSON"
    assert rows[-1]["wireResponse"]["usage"]["total_tokens"] == 42
    assert "private-key" not in budget.journal.read_text()
    assert sent[0]["temperature"] == 0 and sent[0]["enable_thinking"] is False


def test_a_rate_limited_call_waits_and_is_sent_again_without_a_transport_streak(
        tmp_path, monkeypatch):
    import httpx
    from edu_law_eval import diagnostic_budget as db
    from edu_law_rag.providers.chat import ChatMessage, ProviderRateLimitError
    from edu_law_rag.providers.empiriolabs import EmpirioLabsChatClient, EmpirioLabsChatSettings

    waits: list[float] = []
    monkeypatch.setattr(db, "_sleep", waits.append)
    replies = iter([429, 429, 429, 200])

    def transport(request):
        status = next(replies)
        if status == 429:
            return httpx.Response(429, json={})
        return httpx.Response(200, json={"model": "qwen3-5-4b", "choices": [{
            "message": {"content": "{}"}, "finish_reason": "stop"}], "usage": {}})

    budget = DiagnosticBudget(tmp_path / "calls", "SMOKE")
    budget.begin("one", "ADAPTIVE")
    settings = EmpirioLabsChatSettings.from_mapping({"EMPIRIOLABS_API_KEY": "private-key"})
    with httpx.Client(transport=httpx.MockTransport(transport)) as http:
        client = db._DiagnosticClient(EmpirioLabsChatClient(settings, http), budget, "deep")
        assert client.complete_json([ChatMessage(role="user", content="Return JSON")]) == "{}"
        assert waits == list(db.RATE_LIMIT_WAITS) and budget.calls == 4
        assert budget.stop_reason is None
        replies = iter([429] * 4)
        with pytest.raises(ProviderRateLimitError):
            client.complete_json([ChatMessage(role="user", content="Return JSON")])
    assert budget.stop_reason is None and budget.calls == 8
