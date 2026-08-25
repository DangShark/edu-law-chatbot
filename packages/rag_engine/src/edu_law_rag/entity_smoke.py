from __future__ import annotations

import hashlib
from enum import StrEnum
from pathlib import Path
from typing import Protocol, Self

from pydantic import Field, model_validator

from edu_law_rag.contracts import ContractModel
from edu_law_rag.entity_batch import (
    EntityExtractionBatchManifest,
    load_entity_batch_config,
)
from edu_law_rag.entity_extraction import (
    ENTITY_EXTRACTION_PROMPT_VERSION,
    EntityExtractionContext,
    EntityExtractionResponseError,
    EntityExtractionResult,
)
from edu_law_rag.llm_provider import (
    ProviderRateLimitError,
    ProviderRequestError,
    ProviderResponseCode,
    ProviderResponseError,
)


class EntitySmokeFailureCode(StrEnum):
    INVALID_MODEL_OUTPUT = "INVALID_MODEL_OUTPUT"
    PROVIDER_RESPONSE = "PROVIDER_RESPONSE"
    PROVIDER_INVALID_ENVELOPE = "PROVIDER_INVALID_ENVELOPE"
    PROVIDER_EMPTY_CONTENT = "PROVIDER_EMPTY_CONTENT"
    PROVIDER_TRUNCATED = "PROVIDER_TRUNCATED"
    PROVIDER_RATE_LIMIT = "PROVIDER_RATE_LIMIT"
    PROVIDER_REQUEST = "PROVIDER_REQUEST"


class EntitySmokeRunStatus(StrEnum):
    PARTIAL = "PARTIAL"
    COMPLETED = "COMPLETED"
    COMPLETED_WITH_FAILURES = "COMPLETED_WITH_FAILURES"


class EntityExtractionRunKind(StrEnum):
    SMOKE = "SMOKE"
    FULL = "FULL"


class EntitySmokeFailure(ContractModel):
    context_id: str = Field(min_length=1)
    model_name: str = Field(min_length=1)
    error_code: EntitySmokeFailureCode


class EntityExtractionSmokeReport(ContractModel):
    schema_version: str = "1.0"
    clean_tree_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    config_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    batch_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    manifest_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    model_name: str = Field(min_length=1)
    prompt_version: str = Field(min_length=1)
    run_kind: EntityExtractionRunKind = EntityExtractionRunKind.SMOKE
    target_context_ids: tuple[str, ...] = Field(min_length=1)
    seed_context_ids: tuple[str, ...] = ()
    successful_context_count: int = Field(ge=0)
    failed_context_count: int = Field(ge=0)
    completed: bool
    results: tuple[EntityExtractionResult, ...] = ()
    failures: tuple[EntitySmokeFailure, ...] = ()

    @property
    def processed_context_count(self) -> int:
        return self.successful_context_count + self.failed_context_count

    @property
    def run_status(self) -> EntitySmokeRunStatus:
        if not self.completed:
            return EntitySmokeRunStatus.PARTIAL
        if self.failed_context_count:
            return EntitySmokeRunStatus.COMPLETED_WITH_FAILURES
        return EntitySmokeRunStatus.COMPLETED

    @model_validator(mode="after")
    def validate_coverage_and_provenance(self) -> Self:
        if self.run_kind is EntityExtractionRunKind.SMOKE and len(
            self.target_context_ids
        ) != 5:
            raise ValueError("smoke report requires exactly five target context IDs")
        if self.run_kind is EntityExtractionRunKind.FULL and len(
            self.target_context_ids
        ) <= 5:
            raise ValueError("full report requires more than five target context IDs")
        if len(self.target_context_ids) != len(set(self.target_context_ids)):
            raise ValueError("smoke report contains duplicate target context IDs")
        if len(self.seed_context_ids) != len(set(self.seed_context_ids)):
            raise ValueError("entity extraction report contains duplicate seed context IDs")
        if self.target_context_ids[: len(self.seed_context_ids)] != self.seed_context_ids:
            raise ValueError("seed contexts must be a stable target prefix")
        result_ids = [result.context_id for result in self.results]
        failure_ids = [failure.context_id for failure in self.failures]
        if len(result_ids) != len(set(result_ids)) or len(failure_ids) != len(
            set(failure_ids)
        ):
            raise ValueError("smoke report contains duplicate processed context IDs")
        if set(result_ids).intersection(failure_ids):
            raise ValueError("a smoke context cannot have both result and failure")
        if self.successful_context_count != len(self.results):
            raise ValueError("successfulContextCount does not match results")
        if self.failed_context_count != len(self.failures):
            raise ValueError("failedContextCount does not match failures")
        processed_ids = {*result_ids, *failure_ids}
        expected_prefix = set(self.target_context_ids[: self.processed_context_count])
        if processed_ids != expected_prefix:
            raise ValueError("smoke report is not a stable target prefix")
        if self.completed != (
            self.processed_context_count == len(self.target_context_ids)
        ):
            raise ValueError("completed does not match smoke target coverage")
        if any(
            result.model_name != self.model_name
            or result.prompt_version != self.prompt_version
            for result in self.results
        ):
            raise ValueError("smoke result provenance does not match the run")
        if any(failure.model_name != self.model_name for failure in self.failures):
            raise ValueError("smoke failure provenance does not match the run")
        if not set(self.seed_context_ids).issubset(result_ids):
            raise ValueError("seed contexts must have successful extraction results")
        return self


