from __future__ import annotations

from collections.abc import Mapping
from contextlib import ExitStack
from dataclasses import dataclass
from pathlib import Path

import yaml

from edu_law_rag.providers.chat import DeepSeekChatSettings, DeepSeekOpenAIChatClient
from edu_law_rag.providers.workflow import AsyncChatAdapter
from edu_law_rag.retrieval.bookrag.bundle import BookRAGConfig, load_bundle
from edu_law_rag.retrieval.bookrag.encoder import load_encoder
from edu_law_rag.retrieval.bookrag.operators import PaperStyleRetriever
from edu_law_rag.retrieval.bookrag.planner import FPTPlannerProvider, QueryPlanner
from edu_law_rag.retrieval.bookrag.retriever import BookRAGRetriever
from edu_law_rag.retrieval.bookrag.vectors import EmbeddingStore
from edu_law_rag.retrieval.sources import SourceResolver
from edu_law_rag.workflow.engine import AdaptiveWorkflow

BOOKRAG_CONFIG = Path("configs/retrieval/bookrag-v1.yaml")
WORKFLOW_DECISION_MAX_OUTPUT_TOKENS = 8192
WORKFLOW_REASONING_MAX_OUTPUT_TOKENS = 65_536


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
        aggregate_articles=False,
    )


def build_workflow_runtime(root: Path, environment: Mapping[str, str]) -> WorkflowRuntime:
    decision_settings = DeepSeekChatSettings.from_mapping(
        environment, max_tokens=WORKFLOW_DECISION_MAX_OUTPUT_TOKENS
    )
    reasoning_settings = DeepSeekChatSettings.from_mapping(
        environment,
        max_tokens=WORKFLOW_REASONING_MAX_OUTPUT_TOKENS,
        thinking="enabled",
        reasoning_effort="high",
    )
    root = root.resolve()
    config = load_bookrag_config(root)
    records, allowed, bundle = load_bundle(root, config)
    sources = SourceResolver(
        clean_tree_path=root / config.bundle_path / "citation-tree.json",
        repository_root=root,
        aggregate_articles=False,
    )
    with ExitStack() as resources:
        planner_provider = FPTPlannerProvider(environment)
        resources.callback(planner_provider.close)
        decision_provider = DeepSeekOpenAIChatClient(decision_settings)
        resources.callback(decision_provider.close)
        reasoning_provider = DeepSeekOpenAIChatClient(reasoning_settings)
        resources.callback(reasoning_provider.close)
        encoder = load_encoder(root, config.model_cache_path)
        store = EmbeddingStore(root / config.bundle_path / "vectors.npz", encoder)
        operators = PaperStyleRetriever(records, allowed, bundle, store)
        retriever = BookRAGRetriever(
            operators, QueryPlanner(planner_provider), config.context_bytes
        )
        workflow = AdaptiveWorkflow(
            provider=AsyncChatAdapter(decision_provider),
            reasoning_provider=AsyncChatAdapter(decision_provider),
            deep_reasoning_provider=AsyncChatAdapter(reasoning_provider),
            retriever=retriever,
            sources=sources,
        )
        return WorkflowRuntime(workflow=workflow, sources=sources, resources=resources.pop_all())


__all__ = [
    "BOOKRAG_CONFIG",
    "WorkflowRuntime",
    "build_workflow_runtime",
    "bookrag_sources",
    "load_bookrag_config",
    "WORKFLOW_DECISION_MAX_OUTPUT_TOKENS",
    "WORKFLOW_REASONING_MAX_OUTPUT_TOKENS",
]
