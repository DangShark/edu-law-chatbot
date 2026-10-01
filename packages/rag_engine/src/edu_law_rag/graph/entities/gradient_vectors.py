"""BOOKRAG_V5_EXPERIMENT: deterministic cosine retrieval, independent of model libraries."""

from __future__ import annotations

import math


def cosine_distance(left: tuple[float, ...], right: tuple[float, ...]) -> float:
    if not left or len(left) != len(right):
        raise ValueError("embedding dimensions differ or are empty")
    if any(not math.isfinite(x) for x in (*left, *right)):
        raise ValueError("embedding values must be finite")
    left_norm = math.sqrt(sum(x * x for x in left))
    right_norm = math.sqrt(sum(x * x for x in right))
    if left_norm == 0 or right_norm == 0:
        raise ValueError("zero embedding norm")
    similarity = sum(x * y for x, y in zip(left, right, strict=True)) / (left_norm * right_norm)
    return min(2.0, max(0.0, 1.0 - similarity))


def nearest_vectors(
    query: tuple[float, ...],
    candidates: tuple[tuple[str, tuple[float, ...]], ...],
    top_k: int,
) -> tuple[tuple[str, float], ...]:
    if top_k < 1:
        raise ValueError("top-k must be positive")
    identities = [identity for identity, _ in candidates]
    if len(set(identities)) != len(identities):
        raise ValueError("duplicate vector identity")
    distances = tuple((identity, cosine_distance(query, vector)) for identity, vector in candidates)
    return tuple(sorted(distances, key=lambda item: item[1])[:top_k])
