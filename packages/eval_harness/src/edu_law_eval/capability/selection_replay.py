"""F49.2d: replay only the evidence-set step of the Hierarchical branch on probed packs.

A probe keeps the pack the branch built (``packs.jsonl``). Here an evidence-set profile (the
served ``QWEN_V2``) orders that same pack again (one planner call per case), then the answer
budget and B4 cut it as the engine does (``pack_replay.answer_context``) and the capability
rule scores the evidence. A selector variant replayed on identical input is compared free of
the planner and retrieval variation between live runs (F49.2d measured two budget-aware
variants this way; neither passed, both were removed). The saved pack is in the order the
probe's own selection left it (its chosen units first); that order is the input of every
replayed profile alike.

Rows are resumable by case; a provider error is written as an ``ERROR`` row and, when it is
transient (``TRANSIENT_ERRORS``), the case runs again on resume.
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from edu_law_rag.providers.chat import ProviderRequestError, ProviderResponseError
from edu_law_rag.providers.diagnostics import provider_failure_code
from edu_law_rag.retrieval.bookrag.evidence_set_selection import EvidenceSetSelector
from edu_law_rag.retrieval.contracts import Evidence
from edu_law_rag.workflow.structural_packing import PackingSources

from edu_law_eval.capability.adaptive_adapter import (
    CallCapReached,
    CallCounter,
    _lines,
    context_units,
)
from edu_law_eval.capability.dataset import Benchmark, GoldCase
from edu_law_eval.capability.evidence_coverage import coverage
from edu_law_eval.capability.pack_replay import answer_context
from edu_law_eval.capability.retrieval_probe import TRANSIENT_ERRORS, latest, packs, rows
from edu_law_eval.capability.run_contract import ContextUnit
from edu_law_eval.diagnostic_budget import append_receipt

PROFILES = ("QWEN_V2",)
REPLAY = "selection-replay.jsonl"


def selector_for(profile: str, provider: Any) -> EvidenceSetSelector:
    if profile not in PROFILES:
        raise ValueError(f"unknown evidence-set profile {profile}")
    return EvidenceSetSelector(provider, skip_scans=True)


async def replay_case(selector: EvidenceSetSelector, gold: GoldCase,
                      probe_row: Mapping[str, Any], pack_row: Mapping[str, Any], budget: int,
                      sources: PackingSources) -> dict[str, Any]:
    pack = [Evidence.model_validate(item) for item in pack_row["pack"]]
    try:
        ordered, info = await selector.select(gold.question, pack,
                                              probe_row.get("retrievalPlan") or {})
    except (ProviderRequestError, ProviderResponseError) as exc:  # the engine's error code
        return {"caseId": gold.case_id, "status": "ERROR", "errorCode": provider_failure_code(exc)}
    final = answer_context(ordered, pack_row.get("origins") or {}, budget, sources)
    found = coverage(gold, [ContextUnit.model_validate(u) for u in context_units(final)])
    chosen = set(info.get("units") or ())
    return {
        "caseId": gold.case_id, "status": info.get("status"), "errorCode": None,
        "chosen": len(chosen),
        "chosenBytes": sum(len(e.text.encode("utf-8")) for e in pack if e.node_id in chosen),
        "requirements": info.get("requirements") or [],
        "units": [item.node_id for item in final],
        "evidence": {name: {"recall": c.recall, "allFound": c.all_found,
                            "requiredFound": list(c.required_found)}
                     for name, c in found.items()},
    }


async def replay_selection(benchmark: Benchmark, probe: Path, output: Path,
                           selector: EvidenceSetSelector, sources: PackingSources, *,
                           budget: int, counter: CallCounter, parallel: int = 4,
                           ) -> dict[str, Any]:
    output.mkdir(parents=True, exist_ok=True)
    path = output / REPLAY
    probed = {r["caseId"]: r for r in rows(probe)}
    saved = packs(probe)
    done = {c for c, r in latest(_lines(path)).items()
            if not (r["status"] == "ERROR" and r.get("errorCode") in TRANSIENT_ERRORS)}
    gate = asyncio.Semaphore(parallel)

    async def one(gold: GoldCase) -> None:
        async with gate:
            if counter.reached or not saved.get(gold.case_id, {}).get("pack"):
                return
            try:
                row = await replay_case(selector, gold, probed[gold.case_id],
                                        saved[gold.case_id], budget, sources)
            except CallCapReached:
                return
            if not counter.reached:
                append_receipt(path, row)

    await asyncio.gather(*(one(g) for g in benchmark.cases
                           if g.case_id in probed and g.case_id not in done))
    written = list(latest(_lines(path)).values())
    grounded = [r for r in written
                if r["status"] != "ERROR" and r["evidence"]["FINAL"]["recall"] is not None]
    return {"rows": len(written), "qwenCalls": counter.calls, "capReached": counter.reached,
            "errors": sum(r["status"] == "ERROR" for r in written),
            "grounded": len(grounded),
            "allFound": sum(bool(r["evidence"]["FINAL"]["allFound"]) for r in grounded)}


async def run_selection_replay(root: Path, benchmark: Benchmark, probe: Path, output: Path, *,
                               profile: str, qwen_cap: int, base_environment: Mapping[str, str],
                               parallel: int = 4) -> dict[str, Any]:
    """The planner role of the served providers, capped, on the probe's packs."""
    from edu_law_rag.providers.query_factory import build_query_providers, runtime_deep_thinking
    from edu_law_rag.providers.workflow import AsyncChatAdapter
    from edu_law_rag.workflow.runtime import bookrag_sources

    from edu_law_eval.capability.adaptive_adapter import cap_providers, research_environment

    environment = research_environment(base_environment)
    budget = int(environment["ADAPTIVE_ANSWER_CONTEXT_BYTES"])
    output.mkdir(parents=True, exist_ok=True)
    (output / "replay-manifest.json").write_text(json.dumps(
        {"probe": str(probe), "profile": profile, "budgetBytes": budget}, indent=2) + "\n",
        encoding="utf-8")
    counter = CallCounter(qwen_cap, output / "qwen-calls.jsonl")
    counter.calls = len(_lines(counter.ledger))
    with build_query_providers(environment, development_deep_thinking=runtime_deep_thinking(
            environment)) as providers:
        capped = cap_providers(providers, counter)
        selector = selector_for(profile, AsyncChatAdapter(capped.planner))
        return await replay_selection(benchmark, probe, output, selector, bookrag_sources(root),
                                      budget=budget, counter=counter, parallel=parallel)


def replayed(output: Path) -> Sequence[dict[str, Any]]:
    return list(latest(_lines(output / REPLAY)).values())


__all__ = ["PROFILES", "replay_case", "replay_selection", "replayed", "run_selection_replay",
           "selector_for"]
