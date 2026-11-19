"""The raw output contract every system emits for capability-v1 (ADR-0121).

A run directory holds ``run-manifest.json`` and ``records.jsonl`` (one record per case).
Systems never score themselves: the record carries what the user saw (answer text and the
displayed source labels) and the final context, in order, that the answer LLM read.
"""

from __future__ import annotations

import json
from enum import StrEnum
from pathlib import Path

from pydantic import Field, model_validator

from edu_law_eval.capability.dataset import Benchmark
from edu_law_eval.contracts import EvaluationModel

RUN_SCHEMA = "capability-run-v1"
# Adaptive's answer context; a larger context is allowed but flagged (overBudget) in reports.
MAX_CONTEXT_BYTES = 24_000


class SystemId(StrEnum):
    ADAPTIVE = "ADAPTIVE"
    FORCED_HYBRID = "FORCED_HYBRID"
    FORCED_HIERARCHICAL = "FORCED_HIERARCHICAL"
    LIGHTRAG = "LIGHTRAG"
    RAPTOR = "RAPTOR"


FORCED_ROUTE: dict[SystemId, str] = {
    SystemId.FORCED_HYBRID: "HYBRID_RAG",
    SystemId.FORCED_HIERARCHICAL: "HIERARCHICAL_RAG",
}


class ResponseType(StrEnum):
    ANSWER = "ANSWER"
    ABSTENTION = "ABSTENTION"
    CLARIFICATION = "CLARIFICATION"
    ERROR = "ERROR"


class UnitKind(StrEnum):
    SOURCE = "SOURCE"    # regulation text copied from the corpus
    DERIVED = "DERIVED"  # model-written text: RAPTOR summaries, LightRAG entity/relation notes


DOCUMENT_IDS = ("vnu_qd_3079_2010", "vnu_qd_5115_2014", "vnu_qd_3626_2022")


class ContextUnit(EvaluationModel):
    """One unit of the final context, as the answer LLM read it.

    ``document_ids`` names the regulation(s) a SOURCE unit's text comes from, so a rule
    repeated word for word in another regulation is not credited to the wrong one.
    """

    text: str = Field(min_length=1)
    kind: UnitKind
    document_ids: tuple[str, ...] = ()
    source_id: str | None = None

    @model_validator(mode="after")
    def _documents(self) -> ContextUnit:
        if not set(self.document_ids) <= set(DOCUMENT_IDS):
            raise ValueError("unknown documentId in context unit")
        if self.kind is UnitKind.SOURCE and not self.document_ids:
            raise ValueError("SOURCE units must name their regulation")
        return self

    @property
    def size(self) -> int:
        return len(self.text.encode("utf-8"))


class RunRecord(EvaluationModel):
    case_id: str = Field(pattern=r"^(cap|test)-\d{3}$")  # capability-v1 or test-v1
    response_type: ResponseType
    answer_text: str | None = Field(default=None, max_length=40_000)
    citation_labels: tuple[str, ...] = Field(default=(), max_length=60)
    context_units: tuple[ContextUnit, ...] = ()
    route: str | None = Field(default=None, pattern=r"^(HYBRID_RAG|HIERARCHICAL_RAG|GENERAL_LLM)$")
    error_code: str | None = Field(default=None, max_length=120)
    latency_ms: float | None = Field(default=None, ge=0)
    llm_calls: int | None = Field(default=None, ge=0)

    @model_validator(mode="after")
    def _shape(self) -> RunRecord:
        if self.response_type is ResponseType.ERROR:
            if not self.error_code:
                raise ValueError("ERROR records need errorCode")
        elif not (self.answer_text and self.answer_text.strip()):
            raise ValueError("non-ERROR records need the answer text the user saw")
        return self

    @property
    def context_bytes(self) -> int:
        return sum(unit.size for unit in self.context_units)

    @property
    def visible_text(self) -> str:
        """Everything the user saw: the answer and the displayed source labels."""
        parts = [self.answer_text or "", *self.citation_labels]
        return "\n".join(part for part in parts if part)


class RunManifest(EvaluationModel):
    schema_version: str = Field(pattern=f"^{RUN_SCHEMA}$")
    system: SystemId
    run_id: str = Field(min_length=1, max_length=120)
    dataset_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    created_at: str = Field(min_length=1)
    code_revision: str = Field(min_length=1)
    config_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    answer_model: str = Field(min_length=1)
    # None when the system's budget is not in bytes (LightRAG counts tokens); say it in the note.
    context_budget_bytes: int | None = Field(default=None, gt=0)
    context_budget_note: str | None = Field(default=None, max_length=300)
    # F40: a run merged from a first run and infrastructure retry runs names them, in order,
    # and the cases whose record comes from a retry. ``recovered_cases`` lists records rebuilt
    # offline from the saved raw answer, under the policy in ``recovery_note``.
    run_folders: tuple[str, ...] = ()
    retried_cases: tuple[str, ...] = ()
    recovered_cases: tuple[str, ...] = ()
    recovery_note: str | None = Field(default=None, max_length=300)
    # F41: why parts with different config hashes were accepted as one run (``merge_runs``).
    merge_note: str | None = Field(default=None, max_length=1000)

    @model_validator(mode="after")
    def _budget(self) -> RunManifest:
        if self.context_budget_bytes is None and not self.context_budget_note:
            raise ValueError("a run without a byte budget must describe its budget")
        if self.recovered_cases and not self.recovery_note:
            raise ValueError("recovered records need the recovery policy (recoveryNote)")
        return self


class RunContractError(ValueError):
    """A run directory does not satisfy the capability-v1 contract."""


class SystemRun(EvaluationModel):
    manifest: RunManifest
    records: tuple[RunRecord, ...]

    def by_case(self) -> dict[str, RunRecord]:
        return {r.case_id: r for r in self.records}


def load_run(directory: Path, benchmark: Benchmark) -> SystemRun:
    manifest = RunManifest.model_validate_json(
        (directory / "run-manifest.json").read_text(encoding="utf-8"))
    if not benchmark.accepts_dataset(manifest.dataset_sha256):
        raise RunContractError(f"{directory}: run was made on another dataset")
    records = []
    for number, line in enumerate(
            (directory / "records.jsonl").read_text(encoding="utf-8").splitlines(), 1):
        if line.strip():
            try:
                records.append(RunRecord.model_validate(json.loads(line)))
            except ValueError as exc:
                raise RunContractError(f"{directory}: records.jsonl line {number}: {exc}") from exc
    seen = [r.case_id for r in records]
    expected = {c.case_id for c in benchmark.cases}
    if len(seen) != len(set(seen)):
        raise RunContractError(f"{directory}: duplicate caseId")
    if set(seen) != expected:
        missing, extra = sorted(expected - set(seen)), sorted(set(seen) - expected)
        raise RunContractError(f"{directory}: missing {missing[:5]} extra {extra[:5]}")
    forced = FORCED_ROUTE.get(manifest.system)
    for record in records:
        if manifest.system in (SystemId.LIGHTRAG, SystemId.RAPTOR) and record.route is not None:
            raise RunContractError(f"{record.case_id}: only Adaptive arms report a route")
        # A forced arm keeps the router's scope guard, so GENERAL_LLM stays possible (T164 F18).
        if forced and record.route not in (forced, "GENERAL_LLM", None):
            raise RunContractError(f"{record.case_id}: forced arm left its branch")
    order = {c.case_id: i for i, c in enumerate(benchmark.cases)}
    return SystemRun(manifest=manifest,
                     records=tuple(sorted(records, key=lambda r: order[r.case_id])))
