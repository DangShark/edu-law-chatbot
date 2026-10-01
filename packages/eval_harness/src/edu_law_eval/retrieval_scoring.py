"""Pure group-based retrieval scores over the final, visible top-five context."""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from enum import StrEnum

from pydantic import Field

from edu_law_eval.contracts import EvaluationModel


class PrecisionStatus(StrEnum):
    SCORED = "SCORED"
    INCOMPLETE = "INCOMPLETE"
    NOT_EVALUATED = "NOT_EVALUATED"
    NOT_APPLICABLE = "NOT_APPLICABLE"


class EvidenceOption(EvaluationModel):
    """One all-of alternative satisfying an evidence requirement."""

    all_of: tuple[str, ...] = Field(min_length=1)


class EvidenceRequirementGroup(EvaluationModel):
    """At least one of the all-of alternatives must be fully covered."""

    any_of: tuple[EvidenceOption, ...] = Field(min_length=1)


class CoveredExcerpt(EvaluationModel):
    node_id: str = Field(min_length=1)
    excerpt: str = Field(min_length=1)


class FinalContextUnit(EvaluationModel):
    """A ranked retrieval unit with its text *after* context-budget truncation."""

    node_id: str = Field(min_length=1)
    text: str = Field(min_length=1)
    covered_excerpts: tuple[CoveredExcerpt, ...] = ()
    covered_node_ids: tuple[str, ...] = ()


class RetrievalCaseScore(EvaluationModel):
    recall_at_5: float | None = Field(default=None, ge=0, le=1)
    mrr_at_5: float | None = Field(default=None, ge=0, le=1)
    context_precision_at_5: float | None = Field(default=None, ge=0, le=1)
    final_context_recall: float | None = Field(default=None, ge=0, le=1)
    final_context_status: PrecisionStatus = PrecisionStatus.NOT_EVALUATED
    precision_status: PrecisionStatus
    met_group_count: int = Field(ge=0)
    final_context_met_group_count: int = Field(default=0, ge=0)
    required_group_count: int = Field(ge=0)
    unit_count: int = Field(ge=0, le=5)
    final_context_unit_count: int = Field(default=0, ge=0)


class RetrievalSummary(EvaluationModel):
    metric_protocol_version: str = "2.1-group-recall+final-context"
    evaluated_case_count: int = Field(ge=0)
    recall_at_5: float | None = Field(default=None, ge=0, le=1)
    mrr_at_5: float | None = Field(default=None, ge=0, le=1)
    context_precision_at_5: float | None = Field(default=None, ge=0, le=1)
    final_context_recall: float | None = Field(default=None, ge=0, le=1)
    final_context_status: PrecisionStatus = PrecisionStatus.NOT_EVALUATED
    precision_status: PrecisionStatus


