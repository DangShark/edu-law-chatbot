"""F49.2a: forced-Hierarchical retrieval only — the answer context, without an answer or a judge.

Each case runs the engine's evaluation boundary ``AdaptiveWorkflow.retrieve(bookrag_only=True)``
on the served profile: scope step, Hierarchical retrieval, evidence-set selection, the answer
budget and B4 packing — every step the answer LLM's context goes through — then stops. The
clarification and router steps of a forced arm are skipped; they do not change what is
retrieved (both take the question's normalized context from the same analysis). Evidence is
scored with the capability scorer's own rule (``evidence_coverage.coverage``), so a probe row
and a scored run agree on "found". Rows are resumable by case; one Qwen call cap covers the
run, as in ``adaptive_adapter``.
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Protocol
from uuid import uuid4

from edu_law_rag.workflow.contracts import QuestionContext

from edu_law_eval.capability.adaptive_adapter import (
    CallCapReached,
    CallCounter,
    _lines,
    cap_providers,
    code_revision,
    config_sha256,
    context_units,
    research_environment,
)
from edu_law_eval.capability.dataset import Benchmark, GoldCase
from edu_law_eval.capability.evidence_coverage import coverage
from edu_law_eval.capability.run_contract import ContextUnit, SystemId
from edu_law_eval.diagnostic_budget import append_receipt

ROWS = "probe.jsonl"
PACKS = "packs.jsonl"  # the Hierarchical pack before the budget cut, for offline packing replays
MANIFEST = "probe-manifest.json"
SCHEMA = "hierarchical-probe-v1"
# A provider error that says nothing about the case: on resume the case runs again and its new
# row replaces the old one (readers keep the last row of each case).
TRANSIENT_ERRORS = frozenset({"PROVIDER_RATE_LIMIT"})


class RetrievingWorkflow(Protocol):
    async def retrieve(self, question: str, context: QuestionContext, *, request_id: str,
                       bookrag_only: bool = ...) -> Any: ...


def probe_row(gold: GoldCase, run: Any, *, latency_ms: float) -> dict[str, Any]:
    """Pure: one probe row from a finished ``RetrievalRun``."""
    evidence = tuple(getattr(run, "evidence", ()) or ())
    trace = getattr(run, "trace", None)
    units = [ContextUnit.model_validate(u) for u in context_units(evidence)]
    found = coverage(gold, units)
    return {
        "caseId": gold.case_id,
        "status": getattr(run, "status", None),
        "errorCode": getattr(run, "error_code", None),
        "latencyMs": round(latency_ms),
        "providerCalls": getattr(trace, "provider_call_count", None),
        "evidence": {name: {"recall": c.recall, "allFound": c.all_found,
                            "requiredFound": list(c.required_found),
                            "acceptableFound": list(c.acceptable_found)}
                     for name, c in found.items()},
        "contextBytes": sum(u.size for u in units),
        "units": [{"nodeId": e.node_id, "bytes": len(e.text.encode("utf-8"))} for e in evidence],
        "retrievalPlan": getattr(trace, "retrieval_plan", None),
        "structuralPacking": getattr(trace, "structural_packing", None),
        "hierarchicalPack": getattr(trace, "hierarchical_pack", None),
    }


def pack_row(gold: GoldCase, run: Any) -> dict[str, Any]:
    """Pure: the pre-cut pack and the walk's origins the boundary returned, for replays."""
    diagnostics = getattr(run, "diagnostics", None) or {}
    origins = diagnostics.get("bookIndexRelations")
    return {"caseId": gold.case_id,
            "pack": list(diagnostics.get("hierarchicalPackEvidence") or ()),
            "origins": dict(origins) if isinstance(origins, Mapping) else {}}


