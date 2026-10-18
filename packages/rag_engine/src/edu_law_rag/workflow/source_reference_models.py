"""Private reference wire; only server materialization may contain long quotes."""

from typing import Annotated, Literal

from pydantic import AfterValidator, Field, model_validator

from edu_law_rag.retrieval.contracts import ContractModel
from edu_law_rag.workflow.clarification import ClarificationDecision
from edu_law_rag.workflow.clarification_grounding import (
    ClarificationRelease,
    ClarificationRequirement,
    ReleaseSource,
    SourceBoundClarificationDecision,
    validate_release_shape,
    validate_requirement_slots,
)
from edu_law_rag.workflow.contracts import ContextSlot

SOURCE_QUOTE_BYTE_CAP = 36000


def validate_reference_profile(enabled: bool, source_bound_release: bool,
                               *conflicts: bool) -> None:
    if enabled and (not source_bound_release or any(conflicts)):
        raise ValueError("Source-reference clarification requires exclusive source-bound release")


def _server_quote(value: str) -> str:
    if len(value.encode("utf-8")) > SOURCE_QUOTE_BYTE_CAP:
        raise ValueError("Server source span exceeds UTF-8 byte budget")
    return value


ServerQuote = Annotated[
    str, Field(min_length=1, max_length=SOURCE_QUOTE_BYTE_CAP), AfterValidator(_server_quote),
]


class CompiledClarificationRequirement(ClarificationRequirement):
    quote: ServerQuote


class CompiledReleaseSource(ReleaseSource):
    quote: ServerQuote


class CompiledClarificationRelease(ClarificationRelease):
    evidence_refs: tuple[CompiledReleaseSource, ...] = Field(min_length=1, max_length=3)


class CompiledSourceBoundClarificationDecision(SourceBoundClarificationDecision):
    requirements: tuple[CompiledClarificationRequirement, ...] = Field(max_length=6)
    release: CompiledClarificationRelease | None = None


class ReferenceSource(ContractModel):
    source_ref: str = Field(pattern=r"^S[1-9][0-9]*$", max_length=16)


class ReferenceRequirement(ReferenceSource):
    slot: ContextSlot
    reason: str = Field(min_length=1, max_length=500)


class ReferenceRelease(ContractModel):
    kind: Literal["DECISIVE_FACT", "IRRELEVANT_PENDING", "CONDITIONAL_CASES"]
    reason: str = Field(min_length=1, max_length=500)
    input_quote: str | None = Field(default=None, min_length=1, max_length=500)
    evidence_refs: tuple[ReferenceSource, ...] = Field(min_length=1, max_length=3)


class ReferenceClarificationDecision(ClarificationDecision):
    catalog_id: str = Field(pattern=r"^[0-9a-f]{64}$")
    answerable_conditionally: bool
    requirements: tuple[ReferenceRequirement, ...] = Field(max_length=6)
    release: ReferenceRelease | None = None

    @model_validator(mode="after")
    def validate_domain_shape(self) -> "ReferenceClarificationDecision":
        validate_requirement_slots(self.required, self.answerable_conditionally,
                                   self.missing_slots, {item.slot for item in self.requirements})
        validate_release_shape(self.required, self.answerable_conditionally,
                               self.release.kind if self.release else None,
                               self.release.input_quote if self.release else None)
        return self
