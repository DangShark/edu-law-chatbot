"""Baseline fairness includes the exact common generator/verifier wire policy."""

import asyncio
import json
from types import SimpleNamespace

import pytest
from edu_law_eval.canonical_chunk_bridge import CanonicalChunkBridge
from edu_law_eval.common_baseline_workflow import CommonWorkflowSuite, run_common_case
from edu_law_eval.native_baselines import NativeRetrievers
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod, RetrievalRequest
from edu_law_rag.retrieval.sources import CitationMetadata
from edu_law_rag.workflow.contracts import QuestionContext
from edu_law_rag.workflow.engine import AdaptiveWorkflow

DOC = "vnu_qd_3626_2022"
NODE = f"node:{DOC}:attached_regulation:article_1"
TEXT = "Điều 1. Quy định giả lập: được đăng ký khi đã hoàn thành điều kiện K."
QUESTION = "Theo quy chế 2022, đăng ký học phần thế nào?"
ROUTE = '{"route":"HYBRID_RAG","confidence":0.9,"reason":"DIRECT_PROVISION"}'
RECORD = {
    "id": "synthetic-article-one",
    "text": TEXT,
    "metadata": {
        "document_id": DOC, "segment": "quy_che", "article": "Điều 1",
        "clause": None, "point": None, "source": DOC + ".md",
    },
}
DRAFT = json.dumps({"sections": [{
    "questionId": "Q1", "status": "ANSWERED", "claims": [{
        "text": "Được đăng ký khi đã hoàn thành điều kiện K.",
        "references": [{"evidenceId": "E1", "nodeId": NODE}],
    }],
}]})
INDEXED_PASS = json.dumps({
    "claims": [{
        "supported": True, "sourceIndices": [0],
        "claimRequirement": "Điều kiện đăng ký", "sourceRequirement": "Điều kiện đăng ký",
        "ruleMatches": True, "application": "Nguồn quy định hoàn thành điều kiện K.",
    }],
    "complete": True, "applicable": True, "granular": True,
})
LEGACY_PASS = json.dumps({
    "claims": [{"supported": True}],
    "complete": True, "applicable": True, "granular": True,
})


class Sources:
    def resolve(self, node_id: str) -> CitationMetadata:
        assert node_id == NODE
        return CitationMetadata(
            node_id=NODE, document_id=DOC, document_number="Synthetic regulation",
            document_title="Quy chế giả lập", hierarchy_path=("Điều 1",), excerpt=TEXT,
            canonical_path="data/main_data/canonical/synthetic.pdf",
            canonical_page_start=2, canonical_page_end=2,
        )


class Native:
    def __init__(self) -> None:
        self.calls: list[tuple[str, int]] = []
        self.empty = False

    def retrieve(self, question: str, *, top_k: int):
        self.calls.append((question, top_k))
        if self.empty:
            return []
        return [SimpleNamespace(
            id=RECORD["id"], text=TEXT, source=DOC + ".md",
            metadata=RECORD["metadata"], score=1.0,
        )]


class AdaptiveRetriever:
    def __init__(self) -> None:
        self.calls: list[RetrievalRequest] = []

    async def retrieve(self, request: RetrievalRequest) -> tuple[Evidence, ...]:
        self.calls.append(request)
        return (Evidence(
            node_id=NODE, document_id=DOC, text=TEXT, hierarchy_path=("Điều 1",),
            page_start=2, page_end=2, score=1, retrieval_methods=(RetrievalMethod.DENSE,),
        ),)


def suite(
    *, opted: bool, profile: tuple[bool, bool, bool] | None = None,
    isolated: bool = False, source_first: bool = False, premise_bound: bool = False,
):
    decision = FakeJsonChatProvider(model="synthetic-qwen", responses=[ROUTE] * 4)
    generation = FakeJsonChatProvider(
        model="synthetic-qwen", responses=[DRAFT, INDEXED_PASS if opted else LEGACY_PASS] * 4,
    )
    sources, retriever = Sources(), AdaptiveRetriever()
    coverage, review, witnesses = profile or (opted, opted, opted)
    adaptive = AdaptiveWorkflow(
        provider=decision, reasoning_provider=generation, deep_reasoning_provider=generation,
        sources=sources, retriever=retriever, hybrid_retriever=retriever,
        server_owned_document_coverage=coverage, rule_bound_review=review,
        server_owned_rule_witnesses=witnesses,
        **({"isolated_rule_review": True} if isolated else {}),
        **({"source_first_rule_review": True} if source_first else {}),
        **({"premise_bound_rule_review": True} if premise_bound else {}),
    )
    natives = {method: Native() for method in ("B1_DENSE", "B2_HYBRID", "B3_GRAPH")}
    bridge = CanonicalChunkBridge(chunks=[RECORD], node_ids=[NODE], sources=sources)
    common = CommonWorkflowSuite(
        native=NativeRetrievers(natives), bridge=bridge, adaptive=adaptive,
        decision=decision, fast=generation, deep=generation,
    )
    return common, generation, natives, retriever


@pytest.mark.parametrize("opted", [False, True])
def test_all_native_workflows_inherit_injected_adaptive_answer_contract(opted: bool) -> None:
    common, _, _, _ = suite(opted=opted)
    expected = (opted, opted, opted)

    assert common.adaptive.answer_contract_profile == expected
    assert all(
        workflow.answer_contract_profile == expected for workflow in common.workflows.values()
    )


def test_answer_contract_profile_is_read_only() -> None:
    common, _, _, _ = suite(opted=True)

    with pytest.raises(AttributeError):
        common.adaptive.answer_contract_profile = (False, False, False)


