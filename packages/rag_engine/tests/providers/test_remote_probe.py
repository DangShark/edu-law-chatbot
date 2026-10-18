import httpx
import pytest
from edu_law_rag.providers.chat import ProviderRequestError
from edu_law_rag.providers.remote import (
    QWEN_MODEL,
    QWEN_REVISION,
    RemoteChatClient,
    RemoteChatSettings,
)


@pytest.mark.parametrize("revision,ready", [(QWEN_REVISION, True), ("wrong", False)])
def test_remote_probe_checks_pinned_revision_not_just_http_ok(revision: str, ready: bool) -> None:
    def handle(request: httpx.Request) -> httpx.Response:
        assert request.method == "GET" and str(request.url) == "https://remote.example/health"
        return httpx.Response(
            200, json={"model": QWEN_MODEL, "revision": revision, "status": "READY"}
        )

    with RemoteChatClient(
        RemoteChatSettings.from_mapping(
            {
                "REMOTE_LLM_BASE_URL": "https://remote.example/v1",
                "REMOTE_LLM_TOKEN": "test-only",
            }
        ),
        httpx.Client(transport=httpx.MockTransport(handle)),
    ) as client:
        assert client.probe() is ready


def test_probe_failure_never_triggers_generation() -> None:
    seen: list[str] = []

    def handle(request: httpx.Request) -> httpx.Response:
        seen.append(request.method)
        return httpx.Response(503)

    with (
        RemoteChatClient(
            RemoteChatSettings.from_mapping(
                {
                    "REMOTE_LLM_BASE_URL": "https://remote.example/v1",
                    "REMOTE_LLM_TOKEN": "test-only",
                }
            ),
            httpx.Client(transport=httpx.MockTransport(handle)),
        ) as client,
        pytest.raises(ProviderRequestError),
    ):
        client.probe()
    assert seen == ["GET"]
