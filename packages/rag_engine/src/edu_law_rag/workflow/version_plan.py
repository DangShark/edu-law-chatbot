"""Version resolver ``R(q, ctx) → (V_q, mode)`` and subquery binding ``V_s`` (ADR-0111, VER-001).

The three locked regulations are versions of one regulation. ``V_q`` comes from
:func:`question_scope.analyze_question` unchanged, so every branch shares one applicability
rule. A subquery is bound to the regulations it names, intersected with ``V_q``: planner
output is untrusted and can narrow the question scope but never widen it.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass
from enum import StrEnum

from edu_law_rag.workflow.contracts import QuestionContext
from edu_law_rag.workflow.question_scope import (
    DOCUMENTS,
    QuestionAnalysis,
    ScopeExtraction,
    analyze_question,
    requested_documents,
)

# "across the three regulations" asks for a comparison over the whole corpus, so the scope
# question_scope already gives (all three) is resolved, not missing applicability.
_ALL_REGULATIONS = re.compile(r"\b(?:cả\s+)?ba\s+quy\s+chế\b", re.IGNORECASE)


class VersionMode(StrEnum):
    APPLY = "APPLY"
    COMPARE = "COMPARE"
    UNRESOLVED = "UNRESOLVED"


def _normalized(text: str) -> str:
    return " ".join(text.split())


@dataclass(frozen=True)
class VersionPlan:
    mode: VersionMode
    documents: tuple[str, ...]
    subquery_documents: tuple[tuple[str, tuple[str, ...]], ...] = ()

    def documents_for(self, query: str) -> tuple[str, ...]:
        """``V_s`` of a declared subquery; the question itself or any other text gets ``V_q``."""
        bound = dict(self.subquery_documents)
        return bound.get(_normalized(query), self.documents)


def bind_subquery(query: str, documents: tuple[str, ...]) -> tuple[str, ...]:
    named = set(requested_documents(query)) & set(documents)
    return tuple(document for document in documents if document in named) or documents


def resolve_version_plan(
    question: str, context: QuestionContext, subqueries: Iterable[str] = (),
    scope: ScopeExtraction | None = None,
) -> VersionPlan:
    analysis = analyze_question(question, context, scope)
    documents = analysis.document_ids
    whole_corpus = documents == DOCUMENTS and bool(_ALL_REGULATIONS.search(question))
    if not (analysis.applicability_resolved or whole_corpus):
        mode = VersionMode.UNRESOLVED
    elif len(documents) >= 2:
        mode = VersionMode.COMPARE
    else:
        mode = VersionMode.APPLY
    bound = tuple(
        (query, bind_subquery(query, documents))
        for query in dict.fromkeys(_normalized(item) for item in subqueries)
    )
    return VersionPlan(mode, documents, bound)


class VersionScopeProfile(StrEnum):
    """``ADAPTIVE_HIERARCHICAL_RAG_VERSION_SCOPE``: QUESTION is the measured behavior (one scope
    for the
    whole question); SUBQUERY_V1 binds each HierarchicalRAG subquery to ``V_s`` (ADR-0111
    VER-002)."""

    QUESTION = "QUESTION"
    SUBQUERY_V1 = "SUBQUERY_V1"


class VersionPairsProfile(StrEnum):
    """``ADAPTIVE_HIERARCHICAL_RAG_EDIFF``: EDIFF_PAIRS_V1 pairs ``CORRESPONDS_TO`` counterparts
    for a
    COMPARE question in the HierarchicalRAG branch and sends their ``versionDiff`` rows
    (VER-003)."""

    OFF = "OFF"
    EDIFF_PAIRS_V1 = "EDIFF_PAIRS_V1"


class VersionAblation(StrEnum):
    """Evaluation-only removals of a version-aware retrieval component (ADR-0111 E3).

    ``NO_DOC_FILTER`` drops the regulation scope of retrieval altogether; ``NO_APPLICABILITY``
    keeps the regulations a question names but no longer narrows retrieval to the regulation
    inferred from a cohort, admission or study year. Clarification is unchanged by both.
    """

    NONE = "NONE"
    NO_DOC_FILTER = "NO_DOC_FILTER"
    NO_APPLICABILITY = "NO_APPLICABILITY"


def retrieval_documents(analysis: QuestionAnalysis, ablation: VersionAblation) -> tuple[str, ...]:
    """The ``RetrievalRequest.document_ids`` of a question under an E3 ablation."""
    if ablation is VersionAblation.NO_DOC_FILTER:
        return ()
    if ablation is VersionAblation.NO_APPLICABILITY and not analysis.explicit_documents:
        return DOCUMENTS
    return analysis.document_ids


__all__ = [
    "VersionAblation",
    "VersionMode",
    "VersionPairsProfile",
    "VersionPlan",
    "VersionScopeProfile",
    "bind_subquery",
    "resolve_version_plan",
    "retrieval_documents",
]
