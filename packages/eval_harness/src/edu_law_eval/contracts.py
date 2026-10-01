from __future__ import annotations

from enum import StrEnum
from typing import Self

from pydantic import BaseModel, ConfigDict, Field, model_validator
from pydantic.alias_generators import to_camel


class EvaluationModel(BaseModel):
    model_config = ConfigDict(
        alias_generator=to_camel,
        extra="forbid",
        frozen=True,
        populate_by_name=True,
        str_strip_whitespace=True,
    )


class EvaluationSplit(StrEnum):
    DEVELOPMENT = "DEVELOPMENT"
    BENCHMARK = "BENCHMARK"
    SFT = "SFT"


class Behavior(StrEnum):
    GROUNDED_ANSWER = "GROUNDED_ANSWER"
    GENERAL_ANSWER = "GENERAL_ANSWER"
    CLARIFICATION = "CLARIFICATION"
    ABSTENTION = "ABSTENTION"


class ExpectedRoute(StrEnum):
    HYBRID_RAG = "HYBRID_RAG"
    STANDARD_RAG = "HYBRID_RAG"  # Deprecated source-level alias.
    HIERARCHICAL_RAG = "HIERARCHICAL_RAG"
    GENERAL_LLM = "GENERAL_LLM"

    @classmethod
    def _missing_(cls, value: object) -> ExpectedRoute | None:
        if value == "STANDARD_RAG":
            return cls.HYBRID_RAG
        return None


class ReviewStatus(StrEnum):
    PENDING = "PENDING"
    REVIEWED = "REVIEWED"


class EvaluationCase(EvaluationModel):
    case_id: str = Field(pattern=r"^(dev|test|sft)-[a-z0-9-]+$")
    split: EvaluationSplit
    question: str = Field(min_length=3)
    behavior: Behavior
    expected_route: ExpectedRoute | None = None
    required_evidence_node_ids: tuple[str, ...] = ()
    acceptable_evidence_node_ids: tuple[str, ...] = ()
    citation_required: bool
    review_status: ReviewStatus
    tags: tuple[str, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_rubric_consistency(self) -> Self:
        expected_prefix = {
            EvaluationSplit.DEVELOPMENT: "dev-",
            EvaluationSplit.BENCHMARK: "test-",
            EvaluationSplit.SFT: "sft-",
        }[self.split]
        if not self.case_id.startswith(expected_prefix):
            raise ValueError("caseId prefix does not match split")
        if len(self.tags) != len(set(self.tags)):
            raise ValueError("tags must not contain duplicates")
        evidence_ids = (
            *self.required_evidence_node_ids,
            *self.acceptable_evidence_node_ids,
        )
        if len(evidence_ids) != len(set(evidence_ids)):
            raise ValueError("evidence node IDs must not contain duplicates")
        if self.behavior is Behavior.GROUNDED_ANSWER:
            if self.expected_route not in {
                ExpectedRoute.HYBRID_RAG,
                ExpectedRoute.HIERARCHICAL_RAG,
            }:
                raise ValueError("grounded answers require a RAG route")
            if not self.required_evidence_node_ids or not self.citation_required:
                raise ValueError("grounded answers require evidence and citation")
        elif self.behavior is Behavior.GENERAL_ANSWER:
            if self.expected_route is not ExpectedRoute.GENERAL_LLM:
                raise ValueError("general answers require GENERAL_LLM")
            if evidence_ids or self.citation_required:
                raise ValueError("general answers cannot require corpus evidence")
        else:
            if self.expected_route is not None:
                raise ValueError("clarification/abstention must not force a route")
            if evidence_ids or self.citation_required:
                raise ValueError("clarification/abstention cannot require citations")
        return self


__all__ = [
    "Behavior",
    "EvaluationCase",
    "EvaluationSplit",
    "ExpectedRoute",
    "ReviewStatus",
]
