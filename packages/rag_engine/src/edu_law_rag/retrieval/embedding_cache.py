"""On-disk cache for passage embeddings that are recomputed identically at every start (F64).

The concept index of the HierarchicalRAG branch encodes the same concept texts each time the
runtime is built, which took about four minutes on CPU. ``CachedDocumentEmbedding`` stores the
matrix once and reads it back on later starts. The file name is a SHA-256 of the encoder identity
and of every input text, so a changed text, model, revision, device or library version computes
afresh. A matrix is stored only when float32 reproduces the encoder output bit for bit, and a file
that cannot be read or has the wrong shape is ignored, so a cached result always equals the
computed one.
"""

from __future__ import annotations

import hashlib
import json
import os
from collections.abc import Callable, Sequence
from pathlib import Path

import numpy as np

Vectors = tuple[tuple[float, ...], ...]


class CachedDocumentEmbedding:
    """Wraps ``embed_documents``; same call, same result, computed once per input."""

    def __init__(self, embed: Callable[[Sequence[str]], Vectors], identity: str,
                 folder: Path) -> None:
        self._embed = embed
        self._identity = identity
        self.folder = folder

    def path(self, texts: Sequence[str]) -> Path:
        payload = json.dumps({"identity": self._identity, "texts": list(texts)},
                             ensure_ascii=False, separators=(",", ":"))
        return self.folder / f"{hashlib.sha256(payload.encode('utf-8')).hexdigest()}.npy"

    def __call__(self, texts: Sequence[str]) -> Vectors:
        path = self.path(texts)
        cached = _read(path, len(texts))
        if cached is not None:
            return cached
        vectors = self._embed(texts)
        matrix: np.ndarray = np.asarray(vectors, dtype=np.float32)
        original: np.ndarray = np.asarray(vectors, dtype=np.float64)
        exact = (matrix.ndim == 2 and matrix.shape[0] == len(texts)
                 and bool(np.isfinite(matrix).all())
                 and np.array_equal(matrix.astype(np.float64), original))
        if exact:
            _write(path, matrix)
        return vectors


def _read(path: Path, rows: int) -> Vectors | None:
    try:
        matrix = np.load(path, allow_pickle=False)
    except (OSError, ValueError, EOFError):
        return None
    if (matrix.dtype != np.float32 or matrix.ndim != 2 or matrix.shape[0] != rows
            or not np.isfinite(matrix).all()):
        return None
    return tuple(tuple(float(value) for value in row) for row in matrix)


def _write(path: Path, matrix: np.ndarray) -> None:
    """Write to a temporary file and rename, so a reader never sees half a matrix. A folder that
    cannot be written only costs the speed-up."""
    temporary = path.with_name(f"{path.stem}.{os.getpid()}.tmp")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with temporary.open("wb") as handle:
            np.save(handle, matrix, allow_pickle=False)
        os.replace(temporary, path)
    except OSError:
        temporary.unlink(missing_ok=True)


__all__ = ["CachedDocumentEmbedding", "Vectors"]