@dataclass
class HierarchicalProbe:
    benchmark: Benchmark
    output: Path
    environment: Mapping[str, str]
    code_revision: str
    counter: CallCounter

    def __post_init__(self) -> None:
        self.output.mkdir(parents=True, exist_ok=True)
        manifest = {
            "schemaVersion": SCHEMA, "datasetSha256": self.benchmark.sha256,
            "configSha256": config_sha256(SystemId.FORCED_HIERARCHICAL, self.environment),
            "codeRevision": self.code_revision, "cases": len(self.benchmark.cases),
        }
        path = self.output / MANIFEST
        if path.exists():
            existing = json.loads(path.read_text(encoding="utf-8"))
            keys = ("schemaVersion", "datasetSha256", "configSha256", "codeRevision")
            if any(existing.get(k) != manifest[k] for k in keys):
                raise ValueError("output holds a probe of another dataset, config or code")
        else:
            path.write_text(json.dumps({**manifest, "createdAt": datetime.now(UTC).isoformat()},
                                       indent=2) + "\n", encoding="utf-8")

    async def run(self, workflow: RetrievingWorkflow, *, parallel: int = 1) -> dict[str, Any]:
        if parallel < 1:
            raise ValueError("parallel must be at least 1")
        rows = self.output / ROWS
        done = {c for c, r in latest(_lines(rows)).items()
                if not (r.get("status") == "ERROR" and r.get("errorCode") in TRANSIENT_ERRORS)}
        gate = asyncio.Semaphore(parallel)

        async def one(gold: GoldCase) -> None:
            async with gate:
                if self.counter.reached:
                    return
                started = datetime.now(UTC)
                try:
                    run = await workflow.retrieve(
                        gold.question, QuestionContext(),
                        request_id=f"probe-{gold.case_id}-{uuid4().hex[:8]}", bookrag_only=True)
                except CallCapReached:
                    return
                latency = (datetime.now(UTC) - started).total_seconds() * 1000
                if self.counter.reached:  # the cap cut this case part-way: no row
                    return
                append_receipt(self.output / PACKS, pack_row(gold, run))
                append_receipt(rows, probe_row(gold, run, latency_ms=latency))

        await asyncio.gather(*(one(g) for g in self.benchmark.cases if g.case_id not in done))
        written = list(latest(_lines(rows)).values())
        grounded = [r for r in written if r["evidence"]["FINAL"]["recall"] is not None]
        return {
            "rows": len(written), "complete": len(written) == len(self.benchmark.cases),
            "qwenCalls": self.counter.calls, "capReached": self.counter.reached,
            "grounded": len(grounded),
            "allFound": sum(bool(r["evidence"]["FINAL"]["allFound"]) for r in grounded),
            "meanRecall": (round(sum(r["evidence"]["FINAL"]["recall"] for r in grounded)
                                 / len(grounded), 4) if grounded else None),
        }


def with_overrides(environment: Mapping[str, str],
                   overrides: Mapping[str, str]) -> dict[str, str]:
    """The served profile with named ``ADAPTIVE_*`` keys changed for an experiment; the change
    enters the probe's config hash, so it cannot resume into a probe of another profile."""
    bad = sorted(key for key in overrides if not key.startswith("ADAPTIVE_"))
    if bad:
        raise ValueError(f"only ADAPTIVE_* keys can be overridden: {', '.join(bad)}")
    return {**environment, **overrides}


async def run_hierarchical_probe(root: Path, benchmark: Benchmark, output: Path, *,
                                 qwen_cap: int, base_environment: Mapping[str, str],
                                 parallel: int = 4,
                                 overrides: Mapping[str, str] | None = None) -> dict[str, Any]:
    """Build the served runtime (or the served profile with ``overrides``) with capped
    providers and probe every case not yet written."""
    from edu_law_rag.providers.query_factory import build_query_providers, runtime_deep_thinking
    from edu_law_rag.workflow.runtime import build_workflow_runtime

    environment = with_overrides(research_environment(base_environment), overrides or {})
    output.mkdir(parents=True, exist_ok=True)
    counter = CallCounter(qwen_cap, output / "qwen-calls.jsonl")
    counter.calls = len(_lines(counter.ledger))  # the cap spans resumptions
    with build_query_providers(environment, development_deep_thinking=runtime_deep_thinking(
            environment)) as providers:
        runtime = build_workflow_runtime(root, environment,
                                         providers=cap_providers(providers, counter))
        try:
            probe = HierarchicalProbe(benchmark, output, environment, code_revision(root), counter)
            return await probe.run(runtime.workflow, parallel=parallel)
        finally:
            runtime.close()


def latest(lines: Sequence[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """The last row of each case, in file order of first appearance."""
    last: dict[str, dict[str, Any]] = {}
    for line in lines:
        last[line["caseId"]] = line
    return last


def rows(output: Path) -> Sequence[dict[str, Any]]:
    return list(latest(_lines(output / ROWS)).values())


def packs(output: Path) -> dict[str, dict[str, Any]]:
    return latest(_lines(output / PACKS))


__all__ = ["TRANSIENT_ERRORS", "HierarchicalProbe", "latest", "pack_row", "packs", "probe_row",
           "rows", "run_hierarchical_probe", "with_overrides"]
