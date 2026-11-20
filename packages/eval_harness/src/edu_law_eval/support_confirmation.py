"""Same-trace support counterfactual; failed retrievals never get saved fallback credit."""

from __future__ import annotations

from typing import Any

from edu_law_rag.retrieval.contracts import Evidence

from edu_law_eval.saved_contexts import METHODS
from edu_law_eval.saved_cross_encoder import paired_delta


def fused_support_evidence(
    evidence: tuple[Evidence, ...], diagnostics: dict[str, Any]
) -> tuple[Evidence, ...]:
    """Restore the exact pre-support permutation of the same selected units."""
    support = diagnostics.get("requirementSupport")
    if support is None:
        return evidence
    ids = support.get("inputEvidenceIds")
    by_id = {e.node_id: e for e in evidence}
    if (
        not isinstance(ids, list)
        or any(not isinstance(node, str) for node in ids)
        or len(ids) != len(set(ids))
        or len(by_id) != len(evidence)
        or set(ids) != set(by_id)
    ):
        raise ValueError("Support input evidence differs from final units")
    return tuple(by_id[node] for node in ids)


def summarize_support_confirmation(
    records: list[dict[str, Any]], *, expected_grounded_count: int
) -> dict[str, Any]:
    paired: dict[str, Any] = {}
    full_losses = 0
    errors = sum(r["status"] == "ERROR" for r in records)
    provider_errors = sum(
        r.get("retrievalDiagnostics", {}).get("requirementSupport", {}).get("status")
        == "PROVIDER_ERROR" for r in records
    )
    complete = True
    for method in METHODS:
        pairs = [r for r in records if r["variant"] == method and r["score"] is not None
                 and r["supportCounterfactual"]["score"] is not None]
        complete &= len(pairs) == expected_grounded_count
        metrics = {}
        for metric in ("recallAt5", "mrrAt5", "finalContextRecall"):
            differences = [r["score"][metric] - r["supportCounterfactual"]["score"][metric]
                           for r in pairs]
            metrics[metric] = paired_delta(differences) if differences else {
                "count": 0, "meanDelta": None, "wins": 0, "losses": 0, "ties": 0,
                "bootstrap95CI": None,
            }
            if metric == "finalContextRecall":
                full_losses += sum(delta < 0 for delta in differences)
        paired[method] = metrics
    adaptive = paired["ADAPTIVE"]["recallAt5"]["meanDelta"]
    book = paired["HIERARCHICAL_RAG_ONLY"]["recallAt5"]["meanDelta"]
    return {
        "expectedGroundedCaseCount": expected_grounded_count,
        "allGroundedScored": complete,
        "errorCount": errors,
        "supportProviderErrorCount": provider_errors,
        "fullContextLossCount": full_losses,
        "paired": paired,
        "gatePassed": bool(complete and errors == 0 and provider_errors == 0
                           and full_losses == 0 and adaptive is not None and adaptive > 0
                           and book is not None and book >= 0),
        "limitations": ["NEW_PLANNER_SHARED_WITH_COUNTERFACTUAL", "DEVELOPMENT_NOT_HELD_OUT",
                        "ERRORS_NOT_IMPUTED_FROM_SAVED_CONTEXT"],
    }
