"""Allowlisted output-validation diagnostics: hashes/paths, never values or errors."""

import json
import logging
import math
from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from hashlib import sha256
from typing import Any, Literal

from pydantic import ValidationError

from edu_law_rag.providers.chat import (
    ChatMessage,
    ProviderContextLimitError,
    ProviderRateLimitError,
    ProviderRequestError,
    ProviderResponseCode,
    ProviderResponseError,
    ProviderTimeoutError,
)
from edu_law_rag.providers.telemetry import current_workflow_telemetry, record_output_attempt

ProviderFailureCode = Literal[
    "PROVIDER_REQUEST_ERROR",
    "PROVIDER_OUTPUT_ERROR",
    "PROVIDER_CONTEXT_LIMIT",
    "PROVIDER_TIMEOUT",
    "PROVIDER_RATE_LIMIT",
]

_LOGGER = logging.getLogger(__name__)
ConstraintPath = Literal[
    "requirements", "release.evidenceRefs", "release", "release.inputQuote", "missingSlots", "$",
]


class OutputConstraintError(ValueError):
    """Internal rejection with allowlisted metadata, never model-controlled values."""

    def __init__(self, reason: str, *, field_path: ConstraintPath = "$") -> None:
        if reason not in {
            "SOURCE_EVIDENCE", "SOURCE_NODE", "SOURCE_QUOTE", "SOURCE_RESOLVER_REQUIRED",
            "SOURCE_CANONICAL_NODE", "SOURCE_DOCUMENT", "SOURCE_PAGE", "SOURCE_CANONICAL_QUOTE",
            "DOMAIN_MISSING_RELEASE", "DOMAIN_CALLER_FACT", "DOMAIN_KNOWN_SLOT", "DOMAIN_SHAPE",
            "DOMAIN_PROGRAM_ANCHOR",
        } or field_path not in {
            "requirements", "release.evidenceRefs", "release", "release.inputQuote", "missingSlots",
            "$",
        }:
            raise ValueError("Unsupported output constraint diagnostic")
        self.reason = reason
        self.field_path = field_path
        self.category = "SOURCE_BINDING" if reason.startswith("SOURCE_") else "DOMAIN"
        super().__init__(reason)


class OutputShapeError(ProviderResponseError):
    """Safe structural rejection; paths are static, never model-controlled IDs."""

    def __init__(
        self, *, field_path: Literal[
            "sections.questionId", "sections.status",
            "documentCoverage.claimIndices", "documentCoverage"
        ],
    ) -> None:
        if field_path not in (
            "sections.questionId", "sections.status",
            "documentCoverage.claimIndices", "documentCoverage"
        ):
            raise ValueError("Unsupported structural diagnostic path")
        self.field_path = field_path
        super().__init__(
            (
                "SECTION_ALIGNMENT: Grounded provider returned mismatched question sections"
                if field_path == "sections.questionId"
                else "CONDITIONAL_CONTRACT: Grounded provider returned an unconditional section"
                if field_path == "sections.status"
                else "DOCUMENT_COVERAGE: Grounded provider returned mismatched document claim links"
            ),
            code=ProviderResponseCode.INVALID_JSON,
        )


def provider_failure_code(exc: ProviderRequestError | ProviderResponseError) -> ProviderFailureCode:
    if isinstance(exc, ProviderContextLimitError):
        return "PROVIDER_CONTEXT_LIMIT"
    if isinstance(exc, ProviderTimeoutError):
        return "PROVIDER_TIMEOUT"
    if isinstance(exc, ProviderRateLimitError):
        return "PROVIDER_RATE_LIMIT"
    if isinstance(exc, ProviderResponseError):
        return "PROVIDER_OUTPUT_ERROR"
    return "PROVIDER_REQUEST_ERROR"


def _schema_field_names(schema: dict[str, Any]) -> set[str]:
    names: set[str] = set()

    def collect(value: object) -> None:
        if isinstance(value, dict):
            properties = value.get("properties")
            if isinstance(properties, dict):
                names.update(properties)
            for child in value.values():
                collect(child)
        elif isinstance(value, list):
            for child in value:
                collect(child)

    collect(schema)
    return names


def _safe_field_path(item: Mapping[str, Any], names: set[str]) -> str:
    # Extra keys and dictionary keys are model-controlled: never copy them.
    parts = [
        str(part) if type(part) is int else part if part in names else "*"
        for part in item["loc"][:12]
    ]
    if item["type"] == "extra_forbidden" and parts:
        parts[-1] = "*"
    return ".".join(parts) or "$"


def _field_paths(error: ValidationError, schema: dict[str, Any]) -> tuple[str, ...]:
    names = _schema_field_names(schema)
    paths = []
    for item in error.errors(include_input=False, include_context=False, include_url=False)[:20]:
        paths.append(_safe_field_path(item, names))
    return tuple(dict.fromkeys(paths))


