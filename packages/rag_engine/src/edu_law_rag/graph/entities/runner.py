from __future__ import annotations

import hashlib
from concurrent.futures import ThreadPoolExecutor, as_completed
from enum import StrEnum
from pathlib import Path
from typing import Protocol, Self

from pydantic import Field, model_validator

from edu_law_rag.graph.entities.batch import (
    ClosedEntityBatchManifest,
    load_closed_entity_batch_config,
)
from edu_law_rag.graph.entities.extraction import (
    ENTITY_EXTRACTION_PROMPT_VERSION_V4,
    ClosedEntityExtractionContext,
    ClosedEntityExtractionResponseError,
    ClosedEntityExtractionResult,
    ClosedEntityValidationCode,
)
from edu_law_rag.providers.chat import (
    ProviderRateLimitError,
    ProviderRequestError,
    ProviderResponseCode,
    ProviderResponseError,
)
from edu_law_rag.retrieval.contracts import ContractModel


class ClosedEntityFailureCode(StrEnum):
    INVALID_MODEL_OUTPUT = "INVALID_MODEL_OUTPUT"
    PROVIDER_INVALID_ENVELOPE = "PROVIDER_INVALID_ENVELOPE"
    PROVIDER_EMPTY_CONTENT = "PROVIDER_EMPTY_CONTENT"
    PROVIDER_TRUNCATED = "PROVIDER_TRUNCATED"
    PROVIDER_RATE_LIMIT = "PROVIDER_RATE_LIMIT"
    PROVIDER_REQUEST = "PROVIDER_REQUEST"


class ClosedEntityRunStatus(StrEnum):
    PARTIAL = "PARTIAL"
    COMPLETED = "COMPLETED"
    COMPLETED_WITH_FAILURES = "COMPLETED_WITH_FAILURES"


class ClosedEntityRunKind(StrEnum):
    SMOKE = "SMOKE"
    FULL = "FULL"


class ClosedEntityFailure(ContractModel):
    context_id: str = Field(min_length=1)
    model_name: str = Field(min_length=1)
    error_code: ClosedEntityFailureCode
    http_status: int | None = Field(default=None, ge=100, le=599)
    validation_code: ClosedEntityValidationCode | None = None


class ClosedEntityRunReport(ContractModel):
    schema_version: str = "4.0"
    clean_tree_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    canonical_entity_set_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    config_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    batch_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    manifest_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    model_name: str = Field(min_length=1)
    prompt_version: str = Field(min_length=1)
    run_kind: ClosedEntityRunKind
    target_context_ids: tuple[str, ...] = Field(min_length=1)
    seed_context_ids: tuple[str, ...] = ()
    successful_context_count: int = Field(ge=0)
    failed_context_count: int = Field(ge=0)
    completed: bool
    results: tuple[ClosedEntityExtractionResult, ...] = ()
    failures: tuple[ClosedEntityFailure, ...] = ()

    @property
    def processed_context_count(self) -> int:
        return self.successful_context_count + self.failed_context_count

    @property
    def run_status(self) -> ClosedEntityRunStatus:
        if not self.completed:
            return ClosedEntityRunStatus.PARTIAL
        if self.failed_context_count:
            return ClosedEntityRunStatus.COMPLETED_WITH_FAILURES
        return ClosedEntityRunStatus.COMPLETED

    @model_validator(mode="after")
    def validate_closed_run(self) -> Self:
        if self.run_kind is ClosedEntityRunKind.SMOKE and len(self.target_context_ids) != 6:
            raise ValueError("v4 smoke requires exactly six target contexts")
        if self.run_kind is ClosedEntityRunKind.FULL and len(self.target_context_ids) <= 6:
            raise ValueError("v4 full run requires more than six target contexts")
        if len(self.target_context_ids) != len(set(self.target_context_ids)):
            raise ValueError("v4 run contains duplicate target context IDs")
        if len(self.seed_context_ids) != len(set(self.seed_context_ids)):
            raise ValueError("v4 run contains duplicate seed context IDs")
        if self.target_context_ids[: len(self.seed_context_ids)] != self.seed_context_ids:
            raise ValueError("v4 seed contexts must be a stable target prefix")
        result_ids = [result.context_id for result in self.results]
        failure_ids = [failure.context_id for failure in self.failures]
        if len(result_ids) != len(set(result_ids)) or len(failure_ids) != len(set(failure_ids)):
            raise ValueError("v4 run contains duplicate processed context IDs")
        if set(result_ids).intersection(failure_ids):
            raise ValueError("v4 context cannot have both a result and a failure")
        if self.successful_context_count != len(self.results):
            raise ValueError("successfulContextCount does not match v4 results")
        if self.failed_context_count != len(self.failures):
            raise ValueError("failedContextCount does not match v4 failures")
        processed_ids = {*result_ids, *failure_ids}
        if not processed_ids.issubset(self.target_context_ids):
            raise ValueError("v4 report contains a context outside its targets")
        if self.completed != (self.processed_context_count == len(self.target_context_ids)):
            raise ValueError("completed does not match v4 target coverage")
        if any(
            result.model_name != self.model_name or result.prompt_version != self.prompt_version
            for result in self.results
        ):
            raise ValueError("v4 result provenance does not match the run")
        if any(failure.model_name != self.model_name for failure in self.failures):
            raise ValueError("v4 failure provenance does not match the run")
        if not set(self.seed_context_ids).issubset(result_ids):
            raise ValueError("v4 seed contexts must have successful results")
        return self


