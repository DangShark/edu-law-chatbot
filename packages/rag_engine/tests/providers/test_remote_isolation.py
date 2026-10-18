import json

import httpx
from edu_law_rag.providers.chat import ChatMessage
from edu_law_rag.providers.remote import QWEN_MODEL, RemoteChatClient, RemoteChatSettings


def test_reused_client_sends_only_each_calls_messages_and_a_new_id() -> None:
    seen: list[httpx.Request] = []

    def handle(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(
            200,
            json={
                "model": QWEN_MODEL,
                "choices": [
                    {"message": {"content": '{"firstAnswer":"private"}'}, "finish_reason": "stop"}
                ],
            },
        )

    inputs = [
        [
            ChatMessage(role="system", content="router"),
            ChatMessage(role="user", content="first question"),
        ],
        [
            ChatMessage(role="system", content="generator"),
            ChatMessage(role="user", content="second question and selected evidence"),
        ],
    ]
    settings = RemoteChatSettings.from_mapping(
        {
            "REMOTE_LLM_BASE_URL": "https://remote.example/v1",
            "REMOTE_LLM_TOKEN": "test-only",
        }
    )
    with RemoteChatClient(settings, httpx.Client(transport=httpx.MockTransport(handle))) as client:
        for messages in inputs:
            client.complete_json(messages)

    assert len(seen) == 2
    for request, messages in zip(seen, inputs, strict=True):
        body = json.loads(request.content)
        assert body["messages"] == [message.model_dump() for message in messages]
        assert body["max_tokens"] == settings.max_tokens
        assert "firstAnswer" not in request.content.decode()
    assert seen[0].url == seen[1].url
    assert seen[0].headers["X-Request-ID"] != seen[1].headers["X-Request-ID"]
