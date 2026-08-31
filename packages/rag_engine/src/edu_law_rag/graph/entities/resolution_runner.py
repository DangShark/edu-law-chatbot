from __future__ import annotations

import hashlib
from concurrent.futures import ThreadPoolExecutor, as_completed
from enum import StrEnum
from pathlib import Path
from typing import Protocol, Self

from pydantic import Field, model_validator

from edu_law_rag.graph.entities.resolution import (
    ENTITY_RESOLUTION_PROMPT_VERSION,
    EntityIdentityManifest,
    EntityResolutionBatch,
    EntityResolutionResponseError,
    EntityResolutionResult,
    EntityResolutionValidationCode,
)
from edu_law_rag.providers.chat import (
    ProviderRateLimitError,
    ProviderRequestError,
    ProviderResponseError,
)
from edu_law_rag.retrieval.contracts import ContractModel


class EntityResolutionReviewer(Protocol):
    def review(self, batch: EntityResolutionBatch) -> EntityResolutionResult: ...


class EntityResolutionFailureCode(StrEnum):
    INVALID_MODEL_OUTPUT = "INVALID_MODEL_OUTPUT"
    PROVIDER_RATE_LIMIT = "PROVIDER_RATE_LIMIT"
    PROVIDER_REQUEST = "PROVIDER_REQUEST"
    PROVIDER_RESPONSE = "PROVIDER_RESPONSE"


class EntityResolutionFailure(ContractModel):
    batch_id: str = Field(min_length=1)
    model_name: str = Field(min_length=1)
    error_code: EntityResolutionFailureCode
    http_status: int | None = Field(default=None, ge=400, le=599)
    validation_code: EntityResolutionValidationCode | None = None
    diagnostic: str | None = Field(default=None, min_length=1, max_length=1_000)


class EntityResolutionRunReport(ContractModel):
    schema_version: str = "1.0"
    clean_tree_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    source_graph_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    case_manifest_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    batch_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    model_name: str = Field(min_length=1)
    prompt_version: str = ENTITY_RESOLUTION_PROMPT_VERSION
    target_batch_ids: tuple[str, ...] = Field(min_length=1)
    successful_batch_count: int = Field(ge=0)
    failed_batch_count: int = Field(ge=0)
    completed: bool
    results: tuple[EntityResolutionResult, ...] = ()
    failures: tuple[EntityResolutionFailure, ...] = ()

    @model_validator(mode="after")
    def validate_coverage(self) -> Self:
        result_ids = [result.batch_id for result in self.results]
        failure_ids = [failure.batch_id for failure in self.failures]
        if len(result_ids) != len(set(result_ids)) or len(failure_ids) != len(set(failure_ids)):
            raise ValueError("entity-resolution report contains duplicate batch IDs")
        if set(result_ids).intersection(failure_ids):
            raise ValueError("an entity-resolution batch cannot succeed and fail")
        if self.successful_batch_count != len(self.results):
            raise ValueError("successfulBatchCount does not match results")
        if self.failed_batch_count != len(self.failures):
            raise ValueError("failedBatchCount does not match failures")
        processed = {*result_ids, *failure_ids}
        if not processed.issubset(self.target_batch_ids):
            raise ValueError("entity-resolution report references an unknown batch")
        if self.completed != (len(processed) == len(self.target_batch_ids)):
            raise ValueError("completed does not match entity-resolution coverage")
        if any(
            result.model_name != self.model_name or result.prompt_version != self.prompt_version
            for result in self.results
        ):
            raise ValueError("entity-resolution result provenance does not match report")
        return self


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _batch_sha256(batches: tuple[EntityResolutionBatch, ...]) -> str:
    payload = "\n".join(batch.model_dump_json(by_alias=True) for batch in batches)
    return hashlib.sha256(payload.encode()).hexdigest()


def _write_report(path: Path, report: EntityResolutionRunReport) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = path.with_suffix(path.suffix + ".tmp")
    temporary_path.write_text(
        report.model_dump_json(indent=2, by_alias=True) + "\n", encoding="utf-8"
    )
    temporary_path.replace(path)


def _failure_from_exception(
    *, batch_id: str, model_name: str, error: Exception
) -> EntityResolutionFailure:
    if isinstance(error, ProviderRateLimitError):
        code = EntityResolutionFailureCode.PROVIDER_RATE_LIMIT
        status = error.status_code
    elif isinstance(error, ProviderRequestError):
        code = EntityResolutionFailureCode.PROVIDER_REQUEST
        status = error.status_code
    elif isinstance(error, ProviderResponseError):
        code = EntityResolutionFailureCode.PROVIDER_RESPONSE
        status = None
    else:
        code = EntityResolutionFailureCode.INVALID_MODEL_OUTPUT
        status = None
    validation_code = error.code if isinstance(error, EntityResolutionResponseError) else None
    diagnostic = error.diagnostic if isinstance(error, EntityResolutionResponseError) else None
    return EntityResolutionFailure(
        batch_id=batch_id,
        model_name=model_name,
        error_code=code,
        http_status=status,
        validation_code=validation_code,
        diagnostic=diagnostic,
    )