class ClosedEntityCandidateExtractor(Protocol):
    def extract(self, context: ClosedEntityExtractionContext) -> ClosedEntityExtractionResult: ...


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
        raise ValueError("v4 report must use an approved artifact directory")


def _derive_full_report_path(smoke_report_path: Path) -> Path:
    if not smoke_report_path.name.startswith("entity-smoke-"):
        raise ValueError("v4 smoke report filename must start with entity-smoke-")
    return smoke_report_path.with_name(
        smoke_report_path.name.replace("entity-smoke-", "entity-full-", 1)
    )


def _write_report(path: Path, report: ClosedEntityRunReport) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(report.model_dump_json(indent=2, by_alias=True) + "\n", encoding="utf-8")
    temporary.replace(path)


def _attempt_extraction(
    *,
    extractor: ClosedEntityCandidateExtractor,
    context: ClosedEntityExtractionContext,
    model_name: str,
) -> tuple[ClosedEntityExtractionResult | None, ClosedEntityFailure | None, bool]:
    http_status: int | None = None
    stop_after_failure = False
    try:
        return extractor.extract(context), None, False
    except ClosedEntityExtractionResponseError as exc:
        code = ClosedEntityFailureCode.INVALID_MODEL_OUTPUT
        return (
            None,
            ClosedEntityFailure(
                context_id=context.context_id,
                model_name=model_name,
                error_code=code,
                validation_code=exc.code,
            ),
            False,
        )
    except ProviderRateLimitError as exc:
        code = ClosedEntityFailureCode.PROVIDER_RATE_LIMIT
        http_status = exc.status_code
        stop_after_failure = True
    except ProviderRequestError as exc:
        code = ClosedEntityFailureCode.PROVIDER_REQUEST
        http_status = exc.status_code
        stop_after_failure = True
    except ProviderResponseError as exc:
        code = {
            ProviderResponseCode.INVALID_ENVELOPE: (
                ClosedEntityFailureCode.PROVIDER_INVALID_ENVELOPE
            ),
            ProviderResponseCode.EMPTY_CONTENT: (ClosedEntityFailureCode.PROVIDER_EMPTY_CONTENT),
            ProviderResponseCode.TRUNCATED: ClosedEntityFailureCode.PROVIDER_TRUNCATED,
        }[exc.code]
    return (
        None,
        ClosedEntityFailure(
            context_id=context.context_id,
            model_name=model_name,
            error_code=code,
            http_status=http_status,
        ),
        stop_after_failure,
    )


def _load_inputs(
    *, config_path: Path, repository_root: Path
) -> tuple[
    ClosedEntityBatchManifest,
    tuple[ClosedEntityExtractionContext, ...],
    Path,
    Path,
]:
    config_path = _resolve(config_path, repository_root)
    config = load_closed_entity_batch_config(config_path)
    clean_tree_path = _resolve(config.clean_tree_path, repository_root)
    canonical_path = _resolve(config.canonical_entity_set_path, repository_root)
    batch_path = _resolve(config.batch_path, repository_root)
    manifest_path = _resolve(config.manifest_path, repository_root)
    manifest = ClosedEntityBatchManifest.model_validate_json(
        manifest_path.read_text(encoding="utf-8")
    )
    if (
        manifest.clean_tree_sha256 != _sha256(clean_tree_path)
        or manifest.canonical_entity_set_sha256 != _sha256(canonical_path)
        or manifest.config_sha256 != _sha256(config_path)
        or manifest.batch_sha256 != _sha256(batch_path)
        or manifest.model != config.model
        or manifest.prompt_version != ENTITY_EXTRACTION_PROMPT_VERSION_V4
    ):
        raise ValueError("v4 inputs do not match the prepared manifest")
    contexts = tuple(
        ClosedEntityExtractionContext.model_validate_json(line)
        for line in batch_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    )
    context_ids = [context.context_id for context in contexts]
    if len(contexts) != manifest.context_count or len(context_ids) != len(set(context_ids)):
        raise ValueError("prepared v4 batch context coverage is invalid")
    return manifest, contexts, manifest_path, config_path