def _normalized(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().casefold()


def _visible_node_ids(unit: FinalContextUnit) -> set[str]:
    normalized_text = _normalized(unit.text)
    visible = {unit.node_id}
    visible.update(
        covered.node_id
        for covered in unit.covered_excerpts
        if _normalized(covered.excerpt) in normalized_text
    )
    return visible


def _first_five_unique(units: Sequence[FinalContextUnit]) -> tuple[FinalContextUnit, ...]:
    selected: list[FinalContextUnit] = []
    seen: set[str] = set()
    for unit in units:
        if unit.node_id in seen:
            continue
        seen.add(unit.node_id)
        selected.append(unit)
        if len(selected) == 5:
            break
    return tuple(selected)


def _all_unique(units: Sequence[FinalContextUnit]) -> tuple[FinalContextUnit, ...]:
    selected: list[FinalContextUnit] = []
    seen: set[str] = set()
    for unit in units:
        if unit.node_id not in seen:
            seen.add(unit.node_id)
            selected.append(unit)
    return tuple(selected)


def score_retrieval_case(
    groups: Sequence[EvidenceRequirementGroup],
    final_context: Sequence[FinalContextUnit],
    *,
    acceptable_node_ids: Sequence[str] = (),
    relevance_labels: Mapping[str, bool] | None = None,
    evaluate_precision: bool = True,
) -> RetrievalCaseScore:
    """Score only visible context; unjudged units never become negative labels."""

    if not groups:
        return RetrievalCaseScore(
            precision_status=PrecisionStatus.NOT_APPLICABLE,
            final_context_status=PrecisionStatus.NOT_APPLICABLE,
            met_group_count=0,
            final_context_met_group_count=0,
            required_group_count=0,
            unit_count=0,
            final_context_unit_count=0,
        )
    selected = _first_five_unique(final_context)
    all_context = _all_unique(final_context)
    visible_by_unit = tuple(_visible_node_ids(unit) for unit in selected)
    covered = set().union(*visible_by_unit)
    met = sum(
        any(set(option.all_of) <= covered for option in group.any_of) for group in groups
    )
    final_context_covered = set().union(
        *(
            {unit.node_id, *unit.covered_node_ids}
            for unit in all_context
        )
    )
    final_context_met = sum(
        any(set(option.all_of) <= final_context_covered for option in group.any_of)
        for group in groups
    )
    gold_relevant = {
        node_id
        for group in groups
        for option in group.any_of
        for node_id in option.all_of
    } | set(acceptable_node_ids)
    labels = relevance_labels or {}
    relevance: list[bool | None] = []
    for unit, visible in zip(selected, visible_by_unit, strict=True):
        gold_hit = bool(visible & gold_relevant)
        if gold_hit and labels.get(unit.node_id) is False:
            raise ValueError("negative relevance label conflicts with gold evidence")
        relevance.append(True if gold_hit else labels.get(unit.node_id))
    first_relevant = next((rank for rank, value in enumerate(relevance, 1) if value), None)
    if not evaluate_precision:
        precision_status = PrecisionStatus.NOT_EVALUATED
        precision = None
    elif any(value is None for value in relevance):
        precision_status = PrecisionStatus.INCOMPLETE
        precision = None
    else:
        precision_status = PrecisionStatus.SCORED
        precision = sum(value is True for value in relevance) / 5
    return RetrievalCaseScore(
        recall_at_5=met / len(groups),
        mrr_at_5=0 if first_relevant is None else 1 / first_relevant,
        context_precision_at_5=precision,
        final_context_recall=final_context_met / len(groups),
        final_context_status=PrecisionStatus.SCORED,
        precision_status=precision_status,
        met_group_count=met,
        final_context_met_group_count=final_context_met,
        required_group_count=len(groups),
        unit_count=len(selected),
        final_context_unit_count=len(all_context),
    )


def summarize_retrieval(scores: Sequence[RetrievalCaseScore]) -> RetrievalSummary:
    eligible = tuple(score for score in scores if score.recall_at_5 is not None)
    if not eligible:
        return RetrievalSummary(
            evaluated_case_count=0,
            precision_status=PrecisionStatus.NOT_APPLICABLE,
            final_context_status=PrecisionStatus.NOT_APPLICABLE,
        )
    statuses = {score.precision_status for score in eligible}
    final_context_scores = tuple(
        score.final_context_recall
        for score in eligible
        if score.final_context_recall is not None
    )
    final_context_status = (
        PrecisionStatus.SCORED
        if len(final_context_scores) == len(eligible)
        else PrecisionStatus.NOT_EVALUATED
    )
    if PrecisionStatus.INCOMPLETE in statuses:
        precision_status = PrecisionStatus.INCOMPLETE
    elif PrecisionStatus.NOT_EVALUATED in statuses:
        precision_status = PrecisionStatus.NOT_EVALUATED
    else:
        precision_status = PrecisionStatus.SCORED
    return RetrievalSummary(
        evaluated_case_count=len(eligible),
        recall_at_5=sum(score.recall_at_5 for score in eligible if score.recall_at_5 is not None)
        / len(eligible),
        mrr_at_5=sum(score.mrr_at_5 for score in eligible if score.mrr_at_5 is not None)
        / len(eligible),
        final_context_recall=(
            sum(final_context_scores) / len(final_context_scores)
            if final_context_scores
            else None
        ),
        final_context_status=final_context_status,
        context_precision_at_5=(
            sum(
                score.context_precision_at_5
                for score in eligible
                if score.context_precision_at_5 is not None
            )
            / len(eligible)
            if precision_status is PrecisionStatus.SCORED
            else None
        ),
        precision_status=precision_status,
    )


__all__ = [
    "CoveredExcerpt",
    "EvidenceOption",
    "EvidenceRequirementGroup",
    "FinalContextUnit",
    "PrecisionStatus",
    "RetrievalCaseScore",
    "RetrievalSummary",
    "score_retrieval_case",
    "summarize_retrieval",
]