def validation_constraints(
    error: ValidationError, schema: dict[str, Any],
) -> tuple[dict[str, object], ...]:
    """Bounded correction hints; never copy messages, unknown keys or text values.

    Pydantic input/context are inspected only to extract allowlisted numeric
    constraints and length, not sent back as raw model-controlled diagnostics.
    """
    names = _schema_field_names(schema)
    allowed_types = {
        "string_too_long", "string_too_short", "too_long", "too_short", "missing",
        "extra_forbidden", "json_invalid", "int_type", "bool_type", "string_type",
        "literal_error", "enum", "less_than", "less_than_equal", "greater_than",
        "greater_than_equal", "tuple_type", "list_type", "model_type",
    }
    hints: list[dict[str, object]] = []
    for item in error.errors(include_url=False)[:20]:
        hint: dict[str, object] = {
            "fieldPath": _safe_field_path(item, names),
            "errorType": item["type"] if item["type"] in allowed_types else "INVALID_SCHEMA",
        }
        for key in ("min_length", "max_length", "gt", "ge", "lt", "le"):
            value = item.get("ctx", {}).get(key)
            if isinstance(value, (int, float)) and not isinstance(value, bool) and (
                isinstance(value, int) or math.isfinite(value)
            ):
                hint[key] = value
        actual = item.get("input")
        if item["type"] in (
            "string_too_long", "string_too_short", "too_long", "too_short",
        ) and isinstance(actual, (str, tuple, list)):
            hint["actual_length"] = len(actual)
        hints.append(hint)
    return tuple(hints)


@dataclass
class OutputObservation:
    content: str | None = None


@contextmanager
def observe_output(
    messages: Sequence[ChatMessage],
    schema: dict[str, Any],
) -> Iterator[OutputObservation]:
    telemetry = current_workflow_telemetry()
    if telemetry is None:
        yield OutputObservation()
        return
    offset = len(telemetry.provider_calls)
    observation = OutputObservation()
    code: str | None = None
    paths: tuple[str, ...] = ()
    status: int | None = None
    completed = False
    category: str | None = None
    reason: str | None = None
    try:
        yield observation
        completed = True
    except (
        ProviderRequestError, ProviderResponseError, ValidationError, OutputConstraintError,
    ) as exc:
        validation = exc if isinstance(exc, ValidationError) else exc.__cause__
        constraint = exc if isinstance(exc, OutputConstraintError) else exc.__cause__
        if isinstance(constraint, OutputConstraintError):
            paths = (constraint.field_path,)
            code = "INVALID_SCHEMA"
            category, reason = constraint.category, constraint.reason
        elif isinstance(validation, ValidationError):
            paths = _field_paths(validation, schema)
            code = (
                "INVALID_JSON"
                if any(
                    item["type"] == "json_invalid"
                    for item in validation.errors(include_input=False, include_context=False)
                )
                else "INVALID_SCHEMA"
            )
            domain = any(
                item["type"] == "value_error"
                for item in validation.errors(include_input=False, include_context=False)
            )
            category = "JSON_SYNTAX" if code == "INVALID_JSON" else "DOMAIN" if domain else "SCHEMA"
            reason = "MODEL_CONSTRAINT" if domain else category
        elif isinstance(exc, OutputShapeError):
            paths = (exc.field_path,)
            code = "INVALID_SCHEMA"
            category, reason = "DOMAIN", "DOMAIN_SHAPE"
        elif isinstance(exc, ProviderResponseError):
            code = exc.code.value
        else:
            assert isinstance(exc, ProviderRequestError)
            code = provider_failure_code(exc)
            status = exc.status_code
        raise
    finally:

        def digest(value: object) -> str:
            return sha256(
                json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode(
                    "utf-8"
                )
            ).hexdigest()

        schema_hash = digest(schema)
        input_hash = digest([message.model_dump() for message in messages])
        response_hash = (
            sha256(observation.content.encode("utf-8")).hexdigest()
            if observation.content is not None
            else None
        )
        record_output_attempt(
            schema_sha256=schema_hash,
            input_sha256=input_hash,
            response_sha256=response_hash,
            error_code=code if code is not None or completed else "UNCLASSIFIED_FAILURE",
            field_paths=paths,
            status_code=status,
            provider_call_offset=offset,
        )
        if category is not None:
            metric = telemetry.output_attempts[-1]
            _LOGGER.warning(
                "structured_output_rejected category=%s reason=%s stage=%s attempt=%s "
                "input_sha256=%s response_sha256=%s field_paths=%s",
                category, reason, metric.stage, metric.attempt, input_hash, response_hash, paths,
                extra={
                    "validation_category": category, "validation_reason": reason,
                    "field_paths": paths, "schema_sha256": schema_hash,
                    "input_sha256": input_hash, "response_sha256": response_hash,
                    "stage": metric.stage, "attempt": metric.attempt,
                },
            )
