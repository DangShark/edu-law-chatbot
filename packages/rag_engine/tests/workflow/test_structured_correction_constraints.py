"""Correction identifies safe field constraints without changing input or verdicts."""

import asyncio
import json

import pytest
from edu_law_rag.providers.chat import (
    ChatMessage,
    ProviderRequestError,
    ProviderResponseCode,
    ProviderResponseError,
)
from edu_law_rag.providers.telemetry import capture_workflow_telemetry
from edu_law_rag.retrieval.contracts import ContractModel
from edu_law_rag.workflow.structured import complete_structured
from pydantic import Field
from test_source_first_rule_review import SchemaProvider


class BoundedItem(ContractModel):
    label: str = Field(min_length=1, max_length=160)
    count: int = Field(strict=True, ge=0, le=10)


class Review(ContractModel):
    items: tuple[BoundedItem, ...] = Field(min_length=1, max_length=2)
    supported: bool = Field(strict=True)


MESSAGES = (
    ChatMessage(role="system", content="Review input. Return the typed JSON envelope."),
    ChatMessage(role="user", content="Original facts contain INPUT_PRIVATE_SENTINEL."),
)


def payload():
    return {"items": [{"label": "Short description", "count": 1}], "supported": True}


def run(provider, *, schema=None, valid_shape=lambda value: True):
    return asyncio.run(complete_structured(
        provider, MESSAGES, Review, valid_shape=valid_shape,
        shape_instruction="Use exactly one bounded item and a boolean support verdict.",
        schema=schema,
    ))


def diagnostic_segment(provider):
    initial = provider.calls[0][0].content
    correction = provider.calls[1][0].content
    assert correction.startswith(initial)
    return correction[len(initial):]


def test_overlong_label_correction_reports_path_constraint_and_actual_length_without_echo():
    invalid = payload()
    secret_label = "OUTPUT_PRIVATE_SENTINEL" + "x" * (169 - len("OUTPUT_PRIVATE_SENTINEL"))
    assert len(secret_label) == 169
    invalid["items"][0]["label"] = secret_label
    provider = SchemaProvider((json.dumps(invalid), json.dumps(payload())))
    assert run(provider).items[0].label == "Short description"
    correction = diagnostic_segment(provider)
    assert "items.0.label" in correction
    assert "string_too_long" in correction
    assert "160" in correction and "169" in correction
    assert "OUTPUT_PRIVATE_SENTINEL" not in correction
    assert "INPUT_PRIVATE_SENTINEL" not in correction
    assert secret_label not in correction
    assert provider.calls[0][1:] == provider.calls[1][1:]
    assert provider.schemas[0] == provider.schemas[1]
    assert len(provider.calls) == 2


@pytest.mark.parametrize("value,error_type,bound", [
    (11, "less_than_equal", "10"),
    (-1, "greater_than_equal", "0"),
])
def test_numeric_constraint_correction_reports_safe_schema_bound(
    value, error_type, bound,
):
    invalid = payload()
    invalid["items"][0]["count"] = value
    provider = SchemaProvider((json.dumps(invalid), json.dumps(payload())))
    assert run(provider).items[0].count == 1
    correction = diagnostic_segment(provider)
    assert "items.0.count" in correction and error_type in correction
    assert bound in correction


def test_type_error_reports_field_and_type_not_untrusted_value():
    invalid = payload()
    invalid["items"][0]["count"] = "OUTPUT_PRIVATE_TYPE_SENTINEL"
    provider = SchemaProvider((json.dumps(invalid), json.dumps(payload())))
    assert run(provider).supported is True
    correction = diagnostic_segment(provider)
    assert "items.0.count" in correction and "int_type" in correction
    assert "OUTPUT_PRIVATE_TYPE_SENTINEL" not in correction


