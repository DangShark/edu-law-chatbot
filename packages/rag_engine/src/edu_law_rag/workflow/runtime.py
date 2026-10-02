from __future__ import annotations

import asyncio
from collections.abc import Mapping
from contextlib import ExitStack
from dataclasses import dataclass
from pathlib import Path

import yaml
from qdrant_client import QdrantClient

from edu_law_rag.providers.query_factory import QueryProviders, build_query_providers
from edu_law_rag.providers.workflow import AsyncChatAdapter
from edu_law_rag.retrieval.bookrag.bundle import (
    MODEL_ID,
    MODEL_REVISION,
    BookRAGConfig,
    load_bundle,
)
from edu_law_rag.retrieval.bookrag.encoder import load_encoder
from edu_law_rag.retrieval.bookrag.operators import PaperStyleRetriever
from edu_law_rag.retrieval.bookrag.planner import QueryPlanner
from edu_law_rag.retrieval.bookrag.retriever import BookRAGRetriever
from edu_law_rag.retrieval.bookrag.vectors import EmbeddingStore
from edu_law_rag.retrieval.content import ContentStrategy, load_content_units
from edu_law_rag.retrieval.hybrid import HybridRetriever
from edu_law_rag.retrieval.sources import SourceResolver
from edu_law_rag.retrieval.standard.index import IndexManifest, create_sparse_encoder, sha256_file
from edu_law_rag.retrieval.standard.validation import validate_payloads, validate_standard_index
from edu_law_rag.workflow.engine import AdaptiveWorkflow

BOOKRAG_CONFIG = Path("configs/retrieval/bookrag-v1.yaml")
HYBRID_CONFIG = Path("configs/retrieval/standard-v1-3.yaml")


@dataclass
class WorkflowRuntime:
    workflow: AdaptiveWorkflow
    sources: SourceResolver
    resources: ExitStack

    def close(self) -> None:
        self.resources.close()


def load_bookrag_config(root: Path) -> BookRAGConfig:
    return BookRAGConfig.model_validate(
        yaml.safe_load((root / BOOKRAG_CONFIG).read_text(encoding="utf-8"))
    )


def bookrag_sources(root: Path) -> SourceResolver:
    config = load_bookrag_config(root)
    load_bundle(root, config)
    return SourceResolver(
        clean_tree_path=root / config.bundle_path / "citation-tree.json",
        repository_root=root,
        aggregate_articles=True,
    )


def build_workflow_runtime(root: Path, environment: Mapping[str, str]) -> WorkflowRuntime:
    with ExitStack() as resources:
        providers = resources.enter_context(build_query_providers(environment))
        return _build_runtime(root, providers, resources)


def _build_runtime(root: Path, providers: QueryProviders, resources: ExitStack) -> WorkflowRuntime:
    root = root.resolve()
    config = load_bookrag_config(root)
    records, allowed, bundle = load_bundle(root, config)
    hybrid_config = validate_standard_index(root, root / HYBRID_CONFIG)
    if (
        hybrid_config.dense_model != MODEL_ID
        or hybrid_config.dense_model_revision != MODEL_REVISION
        or hybrid_config.dense_dimension != 1024
        or hybrid_config.dense_query_prefix or hybrid_config.dense_passage_prefix
        or hybrid_config.dense_max_sequence_length != 2048
        or sha256_file(root / hybrid_config.clean_tree_path)
        != sha256_file(root / config.bundle_path / "citation-tree.json")
    ):
        raise ValueError("Hybrid and BookRAG must share the pinned embedding/tree contract")
    sources = SourceResolver(
        clean_tree_path=root / config.bundle_path / "citation-tree.json",
        repository_root=root,
        aggregate_articles=True,
    )
    with ExitStack() as retrieval_resources:
        encoder = load_encoder(root, config.model_cache_path)
        encoder_lock = asyncio.Lock()
        client = QdrantClient(path=str(root / hybrid_config.index_path))
        retrieval_resources.callback(client.close)
        manifest = IndexManifest.model_validate_json(
            (root / hybrid_config.manifest_path).read_text(encoding="utf-8")
        )
        if client.count(hybrid_config.collection_name, exact=True).count != manifest.point_count:
            raise ValueError("Hybrid index point count mismatch")
        validate_payloads(client, hybrid_config.collection_name, load_content_units(
            root / hybrid_config.clean_tree_path, ContentStrategy.ARTICLE_ONLY,
        ))
        hybrid = HybridRetriever(
            client=client, collection_name=hybrid_config.collection_name,
            dense_encoder=encoder,
            sparse_encoder=create_sparse_encoder(hybrid_config, lambda path: root / path),
            candidate_limit=hybrid_config.candidate_limit,
            dense_weight=hybrid_config.dense_rrf_weight,
            lexical_weight=hybrid_config.lexical_rrf_weight, lock=encoder_lock,
        )
        store = EmbeddingStore(root / config.bundle_path / "vectors.npz", encoder)
        operators = PaperStyleRetriever(records, allowed, bundle, store)
        retriever = BookRAGRetriever(
            operators, QueryPlanner(AsyncChatAdapter(providers.planner)),
            config.context_bytes, lock=encoder_lock,
        )
        workflow = AdaptiveWorkflow(
            provider=AsyncChatAdapter(providers.decision),
            reasoning_provider=AsyncChatAdapter(providers.fast),
            deep_reasoning_provider=AsyncChatAdapter(providers.deep),
            retriever=retriever,
            hybrid_retriever=hybrid,
            hybrid_context_bytes=config.context_bytes,
            sources=sources,
        )
        resources.callback(retrieval_resources.pop_all().close)
        return WorkflowRuntime(workflow=workflow, sources=sources, resources=resources.pop_all())


__all__ = [
    "BOOKRAG_CONFIG",
    "WorkflowRuntime",
    "build_workflow_runtime",
    "bookrag_sources",
    "load_bookrag_config",
]
