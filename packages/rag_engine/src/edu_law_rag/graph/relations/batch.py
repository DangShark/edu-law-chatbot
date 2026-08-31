from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Literal, Self

import yaml
from pydantic import Field, model_validator

from edu_law_rag.entity_batch import GraphExtractionProvider
from edu_law_rag.graph.models import load_entity_graph
from edu_law_rag.graph.relations.extraction import (
    RELATION_EXTRACTION_PROMPT_VERSION,
    RELATION_EXTRACTION_PROMPT_VERSION_V2,
    RELATION_EXTRACTION_PROMPT_VERSION_V3,
    SUPPORTED_RELATION_EXTRACTION_PROMPT_VERSIONS,
    RelationExtractionContext,
    build_relation_repair_contexts,
    load_relation_extraction_contexts,
    load_relation_extraction_contexts_v2,
)
from edu_law_rag.graph.relations.selective_repair import (
    build_selective_relation_repair_contexts,
    load_selective_relation_repair_cases,
)
from edu_law_rag.retrieval.contracts import ContractModel


class RelationExtractionBatchConfig(ContractModel):
    schema_version: str = "1.0"
    clean_tree_path: Path
    entity_candidates_path: Path | None = None
    canonical_entity_set_path: Path | None = None
    source_graph_path: Path | None = None
    source_context_batch_path: Path | None = None
    selective_repair_cases_path: Path | None = None
    repair_target_mode: Literal["ALL_GAPS", "MISSING_PROVISION_OWNERSHIP", "SELECTIVE_CASES"] = (
        "ALL_GAPS"
    )
    batch_path: Path
    manifest_path: Path
    smoke_report_path: Path | None = None
    full_report_path: Path | None = None
    smoke_context_ids: tuple[str, ...] = ()
    provider: GraphExtractionProvider
    model: Literal["DeepSeek-V4-Flash"]
    prompt_version: str
    max_context_characters: int = Field(default=450_000, ge=100_000, le=500_000)
    max_local_entities_per_context: int | None = Field(default=None, ge=8, le=1024)
    max_concept_provision_pairs_per_context: int | None = Field(default=None, ge=1, le=1_048_576)
    max_nodes_per_context: int | None = Field(default=None, ge=2, le=768)
    max_node_provision_product_per_context: int | None = Field(default=None, ge=1, le=786_432)
    max_output_tokens: int = Field(default=100_000, ge=8192, le=200_000)
    timeout_seconds: float = Field(default=600, gt=0, le=600)
    max_concurrency: int = Field(default=1, ge=1, le=4)

    @property
    def entity_source_path(self) -> Path:
        if self.canonical_entity_set_path is not None:
            return self.canonical_entity_set_path
        if self.entity_candidates_path is None:
            raise ValueError("relation extraction requires one entity source path")
        return self.entity_candidates_path

    @model_validator(mode="after")
    def validate_versioned_source(self) -> Self:
        has_candidates = self.entity_candidates_path is not None
        has_canonical = self.canonical_entity_set_path is not None
        if has_candidates == has_canonical:
            raise ValueError("relation extraction requires exactly one entity source")
        if self.prompt_version not in SUPPORTED_RELATION_EXTRACTION_PROMPT_VERSIONS:
            raise ValueError("relation extraction prompt version is not supported")
        if self.schema_version == "1.0":
            if not has_candidates or self.prompt_version != RELATION_EXTRACTION_PROMPT_VERSION:
                raise ValueError("relation extraction v1 requires candidate entities and v1 prompt")
        elif self.schema_version == "2.0":
            if not has_canonical or self.prompt_version not in {
                RELATION_EXTRACTION_PROMPT_VERSION_V2,
                RELATION_EXTRACTION_PROMPT_VERSION_V3,
            }:
                raise ValueError("relation extraction v2 requires canonical entities")
            is_repair = self.prompt_version == RELATION_EXTRACTION_PROMPT_VERSION_V3
            is_selective = self.repair_target_mode == "SELECTIVE_CASES"
            has_repair_sources = self.source_graph_path is not None and (
                (is_selective and self.selective_repair_cases_path is not None)
                or (not is_selective and self.source_context_batch_path is not None)
            )
            if is_repair != has_repair_sources:
                raise ValueError("relation repair prompt requires graph and source context batch")
            if not is_repair and self.repair_target_mode != "ALL_GAPS":
                raise ValueError("repair target mode requires relation repair sources")
            if is_selective:
                if self.source_context_batch_path is not None or self.full_report_path is None:
                    raise ValueError(
                        "selective relation repair requires cases and full report only"
                    )
            elif self.selective_repair_cases_path is not None:
                raise ValueError("selective repair cases require SELECTIVE_CASES mode")
        else:
            raise ValueError("unsupported relation extraction schema version")
        return self


