from __future__ import annotations

import hashlib
from enum import StrEnum
from pathlib import Path
from typing import Literal

import yaml
from pydantic import Field

from edu_law_rag.entity_extraction import (
    ENTITY_EXTRACTION_PROMPT_VERSION,
    ExtractionContextKind,
    load_entity_extraction_contexts,
)
from edu_law_rag.retrieval.contracts import ContractModel


class GraphExtractionProvider(StrEnum):
    FPT_MARKETPLACE = "FPT_MARKETPLACE"


class EntityExtractionBatchConfig(ContractModel):
    schema_version: str = "1.0"
    clean_tree_path: Path
    batch_path: Path
    manifest_path: Path
    smoke_report_path: Path | None = None
    smoke_context_ids: tuple[str, ...] = ()
    provider: GraphExtractionProvider
    model: Literal["DeepSeek-V4-Flash"]
    prompt_version: Literal["entity-extraction-v3-deepseek-json"]


class EntityExtractionBatchManifest(ContractModel):
    schema_version: str = "1.0"
    clean_tree_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    config_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    batch_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    provider: GraphExtractionProvider
    model: str = Field(min_length=1)
    prompt_version: str = Field(min_length=1)
    context_count: int = Field(ge=1)
    document_context_count: int = Field(ge=1)
    article_context_count: int = Field(ge=1)
    total_context_characters: int = Field(ge=1)
    max_context_characters: int = Field(ge=1, le=50_000)


def _sha256_bytes(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def _sha256_file(path: Path) -> str:
    return _sha256_bytes(path.read_bytes())


def load_entity_batch_config(path: Path) -> EntityExtractionBatchConfig:
    payload = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError("entity extraction config must be a YAML object")
    config = EntityExtractionBatchConfig.model_validate(payload)
    if config.prompt_version != ENTITY_EXTRACTION_PROMPT_VERSION:
        raise ValueError("entity extraction config uses an unsupported prompt version")
    return config


def prepare_entity_extraction_batch(
    *, config_path: Path, repository_root: Path
) -> EntityExtractionBatchManifest:
    config = load_entity_batch_config(config_path)

    def resolve(path: Path) -> Path:
        return path.resolve() if path.is_absolute() else (repository_root / path).resolve()

    clean_tree_path = resolve(config.clean_tree_path)
    expected_clean_tree = (repository_root / "data/processed/clean-tree.json").resolve()
    if clean_tree_path != expected_clean_tree:
        raise ValueError("entity extraction must use data/processed/clean-tree.json")
    batch_path = resolve(config.batch_path)
    manifest_path = resolve(config.manifest_path)
    approved_output_roots = (
        (repository_root / "data/graph_extraction").resolve(),
        (repository_root / "tmp").resolve(),
    )
    if batch_path == manifest_path or any(
        not any(output.is_relative_to(root) for root in approved_output_roots)
        for output in (batch_path, manifest_path)
    ):
        raise ValueError(
            "entity extraction outputs must use distinct approved artifact directories"
        )

    contexts = load_entity_extraction_contexts(clean_tree_path)
    batch_content = (
        "\n".join(context.model_dump_json(by_alias=True) for context in contexts) + "\n"
    ).encode()
    character_counts = tuple(
        sum(len(node.normalized_text) for node in context.nodes) for context in contexts
    )
    manifest = EntityExtractionBatchManifest(
        clean_tree_sha256=_sha256_file(clean_tree_path),
        config_sha256=_sha256_file(config_path),
        batch_sha256=_sha256_bytes(batch_content),
        provider=config.provider,
        model=config.model,
        prompt_version=config.prompt_version,
        context_count=len(contexts),
        document_context_count=sum(
            context.context_kind is ExtractionContextKind.DOCUMENT for context in contexts
        ),
        article_context_count=sum(
            context.context_kind is ExtractionContextKind.ARTICLE for context in contexts
        ),
        total_context_characters=sum(character_counts),
        max_context_characters=max(character_counts),
    )
    _atomic_write_bytes(batch_path, batch_content)
    _atomic_write_bytes(
        manifest_path,
        (manifest.model_dump_json(indent=2, by_alias=True) + "\n").encode(),
    )
    return manifest


def _atomic_write_bytes(path: Path, content: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = path.with_suffix(path.suffix + ".tmp")
    temporary_path.write_bytes(content)
    temporary_path.replace(path)


__all__ = [
    "EntityExtractionBatchConfig",
    "EntityExtractionBatchManifest",
    "GraphExtractionProvider",
    "load_entity_batch_config",
    "prepare_entity_extraction_batch",
]
