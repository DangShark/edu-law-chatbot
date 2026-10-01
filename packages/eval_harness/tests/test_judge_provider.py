import json

import httpx
import pytest
from edu_law_eval.judge_provider import (
    judge_config_manifest,
    make_deepseek_judge_settings,
)
from edu_law_rag.providers.chat import (
    ChatMessage,
    DeepSeekOpenAIChatClient,
    ProviderSettingsError,
)


def _environment() -> dict[str, str]:
    return {
        "DEEPSEEK_API_KEY": "test-only-token",
        "DEEPSEEK_API_BASE_URL": "https://api.deepseek.com",
        "DEEPSEEK_MODEL": "deepseek-flash",
    }


def test_judge_provider_pins_deepseek_and_sends_non_thinking_temperature_zero() -> None:
    requests: list[dict[str, object]] = []

    def respond(request: httpx.Request) -> httpx.Response:
        requests.append(json.loads(request.content))
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {"content": '{"ok":true}'},
                        "finish_reason": "stop",
                    }
                ]
            },
        )

    settings = make_deepseek_judge_settings(_environment())
    with (
        httpx.Client(transport=httpx.MockTransport(respond)) as transport,
        DeepSeekOpenAIChatClient(settings, client=transport) as provider,
    ):
        provider.complete_json((ChatMessage(role="user", content="test"),))

    assert requests[0]["model"] == "deepseek-flash"
    assert requests[0]["temperature"] == 0.0
    assert requests[0]["thinking"] == {"type": "disabled"}
    manifest = judge_config_manifest(settings).model_dump(by_alias=True)
    assert manifest["provider"] == "DEEPSEEK_API"
    assert manifest["temperature"] == 0.0
    assert len(manifest["promptSha256"]) == 64
    assert "apiKey" not in manifest and "test-only-token" not in json.dumps(manifest)


def test_judge_provider_fails_before_network_when_credentials_are_missing() -> None:
    with pytest.raises(ProviderSettingsError, match="DEEPSEEK_API_KEY"):
        make_deepseek_judge_settings(
            {"DEEPSEEK_API_BASE_URL": "https://api.deepseek.com"}
        )