class RelationExtractionBatchManifest(ContractModel):
    schema_version: str = "1.0"
    clean_tree_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    entity_candidates_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    canonical_entity_set_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    source_graph_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    source_context_batch_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    selective_repair_cases_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    repair_target_mode: Literal["ALL_GAPS", "MISSING_PROVISION_OWNERSHIP", "SELECTIVE_CASES"] = (
        "ALL_GAPS"
    )
    config_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    batch_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    provider: GraphExtractionProvider
    model: str = Field(min_length=1)
    prompt_version: str = Field(min_length=1)
    context_count: int = Field(ge=1)
    decision_body_context_count: int = Field(ge=0)
    article_context_count: int = Field(ge=1)
    total_context_characters: int = Field(ge=1)
    max_context_characters: int = Field(ge=1, le=500_000)
    max_local_entities_per_context: int | None = Field(default=None, ge=8, le=1024)
    max_concept_provision_pairs_per_context: int | None = Field(default=None, ge=1, le=1_048_576)
    max_nodes_per_context: int | None = Field(default=None, ge=2, le=768)
    max_node_provision_product_per_context: int | None = Field(default=None, ge=1, le=786_432)
    max_output_tokens: int = Field(ge=8192, le=200_000)
    timeout_seconds: float = Field(gt=0, le=600)

    @property
    def entity_source_sha256(self) -> str:
        value = self.canonical_entity_set_sha256 or self.entity_candidates_sha256
        if value is None:
            raise ValueError("relation manifest requires one entity source hash")
        return value

    @model_validator(mode="after")
    def validate_entity_source_hash(self) -> Self:
        has_candidates = self.entity_candidates_sha256 is not None
        has_canonical = self.canonical_entity_set_sha256 is not None
        if has_candidates == has_canonical:
            raise ValueError("relation manifest requires exactly one entity source hash")
        if self.schema_version == "1.0" and not has_candidates:
            raise ValueError("relation manifest v1 requires entityCandidatesSha256")
        if self.schema_version == "2.0" and not has_canonical:
            raise ValueError("relation manifest v2 requires canonicalEntitySetSha256")
        has_graph = self.source_graph_sha256 is not None
        has_contexts = self.source_context_batch_sha256 is not None
        has_selective_cases = self.selective_repair_cases_sha256 is not None
        if has_contexts and has_selective_cases:
            raise ValueError("relation repair manifest cannot mix source context modes")
        if has_graph != (has_contexts or has_selective_cases):
            raise ValueError("relation repair manifest requires matching source hashes")
        is_repair = self.prompt_version == RELATION_EXTRACTION_PROMPT_VERSION_V3
        if is_repair != has_graph:
            raise ValueError("relation repair manifest source hashes do not match prompt")
        if not is_repair and self.repair_target_mode != "ALL_GAPS":
            raise ValueError("repair target mode requires relation repair provenance")
        if (self.repair_target_mode == "SELECTIVE_CASES") != has_selective_cases:
            raise ValueError("selective repair manifest provenance is inconsistent")
        return self


