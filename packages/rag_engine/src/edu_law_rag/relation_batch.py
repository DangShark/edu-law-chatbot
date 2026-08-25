from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Literal

import yaml
from pydantic import Field

from edu_law_rag.contracts import ContractModel
from edu_law_rag.entity_batch import GraphExtractionProvider
from edu_law_rag.relation_extraction import (
    RELATION_EXTRACTION_PROMPT_VERSION,
    load_relation_extraction_contexts,
)


class RelationExtractionBatchConfig(ContractModel):
    schema_version: str = "1.0"
    clean_tree_path: Path
    entity_candidates_path: Path
    batch_path: Path
    manifest_path: Path
    smoke_report_path: Path | None = None
    smoke_context_ids: tuple[str, ...] = ()
    provider: GraphExtractionProvider
    model: Literal["DeepSeek-V4-Flash"]
    prompt_version: Literal["relation-extraction-v5-deepseek-json"]
    max_context_characters: int = Field(default=450_000, ge=100_000, le=500_000)
    max_output_tokens: int = Field(default=100_000, ge=8192, le=200_000)
    timeout_seconds: float = Field(default=600, gt=0, le=600)


class RelationExtractionBatchManifest(ContractModel):
    schema_version: str = "1.0"
    clean_tree_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    entity_candidates_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    config_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    batch_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    provider: GraphExtractionProvider
    model: str = Field(min_length=1)
    prompt_version: str = Field(min_length=1)
    context_count: int = Field(ge=1)
    decision_body_context_count: int = Field(ge=1)
    article_context_count: int = Field(ge=1)
    total_context_characters: int = Field(ge=1)
    max_context_characters: int = Field(ge=1, le=500_000)
    max_output_tokens: int = Field(ge=8192, le=200_000)
    timeout_seconds: float = Field(gt=0, le=600)


def _sha256_bytes(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def _sha256_file(path: Path) -> str:
    return _sha256_bytes(path.read_bytes())


def load_relation_batch_config(path: Path) -> RelationExtractionBatchConfig:
    payload = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError("relation extraction config must be a YAML object")
    config = RelationExtractionBatchConfig.model_validate(payload)
    if config.prompt_version != RELATION_EXTRACTION_PROMPT_VERSION:
        raise ValueError("relation extraction config uses an unsupported prompt version")
    return config


def prepare_relation_extraction_batch(
    *, config_path: Path, repository_root: Path
) -> RelationExtractionBatchManifest:
    repository_root = repository_root.resolve()
    config_path = _resolve(config_path, repository_root)
    config = load_relation_batch_config(config_path)
    clean_tree_path = _resolve(config.clean_tree_path, repository_root)
    entity_candidates_path = _resolve(config.entity_candidates_path, repository_root)
    if clean_tree_path != (repository_root / "data/processed/clean-tree.json").resolve():
        raise ValueError("relation extraction must use data/processed/clean-tree.json")
    if entity_candidates_path != (
        repository_root / "data/graph_extraction/entity-candidates-v3.json"
    ).resolve():
        raise ValueError("relation extraction must use the validated T25 candidate set")

    batch_path = _resolve(config.batch_path, repository_root)
    manifest_path = _resolve(config.manifest_path, repository_root)
    _assert_distinct_artifact_paths(
        (batch_path, manifest_path), repository_root=repository_root
    )
    contexts = load_relation_extraction_contexts(
        clean_tree_path=clean_tree_path,
        entity_candidates_path=entity_candidates_path,
        max_context_characters=config.max_context_characters,
    )
    batch_content = (
        "\n".join(context.model_dump_json(by_alias=True) for context in contexts) + "\n"
    ).encode()
    character_counts = tuple(
        len(context.model_dump_json(by_alias=True)) for context in contexts
    )
    manifest = RelationExtractionBatchManifest(
        clean_tree_sha256=_sha256_file(clean_tree_path),
        entity_candidates_sha256=_sha256_file(entity_candidates_path),
        config_sha256=_sha256_file(config_path),
        batch_sha256=_sha256_bytes(batch_content),
        provider=config.provider,
        model=config.model,
        prompt_version=config.prompt_version,
        context_count=len(contexts),
        decision_body_context_count=sum(
            context.context_id.endswith(":decision_body") for context in contexts
        ),
        article_context_count=sum(
            not context.context_id.endswith(":decision_body") for context in contexts
        ),
        total_context_characters=sum(character_counts),
        max_context_characters=max(character_counts),
        max_output_tokens=config.max_output_tokens,
        timeout_seconds=config.timeout_seconds,
    )
    _atomic_write(batch_path, batch_content)
    _atomic_write(
        manifest_path,
        (manifest.model_dump_json(indent=2, by_alias=True) + "\n").encode(),
    )
    return manifest


def _resolve(path: Path, repository_root: Path) -> Path:
    return path.resolve() if path.is_absolute() else (repository_root / path).resolve()


def _assert_distinct_artifact_paths(
    paths: tuple[Path, ...], *, repository_root: Path
) -> None:
    approved_roots = (
        (repository_root / "data/graph_extraction").resolve(),
        (repository_root / "tmp").resolve(),
    )
    if len(paths) != len(set(paths)) or any(
        not any(path.is_relative_to(root) for root in approved_roots) for path in paths
    ):
        raise ValueError(
            "relation extraction outputs must use distinct approved artifact directories"
        )


def _atomic_write(path: Path, content: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = path.with_suffix(path.suffix + ".tmp")
    temporary_path.write_bytes(content)
    temporary_path.replace(path)


__all__ = [
    "RelationExtractionBatchConfig",
    "RelationExtractionBatchManifest",
    "load_relation_batch_config",
    "prepare_relation_extraction_batch",
]
