"""Modal result lookups must not resend generation or forward credentials elsewhere."""

import json

import httpx
import pytest
from edu_law_rag.providers.chat import ChatMessage, ProviderRequestError, ProviderTimeoutError
from edu_law_rag.providers.remote import QWEN_MODEL, RemoteChatClient, RemoteChatSettings

BASE = "https://test--qwen.modal.run/v1"
ENDPOINT = BASE + "/chat/completions"
MESSAGES = [ChatMessage(role="user", content="test")]


def make_client(handle, base=BASE):
    return RemoteChatClient(
        RemoteChatSettings.from_mapping(
            {"REMOTE_LLM_BASE_URL": base, "REMOTE_LLM_TOKEN": "test-only"}
        ),
        httpx.Client(transport=httpx.MockTransport(handle), follow_redirects=True),
    )


def test_modal_303_fetches_same_result_without_resubmitting_prompt():
    requests = []

    def handle(request):
        requests.append(request)
        if len(requests) == 1:
            return httpx.Response(303, headers={"Location": ENDPOINT + "?result=public-fixture"})
        return httpx.Response(
            200,
            json={
                "model": QWEN_MODEL,
                "choices": [{"message": {"content": '{"ok":true}'}, "finish_reason": "stop"}],
            },
        )

    with make_client(handle) as client:
        assert json.loads(client.complete_json(MESSAGES)) == {"ok": True}
    assert [request.method for request in requests] == ["POST", "GET"]
    assert requests[1].content == b""
    assert requests[0].headers["X-Request-ID"] == requests[1].headers["X-Request-ID"]
    assert requests[1].headers["Authorization"] == "Bearer test-only"


@pytest.mark.parametrize(
    "location",
    [
        "https://evil.example/v1/chat/completions?result=secret",
        "http://test--qwen.modal.run/v1/chat/completions?result=secret",
        "https://user:secret@test--qwen.modal.run/v1/chat/completions?result=secret",
        "https://test--qwen.modal.run:444/v1/chat/completions?result=secret",
        BASE + "/other?result=secret",
        ENDPOINT,
        ENDPOINT + "?result=secret#fragment",
    ],
)
def test_unsafe_continuation_is_rejected_before_network(location):
    requests = []

    def handle(request):
        requests.append(request)
        return httpx.Response(303, headers={"Location": location})

    with make_client(handle) as client, pytest.raises(ProviderRequestError) as error:
        client.complete_json(MESSAGES)
    assert len(requests) == 1
    assert "secret" not in str(error.value)


def test_non_modal_host_cannot_enable_result_redirects():
    requests = []

    def handle(request):
        requests.append(request)
        return httpx.Response(303, headers={"Location": str(request.url) + "?result=fixture"})

    with (
        make_client(handle, "https://remote.example/v1") as client,
        pytest.raises(ProviderRequestError),
    ):
        client.complete_json(MESSAGES)
    assert len(requests) == 1


def test_continuation_uses_remaining_call_budget(monkeypatch):
    import edu_law_rag.providers.remote as remote

    clock = [10.0]
    monkeypatch.setattr(remote, "perf_counter", lambda: clock[0])
    requests = []

    def handle(request):
        requests.append(request)
        clock[0] = 210.0 if len(requests) == 1 else 251.0
        return httpx.Response(303, headers={"Location": ENDPOINT + "?result=fixture"})

    with make_client(handle) as client, pytest.raises(ProviderTimeoutError):
        client.complete_json(MESSAGES)
    assert len(requests) == 2
    assert requests[1].extensions["timeout"]["read"] == 40.0


def test_continuation_loop_is_bounded():
    requests = []

    def handle(request):
        requests.append(request)
        return httpx.Response(303, headers={"Location": ENDPOINT + "?result=fixture"})

    with make_client(handle) as client, pytest.raises(ProviderRequestError):
        client.complete_json(MESSAGES)
    assert len(requests) == 5  # One POST and at most four GET result lookups.
