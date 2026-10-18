"""Safe internal categories without changing the public error-code union."""

import asyncio
import logging

import pytest
from edu_law_rag.providers.chat import ChatMessage, ProviderResponseError
from edu_law_rag.providers.diagnostics import OutputConstraintError
from edu_law_rag.providers.telemetry import capture_workflow_telemetry
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.retrieval.contracts import ContractModel
from edu_law_rag.workflow.structured import complete_structured
from pydantic import Field
from test_clarification_source_witness import payload, resolve


class Flag(ContractModel):
    ok: bool = Field(strict=True)


@pytest.mark.parametrize("kind,category,trace_code", [
    ("syntax", "JSON_SYNTAX", "INVALID_JSON"),
    ("schema", "SCHEMA", "INVALID_SCHEMA"),
    ("domain", "DOMAIN", "INVALID_SCHEMA"),
])
def test_category_log_keeps_hashes_and_paths_but_not_raw_output(
    caplog, kind, category, trace_code,
):
    response = {"syntax": "PRIVATE_BAD_JSON", "schema": '{"ok":"PRIVATE_BAD_VALUE"}',
                "domain": '{"ok":true}'}[kind]
    provider = FakeJsonChatProvider(model="fake", responses=[response] * 2)
    messages = (ChatMessage(role="system", content="Typed response."),
                ChatMessage(role="user", content="PRIVATE_CALLER_FACT"))
    with capture_workflow_telemetry() as telemetry, pytest.raises(ProviderResponseError):
        asyncio.run(complete_structured(
            provider, messages, Flag, valid_shape=lambda value: kind != "domain",
            shape_instruction="Keep the typed contract.",
        ))
    records = [r for r in caplog.records if r.msg.startswith("structured_output_rejected")]
    assert len(records) == len(provider.calls) == 2
    assert all(r.validation_category == category for r in records)
    assert all(len(r.input_sha256) == 64 and len(r.response_sha256) == 64 for r in records)
    assert [a.error_code for a in telemetry.output_attempts] == [trace_code] * 2
    assert "PRIVATE_" not in repr([r.__dict__ for r in records])
    assert "PRIVATE_CALLER_FACT" not in provider.calls[1][0].content


@pytest.mark.parametrize("required", [False, True])
def test_source_binding_has_distinct_sanitized_reason_without_public_error_change(caplog, required):
    with capture_workflow_telemetry() as telemetry, pytest.raises(ProviderResponseError) as caught:
        resolve(payload(required, quote="PRIVATE_QUOTE_NOT_IN_SOURCE"))
    assert caught.value.code.value == "INVALID_JSON"  # Compatibility, not syntax attribution.
    assert all(a.error_code == "INVALID_SCHEMA" for a in telemetry.output_attempts)
    records = [r for r in caplog.records if r.msg.startswith("structured_output_rejected")]
    assert len(records) == 2
    assert all(r.validation_category == "SOURCE_BINDING" for r in records)
    assert all(r.validation_reason == "SOURCE_QUOTE" for r in records)
    assert "PRIVATE_QUOTE" not in repr([r.__dict__ for r in records])


def test_model_level_domain_constraint_is_not_misreported_as_json_syntax(caplog):
    value = payload(True)
    value["answerableConditionally"] = True
    with capture_workflow_telemetry(), pytest.raises(ProviderResponseError):
        resolve(value)
    records = [r for r in caplog.records if r.msg.startswith("structured_output_rejected")]
    assert records and all(r.validation_category == "DOMAIN" for r in records)
    assert all(r.validation_reason == "MODEL_CONSTRAINT" for r in records)


def test_semantic_false_is_valid_output_not_retried_or_logged(caplog):
    caplog.set_level(logging.WARNING)
    provider = FakeJsonChatProvider(model="fake", responses=['{"ok":false}'])
    with capture_workflow_telemetry():
        result = asyncio.run(complete_structured(
            provider, (ChatMessage(role="system", content="Typed response."),), Flag,
            valid_shape=lambda value: True, shape_instruction="Keep the typed contract.",
        ))
    assert result.ok is False and len(provider.calls) == 1
    assert not [r for r in caplog.records if r.msg.startswith("structured_output_rejected")]


def test_internal_constraint_diagnostics_reject_untrusted_metadata():
    with pytest.raises(ValueError, match="Unsupported output constraint diagnostic"):
        OutputConstraintError("PRIVATE_UNTRUSTED_REASON")


def test_source_repair_only_adds_safe_reason_and_keeps_original_input_schema():
    import json

    from edu_law_rag.workflow.clarification_grounding import SourceBoundClarificationDecision
    from test_clarification_source_witness import Sources, evidence

    value = payload(True, quote="PRIVATE_MISSING_QUOTE")
    provider = FakeJsonChatProvider(model="fake", responses=[json.dumps(value)] * 2)
    messages = (ChatMessage(role="system", content="Keep the contract."),
                ChatMessage(role="user", content="PRIVATE_CALLER_FACT"))

    def validate(decision):
        decision.validate_evidence((evidence(),), sources=Sources())
        return True

    with pytest.raises(ProviderResponseError):
        asyncio.run(complete_structured(
            provider, messages, SourceBoundClarificationDecision,
            valid_shape=validate, shape_instruction="Preserve the same evidence and schema.",
        ))
    assert len(provider.calls) == 2
    assert provider.calls[1][1:] == provider.calls[0][1:]
    correction = provider.calls[1][0].content[len(messages[0].content):]
    assert "SOURCE_QUOTE" in correction and "requirements" in correction
    assert "PRIVATE_" not in correction