def _new_report(
    *,
    manifest: ClosedEntityBatchManifest,
    manifest_sha256: str,
    target_context_ids: tuple[str, ...],
    run_kind: ClosedEntityRunKind,
    seed_context_ids: tuple[str, ...],
    results: tuple[ClosedEntityExtractionResult, ...],
    failures: tuple[ClosedEntityFailure, ...],
) -> ClosedEntityRunReport:
    return ClosedEntityRunReport(
        clean_tree_sha256=manifest.clean_tree_sha256,
        canonical_entity_set_sha256=manifest.canonical_entity_set_sha256,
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
        completed=len(results) + len(failures) == len(target_context_ids),
        results=results,
        failures=failures,
    )


def _run_targets(
    *,
    config_path: Path,
    repository_root: Path,
    extractor: ClosedEntityCandidateExtractor,
    target_context_ids: tuple[str, ...],
    report_path: Path,
    run_kind: ClosedEntityRunKind,
    seed_context_ids: tuple[str, ...] = (),
    seed_results: tuple[ClosedEntityExtractionResult, ...] = (),
    limit: int | None = None,
) -> ClosedEntityRunReport:
    if limit is not None and limit < 1:
        raise ValueError("limit must be at least one")
    repository_root = repository_root.resolve()
    manifest, contexts, manifest_path, _ = _load_inputs(
        config_path=config_path, repository_root=repository_root
    )
    config = load_closed_entity_batch_config(_resolve(config_path, repository_root))
    contexts_by_id = {context.context_id: context for context in contexts}
    if any(context_id not in contexts_by_id for context_id in target_context_ids):
        raise ValueError("v4 extraction target is not in the prepared batch")
    report_path = _resolve(report_path, repository_root)
    _assert_artifact_path(report_path, repository_root)
    manifest_hash = _sha256(manifest_path)
    results = seed_results
    failures: tuple[ClosedEntityFailure, ...] = ()
    if report_path.exists():
        existing = ClosedEntityRunReport.model_validate_json(
            report_path.read_text(encoding="utf-8")
        )
        if (
            existing.clean_tree_sha256 != manifest.clean_tree_sha256
            or existing.canonical_entity_set_sha256 != manifest.canonical_entity_set_sha256
            or existing.config_sha256 != manifest.config_sha256
            or existing.batch_sha256 != manifest.batch_sha256
            or existing.manifest_sha256 != manifest_hash
            or existing.model_name != manifest.model
            or existing.prompt_version != manifest.prompt_version
            or existing.run_kind is not run_kind
            or existing.target_context_ids != target_context_ids
            or existing.seed_context_ids != seed_context_ids
        ):
            raise ValueError("existing v4 report is incompatible with this run")
        results = existing.results
        failures = existing.failures
    current = _new_report(
        manifest=manifest,
        manifest_sha256=manifest_hash,
        target_context_ids=target_context_ids,
        run_kind=run_kind,
        seed_context_ids=seed_context_ids,
        results=results,
        failures=failures,
    )
    _write_report(report_path, current)
    processed_ids = {
        *(result.context_id for result in current.results),
        *(failure.context_id for failure in current.failures),
    }
    remaining_ids = tuple(
        context_id for context_id in target_context_ids if context_id not in processed_ids
    )
    if limit is not None:
        remaining_ids = remaining_ids[:limit]
    results_by_id = {result.context_id: result for result in results}
    failures_by_id = {failure.context_id: failure for failure in failures}

    def record(
        context_id: str,
        result: ClosedEntityExtractionResult | None,
        failure: ClosedEntityFailure | None,
    ) -> None:
        nonlocal current
        if result is not None:
            if (
                result.context_id != context_id
                or result.extraction_pass is not contexts_by_id[context_id].extraction_pass
                or result.model_name != manifest.model
                or result.prompt_version != manifest.prompt_version
            ):
                raise ValueError("v4 extractor returned incompatible provenance")
            results_by_id[context_id] = result
            failures_by_id.pop(context_id, None)
        elif failure is not None:
            failures_by_id[context_id] = failure
        current = _new_report(
            manifest=manifest,
            manifest_sha256=manifest_hash,
            target_context_ids=target_context_ids,
            run_kind=run_kind,
            seed_context_ids=seed_context_ids,
            results=tuple(
                results_by_id[target_id]
                for target_id in target_context_ids
                if target_id in results_by_id
            ),
            failures=tuple(
                failures_by_id[target_id]
                for target_id in target_context_ids
                if target_id in failures_by_id
            ),
        )
        _write_report(report_path, current)

    if config.max_concurrency == 1:
        for context_id in remaining_ids:
            result, failure, stop_after_failure = _attempt_extraction(
                extractor=extractor,
                context=contexts_by_id[context_id],
                model_name=manifest.model,
            )
            record(context_id, result, failure)
            if stop_after_failure:
                break
        return current
    with ThreadPoolExecutor(max_workers=config.max_concurrency) as executor:
        futures = {
            executor.submit(
                _attempt_extraction,
                extractor=extractor,
                context=contexts_by_id[context_id],
                model_name=manifest.model,
            ): context_id
            for context_id in remaining_ids
        }
        for future in as_completed(futures):
            context_id = futures[future]
            result, failure, _ = future.result()
            record(context_id, result, failure)
    return current


