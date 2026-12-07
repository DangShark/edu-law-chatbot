from __future__ import annotations

from typing import Any

import numpy as np
import pytest
from edu_law_rag.retrieval.standard.embeddings import SentenceTransformerDenseEncoder


class FakeSentenceTransformer:
    def __init__(self, dimension: int = 3) -> None:
        self.dimension = dimension
        self.max_seq_length: int | None = None
        self.encoded: list[list[str]] = []

    def get_sentence_embedding_dimension(self) -> int:
        return self.dimension

    def encode(self, texts: list[str], **_: Any) -> np.ndarray:
        self.encoded.append(texts)
        return np.asarray([[1.0, 0.0, 0.0] for _ in texts], dtype=np.float32)


def test_sentence_transformer_encoder_applies_e5_prefixes() -> None:
    model = FakeSentenceTransformer()
    encoder = SentenceTransformerDenseEncoder(
        "fixture-model",
        revision="0" * 40,
        dimension=3,
        query_prefix="query: ",
        passage_prefix="passage: ",
        model=model,
    )

    assert encoder.embed_documents(("Điều kiện tốt nghiệp",)) == ((1.0, 0.0, 0.0),)
    assert encoder.embed_query("Khi nào được tốt nghiệp?") == (1.0, 0.0, 0.0)
    assert model.encoded == [
        ["passage: Điều kiện tốt nghiệp"],
        ["query: Khi nào được tốt nghiệp?"],
    ]


def test_sentence_transformer_encoder_rejects_unexpected_dimension() -> None:
    with pytest.raises(ValueError, match="dimension mismatch"):
        SentenceTransformerDenseEncoder(
            "fixture-model",
            revision="0" * 40,
            dimension=768,
            query_prefix="query: ",
            passage_prefix="passage: ",
            model=FakeSentenceTransformer(),
        )


def test_sentence_transformer_encoder_supports_no_prefix_and_locks_max_length() -> None:
    model = FakeSentenceTransformer()
    encoder = SentenceTransformerDenseEncoder(
        "AITeamVN/Vietnamese_Embedding",
        revision="d" * 40,
        dimension=3,
        query_prefix="",
        passage_prefix="",
        max_sequence_length=2048,
        model=model,
    )

    encoder.embed_documents(("Điều kiện tốt nghiệp",))
    encoder.embed_query("Khi nào được tốt nghiệp?")

    assert model.max_seq_length == 2048
    assert model.encoded == [
        ["Điều kiện tốt nghiệp"],
        ["Khi nào được tốt nghiệp?"],
    ]


def test_cache_identity_changes_with_anything_that_changes_a_vector() -> None:
    def identity(**changes: Any) -> str:
        settings: dict[str, Any] = {"revision": "d" * 40, "passage_prefix": "", "batch_size": 4,
                                    "max_sequence_length": 2048}
        settings.update(changes)
        return SentenceTransformerDenseEncoder(
            "AITeamVN/Vietnamese_Embedding", dimension=3, query_prefix="",
            model=FakeSentenceTransformer(), **settings).cache_identity

    base = identity()
    assert identity() == base
    assert identity(revision="e" * 40) != base
    assert identity(batch_size=8) != base
    assert identity(passage_prefix="passage: ") != base
    assert identity(max_sequence_length=512) != base
    assert '"torch"' in base and '"sentence-transformers"' in base