@pytest.mark.parametrize("profile", [
    (True, False, False), (False, True, False), (True, True, False), (False, True, True),
])
def test_independent_contract_flags_are_inherited_without_conflating_them(
    profile: tuple[bool, bool, bool],
) -> None:
    common, _, _, _ = suite(opted=False, profile=profile)

    assert common.adaptive.answer_contract_profile == profile
    assert all(
        workflow.answer_contract_profile == profile for workflow in common.workflows.values()
    )


@pytest.mark.parametrize("isolated", [False, True])
def test_isolated_rule_review_policy_is_common_without_changing_three_flag_profile(
    isolated: bool,
) -> None:
    common, _, _, _ = suite(opted=True, isolated=isolated)

    assert common.adaptive.answer_contract_profile == (True, True, True)
    assert common.adaptive.isolated_rule_review is isolated
    assert all(
        workflow.answer_contract_profile == (True, True, True)
        and workflow.isolated_rule_review is isolated
        for workflow in common.workflows.values()
    )
    for workflow in (common.adaptive, *common.workflows.values()):
        assert workflow._fast_verifier._isolated_rule_review is isolated
        assert workflow._deep_verifier._isolated_rule_review is isolated


def test_isolated_rule_review_property_is_read_only() -> None:
    common, _, _, _ = suite(opted=True)

    with pytest.raises(AttributeError):
        common.adaptive.isolated_rule_review = True


@pytest.mark.parametrize("source_first", [False, True])
def test_source_first_verification_is_shared_by_all_four_methods(source_first: bool) -> None:
    common, _, _, _ = suite(opted=True, isolated=True, source_first=source_first)

    for workflow in (common.adaptive, *common.workflows.values()):
        assert workflow.source_first_rule_review is source_first
        assert workflow.answer_contract_profile == (True, True, True)
        assert workflow.isolated_rule_review is True
        assert workflow._fast_verifier._source_first_rule_review is source_first
        assert workflow._deep_verifier._source_first_rule_review is source_first


def test_source_first_policy_is_read_only_and_does_not_require_retrieval_changes() -> None:
    common, _, _, _ = suite(opted=True, isolated=True, source_first=True)

    with pytest.raises(AttributeError):
        common.adaptive.source_first_rule_review = False
    assert common.adaptive._source_selector is None
    assert all(workflow._source_selector is None for workflow in common.workflows.values())


def test_source_first_policy_requires_isolated_review() -> None:
    with pytest.raises(ValueError, match="Source-first"):
        suite(opted=True, source_first=True)


@pytest.mark.parametrize("enabled", [False, True])
def test_premise_bound_profile_has_four_method_fast_deep_parity(enabled: bool) -> None:
    common, _, natives, retriever = suite(opted=True, isolated=True, premise_bound=enabled)
    for workflow in (common.adaptive, *common.workflows.values()):
        assert workflow.premise_bound_rule_review is enabled
        assert workflow._fast_verifier._premise_bound_rule_review is enabled
        assert workflow._deep_verifier._premise_bound_rule_review is enabled
        assert workflow.answer_contract_profile == (True, True, True)
        assert workflow._source_selector is None
    assert not retriever.calls and all(not native.calls for native in natives.values())


def test_premise_bound_profile_readonly_and_excludes_source_first() -> None:
    common, _, _, _ = suite(opted=True, isolated=True, premise_bound=True)
    with pytest.raises(AttributeError):
        common.adaptive.premise_bound_rule_review = False
    with pytest.raises(ValueError):
        suite(opted=True, isolated=True, source_first=True, premise_bound=True)


@pytest.mark.parametrize("opted", [False, True])
def test_four_methods_accept_identical_answer_verifier_wires_without_native_algorithm_change(
    opted: bool,
) -> None:
    common, generation, natives, adaptive_retriever = suite(opted=opted)

    results = [asyncio.run(run_common_case(
        common, method=method, question=QUESTION,
        context=QuestionContext(document_id=DOC), request_id=f"synthetic-{method}",
    )) for method in common.methods]

    assert [record["postVerifier"]["response"]["type"] for record in results] == ["ANSWER"] * 4
    assert len(generation.calls) == 8
    assert all(generation.calls[0] == generation.calls[index] for index in (2, 4, 6))
    assert all(generation.calls[1] == generation.calls[index] for index in (3, 5, 7))
    assert [record["methodIdentity"] for record in results] == [
        "DENSE_ONLY", "DENSE_BM25_RRF", "ENTITY_GRAPH_TRAVERSAL", "ADAPTIVE_ROUTER",
    ]
    assert all(native.calls == [(QUESTION, 100)] for native in natives.values())
    assert len(adaptive_retriever.calls) == 1
    assert all(record["finalContext"][0]["text"] == TEXT for record in results)
    assert all(
        record["rawBaselineContext"][0]["chunk_id"] == RECORD["id"] for record in results[:3]
    )
    if opted:
        verifier_input = json.loads(generation.calls[1][1].content)
        assert verifier_input["citedSources"][0][0]["sourceIndex"] == 0
        assert "SERVER-OWNED RULE REVIEW" in generation.calls[1][0].content


def test_opted_native_empty_result_does_not_fallback_to_adaptive_retrieval() -> None:
    common, generation, natives, adaptive_retriever = suite(opted=True)
    natives["B3_GRAPH"].empty = True

    record = asyncio.run(run_common_case(
        common, method="B3_GRAPH", question=QUESTION,
        context=QuestionContext(document_id=DOC), request_id="synthetic-empty-graph",
    ))

    assert record["postVerifier"]["response"]["type"] == "ABSTENTION"
    assert record["methodIdentity"] == "ENTITY_GRAPH_TRAVERSAL"
    assert not record["rawBaselineContext"] and not record["finalContext"]
    assert not adaptive_retriever.calls and not generation.calls
