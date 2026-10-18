"""The reference wire cannot author source text or bypass the domain model."""

import pytest
from edu_law_rag.workflow.clarification_grounding import SourceBoundClarificationDecision
from edu_law_rag.workflow.source_reference_models import (
    CompiledSourceBoundClarificationDecision,
    ReferenceClarificationDecision,
)
from pydantic import ValidationError


def decision(quote: str) -> dict:
    return {
        "required": False, "missingSlots": [], "question": None,
        "normalizedContext": {}, "answerableConditionally": False, "requirements": [],
        "release": {"kind": "IRRELEVANT_PENDING", "reason": "Rule lookup only.",
                    "inputQuote": None, "evidenceRefs": [
                        {"evidenceId": "E1", "nodeId": "n", "quote": quote},
                    ]},
    }


def test_compiled_full_span_is_a_domain_subclass_but_legacy_copy_cap_stays() -> None:
    payload = decision("x" * 2400)
    with pytest.raises(ValidationError):
        SourceBoundClarificationDecision.model_validate(payload)
    compiled = CompiledSourceBoundClarificationDecision.model_validate(payload)
    assert isinstance(compiled, SourceBoundClarificationDecision)
    assert compiled.release.evidence_refs[0].quote == "x" * 2400
    assert CompiledSourceBoundClarificationDecision.model_validate_json(
        compiled.model_dump_json(by_alias=True)
    ) == compiled


@pytest.mark.parametrize("quote", ["x" * 36001, "\u1ed9" * 12001],
                         ids=["ascii-overflow", "utf8-overflow"])
def test_compiled_quote_limit_is_utf8_bytes(quote: str) -> None:
    with pytest.raises(ValidationError):
        CompiledSourceBoundClarificationDecision.model_validate(decision(quote))


@pytest.mark.parametrize("change", [
    {"answerableConditionally": True},
    {"required": True, "missingSlots": ["PROGRAM"], "question": "Program?"},
])
def test_compiled_release_preserves_inherited_cross_field_constraints(change: dict) -> None:
    with pytest.raises(ValidationError):
        CompiledSourceBoundClarificationDecision.model_validate(decision("rule") | change)


def test_reference_wire_forbids_authoring_source_fields() -> None:
    payload = decision("rule")
    payload["catalogId"] = "a" * 64
    payload["release"]["evidenceRefs"] = [{"sourceRef": "S1"}]
    assert ReferenceClarificationDecision.model_validate(payload).catalog_id == "a" * 64
    for field in ("quote", "nodeId", "documentId", "evidenceId"):
        invalid = dict(payload) | {"release": dict(payload["release"]) | {
            "evidenceRefs": [{"sourceRef": "S1", field: "injected"}],
        }}
        with pytest.raises(ValidationError):
            ReferenceClarificationDecision.model_validate(invalid)