def _report_matches_inputs(
    report: EntityResolutionRunReport,
    *,
    manifest: EntityIdentityManifest,
    manifest_path: Path,
    batches: tuple[EntityResolutionBatch, ...],
    model_name: str,
) -> bool:
    return (
        report.clean_tree_sha256 == manifest.clean_tree_sha256
        and report.source_graph_sha256 == manifest.source_graph_sha256
        and report.case_manifest_sha256 == _sha256(manifest_path)
        and report.batch_sha256 == _batch_sha256(batches)
        and report.model_name == model_name
        and report.prompt_version == ENTITY_RESOLUTION_PROMPT_VERSION
        and report.target_batch_ids == tuple(batch.batch_id for batch in batches)
    )


def _seed_report(
    *,
    seed_report_path: Path,
    manifest: EntityIdentityManifest,
    manifest_path: Path,
    batches: tuple[EntityResolutionBatch, ...],
    model_name: str,
    prior_manifest_path: Path | None = None,
) -> EntityResolutionRunReport:
    seed = EntityResolutionRunReport.model_validate_json(
        seed_report_path.read_text(encoding="utf-8")
    )
    if prior_manifest_path is None:
        seed_manifest = manifest
        seed_manifest_hash = _sha256(manifest_path)
    else:
        seed_manifest = EntityIdentityManifest.model_validate_json(
            prior_manifest_path.read_text(encoding="utf-8")
        )
        seed_manifest_hash = _sha256(prior_manifest_path)
    if (
        seed.clean_tree_sha256 != manifest.clean_tree_sha256
        or seed.source_graph_sha256 != seed_manifest.source_graph_sha256
        or seed.case_manifest_sha256 != seed_manifest_hash
        or seed.model_name != model_name
        or seed.prompt_version != ENTITY_RESOLUTION_PROMPT_VERSION
    ):
        raise ValueError("entity-resolution seed report does not match seed sources")
    reusable_case_ids = set(case.case_id for case in manifest.cases)
    if prior_manifest_path is not None:
        prior_by_id = {case.case_id: case for case in seed_manifest.cases}
        reusable_case_ids = {
            case.case_id
            for case in manifest.cases
            if case.case_id in prior_by_id and case == prior_by_id[case.case_id]
        }
    decision_by_case = {
        decision.case_id: decision for result in seed.results for decision in result.decisions
    }
    seeded_results = tuple(
        EntityResolutionResult(
            batch_id=batch.batch_id,
            model_name=model_name,
            decisions=tuple(decision_by_case[case.case_id] for case in batch.cases),
        )
        for batch in batches
        if all(
            case.case_id in decision_by_case and case.case_id in reusable_case_ids
            for case in batch.cases
        )
    )
    target_batch_ids = tuple(batch.batch_id for batch in batches)
    return EntityResolutionRunReport(
        clean_tree_sha256=manifest.clean_tree_sha256,
        source_graph_sha256=manifest.source_graph_sha256,
        case_manifest_sha256=_sha256(manifest_path),
        batch_sha256=_batch_sha256(batches),
        model_name=model_name,
        target_batch_ids=target_batch_ids,
        successful_batch_count=len(seeded_results),
        failed_batch_count=0,
        completed=len(seeded_results) == len(target_batch_ids),
        results=tuple(sorted(seeded_results, key=lambda result: result.batch_id)),
    )


def validate_entity_resolution_coverage(
    manifest: EntityIdentityManifest,
    report: EntityResolutionRunReport,
) -> None:
    if not report.completed or report.failed_batch_count:
        raise ValueError("entity-resolution proposal report is incomplete or has failures")
    expected_case_ids = {case.case_id for case in manifest.cases}
    actual_case_ids = [
        decision.case_id for result in report.results for decision in result.decisions
    ]
    if (
        len(actual_case_ids) != len(set(actual_case_ids))
        or set(actual_case_ids) != expected_case_ids
    ):
        raise ValueError("entity-resolution proposal must cover the exact case manifest")