def test_unknown_extra_key_and_value_are_not_copied_into_correction_or_final_error():
    invalid = payload()
    invalid["OUTPUT_PRIVATE_KEY_SENTINEL"] = "OUTPUT_PRIVATE_VALUE_SENTINEL"
    provider = SchemaProvider((json.dumps(invalid), json.dumps(invalid)))
    with (
        capture_workflow_telemetry() as telemetry,
        pytest.raises(ProviderResponseError) as captured,
    ):
        run(provider)
    correction = diagnostic_segment(provider)
    assert "extra_forbidden" in correction
    for secret in ("OUTPUT_PRIVATE_KEY_SENTINEL", "OUTPUT_PRIVATE_VALUE_SENTINEL"):
        assert secret not in correction and secret not in str(captured.value)
        assert secret not in repr(telemetry.output_attempts)
    assert len(provider.calls) == 2


def test_invalid_json_correction_is_sanitized_and_does_not_copy_raw_response():
    provider = SchemaProvider(("OUTPUT_PRIVATE_BROKEN_JSON_SENTINEL", json.dumps(payload())))
    assert run(provider).supported is True
    correction = diagnostic_segment(provider)
    assert "json_invalid" in correction
    assert "OUTPUT_PRIVATE_BROKEN_JSON_SENTINEL" not in correction


def test_effective_schema_override_is_preserved_and_visible_in_correction():
    effective = Review.model_json_schema(by_alias=True)
    effective["properties"]["items"].update(minItems=1, maxItems=1)
    effective["$defs"]["BoundedItem"]["properties"]["count"]["enum"] = [1]
    invalid = payload()
    invalid["items"][0]["label"] = "x" * 169
    provider = SchemaProvider((json.dumps(invalid), json.dumps(payload())))
    result = run(provider, schema=effective)
    assert result.supported is True
    assert provider.schemas == [effective, effective]
    assert json.dumps(effective, ensure_ascii=False) in diagnostic_segment(provider)
    assert provider.calls[0][1:] == provider.calls[1][1:]


def test_semantic_negative_output_is_not_retried_or_changed_to_positive():
    negative = payload()
    negative["supported"] = False
    provider = SchemaProvider((json.dumps(negative),))
    result = run(provider)
    assert result.supported is False
    assert len(provider.calls) == 1


def test_persistent_overlength_is_not_clipped_and_never_gets_third_attempt():
    invalid = payload()
    invalid["items"][0]["label"] = "x" * 169
    provider = SchemaProvider((json.dumps(invalid), json.dumps(invalid), json.dumps(payload())))
    with pytest.raises(ProviderResponseError):
        run(provider)
    assert len(provider.calls) == 2
    assert provider.schemas[0]["$defs"]["BoundedItem"]["properties"]["label"]["maxLength"] == 160
    assert provider.schemas[0] == provider.schemas[1]
    assert "169" in diagnostic_segment(provider)


def test_transport_failure_stops_without_structure_correction():
    provider = SchemaProvider((ProviderRequestError("Sanitized transport failure"),))
    with pytest.raises(ProviderRequestError, match="Sanitized transport failure"):
        run(provider)
    assert len(provider.calls) == 1


def test_non_correctable_envelope_failure_stops_without_second_attempt():
    provider = SchemaProvider((ProviderResponseError(
        "Sanitized envelope failure", code=ProviderResponseCode.INVALID_ENVELOPE,
    ),))
    with pytest.raises(ProviderResponseError, match="Sanitized envelope failure"):
        run(provider)
    assert len(provider.calls) == 1


def test_shape_validation_failure_keeps_original_inputs_and_attempt_cap():
    provider = SchemaProvider((json.dumps(payload()), json.dumps(payload()), json.dumps(payload())))
    with pytest.raises(ProviderResponseError):
        run(provider, valid_shape=lambda value: False)
    assert len(provider.calls) == 2
    assert provider.calls[0][1:] == provider.calls[1][1:]
    assert provider.schemas[0] == provider.schemas[1]
