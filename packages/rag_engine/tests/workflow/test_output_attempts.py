import asyncio

import httpx
import pytest
from edu_law_rag.providers.chat import ChatMessage, ProviderResponseError
from edu_law_rag.providers.empiriolabs import EmpirioLabsChatClient, EmpirioLabsChatSettings
from edu_law_rag.providers.telemetry import capture_workflow_telemetry, measure_stage
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.retrieval.contracts import ContractModel
from edu_law_rag.workflow.structured import complete_structured


class Payload(ContractModel):
    ok: bool


def complete(responses):
    with capture_workflow_telemetry() as telemetry, measure_stage("verification"):
        result = asyncio.run(
            complete_structured(
                FakeJsonChatProvider(model="fake", responses=responses),
                (ChatMessage(role="system", content="JSON only"),),
                Payload,
                valid_shape=lambda item: item.ok,
                shape_instruction="ok must be true",
            )
        )
    return result, telemetry


def test_schema_retry_retains_field_paths_and_every_attempt_without_input():
    result, telemetry = complete(['{"ok":[],"credential-leak":"secret"}', '{"ok":true}'])
    first, second = telemetry.output_attempts
    assert result.ok and first.error_code == "INVALID_SCHEMA" and second.error_code is None
    assert set(first.field_paths) == {"ok", "*"}
    assert first.stage == second.stage == "verification"
    assert (first.attempt, second.attempt) == (1, 2)
    assert len(first.schema_sha256) == len(first.response_sha256) == 64
    assert first.schema_sha256 == second.schema_sha256
    assert first.input_sha256 != second.input_sha256  # Correction, not a different legal input.
    assert "credential-leak" not in repr(telemetry) and "secret" not in repr(telemetry)


def test_shape_failure_is_not_mislabeled_as_semantic_verdict():
    _, telemetry = complete(['{"ok":false}', '{"ok":true}'])
    assert telemetry.output_attempts[0].error_code == "INVALID_SCHEMA"
    assert telemetry.output_attempts[0].field_paths == ("$",)
    assert telemetry.output_attempts[1].error_code is None


def test_exhausted_schema_errors_retain_both_failed_attempts():
    with (
        capture_workflow_telemetry() as telemetry,
        measure_stage("repair_verification"),
        pytest.raises(ProviderResponseError),
    ):
        asyncio.run(
            complete_structured(
                FakeJsonChatProvider(model="fake", responses=["{}", "{}"]),
                (ChatMessage(role="system", content="JSON only"),),
                Payload,
                valid_shape=lambda _: True,
                shape_instruction="ok boolean",
            )
        )
    assert [item.error_code for item in telemetry.output_attempts] == [
        "INVALID_SCHEMA",
        "INVALID_SCHEMA",
    ]
    assert all(item.field_paths == ("ok",) for item in telemetry.output_attempts)


@pytest.mark.parametrize(
    ("finish", "expected"),
    [
        ("stop", "stop"),
        ("length", "length"),
        ("credential-secret", "UNKNOWN"),
    ],
)
def test_finish_reason_telemetry_is_allowlisted(finish, expected):
    payload = {
        "model": "qwen3-5-4b",
        "choices": [{"message": {"content": '{"ok":true}'}, "finish_reason": finish}],
    }
    with EmpirioLabsChatClient(
        EmpirioLabsChatSettings.from_mapping({"EMPIRIOLABS_API_KEY": "fake"}),
        httpx.Client(transport=httpx.MockTransport(lambda _: httpx.Response(200, json=payload))),
    ) as client, capture_workflow_telemetry() as telemetry:
        if finish == "stop":
            client.complete_json([ChatMessage(role="user", content="JSON")])
        else:
            with pytest.raises(ProviderResponseError):
                client.complete_json([ChatMessage(role="user", content="JSON")])
    assert telemetry.provider_calls[0].finish_reason == expected
    assert "credential-secret" not in repr(telemetry)
