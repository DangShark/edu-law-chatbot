import asyncio
import threading
from collections.abc import Sequence

import pytest
from edu_law_rag.providers.chat import (
    ChatMessage,
    DeepSeekChatSettings,
    DeepSeekOpenAIChatClient,
    ProviderResponseCode,
    ProviderResponseError,
    ProviderTimeoutError,
)
from edu_law_rag.providers.workflow import (
    AsyncChatAdapter,
    FakeJsonChatProvider,
    smoke_workflow_provider,
)


def _values() -> dict[str, str]:
    return {
        "DEEPSEEK_API_KEY": "test-secret",
        "DEEPSEEK_API_BASE_URL": "https://api.deepseek.com",
        "DEEPSEEK_MODEL": "deepseek-flash",
    }


def test_workflow_settings_validate_before_client_can_be_created() -> None:
    settings = DeepSeekChatSettings.from_mapping(_values())
    client = DeepSeekOpenAIChatClient(settings)
    assert client.model == "deepseek-flash"
    client.close()


def test_async_adapter_offloads_sync_provider_without_changing_errors() -> None:
    caller_thread = threading.get_ident()

    class SyncProvider:
        model = "fake-model"

        def complete_json(self, messages: Sequence[ChatMessage]) -> str:
            assert messages[0].content == "Question"
            assert threading.get_ident() != caller_thread
            return '{"ok":true}'

    async def run() -> str:
        return await AsyncChatAdapter(SyncProvider()).complete_json(
            (ChatMessage(role="user", content="Question"),)
        )

    assert asyncio.run(run()) == '{"ok":true}'


def test_fake_provider_is_deterministic_and_fails_closed_when_exhausted() -> None:
    fake = FakeJsonChatProvider(model="fake-model", responses=('{"a":1}',))
    messages = (ChatMessage(role="user", content="Question"),)

    async def run() -> None:
        assert await fake.complete_json(messages) == '{"a":1}'
        with pytest.raises(ProviderResponseError):
            await fake.complete_json(messages)

    asyncio.run(run())
    assert fake.calls == (messages, messages)


def test_fake_provider_can_script_a_typed_provider_failure() -> None:
    fake = FakeJsonChatProvider(
        model="fake-model", responses=(ProviderTimeoutError("request timed out"),)
    )

    async def run() -> None:
        with pytest.raises(ProviderTimeoutError, match="timed out"):
            await fake.complete_json((ChatMessage(role="user", content="Question"),))

    asyncio.run(run())


def test_async_adapter_rejects_invalid_json_without_exposing_model_text() -> None:
    class InvalidProvider:
        model = "fake-model"

        def complete_json(self, _: Sequence[ChatMessage]) -> str:
            return "not json; secret-looking provider text"

    async def run() -> None:
        with pytest.raises(ProviderResponseError) as raised:
            await AsyncChatAdapter(InvalidProvider()).complete_json(
                (ChatMessage(role="user", content="Question"),)
            )
        assert raised.value.code is ProviderResponseCode.INVALID_JSON
        assert "secret-looking" not in str(raised.value)

    asyncio.run(run())


def test_workflow_smoke_accepts_only_expected_bounded_json() -> None:
    good = FakeJsonChatProvider(model="fake-model", responses=('{"ok":true}',))
    bad = FakeJsonChatProvider(model="fake-model", responses=('{"ok":false}',))

    assert asyncio.run(smoke_workflow_provider(good)) is True
    assert asyncio.run(smoke_workflow_provider(bad)) is False
    assert len(good.calls) == 1
