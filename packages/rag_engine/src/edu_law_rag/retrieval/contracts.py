from __future__ import annotations

from enum import StrEnum
from typing import Literal, Protocol, runtime_checkable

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


class PlannerHint(ContractModel):
    """ADR-0111 E4: what the caller already decided for the HierarchicalRAG planner.

    ``category`` replaces the planner's own classification; with ``subqueries`` the
    decomposition is given too and no planner call is made (direct lookups, UNIFIED_V1)."""

    category: Literal["SINGLE_HOP", "MULTI_HOP", "GLOBAL_AGGREGATION"]
    subqueries: tuple[str, ...] | None = Field(default=None, min_length=1, max_length=4)
    entities: tuple[str, ...] = Field(default=(), max_length=8)


class RetrievalRequest(ContractModel):
    question: str = Field(min_length=1)
    document_ids: tuple[str, ...] = ()
    cohort_code: str | None = Field(default=None, min_length=1)
    admission_year: int | None = Field(default=None, ge=1900, le=2200)
    top_k: int = Field(default=10, ge=1, le=100)
    planner_hint: PlannerHint | None = None
    # Router V7 reasoning type (ADR-0114); only the planner v3 fallback reads it. Not serialized,
    # so request payloads of other profiles stay as they were.
    reasoning_type: str | None = Field(default=None, exclude=True)
    # F38.1 (``ADAPTIVE_RETRIEVAL_QUERY``): the question without applicability phrases already
    # resolved into ``document_ids``/``admission_year``. Retrievers search with
    # :attr:`search_query`; the workflow keeps ``question``. Not serialized, like reasoning_type.
    search_text: str | None = Field(default=None, min_length=1, exclude=True)

    @property
    def search_query(self) -> str:
        return self.search_text or self.question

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
    "PlannerHint",
    "RetrievalMethod",
    "RetrievalRequest",
    "RetrievalTraceStep",
    "Retriever",
]
