from __future__ import annotations

from collections.abc import Iterable, Sequence
from pathlib import Path
from typing import Any, Protocol

from fastembed import SparseTextEmbedding, TextEmbedding
from qdrant_client.models import SparseVector


class DenseEncoder(Protocol):
    @property
    def model_name(self) -> str: ...

    def embed_documents(self, texts: Sequence[str]) -> tuple[tuple[float, ...], ...]: ...

    def embed_query(self, query: str) -> tuple[float, ...]: ...


class SparseEncoder(Protocol):
    @property
    def model_name(self) -> str: ...

    def embed_documents(self, texts: Sequence[str]) -> tuple[SparseVector, ...]: ...

    def embed_query(self, query: str) -> SparseVector: ...


def _vectors(values: Iterable[Any]) -> tuple[tuple[float, ...], ...]:
    return tuple(tuple(float(item) for item in value) for value in values)


class FastEmbedDenseEncoder:
    def __init__(self, model_name: str, *, cache_dir: Path | None = None) -> None:
        self._model_name = model_name
        self._model = TextEmbedding(
            model_name=model_name,
            cache_dir=str(cache_dir) if cache_dir is not None else None,
        )

    @property
    def model_name(self) -> str:
        return self._model_name

    def embed_documents(self, texts: Sequence[str]) -> tuple[tuple[float, ...], ...]:
        return _vectors(self._model.embed(texts))

    def embed_query(self, query: str) -> tuple[float, ...]:
        vectors = _vectors(self._model.query_embed(query))
        if len(vectors) != 1:
            raise ValueError("dense encoder returned an unexpected query vector count")
        return vectors[0]


class FastEmbedSparseEncoder:
    def __init__(self, model_name: str = "Qdrant/bm25", *, cache_dir: Path | None = None):
        self._model_name = model_name
        self._model = SparseTextEmbedding(
            model_name=model_name,
            cache_dir=str(cache_dir) if cache_dir is not None else None,
        )

    @property
    def model_name(self) -> str:
        return self._model_name

    def embed_documents(self, texts: Sequence[str]) -> tuple[SparseVector, ...]:
        return tuple(
            SparseVector(indices=value.indices.tolist(), values=value.values.tolist())
            for value in self._model.embed(texts)
        )

    def embed_query(self, query: str) -> SparseVector:
        vectors = self.embed_documents((query,))
        if len(vectors) != 1:
            raise ValueError("sparse encoder returned an unexpected query vector count")
        return vectors[0]


__all__ = [
    "DenseEncoder",
    "FastEmbedDenseEncoder",
    "FastEmbedSparseEncoder",
    "SparseEncoder",
]