class EntityCandidateExtractor(Protocol):
    def extract(self, context: EntityExtractionContext) -> EntityExtractionResult: ...


def _attempt_extraction(
    *,
    extractor: EntityCandidateExtractor,
    context: EntityExtractionContext,
    model_name: str,
) -> tuple[EntityExtractionResult | None, EntitySmokeFailure | None, bool]:
    try:
        return extractor.extract(context), None, False
    except EntityExtractionResponseError:
        code = EntitySmokeFailureCode.INVALID_MODEL_OUTPUT
    except ProviderRateLimitError:
        code = EntitySmokeFailureCode.PROVIDER_RATE_LIMIT
        return None, EntitySmokeFailure(
            context_id=context.context_id, model_name=model_name, error_code=code
        ), True
    except ProviderRequestError:
        code = EntitySmokeFailureCode.PROVIDER_REQUEST
        return None, EntitySmokeFailure(
            context_id=context.context_id, model_name=model_name, error_code=code
        ), True
    except ProviderResponseError as exc:
        code = {
            ProviderResponseCode.INVALID_ENVELOPE: (
                EntitySmokeFailureCode.PROVIDER_INVALID_ENVELOPE
            ),
            ProviderResponseCode.EMPTY_CONTENT: (
                EntitySmokeFailureCode.PROVIDER_EMPTY_CONTENT
            ),
            ProviderResponseCode.TRUNCATED: EntitySmokeFailureCode.PROVIDER_TRUNCATED,
        }[exc.code]
    return None, EntitySmokeFailure(
        context_id=context.context_id, model_name=model_name, error_code=code
    ), False


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _resolve(path: Path, repository_root: Path) -> Path:
    return path.resolve() if path.is_absolute() else (repository_root / path).resolve()


def _assert_artifact_path(path: Path, repository_root: Path) -> None:
    approved_roots = (
        (repository_root / "data/graph_extraction").resolve(),
        (repository_root / "tmp").resolve(),
    )
    if not any(path.is_relative_to(root) for root in approved_roots):
        raise ValueError("entity smoke report must use an approved artifact directory")


def _derive_full_report_path(smoke_report_path: Path) -> Path:
    if not smoke_report_path.name.startswith("entity-smoke-"):
        raise ValueError("smoke report filename must start with entity-smoke-")
    return smoke_report_path.with_name(
        smoke_report_path.name.replace("entity-smoke-", "entity-full-", 1)
    )


def _write_report(path: Path, report: EntityExtractionSmokeReport) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = path.with_suffix(path.suffix + ".tmp")
    temporary_path.write_text(
        report.model_dump_json(indent=2, by_alias=True) + "\n", encoding="utf-8"
    )
    temporary_path.replace(path)


