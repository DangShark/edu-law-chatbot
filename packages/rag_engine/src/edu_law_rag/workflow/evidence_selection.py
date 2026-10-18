"""Build a bounded answer context without shrinking the retrieval candidate pool."""

from __future__ import annotations

import re
from enum import StrEnum
from typing import Any, Protocol

from pydantic import Field

from edu_law_rag.retrieval.contracts import ContractModel, Evidence, RetrievalRequest
from edu_law_rag.workflow.contracts import RouteDecision, RouteReason

_FAST_EVIDENCE_PER_DOCUMENT = 4
_DEEP_EVIDENCE_PER_DOCUMENT = 12
_COMPLEX_QUESTION = re.compile(
    r"\b(?:nếu|ngoại lệ|trừ|mâu thuẫn|tính|gpa|tỷ lệ|tỉ lệ|phần trăm|"
    r"xếp hạng|xếp loại|so sánh|đối chiếu|khác nhau|thay đổi|những|tất cả|liệt kê|"
    r"không còn|không có)\b",
    re.IGNORECASE,
)
_DEEP_ROUTE_REASONS = frozenset(
    {
        RouteReason.AMENDMENT_OR_EXCEPTION,
        RouteReason.STRUCTURAL_CONTEXT,
        RouteReason.LOW_CONFIDENCE_FALLBACK,
    }
)


class ReasoningMode(StrEnum):
    FAST = "FAST"
    DEEP = "DEEP"


class EvidenceSelection(ContractModel):
    evidence: tuple[Evidence, ...]
    reasoning_mode: ReasoningMode
    candidate_count: int
    selected_count: int
    missing_document_ids: tuple[str, ...] = ()
    diagnostics: dict[str, Any] = Field(default_factory=dict)


class EvidencePreparer(Protocol):
    """Optional context boundary for controlled evaluation, not a new route."""

    async def prepare(
        self, request: RetrievalRequest, route: RouteDecision, facets: tuple[str, ...]
    ) -> tuple[EvidenceSelection, tuple[str, ...]]: ...


def choose_reasoning_mode(
    question: str,
    *,
    facets: tuple[str, ...],
    route_reason: RouteReason,
) -> ReasoningMode:
    if (
        len(facets) > 1
        or len(question) > 320
        or route_reason in _DEEP_ROUTE_REASONS
        or _COMPLEX_QUESTION.search(question)
    ):
        return ReasoningMode.DEEP
    return ReasoningMode.FAST


def select_answer_evidence(
    question: str,
    candidates: tuple[Evidence, ...],
    *,
    required_document_ids: tuple[str, ...],
    facets: tuple[str, ...],
    route_reason: RouteReason,
    force_mode: ReasoningMode | None = None,
) -> EvidenceSelection:
    """Select a document-balanced context while retaining candidate count for audit.

    Selection is deterministic and fail-closed on a required-document coverage gap.
    The caller retains ``candidates`` for audit and may escalate a failed fast answer
    using the larger deep selection.
    """

    mode = force_mode or choose_reasoning_mode(question, facets=facets, route_reason=route_reason)
    document_ids = required_document_ids or tuple(
        dict.fromkeys(item.document_id for item in candidates)
    )
    candidate_documents = {item.document_id for item in candidates}
    missing = tuple(
        document_id for document_id in document_ids if document_id not in candidate_documents
    )
    if missing:
        return EvidenceSelection(
            evidence=(),
            reasoning_mode=mode,
            candidate_count=len(candidates),
            selected_count=0,
            missing_document_ids=missing,
        )

    per_document_limit = (
        _FAST_EVIDENCE_PER_DOCUMENT if mode is ReasoningMode.FAST else _DEEP_EVIDENCE_PER_DOCUMENT
    )
    selected: list[Evidence] = []
    for document_id in document_ids:
        ranked = sorted(
            (item for item in candidates if item.document_id == document_id),
            key=lambda item: (-item.score, -len(item.retrieval_methods), item.node_id),
        )
        selected.extend(ranked[:per_document_limit])

    return EvidenceSelection(
        evidence=tuple(selected),
        reasoning_mode=mode,
        candidate_count=len(candidates),
        selected_count=len(selected),
    )


__all__ = ["EvidencePreparer", "EvidenceSelection", "ReasoningMode", "choose_reasoning_mode",
           "select_answer_evidence"]
