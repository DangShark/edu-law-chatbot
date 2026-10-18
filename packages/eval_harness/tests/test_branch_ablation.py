"""Pre-output branch ablation contracts; synthetic metadata and in-process fakes."""

import asyncio
import copy
import random
from collections import Counter

import pytest
from edu_law_eval import branch_ablation
from edu_law_rag.workflow.contracts import QuestionContext, Route

EXPECTED_VARIANTS = (
    "N_NATIVE_HYBRID", "H_INTERNAL_HYBRID", "T_HIERARCHY", "A_ADAPTIVE",
)
SEED = 20261014


def sample():
    return [{
        "caseId": f"synthetic-{index:03}",
        "caseType": "DIRECT" if index % 2 == 0 else "SCENARIO_CALCULATION",
        "question": "A synthetic question, not a routing hint.",
        "questionFamilyId": f"family-{index:03}",
    } for index in reversed(range(50))]


def expected_order(cases):
    rng = random.Random(SEED)
    ids = sorted(case["caseId"] for case in cases)
    rng.shuffle(ids)
    pairs = []
    for case_id in ids:
        methods = list(EXPECTED_VARIANTS)
        rng.shuffle(methods)
        pairs.extend({"caseId": case_id, "method": method} for method in methods)
    return pairs


def test_variant_names_do_not_conflate_forced_hierarchy_with_graph_baseline():
    assert branch_ablation.VARIANTS == EXPECTED_VARIANTS
    assert all("GRAPH" not in method for method in branch_ablation.VARIANTS)


def test_full_pairs_cover_exactly_fifty_cases_and_four_methods_in_seeded_order():
    cases = sample()
    before = copy.deepcopy(cases)
    pairs = branch_ablation.ablation_pairs(cases)
    assert pairs == expected_order(cases)
    assert len(pairs) == 200
    assert Counter((pair["caseId"], pair["method"]) for pair in pairs) == Counter({
        (case["caseId"], method): 1 for case in cases for method in EXPECTED_VARIANTS
    })
    assert cases == before
    assert branch_ablation.ablation_pairs(list(reversed(cases))) == pairs


def test_smoke_uses_metadata_only_and_is_stable_when_gold_answers_or_scores_change():
    cases = sample()
    rng = random.Random(SEED)
    selected = {
        rng.choice(sorted(case["caseId"] for case in cases if case["caseType"] == group))
        for group in ("DIRECT", "SCENARIO_CALCULATION")
    }
    pairs = branch_ablation.ablation_pairs(cases, smoke=True)
    assert len(pairs) == 8
    assert Counter((pair["caseId"], pair["method"]) for pair in pairs) == Counter({
        (case_id, method): 1 for case_id in selected for method in EXPECTED_VARIANTS
    })
    modified = [dict(case, referenceAnswer="Do not use this oracle.", savedScore=0,
                     expectedRoute="HIERARCHICAL_RAG") for case in reversed(cases)]
    assert branch_ablation.ablation_pairs(modified, smoke=True) == pairs


@pytest.mark.parametrize("smoke", [True, False])
def test_duplicate_case_ids_are_rejected_before_execution(smoke):
    cases = sample()
    cases[-1]["caseId"] = cases[0]["caseId"]
    with pytest.raises(ValueError):
        branch_ablation.ablation_pairs(cases, smoke=smoke)


@pytest.mark.parametrize("missing", ["DIRECT", "SCENARIO_CALCULATION"])
def test_smoke_cannot_replace_a_missing_required_question_group(missing):
    cases = [case for case in sample() if case["caseType"] != missing]
    with pytest.raises(ValueError):
        branch_ablation.ablation_pairs(cases, smoke=True)


@pytest.mark.parametrize("variant,method,forced", [
    ("N_NATIVE_HYBRID", "B2_HYBRID", None),
    ("H_INTERNAL_HYBRID", "ADAPTIVE", Route.HYBRID_RAG),
    ("T_HIERARCHY", "ADAPTIVE", Route.HIERARCHICAL_RAG),
    ("A_ADAPTIVE", "ADAPTIVE", None),
])
def test_dispatch_preserves_shared_workflow_and_explicit_intervention(
    monkeypatch, variant, method, forced,
):
    calls = []
    suite = object()
    context = QuestionContext(program="Synthetic program")

    async def run_common(supplied_suite, **kwargs):
        calls.append((supplied_suite, kwargs))
        return {"method": kwargs["method"], "methodIdentity": "raw-common-identity",
                "preVerifier": {"draft": {"claims": []}},
                "postVerifier": {"response": {"type": "GROUNDED"}}}

    monkeypatch.setattr(branch_ablation, "run_common_case", run_common)
    result = asyncio.run(branch_ablation.run_branch_case(
        suite, variant=variant, question="Synthetic question.", context=context,
        request_id="synthetic-request",
    ))
    assert len(calls) == 1
    actual_suite, kwargs = calls[0]
    assert actual_suite is suite
    assert kwargs["method"] == method
    assert kwargs["question"] == "Synthetic question."
    assert kwargs["context"] is context
    assert kwargs["request_id"] == "synthetic-request"
    if forced is None:
        assert "forced_retrieval_route" not in kwargs
    else:
        assert kwargs["forced_retrieval_route"] is forced
    assert result["method"] == variant
    assert result["methodIdentity"] == variant
    assert result["forcedRetrievalRoute"] == (forced.value if forced is not None else None)
    assert "B3_GRAPH" not in str(result)
    assert result["preVerifier"]["draft"] == {"claims": []}


