from __future__ import annotations

import hashlib
import json
from collections import OrderedDict
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import numpy as np

from edu_law_rag.retrieval.standard.embeddings import DenseEncoder


def stable_id(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest().upper()


def query_variants(question: str, plan: dict[str, Any]) -> list[str]:
    entities = " ".join(plan.get("entities", []))
    base = [question, *plan.get("subqueries", [])]
    return list(
        dict.fromkeys(
            " ".join(text.split())
            for text in [*base, *(f"{text} {entities}".strip() for text in base)]
        )
    )


class EmbeddingStore:
    """Static source vectors and bounded online query cache; never a benchmark lookup."""

    def __init__(self, path: Path, encoder: DenseEncoder | None = None) -> None:
        self.encoder = encoder
        self._queries: OrderedDict[str, Any] = OrderedDict()
        with np.load(path, allow_pickle=False) as data:
            self.manifest = json.loads(str(data["manifest"].item()))
            self._ids: dict[str, dict[str, int]] = {}
            self._vectors: dict[str, Any] = {}
            for name in ("families", "entities"):
                ids = [str(item) for item in data[f"ids__{name}"]]
                matrix = data[f"vectors__{name}"].astype(np.float32)
                if len(set(ids)) != len(ids) or matrix.shape != (len(ids), 1024):
                    raise ValueError("HierarchicalRAG embedding ID/dimension mismatch")
                if not np.isfinite(matrix).all() or not np.allclose(
                    np.linalg.norm(matrix, axis=1), 1.0, atol=0.002
                ):
                    raise ValueError("HierarchicalRAG embeddings must be finite and normalized")
                self._ids[name] = {item: i for i, item in enumerate(ids)}
                self._vectors[name] = matrix
            if encoder is None and "ids__queries" in data.files:
                for item, vector in zip(
                    data["ids__queries"], data["vectors__queries"], strict=True
                ):
                    self._queries[str(item)] = vector.astype(np.float32)

    def encode_queries(self, texts: Sequence[str]) -> None:
        requested = list(dict.fromkeys(texts))
        for text in requested:
            # Refresh hits so trimming below never evicts a vector this request needs.
            if stable_id(text) in self._queries:
                self._queries.move_to_end(stable_id(text))
        missing = [text for text in requested if stable_id(text) not in self._queries]
        if missing:
            if self.encoder is None:
                raise ValueError("Online query encoder is required for uncached questions")
            vectors = self.encoder.embed_documents(missing)
            if len(vectors) != len(missing):
                raise ValueError("Query encoder returned the wrong vector count")
            for text, vector in zip(missing, vectors, strict=True):
                matrix: Any = np.asarray(vector, dtype=np.float32)
                if matrix.shape != (1024,) or not np.isfinite(matrix).all():
                    raise ValueError("Invalid online query embedding")
                norm = float(np.linalg.norm(matrix))
                if norm <= 0:
                    raise ValueError("Online query embedding has zero norm")
                self._queries[stable_id(text)] = matrix / norm
        if self.encoder is not None:
            while len(self._queries) > 256:
                self._queries.popitem(last=False)

    def vector(self, collection: str, item_id: str) -> Any:
        if collection == "queries":
            return self._queries[item_id]
        return self._vectors[collection][self._ids[collection][item_id]]

    def matrix(self, collection: str, item_ids: list[str]) -> Any:
        return np.stack([self.vector(collection, item) for item in item_ids])
