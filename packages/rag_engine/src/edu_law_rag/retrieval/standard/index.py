from __future__ import annotations

import hashlib
import json
import uuid
from collections.abc import Callable, Sequence
from enum import StrEnum
from pathlib import Path
from typing import Literal

import yaml
from pydantic import Field
from qdrant_client import QdrantClient, models

from edu_law_rag.retrieval.content import ContentStrategy, ContentUnit, load_content_units
from edu_law_rag.retrieval.contracts import ContractModel
from edu_law_rag.retrieval.standard.embeddings import (
    DenseEncoder,
    FastEmbedDenseEncoder,
    FastEmbedSparseEncoder,
    SentenceTransformerDenseEncoder,
    SparseEncoder,
)

DENSE_VECTOR_NAME = "dense"
LEXICAL_VECTOR_NAME = "lexical"
LOCKED_DOCUMENT_IDS = frozenset({"vnu_qd_3079_2010", "vnu_qd_5115_2014", "vnu_qd_3626_2022"})


class IndexStorage(StrEnum):
    QDRANT_LOCAL = "QDRANT_LOCAL"


class StandardIndexConfig(ContractModel):
    schema_version: str = "1.0"
    storage: IndexStorage = IndexStorage.QDRANT_LOCAL
    collection_name: str = Field(min_length=1)
    clean_tree_path: Path
    index_path: Path
    manifest_path: Path
    model_cache_path: Path | None = None
    dense_model_cache_path: Path | None = None
    sparse_model_cache_path: Path | None = None
    content_strategy: ContentStrategy
    dense_model: str = Field(min_length=1)
    dense_model_revision: str | None = Field(default=None, pattern=r"^[0-9a-f]{40}$")
    dense_dimension: int | None = Field(default=None, ge=1)
    dense_query_prefix: str = ""
    dense_passage_prefix: str = ""
    dense_max_sequence_length: int | None = Field(default=None, ge=1)
    sparse_model: str = Field(min_length=1)
    candidate_limit: int = Field(ge=1)
    top_k: int = Field(ge=1)
    dense_rrf_weight: float = Field(gt=0)
    lexical_rrf_weight: float = Field(gt=0)
    reranker: Literal["DISABLED"] = "DISABLED"


