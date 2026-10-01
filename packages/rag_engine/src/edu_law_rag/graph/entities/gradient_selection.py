"""BOOKRAG_V5_EXPERIMENT: score boundary and gradient prefix (ADR-0023).

Independent implementation of the author's selection rule, including the explicit
all-selected bug fix. This module never merges, publishes, or calls an LLM.
"""

from __future__ import annotations

import math
from typing import Literal

from pydantic import Field

from edu_law_rag.retrieval.contracts import ContractModel


class GradientSelectionPolicy(ContractModel):
    top_k: int = Field(default=10, ge=1, le=100)
    gradient: float = Field(default=0.6, gt=0, le=1, allow_inf_nan=False)
    distance_threshold: float = Field(default=0.2, ge=0, le=2, allow_inf_nan=False)
    score_floor: float = Field(default=0.5, ge=0, le=1, allow_inf_nan=False)


class ScoredEntityCandidate(ContractModel):
    entity_id: str = Field(min_length=1)
    cosine_distance: float = Field(ge=0, le=2, allow_inf_nan=False)
    score: float | None = Field(default=None, ge=0, le=1, allow_inf_nan=False)
    raw_logit: float | None = Field(default=None, allow_inf_nan=False)


class GradientSelection(ContractModel):
    action: Literal["NEW", "LLM_SELECT"]
    reason: Literal[
        "NO_CANDIDATES",
        "DISTANCE_GATE",
        "LOW_RERANK_SCORE",
        "ALL_CANDIDATES_SELECTED",
        "GRADIENT_CUT",
    ]
    ranked_candidates: tuple[ScoredEntityCandidate, ...] = ()
    selected_entity_ids: tuple[str, ...] = ()


def sigmoid_rerank_logit(logit: float) -> float:
    """Map a single reranker logit to [0,1]; this does not calibrate identity probability."""
    if not math.isfinite(logit):
        raise ValueError("reranker logit must be finite")
    if logit >= 0:
        return 1.0 / (1.0 + math.exp(-logit))
    exponent = math.exp(logit)
    return exponent / (1.0 + exponent)


DEFAULT_SELECTION_POLICY = GradientSelectionPolicy()


def select_gradient_prefix(
    candidates: tuple[ScoredEntityCandidate, ...],
    policy: GradientSelectionPolicy = DEFAULT_SELECTION_POLICY,
) -> GradientSelection:
    """Select from at most top-k retrieved candidates, preserving input order for ties.

    Caller handles exact identity, bootstrap, scope filtering and vector retrieval.
    A NEW result may retain selected IDs for audit; it never authorizes a merge.
    """
    identities = [candidate.entity_id for candidate in candidates]
    if len(set(identities)) != len(identities):
        raise ValueError("duplicate candidate identity")
    if len(candidates) > policy.top_k:
        raise ValueError("candidate count exceeds top-k")
    if not candidates:
        return GradientSelection(action="NEW", reason="NO_CANDIDATES")
    if min(candidate.cosine_distance for candidate in candidates) > policy.distance_threshold:
        return GradientSelection(action="NEW", reason="DISTANCE_GATE", ranked_candidates=candidates)
    if any(candidate.score is None for candidate in candidates):
        raise ValueError("rerank score is required inside the distance gate")
    ranked = tuple(sorted(candidates, key=lambda candidate: candidate.score or 0.0, reverse=True))
    first_score = ranked[0].score
    assert first_score is not None
    if first_score < policy.score_floor:
        return GradientSelection(action="NEW", reason="LOW_RERANK_SCORE", ranked_candidates=ranked)
    selected = [ranked[0].entity_id]
    previous = first_score
    for candidate in ranked[1:]:
        score = candidate.score
        assert score is not None
        if score < previous * policy.gradient:
            break
        selected.append(candidate.entity_id)
        previous = score
    # BOOKRAG_V5_BUGFIX: upstream line 452 compares int with list, not their lengths.
    # Source revision and documented intent: ADR-0023 / gradient-er-v5-contract.md.
    all_selected = len(selected) == len(ranked)
    return GradientSelection(
        action="NEW" if all_selected else "LLM_SELECT",
        reason="ALL_CANDIDATES_SELECTED" if all_selected else "GRADIENT_CUT",
        ranked_candidates=ranked,
        selected_entity_ids=tuple(selected),
    )