def _new_report(
    *,
    manifest: EntityExtractionBatchManifest,
    manifest_sha256: str,
    target_context_ids: tuple[str, ...],
    run_kind: EntityExtractionRunKind,
    seed_context_ids: tuple[str, ...],
    results: tuple[EntityExtractionResult, ...],
    failures: tuple[EntitySmokeFailure, ...],
) -> EntityExtractionSmokeReport:
    processed_count = len(results) + len(failures)
    return EntityExtractionSmokeReport(
        clean_tree_sha256=manifest.clean_tree_sha256,
        config_sha256=manifest.config_sha256,
        batch_sha256=manifest.batch_sha256,
        manifest_sha256=manifest_sha256,
        model_name=manifest.model,
        prompt_version=manifest.prompt_version,
        run_kind=run_kind,
        target_context_ids=target_context_ids,
        seed_context_ids=seed_context_ids,
        successful_context_count=len(results),
        failed_context_count=len(failures),
        completed=processed_count == len(target_context_ids),
        results=results,
        failures=failures,
    )


def _run_entity_extraction_targets(
    *,
    config_path: Path,
    repository_root: Path,
    extractor: EntityCandidateExtractor,
    target_context_ids: tuple[str, ...],
    report_path: Path,
    run_kind: EntityExtractionRunKind,
    seed_context_ids: tuple[str, ...] = (),
    seed_results: tuple[EntityExtractionResult, ...] = (),
    limit: int | None = None,
) -> EntityExtractionSmokeReport:
    if limit is not None and limit < 1:
        raise ValueError("limit must be at least one")
    repository_root = repository_root.resolve()
    config_path = _resolve(config_path, repository_root)
    config = load_entity_batch_config(config_path)

    clean_tree_path = _resolve(config.clean_tree_path, repository_root)
    batch_path = _resolve(config.batch_path, repository_root)
    manifest_path = _resolve(config.manifest_path, repository_root)
    report_path = _resolve(report_path, repository_root)
    _assert_artifact_path(report_path, repository_root)
    manifest = EntityExtractionBatchManifest.model_validate_json(
        manifest_path.read_text(encoding="utf-8")
    )
    if (
        manifest.clean_tree_sha256 != _sha256(clean_tree_path)
        or manifest.config_sha256 != _sha256(config_path)
        or manifest.batch_sha256 != _sha256(batch_path)
        or manifest.model != config.model
        or manifest.prompt_version != ENTITY_EXTRACTION_PROMPT_VERSION
    ):
        raise ValueError("entity smoke inputs do not match the prepared manifest")

    contexts = tuple(
        EntityExtractionContext.model_validate_json(line)
        for line in batch_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    )
    contexts_by_id = {context.context_id: context for context in contexts}
    if len(contexts_by_id) != len(contexts):
        raise ValueError("entity extraction batch contains duplicate context IDs")
    if any(context_id not in contexts_by_id for context_id in target_context_ids):
        raise ValueError("entity extraction target is not present in the prepared batch")

    results = seed_results
    failures: tuple[EntitySmokeFailure, ...] = ()
    manifest_sha256 = _sha256(manifest_path)
    if report_path.exists():
        existing = EntityExtractionSmokeReport.model_validate_json(
            report_path.read_text(encoding="utf-8")
        )
        if (
            existing.clean_tree_sha256 != manifest.clean_tree_sha256
            or existing.config_sha256 != manifest.config_sha256
            or existing.batch_sha256 != manifest.batch_sha256
            or existing.manifest_sha256 != manifest_sha256
            or existing.model_name != manifest.model
            or existing.prompt_version != manifest.prompt_version
            or existing.run_kind is not run_kind
            or existing.target_context_ids != target_context_ids
            or existing.seed_context_ids != seed_context_ids
        ):
            raise ValueError("existing entity extraction report is incompatible with this run")
        results = existing.results
        failures = existing.failures

    current = _new_report(
        manifest=manifest,
        manifest_sha256=manifest_sha256,
        target_context_ids=target_context_ids,
        run_kind=run_kind,
        seed_context_ids=seed_context_ids,
        results=results,
        failures=failures,
    )
    _write_report(report_path, current)
    remaining_ids = target_context_ids[current.processed_context_count :]
    if limit is not None:
        remaining_ids = remaining_ids[:limit]
    result_items = list(results)
    failure_items = list(failures)

    for context_id in remaining_ids:
        result, failure, stop_after_failure = _attempt_extraction(
            extractor=extractor,
            context=contexts_by_id[context_id],
            model_name=manifest.model,
        )
        if result is not None:
            if (
                result.context_id != context_id
                or result.model_name != manifest.model
                or result.prompt_version != manifest.prompt_version
            ):
                raise ValueError("entity extractor returned incompatible provenance")
            result_items.append(result)
        elif failure is not None:
            failure_items.append(failure)
        current = _new_report(
            manifest=manifest,
            manifest_sha256=manifest_sha256,
            target_context_ids=target_context_ids,
            run_kind=run_kind,
            seed_context_ids=seed_context_ids,
            results=tuple(result_items),
            failures=tuple(failure_items),
        )
        _write_report(report_path, current)
        if stop_after_failure:
            break
    return current