class IndexManifest(ContractModel):
    schema_version: str = "1.0"
    collection_name: str = Field(min_length=1)
    clean_tree_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    config_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    content_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    document_ids: tuple[str, ...] = Field(min_length=1)
    point_count: int = Field(ge=1)
    dense_dimension: int = Field(ge=1)
    dense_model: str = Field(min_length=1)
    dense_model_revision: str | None = None
    dense_query_prefix: str = ""
    dense_passage_prefix: str = ""
    dense_max_sequence_length: int | None = Field(default=None, ge=1)
    sparse_model: str = Field(min_length=1)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while chunk := stream.read(1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


def _content_sha256(units: Sequence[ContentUnit]) -> str:
    content = json.dumps(
        [unit.model_dump(mode="json", by_alias=True) for unit in units],
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


def stable_point_id(node_id: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"edu-law-chatbot:{node_id}"))


def load_index_config(path: Path) -> StandardIndexConfig:
    payload = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError("Standard index config must be a YAML object")
    return StandardIndexConfig.model_validate(payload)


def create_dense_encoder(
    config: StandardIndexConfig, resolve: Callable[[Path], Path]
) -> DenseEncoder:
    if config.dense_model_revision is None:
        if config.model_cache_path is None:
            raise ValueError("schema-v1 config requires modelCachePath")
        return FastEmbedDenseEncoder(
            config.dense_model, cache_dir=resolve(config.model_cache_path)
        )
    if config.dense_dimension is None:
        raise ValueError("schema-v2 config requires dense model dimension")
    return SentenceTransformerDenseEncoder(
        config.dense_model,
        revision=config.dense_model_revision,
        dimension=config.dense_dimension,
        query_prefix=config.dense_query_prefix,
        passage_prefix=config.dense_passage_prefix,
        max_sequence_length=config.dense_max_sequence_length,
        cache_dir=(
            resolve(config.dense_model_cache_path)
            if config.dense_model_cache_path is not None
            else None
        ),
    )


def create_sparse_encoder(
    config: StandardIndexConfig, resolve: Callable[[Path], Path]
) -> SparseEncoder:
    cache_path = config.sparse_model_cache_path or config.model_cache_path
    if cache_path is None:
        raise ValueError("retrieval config requires a sparse model cache path")
    return FastEmbedSparseEncoder(config.sparse_model, cache_dir=resolve(cache_path))


def build_local_index_from_config(*, config_path: Path, repository_root: Path) -> IndexManifest:
    config = load_index_config(config_path)

    def resolve(path: Path) -> Path:
        return path if path.is_absolute() else repository_root / path

    clean_tree_path = resolve(config.clean_tree_path)
    index_path = resolve(config.index_path)
    manifest_path = resolve(config.manifest_path)
    units = load_content_units(clean_tree_path, config.content_strategy)
    index_path.mkdir(parents=True, exist_ok=True)
    client = QdrantClient(path=str(index_path))
    try:
        manifest = build_content_index(
            client=client,
            collection_name=config.collection_name,
            units=units,
            dense_encoder=create_dense_encoder(config, resolve),
            sparse_encoder=create_sparse_encoder(config, resolve),
            clean_tree_sha256=sha256_file(clean_tree_path),
            config_sha256=sha256_file(config_path),
            manifest_schema_version=config.schema_version,
            dense_model_revision=config.dense_model_revision,
            dense_query_prefix=config.dense_query_prefix,
            dense_passage_prefix=config.dense_passage_prefix,
            dense_max_sequence_length=config.dense_max_sequence_length,
        )
        write_index_manifest(manifest_path, manifest)
        return manifest
    finally:
        client.close()


def build_content_index(
    *,
    client: QdrantClient,
    collection_name: str,
    units: Sequence[ContentUnit],
    dense_encoder: DenseEncoder,
    sparse_encoder: SparseEncoder,
    clean_tree_sha256: str,
    config_sha256: str,
    manifest_schema_version: str = "1.0",
    dense_model_revision: str | None = None,
    dense_query_prefix: str = "",
    dense_passage_prefix: str = "",
    dense_max_sequence_length: int | None = None,
) -> IndexManifest:
    if not units:
        raise ValueError("index build requires at least one content unit")
    document_ids = tuple(sorted({unit.document_id for unit in units}))
    if set(document_ids) != LOCKED_DOCUMENT_IDS:
        raise ValueError("Standard RAG index must contain the three locked documents")
    texts = tuple(unit.text for unit in units)
    dense_vectors = dense_encoder.embed_documents(texts)
    sparse_vectors = sparse_encoder.embed_documents(texts)
    if len(dense_vectors) != len(units) or len(sparse_vectors) != len(units):
        raise ValueError("encoder output count does not match content unit count")
    dense_dimension = len(dense_vectors[0])
    if dense_dimension < 1 or any(len(vector) != dense_dimension for vector in dense_vectors):
        raise ValueError("dense vectors must have one non-empty dimension")

    if client.collection_exists(collection_name):
        client.delete_collection(collection_name)
    client.create_collection(
        collection_name=collection_name,
        vectors_config={
            DENSE_VECTOR_NAME: models.VectorParams(
                size=dense_dimension, distance=models.Distance.COSINE
            )
        },
        sparse_vectors_config={
            LEXICAL_VECTOR_NAME: models.SparseVectorParams(modifier=models.Modifier.IDF)
        },
    )
    points = [
        models.PointStruct(
            id=stable_point_id(unit.node_id),
            vector={
                DENSE_VECTOR_NAME: list(dense_vector),
                LEXICAL_VECTOR_NAME: sparse_vector,
            },
            payload=unit.model_dump(mode="json", by_alias=True),
        )
        for unit, dense_vector, sparse_vector in zip(
            units, dense_vectors, sparse_vectors, strict=True
        )
    ]
    client.upsert(collection_name=collection_name, points=points, wait=True)
    point_count = client.count(collection_name=collection_name, exact=True).count
    if point_count != len(units):
        raise RuntimeError("Qdrant point count does not match indexed content")
    return IndexManifest(
        schema_version=manifest_schema_version,
        collection_name=collection_name,
        clean_tree_sha256=clean_tree_sha256,
        config_sha256=config_sha256,
        content_sha256=_content_sha256(units),
        document_ids=document_ids,
        point_count=point_count,
        dense_dimension=dense_dimension,
        dense_model=dense_encoder.model_name,
        dense_model_revision=dense_model_revision,
        dense_query_prefix=dense_query_prefix,
        dense_passage_prefix=dense_passage_prefix,
        dense_max_sequence_length=dense_max_sequence_length,
        sparse_model=sparse_encoder.model_name,
    )


def write_index_manifest(path: Path, manifest: IndexManifest) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = path.with_suffix(path.suffix + ".tmp")
    temporary_path.write_text(
        manifest.model_dump_json(indent=2, by_alias=True) + "\n", encoding="utf-8"
    )
    temporary_path.replace(path)


__all__ = [
    "DENSE_VECTOR_NAME",
    "LEXICAL_VECTOR_NAME",
    "LOCKED_DOCUMENT_IDS",
    "IndexManifest",
    "IndexStorage",
    "StandardIndexConfig",
    "build_content_index",
    "build_local_index_from_config",
    "create_dense_encoder",
    "create_sparse_encoder",
    "load_index_config",
    "sha256_file",
    "stable_point_id",
    "write_index_manifest",
]