def run_closed_entity_extraction_smoke(
    *,
    config_path: Path,
    repository_root: Path,
    extractor: ClosedEntityCandidateExtractor,
    limit: int | None = None,
) -> ClosedEntityRunReport:
    repository_root = repository_root.resolve()
    config_path = _resolve(config_path, repository_root)
    config = load_closed_entity_batch_config(config_path)
    manifest, _, _, _ = _load_inputs(config_path=config_path, repository_root=repository_root)
    smoke_ids = config.smoke_context_ids or manifest.recommended_smoke_context_ids
    return _run_targets(
        config_path=config_path,
        repository_root=repository_root,
        extractor=extractor,
        target_context_ids=smoke_ids,
        report_path=config.smoke_report_path,
        run_kind=ClosedEntityRunKind.SMOKE,
        limit=limit,
    )


def run_closed_entity_extraction_full(
    *,
    config_path: Path,
    repository_root: Path,
    extractor: ClosedEntityCandidateExtractor,
    limit: int | None = None,
) -> ClosedEntityRunReport:
    repository_root = repository_root.resolve()
    config_path = _resolve(config_path, repository_root)
    config = load_closed_entity_batch_config(config_path)
    manifest, contexts, manifest_path, _ = _load_inputs(
        config_path=config_path, repository_root=repository_root
    )
    smoke_ids = config.smoke_context_ids or manifest.recommended_smoke_context_ids
    smoke_path = _resolve(config.smoke_report_path, repository_root)
    smoke = ClosedEntityRunReport.model_validate_json(smoke_path.read_text(encoding="utf-8"))
    if (
        smoke.run_kind is not ClosedEntityRunKind.SMOKE
        or not smoke.completed
        or smoke.failed_context_count
        or smoke.target_context_ids != smoke_ids
        or smoke.clean_tree_sha256 != manifest.clean_tree_sha256
        or smoke.canonical_entity_set_sha256 != manifest.canonical_entity_set_sha256
        or smoke.config_sha256 != manifest.config_sha256
        or smoke.batch_sha256 != manifest.batch_sha256
        or smoke.manifest_sha256 != _sha256(manifest_path)
        or smoke.model_name != manifest.model
        or smoke.prompt_version != manifest.prompt_version
    ):
        raise ValueError("v4 full extraction requires a compatible successful smoke")
    batch_ids = tuple(context.context_id for context in contexts)
    smoke_set = set(smoke_ids)
    target_ids = (*smoke_ids, *(item for item in batch_ids if item not in smoke_set))
    return _run_targets(
        config_path=config_path,
        repository_root=repository_root,
        extractor=extractor,
        target_context_ids=target_ids,
        report_path=_derive_full_report_path(config.smoke_report_path),
        run_kind=ClosedEntityRunKind.FULL,
        seed_context_ids=smoke_ids,
        seed_results=smoke.results,
        limit=limit,
    )


