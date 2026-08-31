from __future__ import annotations

import hashlib
from concurrent.futures import ThreadPoolExecutor, as_completed
from enum import StrEnum
from pathlib import Path
from typing import Protocol, Self

from pydantic import Field, model_validator

from edu_law_rag.graph.relations.batch import (
    RelationExtractionBatchManifest,
    load_relation_batch_config,
)
from edu_law_rag.graph.relations.extraction import (
    SUPPORTED_RELATION_EXTRACTION_PROMPT_VERSIONS,
    RelationExtractionContext,
    RelationExtractionResponseError,
    RelationExtractionResult,
    RelationValidationCode,
)
from edu_law_rag.providers.chat import (
    ProviderRateLimitError,
    ProviderRequestError,
    ProviderResponseCode,
    ProviderResponseError,
)
from edu_law_rag.retrieval.contracts import ContractModel


class RelationFailureCode(StrEnum):
    INVALID_MODEL_OUTPUT = "INVALID_MODEL_OUTPUT"
    PROVIDER_INVALID_ENVELOPE = "PROVIDER_INVALID_ENVELOPE"
    PROVIDER_EMPTY_CONTENT = "PROVIDER_EMPTY_CONTENT"
    PROVIDER_TRUNCATED = "PROVIDER_TRUNCATED"
    PROVIDER_RATE_LIMIT = "PROVIDER_RATE_LIMIT"
    PROVIDER_REQUEST = "PROVIDER_REQUEST"


class RelationRunStatus(StrEnum):
    PARTIAL = "PARTIAL"
    COMPLETED = "COMPLETED"
    COMPLETED_WITH_FAILURES = "COMPLETED_WITH_FAILURES"


class RelationRunKind(StrEnum):
    SMOKE = "SMOKE"
    FULL = "FULL"


class RelationFailure(ContractModel):
    context_id: str = Field(min_length=1)
    model_name: str = Field(min_length=1)
    error_code: RelationFailureCode
    http_status: int | None = Field(default=None, ge=400, le=599)
    validation_code: RelationValidationCode | None = None
    validation_diagnostic: str | None = Field(default=None, max_length=1000)


class RelationExtractionReport(ContractModel):
    schema_version: str = "1.0"
    clean_tree_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    entity_candidates_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    canonical_entity_set_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    config_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    batch_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    manifest_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    model_name: str = Field(min_length=1)
    prompt_version: str = Field(min_length=1)
    selective_repair: bool | None = None
    run_kind: RelationRunKind
    target_context_ids: tuple[str, ...] = Field(min_length=1)
    seed_context_ids: tuple[str, ...] = ()
    successful_context_count: int = Field(ge=0)
    failed_context_count: int = Field(ge=0)
    completed: bool
    results: tuple[RelationExtractionResult, ...] = ()
    failures: tuple[RelationFailure, ...] = ()

    @property
    def entity_source_sha256(self) -> str:
        value = self.canonical_entity_set_sha256 or self.entity_candidates_sha256
        if value is None:
            raise ValueError("relation report requires one entity source hash")
        return value

    @property
    def processed_context_count(self) -> int:
        return self.successful_context_count + self.failed_context_count

    @property
    def run_status(self) -> RelationRunStatus:
        if not self.completed:
            return RelationRunStatus.PARTIAL
        if self.failed_context_count:
            return RelationRunStatus.COMPLETED_WITH_FAILURES
        return RelationRunStatus.COMPLETED

    @model_validator(mode="after")
    def validate_coverage_and_provenance(self) -> Self:
        has_candidates = self.entity_candidates_sha256 is not None
        has_canonical = self.canonical_entity_set_sha256 is not None
        if has_candidates == has_canonical:
            raise ValueError("relation report requires exactly one entity source hash")
        if self.schema_version == "1.0" and not has_candidates:
            raise ValueError("relation report v1 requires entityCandidatesSha256")
        if self.schema_version == "2.0" and not has_canonical:
            raise ValueError("relation report v2 requires canonicalEntitySetSha256")
        is_selective = self.selective_repair is True or (
            self.selective_repair is None
            and all(
                context_id.startswith("relation-repair-selective:")
                for context_id in self.target_context_ids
            )
        )
        expected_minimum = (
            5 if self.run_kind is RelationRunKind.SMOKE else (1 if is_selective else 6)
        )
        if len(self.target_context_ids) < expected_minimum:
            raise ValueError("relation report has too few target contexts for its run kind")
        if self.run_kind is RelationRunKind.SMOKE and len(self.target_context_ids) != 5:
            raise ValueError("relation smoke requires exactly five target contexts")
        if len(self.target_context_ids) != len(set(self.target_context_ids)):
            raise ValueError("relation report target context IDs must be unique")
        if self.target_context_ids[: len(self.seed_context_ids)] != self.seed_context_ids:
            raise ValueError("seed contexts must be a stable target prefix")
        result_ids = [result.context_id for result in self.results]
        failure_ids = [failure.context_id for failure in self.failures]
        if len(result_ids) != len(set(result_ids)) or len(failure_ids) != len(set(failure_ids)):
            raise ValueError("relation report contains duplicate processed contexts")
        if set(result_ids).intersection(failure_ids):
            raise ValueError("a relation context cannot have both result and failure")
        if self.successful_context_count != len(self.results):
            raise ValueError("successfulContextCount does not match results")
        if self.failed_context_count != len(self.failures):
            raise ValueError("failedContextCount does not match failures")
        processed_ids = {*result_ids, *failure_ids}
        if not processed_ids.issubset(self.target_context_ids):
            raise ValueError("relation report references a context outside its targets")
        if self.completed != (self.processed_context_count == len(self.target_context_ids)):
            raise ValueError("completed does not match relation target coverage")
        if any(
            result.model_name != self.model_name or result.prompt_version != self.prompt_version
            for result in self.results
        ):
            raise ValueError("relation result provenance does not match the run")
        if any(failure.model_name != self.model_name for failure in self.failures):
            raise ValueError("relation failure provenance does not match the run")
        if not set(self.seed_context_ids).issubset(result_ids):
            raise ValueError("seed contexts must have successful relation results")
        return self


