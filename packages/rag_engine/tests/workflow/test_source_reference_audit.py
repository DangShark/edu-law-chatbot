"""Private capture may roundtrip long spans; legacy readers must not accept it."""

import pytest
from edu_law_rag.workflow.clarification import ClarificationDecision
from edu_law_rag.workflow.contracts import ContextSlot, QuestionContext
from edu_law_rag.workflow.diagnostics import ClarificationReview
from edu_law_rag.workflow.source_reference_models import CompiledSourceBoundClarificationDecision
from edu_law_rag.workflow.source_references import build_source_reference_catalog
from pydantic import ValidationError
from test_clarification_source_witness import Sources, evidence, payload


def test_private_reference_capture_roundtrips_and_revalidates_source_lineage():
    from edu_law_rag.workflow.diagnostics import SourceReferenceClarificationReview

    text = "x" * 2400
    source = Sources(text=text)
    shown = (evidence(text=text),)
    pending = ClarificationDecision(required=True, missing_slots=(ContextSlot.PROGRAM,),
                                    question="Program?")
    context = QuestionContext()
    catalog = build_source_reference_catalog(question="Question?", context=context,
                                              pending=pending, evidence=shown, sources=source)
    resolved = CompiledSourceBoundClarificationDecision.model_validate(payload(False, quote=text))
    resolved.validate_evidence(shown, sources=source)
    review = SourceReferenceClarificationReview(
        pending=pending, context=context, evidence=shown, resolved=resolved,
        catalog_receipt=catalog.receipt(),
    )
    encoded = review.model_dump_json(by_alias=True)
    loaded = SourceReferenceClarificationReview.model_validate_json(encoded)
    loaded.validate_lineage(question="Question?", sources=source)
    assert loaded.resolved.release.evidence_refs[0].quote == text
    assert loaded.resolved.source_witnesses
    with pytest.raises(ValidationError):
        ClarificationReview.model_validate_json(encoded)
    with pytest.raises(ValueError):
        loaded.validate_lineage(question="Different?", sources=source)


def test_empty_reference_review_is_typed_before_provider_failure():
    from edu_law_rag.workflow.diagnostics import SourceReferenceClarificationReview

    review = SourceReferenceClarificationReview(
        pending=ClarificationDecision(required=True, missing_slots=(ContextSlot.PROGRAM,),
                                      question="Program?"),
        context=QuestionContext(), evidence=(evidence(),),
    )
    assert review.profile == "SOURCE_REFERENCE_V1"
    assert review.resolved is None and review.catalog_receipt is None