def run_entity_extraction_smoke(
    *,
    config_path: Path,
    repository_root: Path,
    extractor: EntityCandidateExtractor,
    limit: int | None = None,
) -> EntityExtractionSmokeReport:
    repository_root = repository_root.resolve()
    config_path = _resolve(config_path, repository_root)
    config = load_entity_batch_config(config_path)
    if config.smoke_report_path is None or len(config.smoke_context_ids) != 5:
        raise ValueError("entity smoke config requires exactly five context IDs")
    return _run_entity_extraction_targets(
        config_path=config_path,
        repository_root=repository_root,
        extractor=extractor,
        target_context_ids=config.smoke_context_ids,
        report_path=config.smoke_report_path,
        run_kind=EntityExtractionRunKind.SMOKE,
        limit=limit,
    )


def retry_entity_extraction_failures(
    *,
    config_path: Path,
    repository_root: Path,
    extractor: EntityCandidateExtractor,
    limit: int | None = None,
) -> EntityExtractionSmokeReport:
    if limit is not None and limit < 1:
        raise ValueError("limit must be at least one")
    repository_root = repository_root.resolve()
    config_path = _resolve(config_path, repository_root)
    config = load_entity_batch_config(config_path)
    if config.smoke_report_path is None:
        raise ValueError("failure retry requires a smoke report path")
    batch_path = _resolve(config.batch_path, repository_root)
    manifest_path = _resolve(config.manifest_path, repository_root)
    full_report_path = _resolve(
        _derive_full_report_path(config.smoke_report_path), repository_root
    )
    _assert_artifact_path(full_report_path, repository_root)
    manifest = EntityExtractionBatchManifest.model_validate_json(
        manifest_path.read_text(encoding="utf-8")
    )
    current = EntityExtractionSmokeReport.model_validate_json(
        full_report_path.read_text(encoding="utf-8")
    )
    if (
        current.run_kind is not EntityExtractionRunKind.FULL
        or current.clean_tree_sha256 != manifest.clean_tree_sha256
        or current.config_sha256 != _sha256(config_path)
        or current.batch_sha256 != _sha256(batch_path)
        or current.manifest_sha256 != _sha256(manifest_path)
        or current.model_name != manifest.model
        or current.prompt_version != manifest.prompt_version
    ):
        raise ValueError("existing full entity report is incompatible with retry")

    contexts = tuple(
        EntityExtractionContext.model_validate_json(line)
        for line in batch_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    )
    contexts_by_id = {context.context_id: context for context in contexts}
    failures_to_retry = current.failures[:limit] if limit else current.failures
    results = list(current.results)
    failures_by_id = {failure.context_id: failure for failure in current.failures}
    for previous_failure in failures_to_retry:
        context = contexts_by_id.get(previous_failure.context_id)
        if context is None:
            raise ValueError("failure retry references a context outside the batch")
        result, replacement_failure, stop_after_failure = _attempt_extraction(
            extractor=extractor,
            context=context,
            model_name=manifest.model,
        )
        if result is not None:
            if (
                result.context_id != context.context_id
                or result.model_name != manifest.model
                or result.prompt_version != manifest.prompt_version
            ):
                raise ValueError("entity retry returned incompatible provenance")
            results.append(result)
            failures_by_id.pop(context.context_id)
        elif replacement_failure is not None:
            failures_by_id[context.context_id] = replacement_failure
        current = _new_report(
            manifest=manifest,
            manifest_sha256=_sha256(manifest_path),
            target_context_ids=current.target_context_ids,
            run_kind=EntityExtractionRunKind.FULL,
            seed_context_ids=current.seed_context_ids,
            results=tuple(results),
            failures=tuple(
                failures_by_id[context_id]
                for context_id in current.target_context_ids
                if context_id in failures_by_id
            ),
        )
        _write_report(full_report_path, current)
        if stop_after_failure:
            break
    return current