class RelationCandidateExtractor(Protocol):
    def extract(self, context: RelationExtractionContext) -> RelationExtractionResult: ...


def run_relation_extraction_smoke(
    *,
    config_path: Path,
    repository_root: Path,
    extractor: RelationCandidateExtractor,
    limit: int | None = None,
) -> RelationExtractionReport:
    repository_root = repository_root.resolve()
    config_path = _resolve(config_path, repository_root)
    config = load_relation_batch_config(config_path)
    if config.smoke_report_path is None or len(config.smoke_context_ids) != 5:
        raise ValueError("relation smoke config requires exactly five context IDs")
    return _run_targets(
        config_path=config_path,
        repository_root=repository_root,
        extractor=extractor,
        target_context_ids=config.smoke_context_ids,
        report_path=config.smoke_report_path,
        run_kind=RelationRunKind.SMOKE,
        limit=limit,
    )


def run_relation_extraction_full(
    *,
    config_path: Path,
    repository_root: Path,
    extractor: RelationCandidateExtractor,
    limit: int | None = None,
) -> RelationExtractionReport:
    repository_root = repository_root.resolve()
    config_path = _resolve(config_path, repository_root)
    config = load_relation_batch_config(config_path)
    if config.smoke_report_path is None:
        raise ValueError("full relation extraction requires a smoke report path")
    batch_path = _resolve(config.batch_path, repository_root)
    manifest_path = _resolve(config.manifest_path, repository_root)
    smoke_path = _resolve(config.smoke_report_path, repository_root)
    manifest = _load_manifest(manifest_path)
    smoke = RelationExtractionReport.model_validate_json(smoke_path.read_text(encoding="utf-8"))
    if (
        smoke.run_kind is not RelationRunKind.SMOKE
        or not smoke.completed
        or smoke.failed_context_count
        or smoke.target_context_ids != config.smoke_context_ids
        or not _report_matches_manifest(
            smoke,
            manifest=manifest,
            manifest_path=manifest_path,
            config_path=config_path,
            batch_path=batch_path,
        )
    ):
        raise ValueError("full relation extraction requires a compatible successful smoke")
    contexts = _load_contexts(batch_path)
    batch_ids = tuple(context.context_id for context in contexts)
    if len(batch_ids) != manifest.context_count or len(batch_ids) != len(set(batch_ids)):
        raise ValueError("prepared relation batch context coverage is invalid")
    smoke_ids = set(config.smoke_context_ids)
    target_ids = (
        *config.smoke_context_ids,
        *(context_id for context_id in batch_ids if context_id not in smoke_ids),
    )
    return _run_targets(
        config_path=config_path,
        repository_root=repository_root,
        extractor=extractor,
        target_context_ids=target_ids,
        report_path=_full_report_path(config.smoke_report_path),
        run_kind=RelationRunKind.FULL,
        seed_context_ids=config.smoke_context_ids,
        seed_results=smoke.results,
        limit=limit,
    )


