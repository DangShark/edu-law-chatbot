"""Version-leakage metrics over saved evidence (ADR-0111 §5, EVAL-VER).

``A(q)`` — the regulations a case is about — comes from the gold record only here, at scoring
time: the requested regulation years when the case names them, otherwise the documents of the
gold evidence. Cases without gold evidence are not scored. Every metric is a pure function of
unit document IDs, so any branch or receipt format can be scored the same way.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from edu_law_rag.workflow.question_scope import DOCUMENTS, requested_documents
from edu_law_rag.workflow.version_plan import VersionMode, VersionPlan

DOCUMENT_BY_YEAR = {2010: DOCUMENTS[0], 2014: DOCUMENTS[1], 2022: DOCUMENTS[2]}
TOP_K = 5


class ApplicabilitySource(StrEnum):
    REQUESTED = "REQUESTED"
    GOLD_EVIDENCE = "GOLD_EVIDENCE"


class ScopeGroup(StrEnum):
    NAMED_ONE = "NAMED_ONE"
    NAMED_MANY = "NAMED_MANY"
    COHORT_ONLY = "COHORT_ONLY"
    NONE = "NONE"


class ResolutionOutcome(StrEnum):
    EXACT = "EXACT"
    SUPERSET = "SUPERSET"
    SUBSET = "SUBSET"
    PARTIAL = "PARTIAL"
    DISJOINT = "DISJOINT"
    UNRESOLVED = "UNRESOLVED"


@dataclass(frozen=True)
class Applicability:
    documents: tuple[str, ...]
    source: ApplicabilitySource


def _ordered(documents: Iterable[str]) -> tuple[str, ...]:
    wanted = set(documents)
    unknown = wanted - set(DOCUMENTS)
    if unknown:
        raise ValueError(f"Unknown document IDs: {sorted(unknown)}")
    return tuple(document for document in DOCUMENTS if document in wanted)


def applicable_documents(case: Mapping[str, Any]) -> Applicability | None:
    years = case["applicability"]["requestedRegulationYears"]
    if years:
        unknown = [year for year in years if year not in DOCUMENT_BY_YEAR]
        if unknown:
            raise ValueError(f"{case['caseId']}: unknown regulation years {unknown}")
        return Applicability(_ordered(DOCUMENT_BY_YEAR[year] for year in years),
                             ApplicabilitySource.REQUESTED)
    gold = [item["documentId"] for item in case.get("evidence") or ()]
    if not gold:
        return None
    return Applicability(_ordered(gold), ApplicabilitySource.GOLD_EVIDENCE)


def scope_group(case: Mapping[str, Any]) -> ScopeGroup:
    applicability = case["applicability"]
    years = applicability["requestedRegulationYears"]
    if len(years) == 1:
        return ScopeGroup.NAMED_ONE
    if years:
        return ScopeGroup.NAMED_MANY
    if applicability.get("cohortYear") is not None:
        return ScopeGroup.COHORT_ONLY
    return ScopeGroup.NONE


def unit_document(unit_id: str) -> str:
    """The regulation of a unit ID.

    Tree node/family IDs embed the document ID as a ``:`` segment; legacy baseline chunk IDs
    start with ``qd<decision number>_``.
    """
    found = [document for document in DOCUMENTS if document in unit_id.split(":")
             or unit_id.startswith(f"qd{document.split('_')[2]}_")]
    if len(found) != 1:
        raise ValueError(f"Cannot resolve the document of unit {unit_id!r}")
    return found[0]


def first_unique(unit_ids: Sequence[str], limit: int = TOP_K) -> tuple[str, ...]:
    """The scorer's top-k: the first ``limit`` distinct units in context order."""
    return tuple(dict.fromkeys(unit_ids))[:limit]


def leakage(unit_documents: Sequence[str], applicable: Iterable[str]) -> float | None:
    """Share of units outside ``A(q)``; ``None`` when there is no unit to judge."""
    if not unit_documents:
        return None
    allowed = set(applicable)
    return sum(document not in allowed for document in unit_documents) / len(unit_documents)


def subquery_purity(subquery: str, unit_documents: Sequence[str]) -> float | None:
    """Share of a subquery's units from the one regulation it names; ``None`` otherwise."""
    named = requested_documents(subquery)
    if len(named) != 1 or not unit_documents:
        return None
    return sum(document == named[0] for document in unit_documents) / len(unit_documents)


def resolution_outcome(plan: VersionPlan, applicable: Iterable[str]) -> ResolutionOutcome:
    if plan.mode is VersionMode.UNRESOLVED:
        return ResolutionOutcome.UNRESOLVED
    resolved, expected = set(plan.documents), set(applicable)
    if resolved == expected:
        return ResolutionOutcome.EXACT
    if resolved > expected:
        return ResolutionOutcome.SUPERSET
    if resolved < expected:
        return ResolutionOutcome.SUBSET
    return ResolutionOutcome.PARTIAL if resolved & expected else ResolutionOutcome.DISJOINT


__all__ = [
    "Applicability",
    "ApplicabilitySource",
    "ResolutionOutcome",
    "ScopeGroup",
    "applicable_documents",
    "first_unique",
    "leakage",
    "resolution_outcome",
    "scope_group",
    "subquery_purity",
    "unit_document",
]
