"""Run Adaptive and its two forced-branch arms on capability-v1 and emit ``capability-run-v1``.

All three arms use ``RESEARCH_PROFILE_ENVIRONMENT`` (ADR-0120 + F22.1), the engine's own
reasoning default (as the served app), and receive only the question text (the same input as
every baseline). A forced arm passes ``retrieval_route`` exactly as the T164 forced-Hybrid arm
did: the router still runs for the scope guard and a forced route never escalates.

The record holds what the user sees (answer, abstention reason, clarification question or
general answer with its notice; the source labels as the web UI prints them) and the final
context the answer LLM read (the last context snapshot). One Qwen call cap covers every role;
calls are written to a ledger before they are sent. A case interrupted mid-run is recorded
as an ERROR on resume, never answered again automatically.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import subprocess
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Protocol
from uuid import uuid4

from edu_law_rag.providers.chat import ChatMessage
from edu_law_rag.workflow.contracts import Citation, QuestionContext, Route

from edu_law_eval.capability.dataset import Benchmark, GoldCase
from edu_law_eval.capability.run_contract import (
    RUN_SCHEMA,
    ResponseType,
    RunManifest,
    RunRecord,
    SystemId,
)
from edu_law_eval.capability.run_trace import trace_record
from edu_law_eval.diagnostic_budget import append_receipt

ADAPTIVE_SYSTEMS = (SystemId.ADAPTIVE, SystemId.FORCED_HYBRID, SystemId.FORCED_HIERARCHICAL)
FORCED_RETRIEVAL_ROUTE: Mapping[SystemId, Route] = {
    SystemId.FORCED_HYBRID: Route.HYBRID_RAG,
    SystemId.FORCED_HIERARCHICAL: Route.HIERARCHICAL_RAG,
}
_YEARS = {"vnu_qd_3079_2010": 2010, "vnu_qd_5115_2014": 2014, "vnu_qd_3626_2022": 2022}


def citation_label(citation: Citation) -> str:
    """The label the web UI shows (apps/web/lib/document-labels.ts), e.g.
    "Quy chế 3079/QĐ-ĐHQGHN (2010) — Điều 51, Khoản 3"."""
    year = _YEARS.get(citation.document_id)
    number = citation.document_number
    document = (number if year is None else f"Quy chế {number}" if str(year) in number
                else f"Quy chế {number} ({year})")
    parts = [p for p in citation.hierarchy_path if p not in (number, "Quy chế đính kèm")]
    article = next((i for i, p in enumerate(parts) if p.startswith("Điều")), None)
    provision = ", ".join(parts[article:] if article is not None else parts) or number
    return f"{document} — {provision}"


def _route_of(response: Any) -> str | None:
    route = getattr(response, "route", None)
    if route is None:
        decision = getattr(getattr(response, "trace", None), "route_decision", None)
        route = getattr(decision, "route", None)
    value = getattr(route, "value", route)
    return value if value in ("HYBRID_RAG", "HIERARCHICAL_RAG", "GENERAL_LLM") else None


def context_units(final_evidence: Sequence[Any]) -> list[dict[str, Any]]:
    """The final context as capability ``contextUnits`` (every unit is quoted regulation text)."""
    return [{"text": e.text, "kind": "SOURCE", "documentIds": [e.document_id],
             "sourceId": e.node_id} for e in final_evidence]


def record_from_response(case_id: str, response: Any, final_evidence: Sequence[Any],
                         *, latency_ms: float | None = None,
                         llm_calls: int | None = None) -> RunRecord:
    """Pure conversion of one workflow response into a capability record."""
    kind = response.type
    units = context_units(final_evidence)
    common: dict[str, Any] = {"caseId": case_id, "route": _route_of(response),
                              "contextUnits": units, "latencyMs": latency_ms,
                              "llmCalls": llm_calls}
    if kind == "ANSWER":
        body = {"responseType": "ANSWER", "answerText": response.answer,
                "citationLabels": list(dict.fromkeys(citation_label(c)
                                                     for c in response.citations))}
    elif kind == "GENERAL_ANSWER":
        body = {"responseType": "ANSWER",
                "answerText": f"{response.answer}\n\n{response.notice}".strip()}
    elif kind == "ABSTENTION":
        body = {"responseType": "ABSTENTION", "answerText": response.reason}
    elif kind == "CLARIFICATION":
        body = {"responseType": "CLARIFICATION", "answerText": response.question}
    else:
        body = {"responseType": "ERROR", "errorCode": str(getattr(response, "code", kind))}
    return RunRecord.model_validate({**common, **body})


class CallCapReached(RuntimeError):
    """The Qwen call cap is spent; the case in progress is discarded and the run stops."""


@dataclass
class CallCounter:
    cap: int
    ledger: Path
    calls: int = 0
    reached: bool = False
    case_id: str | None = None

    def reserve(self, role: str) -> None:
        if self.calls >= self.cap:
            self.reached = True
            raise CallCapReached(f"Qwen call cap {self.cap} reached")
        self.calls += 1
        append_receipt(self.ledger, {"call": self.calls, "role": role, "caseId": self.case_id,
                                     "at": datetime.now(UTC).isoformat()})


@dataclass
class CappedClient:
    """Counts every call of one provider role against the shared cap; forwards the rest."""

    original: Any
    counter: CallCounter
    role: str

    def complete_json(self, messages: Sequence[ChatMessage]) -> str:
        self.counter.reserve(self.role)
        result: str = self.original.complete_json(messages)
        return result

    def __getattr__(self, name: str) -> Any:
        return getattr(self.original, name)


ROLES = ("decision", "fast", "deep", "planner", "rerank", "support")


def cap_providers(providers: Any, counter: CallCounter) -> Any:
    from dataclasses import replace
    return replace(providers, **{role: CappedClient(getattr(providers, role), counter, role)
                                 for role in ROLES})


class Workflow(Protocol):
    async def run(self, question: str, context: QuestionContext, *, request_id: str,
                  retrieval_route: Route | None = ...) -> Any: ...


def code_revision(root: Path) -> str:
    try:
        head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=root, capture_output=True,
                              text=True, check=True).stdout.strip()
        dirty = subprocess.run(["git", "status", "--porcelain"], cwd=root, capture_output=True,
                               text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "unknown"
    return f"{head}{'+dirty' if dirty else ''}"


def configuration(environment: Mapping[str, str]) -> dict[str, str]:
    """F39.2: the keys that decide behaviour — the research profile's keys and every
    ``ADAPTIVE_*`` flag — never endpoints, credentials or the rest of the shell."""
    from edu_law_rag.workflow.runtime import RESEARCH_PROFILE_ENVIRONMENT

    return {key: environment[key] for key in sorted(environment)
            if key in RESEARCH_PROFILE_ENVIRONMENT or key.startswith("ADAPTIVE_")}


def config_sha256(system: SystemId, environment: Mapping[str, str]) -> str:
    payload = {"system": system.value, "profile": configuration(environment),
               "forcedRoute": getattr(FORCED_RETRIEVAL_ROUTE.get(system), "value", None)}
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()


def research_environment(base: Mapping[str, str]) -> dict[str, str]:
    """The frozen profile on top of the process environment (credentials, endpoints). A shell
    variable that changes a profile key stops the run instead of silently changing it."""
    from edu_law_rag.workflow.runtime import RESEARCH_PROFILE_ENVIRONMENT, profile_overrides

    overrides = profile_overrides(base)
    if overrides:
        raise ValueError(f"environment overrides the research profile: {', '.join(overrides)}")
    return {**base, **RESEARCH_PROFILE_ENVIRONMENT}


async def run_adaptive_arm(root: Path, benchmark: Benchmark, system: SystemId, output: Path,
                           *, qwen_cap: int, base_environment: Mapping[str, str]
                           ) -> dict[str, Any]:
    """Build the served runtime (as ``apps/api``) with capped providers and run one arm."""
    from edu_law_rag.providers.query_factory import build_query_providers, runtime_deep_thinking
    from edu_law_rag.workflow.runtime import build_workflow_runtime

    environment = research_environment(base_environment)
    output.mkdir(parents=True, exist_ok=True)
    counter = CallCounter(qwen_cap, output / "qwen-calls.jsonl")
    counter.calls = len(_lines(counter.ledger))  # the cap spans resumptions
    with build_query_providers(environment, development_deep_thinking=runtime_deep_thinking(
            environment)) as providers:
        runtime = build_workflow_runtime(root, environment,
                                         providers=cap_providers(providers, counter))
        try:
            arm = AdaptiveRun(benchmark, system, output, environment,
                              answer_model=str(getattr(providers.deep, "model", "unknown")),
                              code_revision=code_revision(root), counter=counter)
            return await arm.run(runtime.workflow)
        finally:
            runtime.close()


def _lines(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip()]


@dataclass
class AdaptiveRun:
    """One arm writing ``run-manifest.json``, ``records.jsonl``, ``progress.jsonl``."""

    benchmark: Benchmark
    system: SystemId
    output: Path
    environment: Mapping[str, str]
    answer_model: str
    code_revision: str
    counter: CallCounter
    stopped: str | None = field(default=None, init=False)

    def __post_init__(self) -> None:
        if self.system not in ADAPTIVE_SYSTEMS:
            raise ValueError("AdaptiveRun only runs Adaptive and its forced arms")
        self.output.mkdir(parents=True, exist_ok=True)
        manifest_path = self.output / "run-manifest.json"
        manifest = RunManifest(
            schema_version=RUN_SCHEMA, system=self.system,
            run_id=f"{self.system.value.lower()}-{self.benchmark.taxonomy.name}",
            dataset_sha256=self.benchmark.sha256,
            created_at=datetime.now(UTC).isoformat(), code_revision=self.code_revision,
            config_sha256=config_sha256(self.system, self.environment),
            answer_model=self.answer_model,
            context_budget_bytes=int(self.environment.get("ADAPTIVE_ANSWER_CONTEXT_BYTES",
                                                          "24000")),
        )
        if manifest_path.exists():
            existing = RunManifest.model_validate_json(manifest_path.read_text(encoding="utf-8"))
            same = (existing.system, existing.dataset_sha256, existing.config_sha256,
                    existing.code_revision)
            if same != (manifest.system, manifest.dataset_sha256, manifest.config_sha256,
                        manifest.code_revision):
                raise ValueError("output holds a run of another system, dataset, config or code")
        else:
            manifest_path.write_text(manifest.model_dump_json(by_alias=True, indent=2) + "\n",
                                     encoding="utf-8")

    async def run(self, workflow: Workflow, *, parallel: int = 1) -> dict[str, Any]:
        """Answer every case not yet recorded; ``parallel`` cases at a time (1 = one by one).

        With several cases in flight the call ledger is shared, so a case's ``llmCalls`` is
        its own workflow telemetry count and a case cut by the call cap is discarded."""
        if parallel < 1:
            raise ValueError("parallel must be at least 1")
        records_path = self.output / "records.jsonl"
        progress_path = self.output / "progress.jsonl"
        done = {r["caseId"] for r in _lines(records_path)}
        last_event: dict[str, str] = {}
        for entry in _lines(progress_path):
            last_event[entry["caseId"]] = entry["event"]
        # START with no end: the process died mid-case. It is recorded, never answered again.
        # A case discarded at the call cap may run again once the user raises the cap.
        for case_id in sorted(c for c, e in last_event.items() if e == "START" and c not in done):
            record = RunRecord(case_id=case_id, response_type=ResponseType.ERROR,
                               error_code="INTERRUPTED")
            append_receipt(records_path, record.model_dump(mode="json", by_alias=True))
            done.add(case_id)
        forced = FORCED_RETRIEVAL_ROUTE.get(self.system)
        pending = [gold for gold in self.benchmark.cases if gold.case_id not in done]
        if parallel == 1:
            for gold in pending:
                if not await self._case(workflow, gold, forced, shared=False):
                    break
        else:
            gate = asyncio.Semaphore(parallel)

            async def bounded(gold: GoldCase) -> None:
                async with gate:
                    if not self.counter.reached:
                        await self._case(workflow, gold, forced, shared=True)

            await asyncio.gather(*(bounded(gold) for gold in pending))
        written = len(_lines(records_path))
        return {"system": self.system.value, "records": written,
                "complete": written == len(self.benchmark.cases), "qwenCalls": self.counter.calls,
                "stopReason": self.stopped}

    async def _case(self, workflow: Workflow, gold: GoldCase, forced: Route | None,
                    *, shared: bool) -> bool:
        """Answer and record one case; False when the call cap discarded it."""
        records_path = self.output / "records.jsonl"
        progress_path = self.output / "progress.jsonl"
        self.counter.case_id = gold.case_id  # a label only when ``shared``
        before = self.counter.calls
        append_receipt(progress_path, {"event": "START", "caseId": gold.case_id})
        started_at = datetime.now(UTC)
        failure: str | None = None
        run: Any = None
        try:
            run = await workflow.run(
                gold.question, QuestionContext(),
                request_id=f"cap-{gold.case_id}-{uuid4().hex[:8]}",
                **({"retrieval_route": forced} if forced is not None else {}))
        except CallCapReached:
            pass
        except Exception as exc:  # recorded as the case's ERROR, the run goes on
            failure = f"EXCEPTION_{type(exc).__name__}"
        if self.counter.reached:  # the cap stopped this case part-way: discard it
            append_receipt(progress_path, {"event": "DISCARDED_AT_CAP", "caseId": gold.case_id})
            self.stopped = "QWEN_CAP"
            return False
        latency = (datetime.now(UTC) - started_at).total_seconds() * 1000
        trace = getattr(getattr(run, "response", None), "trace", None)
        calls = (getattr(trace, "provider_call_count", None) if shared
                 else self.counter.calls - before)
        if failure is not None:
            record = RunRecord(case_id=gold.case_id, response_type=ResponseType.ERROR,
                               error_code=failure, latency_ms=latency,
                               llm_calls=None if shared else calls)
        else:
            snapshots = getattr(run, "context_snapshots", ())
            evidence = snapshots[-1].evidence if snapshots else ()
            record = record_from_response(gold.case_id, run.response, evidence,
                                          latency_ms=latency, llm_calls=calls)
        append_receipt(records_path, record.model_dump(mode="json", by_alias=True))
        # ADR-0131 (F45.2): diagnosis beside the record; the scorer never reads it.
        finished = run if failure is None else None
        shots: Sequence[Any] = getattr(finished, "context_snapshots", None) or ()
        append_receipt(self.output / "traces.jsonl", trace_record(
            gold.case_id, finished, shots[-1].evidence if shots else ()))
        append_receipt(progress_path, {"event": "FINISH", "caseId": gold.case_id})
        return True