def retry_closed_entity_extraction_failures(
    *,
    config_path: Path,
    repository_root: Path,
    extractor: ClosedEntityCandidateExtractor,
    limit: int | None = None,
) -> ClosedEntityRunReport:
    if limit is not None and limit < 1:
        raise ValueError("limit must be at least one")
    repository_root = repository_root.resolve()
    config_path = _resolve(config_path, repository_root)
    config = load_closed_entity_batch_config(config_path)
    manifest, contexts, manifest_path, _ = _load_inputs(
        config_path=config_path, repository_root=repository_root
    )
    full_path = _resolve(_derive_full_report_path(config.smoke_report_path), repository_root)
    smoke_path = _resolve(config.smoke_report_path, repository_root)
    report_path = full_path if full_path.exists() else smoke_path
    _assert_artifact_path(report_path, repository_root)
    current = ClosedEntityRunReport.model_validate_json(report_path.read_text(encoding="utf-8"))
    expected_kind = (
        ClosedEntityRunKind.FULL if report_path == full_path else ClosedEntityRunKind.SMOKE
    )
    if (
        current.run_kind is not expected_kind
        or current.clean_tree_sha256 != manifest.clean_tree_sha256
        or current.canonical_entity_set_sha256 != manifest.canonical_entity_set_sha256
        or current.config_sha256 != manifest.config_sha256
        or current.batch_sha256 != manifest.batch_sha256
        or current.manifest_sha256 != _sha256(manifest_path)
        or current.model_name != manifest.model
        or current.prompt_version != manifest.prompt_version
    ):
        raise ValueError("existing v4 report is incompatible with retry")
    contexts_by_id = {context.context_id: context for context in contexts}
    retry_items = current.failures[:limit] if limit else current.failures
    if any(item.context_id not in contexts_by_id for item in retry_items):
        raise ValueError("v4 retry references a context outside the batch")
    results_by_id = {result.context_id: result for result in current.results}
    failures_by_id = {failure.context_id: failure for failure in current.failures}

    def record(
        context: ClosedEntityExtractionContext,
        result: ClosedEntityExtractionResult | None,
        replacement: ClosedEntityFailure | None,
    ) -> None:
        nonlocal current
        if result is not None:
            if (
                result.context_id != context.context_id
                or result.extraction_pass is not context.extraction_pass
                or result.model_name != manifest.model
                or result.prompt_version != manifest.prompt_version
            ):
                raise ValueError("v4 retry returned incompatible provenance")
            results_by_id[context.context_id] = result
            failures_by_id.pop(context.context_id)
        elif replacement is not None:
            failures_by_id[context.context_id] = replacement
        current = _new_report(
            manifest=manifest,
            manifest_sha256=_sha256(manifest_path),
            target_context_ids=current.target_context_ids,
            run_kind=current.run_kind,
            seed_context_ids=current.seed_context_ids,
            results=tuple(
                results_by_id[context_id]
                for context_id in current.target_context_ids
                if context_id in results_by_id
            ),
            failures=tuple(
                failures_by_id[context_id]
                for context_id in current.target_context_ids
                if context_id in failures_by_id
            ),
        )
        _write_report(report_path, current)

    if config.max_concurrency == 1:
        for previous in retry_items:
            context = contexts_by_id[previous.context_id]
            result, replacement, stop_after_failure = _attempt_extraction(
                extractor=extractor, context=context, model_name=manifest.model
            )
            record(context, result, replacement)
            if stop_after_failure:
                break
        return current
    with ThreadPoolExecutor(max_workers=config.max_concurrency) as executor:
        futures = {
            executor.submit(
                _attempt_extraction,
                extractor=extractor,
                context=contexts_by_id[previous.context_id],
                model_name=manifest.model,
            ): contexts_by_id[previous.context_id]
            for previous in retry_items
        }
        for future in as_completed(futures):
            context = futures[future]
            result, replacement, _ = future.result()
            record(context, result, replacement)
    return current


__all__ = [
    "ClosedEntityCandidateExtractor",
    "ClosedEntityFailure",
    "ClosedEntityFailureCode",
    "ClosedEntityRunKind",
    "ClosedEntityRunReport",
    "ClosedEntityRunStatus",
    "retry_closed_entity_extraction_failures",
    "run_closed_entity_extraction_full",
    "run_closed_entity_extraction_smoke",
]
