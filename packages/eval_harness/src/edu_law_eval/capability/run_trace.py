"""ADR-0131 (F45.2): one diagnosis row per case beside ``records.jsonl``, never scored.

Router output, the validated Hierarchical plan (category, intent, F38.2 seeds), structural
packing, the Hierarchical pack before the budget cut (F49.2a), the ranking that put each
answer-context unit there (dense / BM25 rank) and the provider token counts, so router,
planner and cost analyses need no rerun. Pure: reads a finished ``WorkflowRun``.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any


def _unit(evidence: Any) -> dict[str, Any]:
    ranks = {step.method.value: step.rank for step in getattr(evidence, "trace", ())}
    return {
        "nodeId": evidence.node_id,
        "documentId": evidence.document_id,
        "bytes": len(evidence.text.encode("utf-8")),
        "methods": [method.value for method in getattr(evidence, "retrieval_methods", ())],
        "denseRank": ranks.get("DENSE"),
        "lexicalRank": ranks.get("LEXICAL"),
    }


def trace_record(case_id: str, run: Any, final_evidence: Sequence[Any] = ()) -> dict[str, Any]:
    """The diagnosis row of one case; ``run`` may be ``None`` for a failed case."""
    response = getattr(run, "response", None)
    trace = getattr(response, "trace", None)
    if trace is None:
        return {"caseId": case_id, "trace": None}
    decision = trace.route_decision
    return {
        "caseId": case_id,
        "route": getattr(getattr(response, "route", None), "value", None),
        "initialRoute": getattr(trace.initial_route, "value", None),
        "retrievalEscalationReason": trace.retrieval_escalation_reason,
        "routeDecision": (decision.model_dump(mode="json", by_alias=True)
                          if decision is not None else None),
        "retrievalPlan": trace.retrieval_plan,
        "structuralPacking": trace.structural_packing,
        "hierarchicalPack": getattr(trace, "hierarchical_pack", None),
        "units": [_unit(item) for item in final_evidence],
        "providerCalls": trace.provider_call_count,
        "promptTokens": trace.provider_prompt_tokens,
        "completionTokens": trace.provider_completion_tokens,
        "totalTokens": trace.provider_total_tokens,
    }


__all__ = ["trace_record"]
