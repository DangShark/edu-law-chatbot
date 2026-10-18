"""Private replay snapshots, separate from public API traces and application logs."""

import hashlib
import json
from typing import TYPE_CHECKING, Annotated, Literal

from pydantic import Discriminator, Field, Tag, TypeAdapter

from edu_law_rag.retrieval.contracts import ContractModel, Evidence
from edu_law_rag.workflow.answer_led import AnswerLedDraft
from edu_law_rag.workflow.answer_requirements import FrozenRequirements
from edu_law_rag.workflow.clarification import ClarificationDecision
from edu_law_rag.workflow.clarification_grounding import GroundedClarificationDecision
from edu_law_rag.workflow.contracts import QuestionContext
from edu_law_rag.workflow.grounded import GroundedDraft, QuestionPart
from edu_law_rag.workflow.source_reference_models import CompiledSourceBoundClarificationDecision
from edu_law_rag.workflow.source_references import (
    SourceReferenceReceipt,
    build_source_reference_catalog,
)

if TYPE_CHECKING:
    from edu_law_rag.workflow.grounded import SourceLookup


class ClarificationReview(ContractModel):
    """Private validated decisions; no unvalidated provider output or raw errors."""

    pending: ClarificationDecision
    context: QuestionContext
    evidence: tuple[Evidence, ...]
    resolved: GroundedClarificationDecision | None = None


class SourceReferenceClarificationReview(ClarificationReview):
    """Private v1 capture; never load this profile using the legacy reader."""

    profile: Literal["SOURCE_REFERENCE_V1"] = "SOURCE_REFERENCE_V1"
    catalog_receipt: SourceReferenceReceipt | None = None
    resolved: CompiledSourceBoundClarificationDecision | None = None

    def validate_lineage(self, *, question: str, sources: "SourceLookup") -> None:
        if self.catalog_receipt is None:
            if self.resolved is not None:
                raise ValueError("Compiled audit has no source-reference receipt")
            return
        rebuilt = build_source_reference_catalog(
            question=question, context=self.context, pending=self.pending,
            evidence=self.evidence, sources=sources,
        )
        if rebuilt.receipt() != self.catalog_receipt:
            raise ValueError("Source-reference audit lineage differs from request sources")
        if self.resolved is not None:
            refs = [*self.resolved.requirements]
            allowed = {(entry.evidence_id, entry.node_id, entry.quote) for entry in rebuilt.entries}
            anchors = [(item.evidence_id, item.node_id, item.quote) for item in refs]
            if self.resolved.release:
                anchors.extend((item.evidence_id, item.node_id, item.quote)
                               for item in self.resolved.release.evidence_refs)
            if any(anchor not in allowed for anchor in anchors):
                raise ValueError("Compiled audit contains a source outside its catalog")
            self.resolved.validate_evidence(self.evidence, sources=sources)


def _review_profile(value: object) -> str:
    if isinstance(value, dict):
        return str(value.get("profile", "LEGACY"))
    return str(getattr(value, "profile", "LEGACY"))


PrivateClarificationReview = Annotated[
    Annotated[ClarificationReview, Tag("LEGACY")]
    | Annotated[SourceReferenceClarificationReview, Tag("SOURCE_REFERENCE_V1")],
    Discriminator(_review_profile),
]

PrivateDraft = Annotated[
    Annotated[GroundedDraft, Tag("LEGACY")]
    | Annotated[AnswerLedDraft, Tag("ANSWER_LED_V1")],
    Discriminator(_review_profile),
]
PrivateDraftAdapter: TypeAdapter[PrivateDraft] = TypeAdapter(PrivateDraft)


class ContextSnapshot(ContractModel):
    stage: Literal[
        "requirements", "generation", "verification", "repair_generation", "repair_verification"
    ]
    attempt: int = Field(ge=1)
    question_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    context_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    context: QuestionContext
    evidence: tuple[Evidence, ...]
    candidate_evidence_ids: tuple[str, ...]
    question_parts: tuple[QuestionPart, ...]
    required_document_ids: tuple[str, ...]
    input_draft: PrivateDraft | None = None
    requirements: FrozenRequirements | None = None
    caller_context: QuestionContext | None = None

    @classmethod
    def capture(
        cls,
        *,
        question: str,
        stage: Literal[
            "requirements", "generation", "verification", "repair_generation", "repair_verification"
        ],
        attempt: int,
        context: QuestionContext,
        evidence: tuple[Evidence, ...],
        candidate_evidence_ids: tuple[str, ...],
        question_parts: tuple[QuestionPart, ...],
        required_document_ids: tuple[str, ...],
        input_draft: PrivateDraft | None = None,
        requirements: FrozenRequirements | None = None,
        caller_context: QuestionContext | None = None,
    ) -> "ContextSnapshot":
        payload = {
            "context": context.model_dump(mode="json", by_alias=True),
            "evidence": [item.model_dump(mode="json", by_alias=True) for item in evidence],
            "questionParts": [
                item.model_dump(mode="json", by_alias=True) for item in question_parts
            ],
            "requiredDocumentIds": required_document_ids,
            "inputDraft": input_draft.model_dump(mode="json", by_alias=True)
            if input_draft is not None
            else None,
        }
        if requirements is not None:
            payload["frozenRequirements"] = requirements.model_dump(mode="json", by_alias=True)
        if caller_context is not None:
            payload["callerContext"] = caller_context.model_dump(mode="json", by_alias=True)
        digest = hashlib.sha256(
            json.dumps(
                payload,
                sort_keys=True,
                ensure_ascii=False,
                separators=(",", ":"),
            ).encode("utf-8")
        ).hexdigest()
        return cls(
            stage=stage,
            attempt=attempt,
            question_sha256=hashlib.sha256(question.encode("utf-8")).hexdigest(),
            context_sha256=digest,
            context=context,
            evidence=evidence,
            candidate_evidence_ids=candidate_evidence_ids,
            question_parts=question_parts,
            required_document_ids=required_document_ids,
            input_draft=input_draft,
            requirements=requirements,
            caller_context=caller_context,
        )
