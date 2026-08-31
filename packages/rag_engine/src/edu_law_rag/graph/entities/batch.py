from __future__ import annotations

import hashlib
from enum import StrEnum
from pathlib import Path
from typing import Literal

import yaml
from pydantic import Field, model_validator

from edu_law_rag.graph.entities.extraction import (
    ENTITY_EXTRACTION_PROMPT_VERSION_V4,
    ClosedEntityExtractionContext,
    EntityExtractionPass,
    load_closed_entity_extraction_contexts,
)
from edu_law_rag.retrieval.contracts import ContractModel


class GraphExtractionProviderV4(StrEnum):
    FPT_MARKETPLACE = "FPT_MARKETPLACE"


class ClosedEntityBatchConfig(ContractModel):
    schema_version: Literal["4.0"] = "4.0"
    clean_tree_path: Path
    canonical_entity_set_path: Path
    batch_path: Path
    manifest_path: Path
    smoke_report_path: Path
    smoke_context_ids: tuple[str, ...] = ()
    provider: GraphExtractionProviderV4
    model: Literal["DeepSeek-V4-Flash"]
    prompt_version: Literal["entity-extraction-v4-closed-coverage-deepseek-json"]
    max_targets_per_context: int = Field(default=12, ge=1, le=24)
    max_context_characters: int = Field(default=50_000, ge=1_000, le=50_000)
    max_output_tokens: int = Field(default=32_768, ge=1_024, le=200_000)
    timeout_seconds: float = Field(default=600, ge=1, le=1_800)
    max_concurrency: int = Field(default=1, ge=1, le=4)

    @model_validator(mode="after")
    def validate_smoke_ids(self) -> ClosedEntityBatchConfig:
        if self.smoke_context_ids and len(self.smoke_context_ids) != 6:
            raise ValueError("v4 smoke context IDs must be empty or contain six IDs")
        return self


class ClosedEntityBatchManifest(ContractModel):
    schema_version: str = "4.0"
    clean_tree_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    canonical_entity_set_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    config_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    batch_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    provider: GraphExtractionProviderV4
    model: str = Field(min_length=1)
    prompt_version: str = Field(min_length=1)
    context_count: int = Field(ge=2)
    provision_context_count: int = Field(ge=1)
    concept_context_count: int = Field(ge=1)
    provision_target_count: int = Field(ge=1)
    concept_target_count: int = Field(ge=1)
    max_targets_per_context: int = Field(ge=1, le=24)
    max_context_characters: int = Field(ge=1)
    recommended_smoke_context_ids: tuple[str, ...] = Field(min_length=6, max_length=6)


def _sha256_bytes(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def _sha256_file(path: Path) -> str:
    return _sha256_bytes(path.read_bytes())


def load_closed_entity_batch_config(path: Path) -> ClosedEntityBatchConfig:
    payload = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError("v4 entity extraction config must be a YAML object")
    config = ClosedEntityBatchConfig.model_validate(payload)
    if config.prompt_version != ENTITY_EXTRACTION_PROMPT_VERSION_V4:
        raise ValueError("v4 entity extraction config uses an unsupported prompt")
    return config


def _resolve(path: Path, repository_root: Path) -> Path:
    return path.resolve() if path.is_absolute() else (repository_root / path).resolve()


def _assert_output(path: Path, repository_root: Path) -> None:
    roots = (
        (repository_root / "data/graph_extraction").resolve(),
        (repository_root / "tmp").resolve(),
    )
    if not any(path.is_relative_to(root) for root in roots):
        raise ValueError("v4 entity outputs must use an approved artifact directory")


def _atomic_write(path: Path, content: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_bytes(content)
    temporary.replace(path)


def _recommended_smoke_ids(
    contexts: tuple[ClosedEntityExtractionContext, ...],
) -> tuple[str, ...]:
    selected: list[str] = []
    document_ids = sorted({context.document_id for context in contexts})
    if len(document_ids) != 3:
        raise ValueError("v4 smoke selection requires the three locked documents")
    for extraction_pass in EntityExtractionPass:
        for document_id in document_ids:
            matching = [
                context
                for context in contexts
                if context.extraction_pass is extraction_pass and context.document_id == document_id
            ]
            ranked = sorted(
                matching,
                key=lambda context: (
                    -len(context.target_node_ids),
                    context.context_id,
                ),
            )
            if not ranked:
                raise ValueError("every locked document needs a v4 smoke context")
            selected.append(ranked[0].context_id)
    return tuple(selected)


def prepare_closed_entity_extraction_batch(
    *, config_path: Path, repository_root: Path
) -> ClosedEntityBatchManifest:
    repository_root = repository_root.resolve()
    config_path = _resolve(config_path, repository_root)
    config = load_closed_entity_batch_config(config_path)
    clean_tree_path = _resolve(config.clean_tree_path, repository_root)
    canonical_path = _resolve(config.canonical_entity_set_path, repository_root)
    expected_tree = (repository_root / "data/processed/clean-tree.json").resolve()
    if clean_tree_path != expected_tree:
        raise ValueError("v4 entity extraction must use the published clean Tree")
    batch_path = _resolve(config.batch_path, repository_root)
    manifest_path = _resolve(config.manifest_path, repository_root)
    for output in (
        batch_path,
        manifest_path,
        _resolve(config.smoke_report_path, repository_root),
    ):
        _assert_output(output, repository_root)
    if len({batch_path, manifest_path}) != 2:
        raise ValueError("v4 batch and manifest paths must be distinct")
    contexts = load_closed_entity_extraction_contexts(
        clean_tree_path=clean_tree_path,
        canonical_entity_set_path=canonical_path,
        max_targets_per_context=config.max_targets_per_context,
        max_context_characters=config.max_context_characters,
    )
    batch_content = (
        "\n".join(context.model_dump_json(by_alias=True) for context in contexts) + "\n"
    ).encode()
    provision = tuple(
        context for context in contexts if context.extraction_pass is EntityExtractionPass.PROVISION
    )
    concept = tuple(
        context for context in contexts if context.extraction_pass is EntityExtractionPass.CONCEPT
    )
    recommended = (
        config.smoke_context_ids if config.smoke_context_ids else _recommended_smoke_ids(contexts)
    )
    manifest = ClosedEntityBatchManifest(
        clean_tree_sha256=_sha256_file(clean_tree_path),
        canonical_entity_set_sha256=_sha256_file(canonical_path),
        config_sha256=_sha256_file(config_path),
        batch_sha256=_sha256_bytes(batch_content),
        provider=config.provider,
        model=config.model,
        prompt_version=config.prompt_version,
        context_count=len(contexts),
        provision_context_count=len(provision),
        concept_context_count=len(concept),
        provision_target_count=sum(len(context.target_node_ids) for context in provision),
        concept_target_count=sum(len(context.target_node_ids) for context in concept),
        max_targets_per_context=config.max_targets_per_context,
        max_context_characters=max(
            sum(len(node.normalized_text) for node in context.nodes) for context in contexts
        ),
        recommended_smoke_context_ids=recommended,
    )
    _atomic_write(batch_path, batch_content)
    _atomic_write(
        manifest_path,
        (manifest.model_dump_json(indent=2, by_alias=True) + "\n").encode(),
    )
    return manifest


__all__ = [
    "ClosedEntityBatchConfig",
    "ClosedEntityBatchManifest",
    "load_closed_entity_batch_config",
    "prepare_closed_entity_extraction_batch",
]
