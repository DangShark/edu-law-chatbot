from __future__ import annotations

import math
import re
import unicodedata
from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence

from pydantic import Field

from edu_law_rag.content import ContentUnit
from edu_law_rag.contracts import ContractModel


def tokenize(text: str) -> tuple[str, ...]:
    normalized = unicodedata.normalize("NFC", text).casefold()
    return tuple(re.findall(r"\w+", normalized, flags=re.UNICODE))


class RankedHit(ContractModel):
    node_id: str = Field(min_length=1)
    rank: int = Field(ge=1)
    score: float = Field(allow_inf_nan=False)


class FusedHit(ContractModel):
    node_id: str = Field(min_length=1)
    score: float = Field(gt=0, allow_inf_nan=False)
    methods: tuple[str, ...] = Field(min_length=1)


class Bm25Index:
    def __init__(self, units: Sequence[ContentUnit], *, k1: float = 1.5, b: float = 0.75):
        if not units:
            raise ValueError("BM25 index requires at least one content unit")
        self._units = tuple(units)
        self._k1 = k1
        self._b = b
        self._tokens = tuple(tokenize(unit.text) for unit in units)
        self._term_frequencies = tuple(Counter(tokens) for tokens in self._tokens)
        self._average_length = sum(map(len, self._tokens)) / len(self._tokens)
        self._document_frequency = Counter(
            term for tokens in self._tokens for term in set(tokens)
        )

    def search(self, query: str, *, limit: int) -> tuple[RankedHit, ...]:
        if limit < 1:
            raise ValueError("limit must be at least one")
        query_terms = set(tokenize(query))
        scores: list[tuple[str, float]] = []
        document_count = len(self._units)
        for unit, tokens, frequencies in zip(
            self._units, self._tokens, self._term_frequencies, strict=True
        ):
            score = 0.0
            length_ratio = len(tokens) / self._average_length if self._average_length else 0.0
            for term in query_terms:
                frequency = frequencies.get(term, 0)
                if not frequency:
                    continue
                document_frequency = self._document_frequency[term]
                inverse_document_frequency = math.log(
                    1 + (document_count - document_frequency + 0.5) / (document_frequency + 0.5)
                )
                denominator = frequency + self._k1 * (
                    1 - self._b + self._b * length_ratio
                )
                score += inverse_document_frequency * frequency * (self._k1 + 1) / denominator
            if score > 0:
                scores.append((unit.node_id, score))
        scores.sort(key=lambda item: (-item[1], item[0]))
        return tuple(
            RankedHit(node_id=node_id, rank=rank, score=score)
            for rank, (node_id, score) in enumerate(scores[:limit], 1)
        )


class DenseIndex:
    def __init__(self, units: Sequence[ContentUnit], vectors: Sequence[Sequence[float]]) -> None:
        matrix = tuple(tuple(float(value) for value in vector) for vector in vectors)
        if len(matrix) != len(units) or not matrix or not matrix[0]:
            raise ValueError("dense vector matrix does not match content units")
        dimension = len(matrix[0])
        if any(len(vector) != dimension for vector in matrix):
            raise ValueError("dense document vectors must share one dimension")
        self._units = tuple(units)
        normalized: list[tuple[float, ...]] = []
        for vector in matrix:
            norm = math.sqrt(sum(value * value for value in vector))
            if norm == 0:
                raise ValueError("dense document vectors must be non-zero")
            normalized.append(tuple(value / norm for value in vector))
        self._vectors = tuple(normalized)

    def search(self, query_vector: Sequence[float], *, limit: int) -> tuple[RankedHit, ...]:
        if limit < 1:
            raise ValueError("limit must be at least one")
        query = tuple(float(value) for value in query_vector)
        if len(query) != len(self._vectors[0]):
            raise ValueError("query vector dimension does not match dense index")
        norm = math.sqrt(sum(value * value for value in query))
        if norm == 0:
            return ()
        normalized_query = tuple(value / norm for value in query)
        scores = tuple(
            sum(left * right for left, right in zip(vector, normalized_query, strict=True))
            for vector in self._vectors
        )
        ordered = sorted(
            range(len(self._units)),
            key=lambda position: (-float(scores[position]), self._units[position].node_id),
        )[:limit]
        return tuple(
            RankedHit(
                node_id=self._units[position].node_id,
                rank=rank,
                score=float(scores[position]),
            )
            for rank, position in enumerate(ordered, 1)
        )


def reciprocal_rank_fusion(
    rankings: Mapping[str, Sequence[str]],
    *,
    limit: int,
    rank_constant: int = 60,
    method_weights: Mapping[str, float] | None = None,
) -> tuple[FusedHit, ...]:
    if limit < 1 or rank_constant < 1:
        raise ValueError("limit and rank_constant must be positive")
    weights = method_weights or {method: 1.0 for method in rankings}
    if set(weights) != set(rankings) or any(weight <= 0 for weight in weights.values()):
        raise ValueError("RRF weights must be positive and cover every method")
    scores: defaultdict[str, float] = defaultdict(float)
    methods: defaultdict[str, list[str]] = defaultdict(list)
    for method, node_ids in rankings.items():
        for rank, node_id in enumerate(node_ids, 1):
            scores[node_id] += weights[method] / (rank_constant + rank)
            methods[node_id].append(method)
    ordered = sorted(scores, key=lambda node_id: (-scores[node_id], node_id))[:limit]
    return tuple(
        FusedHit(node_id=node_id, score=scores[node_id], methods=tuple(methods[node_id]))
        for node_id in ordered
    )


def token_overlap_rerank(
    query: str,
    candidates: Sequence[FusedHit],
    units: Sequence[ContentUnit],
    *,
    limit: int,
    overlap_weight: float = 0.25,
) -> tuple[FusedHit, ...]:
    if limit < 1 or not 0 <= overlap_weight <= 1:
        raise ValueError("invalid reranker limit or weight")
    if not candidates:
        return ()
    units_by_id = {unit.node_id: unit for unit in units}
    query_tokens = set(tokenize(query))
    max_fused_score = max(candidate.score for candidate in candidates)
    scored: list[tuple[FusedHit, float, int]] = []
    for original_rank, candidate in enumerate(candidates, 1):
        unit = units_by_id.get(candidate.node_id)
        if unit is None:
            raise ValueError(f"rerank candidate is absent from content units: {candidate.node_id}")
        content_tokens = set(tokenize(unit.text))
        union = query_tokens | content_tokens
        overlap = len(query_tokens & content_tokens) / len(union) if union else 0.0
        base_score = candidate.score / max_fused_score
        score = (1 - overlap_weight) * base_score + overlap_weight * overlap
        scored.append((candidate, score, original_rank))
    scored.sort(key=lambda item: (-item[1], item[2], item[0].node_id))
    return tuple(
        FusedHit(
            node_id=candidate.node_id,
            score=score,
            methods=(*candidate.methods, "RERANK"),
        )
        for candidate, score, _ in scored[:limit]
    )


__all__ = [
    "Bm25Index",
    "DenseIndex",
    "FusedHit",
    "RankedHit",
    "reciprocal_rank_fusion",
    "token_overlap_rerank",
    "tokenize",
]