def run_selective_relation_extraction(
    *,
    config_path: Path,
    repository_root: Path,
    extractor: RelationCandidateExtractor,
    limit: int | None = None,
) -> RelationExtractionReport:
    repository_root = repository_root.resolve()
    config_path = _resolve(config_path, repository_root)
    config = load_relation_batch_config(config_path)
    if config.repair_target_mode != "SELECTIVE_CASES" or config.full_report_path is None:
        raise ValueError("selective relation extraction requires SELECTIVE_CASES config")
    contexts = _load_contexts(_resolve(config.batch_path, repository_root))
    target_context_ids = tuple(context.context_id for context in contexts)
    return _run_targets(
        config_path=config_path,
        repository_root=repository_root,
        extractor=extractor,
        target_context_ids=target_context_ids,
        report_path=config.full_report_path,
        run_kind=RelationRunKind.FULL,
        limit=limit,
    )


def retry_relation_extraction_failures(
    *,
    config_path: Path,
    repository_root: Path,
    extractor: RelationCandidateExtractor,
    limit: int | None = None,
) -> RelationExtractionReport:
    if limit is not None and limit < 1:
        raise ValueError("limit must be at least one")
    repository_root = repository_root.resolve()
    config_path = _resolve(config_path, repository_root)
    config = load_relation_batch_config(config_path)
    if config.repair_target_mode == "SELECTIVE_CASES":
        if config.full_report_path is None:
            raise ValueError("selective relation retry requires a full report path")
        report_path = _resolve(config.full_report_path, repository_root)
        manifest = _load_manifest(_resolve(config.manifest_path, repository_root))
        current = RelationExtractionReport.model_validate_json(
            report_path.read_text(encoding="utf-8")
        )
        if current.run_kind is not RelationRunKind.FULL:
            raise ValueError("selective relation retry requires a full report")
        return _retry_report_failures(
            current=current,
            report_path=report_path,
            config_path=config_path,
            repository_root=repository_root,
            manifest=manifest,
            extractor=extractor,
            limit=limit,
        )
    if config.smoke_report_path is None:
        raise ValueError("relation retry requires a smoke report path")
    batch_path = _resolve(config.batch_path, repository_root)
    manifest_path = _resolve(config.manifest_path, repository_root)
    smoke_report_path = _resolve(config.smoke_report_path, repository_root)
    full_report_path = _resolve(_full_report_path(config.smoke_report_path), repository_root)
    report_path = full_report_path if full_report_path.exists() else smoke_report_path
    manifest = _load_manifest(manifest_path)
    current = RelationExtractionReport.model_validate_json(report_path.read_text(encoding="utf-8"))
    expected_kind = (
        RelationRunKind.FULL if report_path == full_report_path else RelationRunKind.SMOKE
    )
    if current.run_kind is not expected_kind or not _report_matches_manifest(
        current,
        manifest=manifest,
        manifest_path=manifest_path,
        config_path=config_path,
        batch_path=batch_path,
    ):
        raise ValueError("existing relation report is incompatible with retry")
    return _retry_report_failures(
        current=current,
        report_path=report_path,
        config_path=config_path,
        repository_root=repository_root,
        manifest=manifest,
        extractor=extractor,
        limit=limit,
    )


