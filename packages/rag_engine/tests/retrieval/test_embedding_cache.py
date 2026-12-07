"""F64: the concept-vector cache returns exactly what the encoder returns, and computes again
whenever the inputs, the encoder or the file are not the ones it was made from."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

import numpy as np
from edu_law_rag.retrieval.embedding_cache import CachedDocumentEmbedding, Vectors


class CountingEncoder:
    def __init__(self, dtype: type = np.float32) -> None:
        self.calls: list[tuple[str, ...]] = []
        self.dtype = dtype

    def __call__(self, texts: Sequence[str]) -> Vectors:
        self.calls.append(tuple(texts))
        rng = np.random.default_rng(len(self.calls) + sum(len(t) for t in texts))
        matrix = rng.standard_normal((len(texts), 4)).astype(self.dtype)
        return tuple(tuple(float(value) for value in row) for row in matrix)


TEXTS = ("Học phần tiên quyết", "Cảnh báo học vụ. Liên quan: điểm trung bình")


def test_a_second_start_reads_the_file_and_gets_the_same_bits(tmp_path: Path) -> None:
    first_encoder = CountingEncoder()
    computed = CachedDocumentEmbedding(first_encoder, "model@rev", tmp_path)(TEXTS)
    second_encoder = CountingEncoder()
    cached = CachedDocumentEmbedding(second_encoder, "model@rev", tmp_path)(TEXTS)

    assert len(first_encoder.calls) == 1
    assert second_encoder.calls == []
    assert cached == computed
    assert np.array_equal(np.asarray(cached).view(np.uint64), np.asarray(computed).view(np.uint64))


def test_other_texts_or_another_encoder_compute_again(tmp_path: Path) -> None:
    encoder = CountingEncoder()
    CachedDocumentEmbedding(encoder, "model@rev", tmp_path)(TEXTS)
    CachedDocumentEmbedding(encoder, "model@rev", tmp_path)((*TEXTS, "Thôi học"))
    CachedDocumentEmbedding(encoder, "model@other-revision", tmp_path)(TEXTS)

    assert len(encoder.calls) == 3
    assert len(list(tmp_path.glob("*.npy"))) == 3


def test_an_unreadable_or_wrong_file_is_ignored_and_replaced(tmp_path: Path) -> None:
    encoder = CountingEncoder()
    cache = CachedDocumentEmbedding(encoder, "model@rev", tmp_path)
    expected = cache(TEXTS)
    path = cache.path(TEXTS)

    path.write_bytes(b"not a numpy file")
    assert cache(TEXTS) is not None
    np.save(path, np.ones((5, 4), dtype=np.float32))  # wrong number of rows
    cache(TEXTS)
    np.save(path, np.full((2, 4), np.nan, dtype=np.float32))  # not finite
    again = cache(TEXTS)

    assert len(encoder.calls) == 4
    assert np.load(path).shape == (2, 4)
    assert len(again) == len(expected) == 2


def test_vectors_float32_cannot_hold_exactly_are_not_stored(tmp_path: Path) -> None:
    encoder = CountingEncoder(dtype=np.float64)
    cache = CachedDocumentEmbedding(encoder, "model@rev", tmp_path)
    first = cache(TEXTS)
    second = cache(TEXTS)

    assert len(encoder.calls) == 2
    assert first and second
    assert list(tmp_path.glob("*.npy")) == []
