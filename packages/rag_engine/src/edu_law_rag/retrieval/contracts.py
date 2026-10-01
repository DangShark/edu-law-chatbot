from __future__ import annotations

from enum import StrEnum
from typing import Protocol, runtime_checkable

from pydantic import BaseModel, ConfigDict, Field, model_validator
from pydantic.alias_generators import to_camel


class ContractModel(BaseModel):
    model_config = ConfigDict(
        alias_generator=to_camel,
        extra="forbid",
        frozen=True,
        populate_by_name=True,
        str_strip_whitespace=True,
    )


class RetrievalMethod(StrEnum):
    DENSE = "DENSE"
    LEXICAL = "LEXICAL"
    RERANK = "RERANK"
    GRAPH = "GRAPH"
    TREE = "TREE"


class RetrievalRequest(ContractModel):
    question: str = Field(min_length=1)
    document_ids: tuple[str, ...] = ()
    cohort_code: str | None = Field(default=None, min_length=1)
    admission_year: int | None = Field(default=None, ge=1900, le=2200)
    top_k: int = Field(default=10, ge=1, le=100)

    @model_validator(mode="after")
    def validate_document_ids(self) -> RetrievalRequest:
        if any(not item.strip() for item in self.document_ids):
            raise ValueError("documentIds must not contain empty IDs")
        if len(self.document_ids) != len(set(self.document_ids)):
            raise ValueError("documentIds must not contain duplicates")
        return self


class RetrievalTraceStep(ContractModel):
    method: RetrievalMethod
    rank: int = Field(ge=1)
    score: float = Field(allow_inf_nan=False)
    reason: str | None = Field(default=None, min_length=1)


class Evidence(ContractModel):
    covered_node_ids: tuple[str, ...] = ()
    node_id: str = Field(min_length=1)
    document_id: str = Field(min_length=1)
    text: str = Field(min_length=1)
    hierarchy_path: tuple[str, ...] = Field(min_length=1)
    page_start: int = Field(ge=1)
    page_end: int = Field(ge=1)
    retrieval_methods: tuple[RetrievalMethod, ...] = Field(min_length=1)
    score: float = Field(allow_inf_nan=False)
    trace: tuple[RetrievalTraceStep, ...] = ()

    @model_validator(mode="after")
    def validate_page_range(self) -> Evidence:
        if self.page_end < self.page_start:
            raise ValueError("pageEnd must be greater than or equal to pageStart")
        if len(self.retrieval_methods) != len(set(self.retrieval_methods)):
            raise ValueError("retrievalMethods must not contain duplicates")
        return self


@runtime_checkable
class Retriever(Protocol):
    async def retrieve(self, request: RetrievalRequest) -> tuple[Evidence, ...]: ...


__all__ = [
    "Evidence",
    "RetrievalMethod",
    "RetrievalRequest",
    "RetrievalTraceStep",
    "Retriever",
]