def _retry_report_failures(
    *,
    current: RelationExtractionReport,
    report_path: Path,
    config_path: Path,
    repository_root: Path,
    manifest: RelationExtractionBatchManifest,
    extractor: RelationCandidateExtractor,
    limit: int | None,
) -> RelationExtractionReport:
    config = load_relation_batch_config(config_path)
    batch_path = _resolve(config.batch_path, repository_root)
    manifest_path = _resolve(config.manifest_path, repository_root)
    _assert_manifest_inputs(
        manifest,
        config_path=config_path,
        batch_path=batch_path,
        clean_tree_path=_resolve(config.clean_tree_path, repository_root),
        entity_candidates_path=_resolve(config.entity_source_path, repository_root),
        source_graph_path=(
            _resolve(config.source_graph_path, repository_root)
            if config.source_graph_path is not None
            else None
        ),
        source_context_batch_path=(
            _resolve(config.source_context_batch_path, repository_root)
            if config.source_context_batch_path is not None
            else None
        ),
        selective_repair_cases_path=(
            _resolve(config.selective_repair_cases_path, repository_root)
            if config.selective_repair_cases_path is not None
            else None
        ),
    )
    if not _report_matches_manifest(
        current,
        manifest=manifest,
        manifest_path=manifest_path,
        config_path=config_path,
        batch_path=batch_path,
    ):
        raise ValueError("existing relation report is incompatible with retry")
    contexts_by_id = {context.context_id: context for context in _load_contexts(batch_path)}
    failures_to_retry = current.failures[:limit] if limit else current.failures
    results = list(current.results)
    failures_by_id = {failure.context_id: failure for failure in current.failures}
    for previous in failures_to_retry:
        context = contexts_by_id.get(previous.context_id)
        if context is None:
            raise ValueError("relation retry references a context outside the batch")
        result, failure, stop = _attempt(
            extractor=extractor, context=context, model_name=manifest.model
        )
        if result is not None:
            _assert_result_provenance(result, context.context_id, manifest)
            results.append(result)
            failures_by_id.pop(context.context_id)
        elif failure is not None:
            failures_by_id[context.context_id] = failure
        current = _new_report(
            manifest=manifest,
            manifest_sha256=_sha256(manifest_path),
            target_context_ids=current.target_context_ids,
            run_kind=current.run_kind,
            seed_context_ids=current.seed_context_ids,
            results=tuple(results),
            failures=tuple(
                failures_by_id[context_id]
                for context_id in current.target_context_ids
                if context_id in failures_by_id
            ),
        )
        _write_report(report_path, current)
        if stop:
            break
    return current