def run_entity_resolution(
    *,
    manifest: EntityIdentityManifest,
    manifest_path: Path,
    batches: tuple[EntityResolutionBatch, ...],
    output_path: Path,
    reviewer: EntityResolutionReviewer,
    model_name: str,
    repository_root: Path,
    limit: int | None = None,
    retry_failures: bool = False,
    max_concurrency: int = 1,
    seed_report_path: Path | None = None,
    prior_manifest_path: Path | None = None,
) -> EntityResolutionRunReport:
    if not batches:
        raise ValueError("entity resolution requires at least one batch")
    if limit is not None and limit < 1:
        raise ValueError("entity-resolution limit must be at least one")
    if not 1 <= max_concurrency <= 4:
        raise ValueError("entity-resolution concurrency must be between one and four")
    repository_root = repository_root.resolve()
    manifest_path = manifest_path.resolve()
    output_path = output_path.resolve()
    if seed_report_path is not None:
        seed_report_path = seed_report_path.resolve()
    if prior_manifest_path is not None:
        prior_manifest_path = prior_manifest_path.resolve()
    if prior_manifest_path is not None and seed_report_path is None:
        raise ValueError("cross-source entity seed requires a prior proposal report")
    allowed_root = repository_root / "data/graph_extraction"
    temporary_root = repository_root / "tmp"
    if not (
        manifest_path.is_relative_to(allowed_root) or manifest_path.is_relative_to(temporary_root)
    ):
        raise ValueError("entity-resolution manifest path is outside approved directories")
    if not (output_path.is_relative_to(allowed_root) or output_path.is_relative_to(temporary_root)):
        raise ValueError("entity-resolution report path is outside approved directories")
    if seed_report_path is not None and not (
        seed_report_path.is_relative_to(allowed_root)
        or seed_report_path.is_relative_to(temporary_root)
    ):
        raise ValueError("entity-resolution seed path is outside approved directories")
    if prior_manifest_path is not None and not (
        prior_manifest_path.is_relative_to(allowed_root)
        or prior_manifest_path.is_relative_to(temporary_root)
    ):
        raise ValueError("entity-resolution prior manifest is outside approved directories")
    target_batch_ids = tuple(batch.batch_id for batch in batches)
    if len(target_batch_ids) != len(set(target_batch_ids)):
        raise ValueError("entity-resolution batch IDs must be unique")

    if output_path.exists():
        current = EntityResolutionRunReport.model_validate_json(
            output_path.read_text(encoding="utf-8")
        )
        if not _report_matches_inputs(
            current,
            manifest=manifest,
            manifest_path=manifest_path,
            batches=batches,
            model_name=model_name,
        ):
            raise ValueError("existing entity-resolution report does not match current inputs")
    elif seed_report_path is not None:
        current = _seed_report(
            seed_report_path=seed_report_path,
            manifest=manifest,
            manifest_path=manifest_path,
            batches=batches,
            model_name=model_name,
            prior_manifest_path=prior_manifest_path,
        )
        _write_report(output_path, current)
    else:
        current = EntityResolutionRunReport(
            clean_tree_sha256=manifest.clean_tree_sha256,
            source_graph_sha256=manifest.source_graph_sha256,
            case_manifest_sha256=_sha256(manifest_path),
            batch_sha256=_batch_sha256(batches),
            model_name=model_name,
            target_batch_ids=target_batch_ids,
            successful_batch_count=0,
            failed_batch_count=0,
            completed=False,
        )

    results_by_id = {result.batch_id: result for result in current.results}
    failures_by_id = {failure.batch_id: failure for failure in current.failures}
    if retry_failures:
        target_batches = [batch for batch in batches if batch.batch_id in failures_by_id]
    else:
        processed = {*results_by_id, *failures_by_id}
        target_batches = [batch for batch in batches if batch.batch_id not in processed]
    if limit is not None:
        target_batches = target_batches[:limit]

    def record_outcome(
        batch: EntityResolutionBatch,
        *,
        result: EntityResolutionResult | None = None,
        error: Exception | None = None,
    ) -> None:
        nonlocal current
        if error is not None:
            failures_by_id[batch.batch_id] = _failure_from_exception(
                batch_id=batch.batch_id,
                model_name=model_name,
                error=error,
            )
        else:
            if result is None:
                raise AssertionError("successful entity-resolution outcome needs a result")
            results_by_id[batch.batch_id] = result
            failures_by_id.pop(batch.batch_id, None)
        processed_ids = {*results_by_id, *failures_by_id}
        current = EntityResolutionRunReport(
            clean_tree_sha256=manifest.clean_tree_sha256,
            source_graph_sha256=manifest.source_graph_sha256,
            case_manifest_sha256=_sha256(manifest_path),
            batch_sha256=_batch_sha256(batches),
            model_name=model_name,
            target_batch_ids=target_batch_ids,
            successful_batch_count=len(results_by_id),
            failed_batch_count=len(failures_by_id),
            completed=len(processed_ids) == len(target_batch_ids),
            results=tuple(results_by_id[key] for key in sorted(results_by_id)),
            failures=tuple(failures_by_id[key] for key in sorted(failures_by_id)),
        )
        _write_report(output_path, current)

    handled_errors = (
        EntityResolutionResponseError,
        ProviderRateLimitError,
        ProviderRequestError,
        ProviderResponseError,
    )
    if max_concurrency == 1:
        for batch in target_batches:
            try:
                result = reviewer.review(batch)
            except handled_errors as exc:
                record_outcome(batch, error=exc)
            else:
                record_outcome(batch, result=result)
    else:
        with ThreadPoolExecutor(max_workers=max_concurrency) as executor:
            futures = {executor.submit(reviewer.review, batch): batch for batch in target_batches}
            for future in as_completed(futures):
                batch = futures[future]
                try:
                    result = future.result()
                except handled_errors as exc:
                    record_outcome(batch, error=exc)
                else:
                    record_outcome(batch, result=result)
    if current.completed and not current.failed_batch_count:
        validate_entity_resolution_coverage(manifest, current)
    return current


__all__ = [
    "EntityResolutionFailure",
    "EntityResolutionFailureCode",
    "EntityResolutionReviewer",
    "EntityResolutionRunReport",
    "run_entity_resolution",
    "validate_entity_resolution_coverage",
]