def _sha256_bytes(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def _sha256_file(path: Path) -> str:
    return _sha256_bytes(path.read_bytes())


def load_relation_batch_config(path: Path) -> RelationExtractionBatchConfig:
    payload = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError("relation extraction config must be a YAML object")
    config = RelationExtractionBatchConfig.model_validate(payload)
    return config


def prepare_relation_extraction_batch(
    *, config_path: Path, repository_root: Path
) -> RelationExtractionBatchManifest:
    repository_root = repository_root.resolve()
    config_path = _resolve(config_path, repository_root)
    config = load_relation_batch_config(config_path)
    clean_tree_path = _resolve(config.clean_tree_path, repository_root)
    entity_source_path = _resolve(config.entity_source_path, repository_root)
    if clean_tree_path != (repository_root / "data/processed/clean-tree.json").resolve():
        raise ValueError("relation extraction must use data/processed/clean-tree.json")
    if config.schema_version == "1.0":
        expected_source = (
            repository_root / "data/graph_extraction/entity-candidates-v3.json"
        ).resolve()
        if entity_source_path != expected_source:
            raise ValueError("relation extraction v1 must use the validated T25 candidates")
    else:
        allowed_sources = {
            (repository_root / "data/graph_extraction/canonical-entities-v2.json").resolve(),
            (repository_root / "data/graph_extraction/canonical-entities-v4.json").resolve(),
        }
        if entity_source_path not in allowed_sources:
            raise ValueError("canonical relation extraction must use a reviewed v2 or v4 catalog")

    batch_path = _resolve(config.batch_path, repository_root)
    manifest_path = _resolve(config.manifest_path, repository_root)
    _assert_distinct_artifact_paths((batch_path, manifest_path), repository_root=repository_root)
    source_graph_sha256: str | None = None
    source_context_batch_sha256: str | None = None
    selective_repair_cases_sha256: str | None = None
    if config.prompt_version == RELATION_EXTRACTION_PROMPT_VERSION_V3:
        if config.source_graph_path is None:
            raise AssertionError("validated relation repair sources are missing")
        source_graph_path = _resolve(config.source_graph_path, repository_root)
        if config.repair_target_mode == "SELECTIVE_CASES":
            if config.selective_repair_cases_path is None:
                raise AssertionError("validated selective repair cases are missing")
            expected_graph_path = (
                repository_root / "data/processed/clean-graph-v4-final.json"
            ).resolve()
            if source_graph_path != expected_graph_path:
                raise ValueError("selective relation repair must use clean-graph-v4-final.json")
            selective_cases_path = _resolve(config.selective_repair_cases_path, repository_root)
            contexts = build_selective_relation_repair_contexts(
                clean_tree_path=clean_tree_path,
                source_graph_path=source_graph_path,
                graph=load_entity_graph(source_graph_path),
                cases=load_selective_relation_repair_cases(selective_cases_path),
                max_context_characters=config.max_context_characters,
            )
            source_graph_sha256 = _sha256_file(source_graph_path)
            selective_repair_cases_sha256 = _sha256_file(selective_cases_path)
        else:
            if config.source_context_batch_path is None:
                raise AssertionError("validated relation repair contexts are missing")
            source_context_batch_path = _resolve(config.source_context_batch_path, repository_root)
            allowed_repair_sources = {
                (
                    (repository_root / "data/processed/clean-graph-v2.json").resolve(),
                    (
                        repository_root / "data/graph_extraction/relation-contexts-v6.jsonl"
                    ).resolve(),
                ),
                (
                    (repository_root / "data/processed/clean-graph-v4-repaired.json").resolve(),
                    (
                        repository_root / "data/graph_extraction/relation-contexts-v4.jsonl"
                    ).resolve(),
                ),
            }
            if (source_graph_path, source_context_batch_path) not in allowed_repair_sources:
                raise ValueError("relation repair received an unsupported graph/context pair")
            source_contexts = tuple(
                RelationExtractionContext.model_validate_json(line)
                for line in source_context_batch_path.read_text(encoding="utf-8").splitlines()
                if line.strip()
            )
            contexts = build_relation_repair_contexts(
                graph=load_entity_graph(source_graph_path),
                source_contexts=source_contexts,
            )
            if config.repair_target_mode == "MISSING_PROVISION_OWNERSHIP":
                graph = load_entity_graph(source_graph_path)
                entity_types = {entity.entity_id: entity.entity_type for entity in graph.entities}
                contexts = tuple(
                    context
                    for context in contexts
                    if len(context.audit_entity_ids) == 1
                    and entity_types[context.audit_entity_ids[0]].value == "PROVISION"
                )
            source_graph_sha256 = _sha256_file(source_graph_path)
            source_context_batch_sha256 = _sha256_file(source_context_batch_path)
    elif config.schema_version == "2.0":
        contexts = load_relation_extraction_contexts_v2(
            clean_tree_path=clean_tree_path,
            canonical_entity_set_path=entity_source_path,
            max_context_characters=config.max_context_characters,
            max_local_entities_per_context=config.max_local_entities_per_context,
            max_concept_provision_pairs_per_context=(
                config.max_concept_provision_pairs_per_context
            ),
            max_nodes_per_context=config.max_nodes_per_context,
            max_node_provision_product_per_context=(config.max_node_provision_product_per_context),
        )
    else:
        contexts = load_relation_extraction_contexts(
            clean_tree_path=clean_tree_path,
            entity_candidates_path=entity_source_path,
            max_context_characters=config.max_context_characters,
        )
    batch_content = (
        "\n".join(context.model_dump_json(by_alias=True) for context in contexts) + "\n"
    ).encode()
    character_counts = tuple(len(context.model_dump_json(by_alias=True)) for context in contexts)
    entity_source_sha256 = _sha256_file(entity_source_path)
    manifest = RelationExtractionBatchManifest(
        schema_version=config.schema_version,
        clean_tree_sha256=_sha256_file(clean_tree_path),
        entity_candidates_sha256=(entity_source_sha256 if config.schema_version == "1.0" else None),
        canonical_entity_set_sha256=(
            entity_source_sha256 if config.schema_version == "2.0" else None
        ),
        source_graph_sha256=source_graph_sha256,
        source_context_batch_sha256=source_context_batch_sha256,
        selective_repair_cases_sha256=selective_repair_cases_sha256,
        repair_target_mode=config.repair_target_mode,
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
        max_local_entities_per_context=config.max_local_entities_per_context,
        max_concept_provision_pairs_per_context=(config.max_concept_provision_pairs_per_context),
        max_nodes_per_context=config.max_nodes_per_context,
        max_node_provision_product_per_context=(config.max_node_provision_product_per_context),
        max_output_tokens=config.max_output_tokens,
        timeout_seconds=config.timeout_seconds,
    )
    _atomic_write(batch_path, batch_content)
    _atomic_write(
        manifest_path,
        (manifest.model_dump_json(indent=2, by_alias=True, exclude_none=True) + "\n").encode(),
    )
    return manifest


def _resolve(path: Path, repository_root: Path) -> Path:
    return path.resolve() if path.is_absolute() else (repository_root / path).resolve()


def _assert_distinct_artifact_paths(paths: tuple[Path, ...], *, repository_root: Path) -> None:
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
