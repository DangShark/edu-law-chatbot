from __future__ import annotations

import math

import pytest
from edu_law_rag.graph.entities.gradient_selection import (
    ScoredEntityCandidate,
    select_gradient_prefix,
    sigmoid_rerank_logit,
)


def _scores(*scores: float, distance: float = 0.1) -> tuple[ScoredEntityCandidate, ...]:
    return tuple(
        ScoredEntityCandidate(entity_id=str(index), cosine_distance=distance, score=score)
        for index, score in enumerate(scores)
    )


@pytest.mark.parametrize(
    "scores, reason",
    [
        ((), "NO_CANDIDATES"),
        ((0.49, 0.1), "LOW_RERANK_SCORE"),
        ((0.9,), "ALL_CANDIDATES_SELECTED"),
        ((0.9, 0.8), "ALL_CANDIDATES_SELECTED"),
    ],
)
def test_new_entity_branches(scores: tuple[float, ...], reason: str) -> None:
    result = select_gradient_prefix(_scores(*scores))
    assert result.action == "NEW"
    assert result.reason == reason


def test_gradient_uses_previous_selected_score_not_first_score() -> None:
    result = select_gradient_prefix(_scores(0.9, 0.6, 0.4, 0.1))
    assert result.action == "LLM_SELECT"
    assert result.selected_entity_ids == ("0", "1", "2")


def test_singleton_after_cut_requires_llm_selection_like_author_code() -> None:
    result = select_gradient_prefix(_scores(0.9, 0.1))
    assert result.action == "LLM_SELECT"
    assert result.selected_entity_ids == ("0",)


def test_exact_threshold_is_inclusive_and_all_selected_is_new() -> None:
    result = select_gradient_prefix(_scores(1.0, 0.6))
    assert result.action == "NEW"
    assert result.reason == "ALL_CANDIDATES_SELECTED"
    assert result.selected_entity_ids == ("0", "1")


def test_distance_gate_uses_best_distance_not_per_candidate_filtering() -> None:
    assert select_gradient_prefix(_scores(0.9, 0.1, distance=0.21)).reason == "DISTANCE_GATE"
    candidates = (
        ScoredEntityCandidate(entity_id="near", cosine_distance=0.2, score=0.5),
        ScoredEntityCandidate(entity_id="far", cosine_distance=1.0, score=0.1),
    )
    result = select_gradient_prefix(candidates)
    assert result.action == "LLM_SELECT"
    assert len(result.ranked_candidates) == 2


def test_distance_gate_accepts_unscored_candidates_because_reranker_was_skipped() -> None:
    result = select_gradient_prefix(
        (ScoredEntityCandidate(entity_id="a", cosine_distance=0.21, score=None),)
    )
    assert result.action == "NEW"
    assert result.reason == "DISTANCE_GATE"


def test_unscored_candidate_inside_distance_gate_is_invalid() -> None:
    with pytest.raises(ValueError, match="rerank score"):
        select_gradient_prefix(
            (ScoredEntityCandidate(entity_id="a", cosine_distance=0.1, score=None),)
        )


def test_sorting_is_descending_with_stable_ties() -> None:
    candidates = _scores(0.1, 0.9, 0.9)
    result = select_gradient_prefix(candidates)
    assert result.selected_entity_ids == ("1", "2")
    assert tuple(candidate.entity_id for candidate in result.ranked_candidates) == ("1", "2", "0")
    assert candidates[0].entity_id == "0"  # Do not mutate caller data.


def test_rejects_duplicate_and_excess_candidates() -> None:
    candidate = _scores(0.8)[0]
    with pytest.raises(ValueError, match="duplicate"):
        select_gradient_prefix((candidate, candidate))
    with pytest.raises(ValueError, match="top-k"):
        select_gradient_prefix(_scores(*([0.8] * 11)))


@pytest.mark.parametrize("invalid", [-0.1, 1.1, math.nan, math.inf])
def test_rejects_raw_logit_or_invalid_normalized_score(invalid: float) -> None:
    with pytest.raises(ValueError):
        _scores(invalid)


@pytest.mark.parametrize("invalid", [math.nan, math.inf, -math.inf])
def test_sigmoid_rejects_nonfinite_provider_output(invalid: float) -> None:
    with pytest.raises(ValueError, match="finite"):
        sigmoid_rerank_logit(invalid)


def test_sigmoid_is_stable_for_extreme_logits() -> None:
    assert sigmoid_rerank_logit(0.0) == 0.5
    assert sigmoid_rerank_logit(1000) == 1.0
    assert sigmoid_rerank_logit(-1000) == 0.0
    assert sigmoid_rerank_logit(1.0) == pytest.approx(0.7310585786)