def test_unknown_variant_is_rejected_before_calling_common_workflow(monkeypatch):
    async def must_not_run(*args, **kwargs):
        pytest.fail("Unknown variant reached workflow execution")

    monkeypatch.setattr(branch_ablation, "run_common_case", must_not_run)
    with pytest.raises(ValueError):
        asyncio.run(branch_ablation.run_branch_case(
            object(), variant="B3_GRAPH", question="Synthetic question.",
            context=QuestionContext(), request_id="invalid",
        ))


def smoke_records():
    return [{
        "caseId": case_id, "method": method, "methodIdentity": method,
        "status": "COMPLETE", "technicalIssues": [],
        "preVerifier": {"draft": {"claims": [{"text": "A grounded draft."}]}},
        "postVerifier": {"response": {"type": "GROUNDED"}},
    } for case_id in ("synthetic-direct", "synthetic-scenario") for method in EXPECTED_VARIANTS]


def test_smoke_gate_accepts_eight_settled_slots_with_draft_for_every_variant():
    assert branch_ablation.review_branch_smoke(smoke_records())["gate"] == "PASS_DIAGNOSTIC_ONLY"


def test_handled_error_remains_measured_outcome_when_other_case_has_draft():
    records = smoke_records()
    records[0]["preVerifier"]["draft"] = None
    records[0]["postVerifier"]["response"] = {
        "type": "ERROR", "code": "PROVIDER_RESPONSE_ERROR",
    }
    assert branch_ablation.review_branch_smoke(records)["gate"] == "PASS_DIAGNOSTIC_ONLY"


@pytest.mark.parametrize("defect", [
    "missing_slot", "duplicate_slot", "missing_variant", "not_run", "technical_issue",
    "one_variant_without_draft",
])
def test_smoke_gate_rejects_incomplete_or_untrustworthy_measurement(defect):
    records = smoke_records()
    if defect == "missing_slot":
        records.pop()
    elif defect == "duplicate_slot":
        records[-1] = copy.deepcopy(records[0])
    elif defect == "missing_variant":
        for row in records:
            if row["method"] == "T_HIERARCHY":
                row["method"] = "B3_GRAPH"
    elif defect == "not_run":
        records[0]["status"] = "NOT_RUN"
    elif defect == "technical_issue":
        records[0]["technicalIssues"] = ["INPUT_DRIFT"]
    else:
        for row in records:
            if row["method"] == "H_INTERNAL_HYBRID":
                row["preVerifier"]["draft"] = None
    assert branch_ablation.review_branch_smoke(records)["gate"] != "PASS_DIAGNOSTIC_ONLY"


@pytest.mark.parametrize("variant,hybrid_calls,hierarchy_calls", [
    ("N_NATIVE_HYBRID", 0, 0), ("H_INTERNAL_HYBRID", 1, 0),
    ("T_HIERARCHY", 0, 1), ("A_ADAPTIVE", 1, 0),
])
def test_real_common_workflow_interventions_call_only_the_selected_branch(
    variant, hybrid_calls, hierarchy_calls,
):
    from test_common_baseline_workflow import DOC, QUESTION, AdaptiveRetriever, suite

    runtime, decision, generation, native = suite(route_count=1)

    class CountingRetriever(AdaptiveRetriever):
        def __init__(self):
            self.calls = 0

        async def retrieve(self, request):
            self.calls += 1
            return await super().retrieve(request)

    hybrid, hierarchy = CountingRetriever(), CountingRetriever()
    runtime.adaptive._hybrid_retriever = hybrid
    runtime.adaptive._retriever = hierarchy
    result = asyncio.run(branch_ablation.run_branch_case(
        runtime, variant=variant, question=QUESTION,
        context=QuestionContext(document_id=DOC), request_id="actual-branch-test",
    ))
    assert hybrid.calls == hybrid_calls and hierarchy.calls == hierarchy_calls
    assert len(native["B2_HYBRID"].calls) == (1 if variant == "N_NATIVE_HYBRID" else 0)
    assert not native["B1_DENSE"].calls and not native["B3_GRAPH"].calls
    assert len(decision.calls) == 1 and len(generation.calls) == 2
    assert result["preVerifier"]["draft"]
    assert result["postVerifier"]["response"]["type"] == "ANSWER"