def run_entity_extraction_full(
    *,
    config_path: Path,
    repository_root: Path,
    extractor: EntityCandidateExtractor,
    limit: int | None = None,
) -> EntityExtractionSmokeReport:
    repository_root = repository_root.resolve()
    config_path = _resolve(config_path, repository_root)
    config = load_entity_batch_config(config_path)
    if config.smoke_report_path is None:
        raise ValueError("full entity extraction requires a smoke report path")

    batch_path = _resolve(config.batch_path, repository_root)
    manifest_path = _resolve(config.manifest_path, repository_root)
    smoke_path = _resolve(config.smoke_report_path, repository_root)
    manifest = EntityExtractionBatchManifest.model_validate_json(
        manifest_path.read_text(encoding="utf-8")
    )
    smoke = EntityExtractionSmokeReport.model_validate_json(
        smoke_path.read_text(encoding="utf-8")
    )
    if (
        smoke.run_kind is not EntityExtractionRunKind.SMOKE
        or not smoke.completed
        or smoke.failed_context_count
        or smoke.successful_context_count != len(config.smoke_context_ids)
        or smoke.target_context_ids != config.smoke_context_ids
        or smoke.clean_tree_sha256 != manifest.clean_tree_sha256
        or smoke.config_sha256 != manifest.config_sha256
        or smoke.batch_sha256 != manifest.batch_sha256
        or smoke.manifest_sha256 != _sha256(manifest_path)
        or smoke.model_name != manifest.model
        or smoke.prompt_version != manifest.prompt_version
    ):
        raise ValueError("full entity extraction requires a compatible successful smoke")

    contexts = tuple(
        EntityExtractionContext.model_validate_json(line)
        for line in batch_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    )
    batch_context_ids = tuple(context.context_id for context in contexts)
    if len(batch_context_ids) != manifest.context_count or len(batch_context_ids) != len(
        set(batch_context_ids)
    ):
        raise ValueError("prepared entity batch context coverage is invalid")
    smoke_ids = set(config.smoke_context_ids)
    target_context_ids = (
        *config.smoke_context_ids,
        *(context_id for context_id in batch_context_ids if context_id not in smoke_ids),
    )
    return _run_entity_extraction_targets(
        config_path=config_path,
        repository_root=repository_root,
        extractor=extractor,
        target_context_ids=target_context_ids,
        report_path=_derive_full_report_path(config.smoke_report_path),
        run_kind=EntityExtractionRunKind.FULL,
        seed_context_ids=config.smoke_context_ids,
        seed_results=smoke.results,
        limit=limit,
    )


__all__ = [
    "EntityCandidateExtractor",
    "EntityExtractionRunKind",
    "EntityExtractionSmokeReport",
    "EntitySmokeFailure",
    "EntitySmokeFailureCode",
    "EntitySmokeRunStatus",
    "retry_entity_extraction_failures",
    "run_entity_extraction_full",
    "run_entity_extraction_smoke",
]