def _run_targets(
    *,
    config_path: Path,
    repository_root: Path,
    extractor: RelationCandidateExtractor,
    target_context_ids: tuple[str, ...],
    report_path: Path,
    run_kind: RelationRunKind,
    seed_context_ids: tuple[str, ...] = (),
    seed_results: tuple[RelationExtractionResult, ...] = (),
    limit: int | None = None,
) -> RelationExtractionReport:
    if limit is not None and limit < 1:
        raise ValueError("limit must be at least one")
    config = load_relation_batch_config(config_path)
    batch_path = _resolve(config.batch_path, repository_root)
    manifest_path = _resolve(config.manifest_path, repository_root)
    report_path = _resolve(report_path, repository_root)
    _assert_report_path(report_path, repository_root)
    manifest = _load_manifest(manifest_path)
    _assert_manifest_inputs(
        manifest,
        config_path=config_path,
        batch_path=batch_path,
        clean_tree_path=_resolve(config.clean_tree_path, repository_root),
        entity_candidates_path=_resolve(config.entity_source_path, repository_root),
        source_graph_path=(
            _resolve(config.source_graph_path, repository_root)
            if config.source_graph_path is not None
            else None
        ),
        source_context_batch_path=(
            _resolve(config.source_context_batch_path, repository_root)
            if config.source_context_batch_path is not None
            else None
        ),
        selective_repair_cases_path=(
            _resolve(config.selective_repair_cases_path, repository_root)
            if config.selective_repair_cases_path is not None
            else None
        ),
    )
    contexts = _load_contexts(batch_path)
    contexts_by_id = {context.context_id: context for context in contexts}
    if len(contexts_by_id) != len(contexts) or any(
        context_id not in contexts_by_id for context_id in target_context_ids
    ):
        raise ValueError("relation extraction targets do not match the prepared batch")

    results = seed_results
    failures: tuple[RelationFailure, ...] = ()
    manifest_sha256 = _sha256(manifest_path)
    if report_path.exists():
        existing = RelationExtractionReport.model_validate_json(
            report_path.read_text(encoding="utf-8")
        )
        if (
            existing.run_kind is not run_kind
            or existing.target_context_ids != target_context_ids
            or existing.seed_context_ids != seed_context_ids
            or not _report_matches_manifest(
                existing,
                manifest=manifest,
                manifest_path=manifest_path,
                config_path=config_path,
                batch_path=batch_path,
            )
        ):
            raise ValueError("existing relation report is incompatible with this run")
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
    processed_ids = {
        *(result.context_id for result in current.results),
        *(failure.context_id for failure in current.failures),
    }
    remaining = tuple(
        context_id for context_id in target_context_ids if context_id not in processed_ids
    )
    if limit is not None:
        remaining = remaining[:limit]
    results_by_id = {result.context_id: result for result in results}
    failures_by_id = {failure.context_id: failure for failure in failures}

    def record(
        context_id: str,
        result: RelationExtractionResult | None,
        failure: RelationFailure | None,
    ) -> None:
        nonlocal current
        if result is not None:
            _assert_result_provenance(result, context_id, manifest)
            results_by_id[context_id] = result
            failures_by_id.pop(context_id, None)
        elif failure is not None:
            failures_by_id[context_id] = failure
        current = _new_report(
            manifest=manifest,
            manifest_sha256=manifest_sha256,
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
        for context_id in remaining:
            result, failure, stop = _attempt(
                extractor=extractor,
                context=contexts_by_id[context_id],
                model_name=manifest.model,
            )
            record(context_id, result, failure)
            if stop:
                break
        return current

    with ThreadPoolExecutor(max_workers=config.max_concurrency) as executor:
        futures = {
            executor.submit(
                _attempt,
                extractor=extractor,
                context=contexts_by_id[context_id],
                model_name=manifest.model,
            ): context_id
            for context_id in remaining
        }
        for future in as_completed(futures):
            context_id = futures[future]
            result, failure, _ = future.result()
            record(context_id, result, failure)
    return current


def _attempt(
    *,
    extractor: RelationCandidateExtractor,
    context: RelationExtractionContext,
    model_name: str,
) -> tuple[RelationExtractionResult | None, RelationFailure | None, bool]:
    try:
        return extractor.extract(context), None, False
    except RelationExtractionResponseError as exc:
        return (
            None,
            _failure(
                context,
                model_name,
                RelationFailureCode.INVALID_MODEL_OUTPUT,
                validation_code=exc.code,
                validation_diagnostic=exc.diagnostic,
            ),
            False,
        )
    except ProviderRateLimitError as exc:
        return (
            None,
            _failure(
                context,
                model_name,
                RelationFailureCode.PROVIDER_RATE_LIMIT,
                http_status=exc.status_code,
            ),
            True,
        )
    except ProviderRequestError as exc:
        return (
            None,
            _failure(
                context,
                model_name,
                RelationFailureCode.PROVIDER_REQUEST,
                http_status=exc.status_code,
            ),
            False,
        )
    except ProviderResponseError as exc:
        code = {
            ProviderResponseCode.INVALID_ENVELOPE: RelationFailureCode.PROVIDER_INVALID_ENVELOPE,
            ProviderResponseCode.EMPTY_CONTENT: RelationFailureCode.PROVIDER_EMPTY_CONTENT,
            ProviderResponseCode.TRUNCATED: RelationFailureCode.PROVIDER_TRUNCATED,
        }[exc.code]
    return None, _failure(context, model_name, code), False


def _failure(
    context: RelationExtractionContext,
    model_name: str,
    code: RelationFailureCode,
    *,
    http_status: int | None = None,
    validation_code: RelationValidationCode | None = None,
    validation_diagnostic: str | None = None,
) -> RelationFailure:
    return RelationFailure(
        context_id=context.context_id,
        model_name=model_name,
        error_code=code,
        http_status=http_status,
        validation_code=validation_code,
        validation_diagnostic=validation_diagnostic,
    )


def _new_report(
    *,
    manifest: RelationExtractionBatchManifest,
    manifest_sha256: str,
    target_context_ids: tuple[str, ...],
    run_kind: RelationRunKind,
    seed_context_ids: tuple[str, ...],
    results: tuple[RelationExtractionResult, ...],
    failures: tuple[RelationFailure, ...],
) -> RelationExtractionReport:
    return RelationExtractionReport(
        schema_version=manifest.schema_version,
        clean_tree_sha256=manifest.clean_tree_sha256,
        entity_candidates_sha256=manifest.entity_candidates_sha256,
        canonical_entity_set_sha256=manifest.canonical_entity_set_sha256,
        config_sha256=manifest.config_sha256,
        batch_sha256=manifest.batch_sha256,
        manifest_sha256=manifest_sha256,
        model_name=manifest.model,
        prompt_version=manifest.prompt_version,
        selective_repair=(manifest.repair_target_mode == "SELECTIVE_CASES"),
        run_kind=run_kind,
        target_context_ids=target_context_ids,
        seed_context_ids=seed_context_ids,
        successful_context_count=len(results),
        failed_context_count=len(failures),
        completed=len(results) + len(failures) == len(target_context_ids),
        results=results,
        failures=failures,
    )


def _assert_manifest_inputs(
    manifest: RelationExtractionBatchManifest,
    *,
    config_path: Path,
    batch_path: Path,
    clean_tree_path: Path,
    entity_candidates_path: Path,
    source_graph_path: Path | None,
    source_context_batch_path: Path | None,
    selective_repair_cases_path: Path | None,
) -> None:
    if (
        manifest.clean_tree_sha256 != _sha256(clean_tree_path)
        or manifest.entity_source_sha256 != _sha256(entity_candidates_path)
        or manifest.config_sha256 != _sha256(config_path)
        or manifest.batch_sha256 != _sha256(batch_path)
        or manifest.prompt_version not in SUPPORTED_RELATION_EXTRACTION_PROMPT_VERSIONS
        or (
            manifest.source_graph_sha256
            != (_sha256(source_graph_path) if source_graph_path is not None else None)
        )
        or (
            manifest.source_context_batch_sha256
            != (
                _sha256(source_context_batch_path)
                if source_context_batch_path is not None
                else None
            )
        )
        or (
            manifest.selective_repair_cases_sha256
            != (
                _sha256(selective_repair_cases_path)
                if selective_repair_cases_path is not None
                else None
            )
        )
    ):
        raise ValueError("relation extraction inputs do not match the prepared manifest")


def _report_matches_manifest(
    report: RelationExtractionReport,
    *,
    manifest: RelationExtractionBatchManifest,
    manifest_path: Path,
    config_path: Path,
    batch_path: Path,
) -> bool:
    return (
        report.clean_tree_sha256 == manifest.clean_tree_sha256
        and report.entity_source_sha256 == manifest.entity_source_sha256
        and report.config_sha256 == _sha256(config_path)
        and report.batch_sha256 == _sha256(batch_path)
        and report.manifest_sha256 == _sha256(manifest_path)
        and report.model_name == manifest.model
        and report.prompt_version == manifest.prompt_version
    )


def _assert_result_provenance(
    result: RelationExtractionResult,
    context_id: str,
    manifest: RelationExtractionBatchManifest,
) -> None:
    if (
        result.context_id != context_id
        or result.model_name != manifest.model
        or result.prompt_version != manifest.prompt_version
    ):
        raise ValueError("relation extractor returned incompatible provenance")


def _load_manifest(path: Path) -> RelationExtractionBatchManifest:
    return RelationExtractionBatchManifest.model_validate_json(path.read_text(encoding="utf-8"))


def _load_contexts(path: Path) -> tuple[RelationExtractionContext, ...]:
    return tuple(
        RelationExtractionContext.model_validate_json(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    )


def _full_report_path(smoke_path: Path) -> Path:
    prefixes = (
        ("relation-smoke-", "relation-full-"),
        ("relation-repair-smoke-", "relation-repair-full-"),
    )
    for smoke_prefix, full_prefix in prefixes:
        if smoke_path.name.startswith(smoke_prefix):
            return smoke_path.with_name(smoke_path.name.replace(smoke_prefix, full_prefix, 1))
    raise ValueError("unsupported relation smoke report filename")


def _resolve(path: Path, repository_root: Path) -> Path:
    return path.resolve() if path.is_absolute() else (repository_root / path).resolve()


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _assert_report_path(path: Path, repository_root: Path) -> None:
    approved_roots = (
        (repository_root / "data/graph_extraction").resolve(),
        (repository_root / "tmp").resolve(),
    )
    if not any(path.is_relative_to(root) for root in approved_roots):
        raise ValueError("relation report must use an approved artifact directory")


def _write_report(path: Path, report: RelationExtractionReport) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = path.with_suffix(path.suffix + ".tmp")
    temporary_path.write_text(
        report.model_dump_json(indent=2, by_alias=True, exclude_none=True) + "\n",
        encoding="utf-8",
    )
    temporary_path.replace(path)


__all__ = [
    "RelationExtractionReport",
    "RelationFailure",
    "RelationFailureCode",
    "RelationRunKind",
    "RelationRunStatus",
    "retry_relation_extraction_failures",
    "run_relation_extraction_full",
    "run_relation_extraction_smoke",
    "run_selective_relation_extraction",
]
