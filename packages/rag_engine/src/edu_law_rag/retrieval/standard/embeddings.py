from __future__ import annotations

import json
from collections.abc import Iterable, Sequence
from importlib import metadata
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


def _version(distribution: str) -> str:
    try:
        return metadata.version(distribution)
    except metadata.PackageNotFoundError:
        return "absent"


class SentenceTransformerDenseEncoder:
    def __init__(
        self,
        model_name: str,
        *,
        revision: str,
        dimension: int,
        query_prefix: str,
        passage_prefix: str,
        max_sequence_length: int | None = None,
        cache_dir: Path | None = None,
        device: str = "cpu",
        model: Any | None = None,
        batch_size: int | None = None,
    ) -> None:
        if dimension < 1:
            raise ValueError("dense embedding dimension must be positive")
        if max_sequence_length is not None and max_sequence_length < 1:
            raise ValueError("dense embedding max sequence length must be positive")
        self._model_name = model_name
        if batch_size is not None and batch_size < 1:
            raise ValueError("dense embedding batch size must be positive")
        self._batch_size = batch_size
        self._dimension = dimension
        self._query_prefix = query_prefix
        self._passage_prefix = passage_prefix
        self._revision = revision
        self._max_sequence_length = max_sequence_length
        if model is None:
            from sentence_transformers import SentenceTransformer

            model = SentenceTransformer(
                model_name,
                revision=revision,
                device=device,
                cache_folder=str(cache_dir) if cache_dir is not None else None,
                trust_remote_code=False,
                truncate_dim=None,
            )
        self._model = model
        if max_sequence_length is not None:
            self._model.max_seq_length = max_sequence_length
        dimension_getter = getattr(self._model, "get_embedding_dimension", None)
        actual_dimension = (
            dimension_getter()
            if dimension_getter is not None
            else self._model.get_sentence_embedding_dimension()
        )
        if actual_dimension != dimension:
            raise ValueError(
                f"dense embedding dimension mismatch: {actual_dimension} != {dimension}"
            )

    @property
    def model_name(self) -> str:
        return self._model_name

    @property
    def cache_identity(self) -> str:
        """F64: everything that can change a passage vector, as the key part of an on-disk cache
        of ``embed_documents`` (model and revision, prefix, length, batch, device and dtype,
        library versions)."""
        parameters = getattr(self._model, "parameters", None)
        first = next(iter(parameters()), None) if callable(parameters) else None
        identity = {
            "model": self._model_name,
            "revision": self._revision,
            "dimension": self._dimension,
            "passagePrefix": self._passage_prefix,
            "maxSequenceLength": self._max_sequence_length,
            "batchSize": self._batch_size,
            "device": str(getattr(self._model, "device", "unknown")),
            "dtype": str(getattr(first, "dtype", "unknown")),
            "libraries": {name: _version(name)
                          for name in ("torch", "transformers", "sentence-transformers")},
        }
        return json.dumps(identity, sort_keys=True)

    def embed_documents(self, texts: Sequence[str]) -> tuple[tuple[float, ...], ...]:
        return self._encode(tuple(self._prefixed(self._passage_prefix, text) for text in texts))

    def embed_query(self, query: str) -> tuple[float, ...]:
        vectors = self._encode((self._prefixed(self._query_prefix, query),))
        if len(vectors) != 1:
            raise ValueError("dense encoder returned an unexpected query vector count")
        return vectors[0]

    def _encode(self, texts: Sequence[str]) -> tuple[tuple[float, ...], ...]:
        if not texts or any(not text.strip() for text in texts):
            raise ValueError("dense embedding input must contain non-empty text")
        vectors = _vectors(
            self._model.encode(
                list(texts),
                normalize_embeddings=True,
                convert_to_numpy=True,
                show_progress_bar=False,
                **({"batch_size": self._batch_size} if self._batch_size is not None else {}),
            )
        )
        if any(len(vector) != self._dimension for vector in vectors):
            raise ValueError("dense encoder returned an unexpected embedding dimension")
        return vectors

    @staticmethod
    def _prefixed(prefix: str, text: str) -> str:
        normalized_prefix = prefix.rstrip()
        return text if not normalized_prefix else f"{normalized_prefix} {text}"


class FastEmbedDenseEncoder:
    """Legacy encoder retained only for archived schema-v1 indexes."""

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
    "SentenceTransformerDenseEncoder",
    "SparseEncoder",
]
