"""Metadata-only order and explicit full-workflow branch interventions."""

from __future__ import annotations

import random
from collections import Counter
from collections.abc import Mapping, Sequence
from typing import Any

from edu_law_rag.workflow.contracts import QuestionContext, Route

from edu_law_eval.common_baseline_workflow import CommonWorkflowSuite, run_common_case

VARIANTS = ("N_NATIVE_HYBRID", "H_INTERNAL_HYBRID", "T_HIERARCHY", "A_ADAPTIVE")
SEED = 20261014


def ablation_pairs(
    cases: Sequence[Mapping[str, Any]], *, smoke: bool = False,
) -> list[dict[str, str]]:
    ids = sorted(str(case["caseId"]) for case in cases)
    if not ids or len(ids) != len(set(ids)):
        raise ValueError("Ablation requires unique nonempty cases")
    if smoke:
        selection = random.Random(SEED)
        ids = []
        for group in ("DIRECT", "SCENARIO_CALCULATION"):
            eligible = sorted(str(case["caseId"]) for case in cases if case["caseType"] == group)
            if not eligible:
                raise ValueError("Smoke requires direct and scenario metadata groups")
            ids.append(selection.choice(eligible))
        ids.sort()
    rng = random.Random(SEED)
    rng.shuffle(ids)
    pairs: list[dict[str, str]] = []
    for case_id in ids:
        methods = list(VARIANTS)
        rng.shuffle(methods)
        pairs.extend({"caseId": case_id, "method": method} for method in methods)
    return pairs


async def run_branch_case(
    suite: CommonWorkflowSuite, *, variant: str, question: str,
    context: QuestionContext, request_id: str,
) -> dict[str, Any]:
    if variant not in VARIANTS:
        raise ValueError("Unknown ablation variant")
    forced = {"H_INTERNAL_HYBRID": Route.HYBRID_RAG,
              "T_HIERARCHY": Route.HIERARCHICAL_RAG}.get(variant)
    kwargs = {"forced_retrieval_route": forced} if forced is not None else {}
    result = await run_common_case(
        suite, method="B2_HYBRID" if variant == "N_NATIVE_HYBRID" else "ADAPTIVE",
        question=question, context=context, request_id=request_id, **kwargs,
    )
    return result | {
        "method": variant, "methodIdentity": variant,
        "underlyingMethodIdentity": result["methodIdentity"],
        "forcedRetrievalRoute": forced.value if forced is not None else None,
    }


def review_branch_smoke(records: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    keys = {(row["caseId"], row["method"]) for row in records}
    counts = Counter(row["method"] for row in records)
    drafted = {
        row["method"] for row in records if row.get("preVerifier", {}).get("draft")
    }
    passed = (
        len(records) == len(keys) == 8 and counts == Counter(dict.fromkeys(VARIANTS, 2))
        and len({row["caseId"] for row in records}) == 2
        and all(row.get("status") == "COMPLETE" and not row.get("technicalIssues")
                and row.get("methodIdentity") == row["method"] for row in records)
        and drafted == set(VARIANTS)
    )
    return {"gate": "PASS_DIAGNOSTIC_ONLY" if passed else "FAIL",
            "draftedVariants": sorted(drafted), "qualityAcceptance": "NOT_ESTABLISHED"}
