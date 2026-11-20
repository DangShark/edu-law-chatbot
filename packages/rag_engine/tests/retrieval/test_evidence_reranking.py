from __future__ import annotations

import asyncio
import json
from types import SimpleNamespace

import pytest
from edu_law_rag.providers.chat import ProviderTimeoutError
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod, RetrievalRequest
from edu_law_rag.retrieval.evidence_reranking import (
    EvidenceReranker,
    RerankMode,
    reorder_evidence,
)
from edu_law_rag.retrieval.hierarchical_rag.planner import QueryPlanner
from edu_law_rag.retrieval.hierarchical_rag.retriever import HierarchicalRAGRetriever


def evidence() -> tuple[Evidence, ...]:
    return tuple(
        Evidence(
            node_id=f"node-{i}",
            document_id="doc",
            text=text,
            hierarchy_path=("doc", f"node-{i}"),
            page_start=1,
            page_end=1,
            retrieval_methods=(RetrievalMethod.TREE,),
            score=1 / (i + 1),
            covered_node_ids=(f"node-{i}", f"point-{i}"),
        )
        for i, text in enumerate(
            (
                "Heading and context.",
                "First rule and exception.",
                "Repeated first rule.",
                "Second rule and condition.",
            )
        )
    )


def response() -> dict[str, object]:
    return {
        "facets": ["first rule", "second rule"],
        "candidates": [
            {"evidenceId": "E002", "relevance": 3, "facetIndices": [0], "quote": "First rule"},
            {"evidenceId": "E003", "relevance": 3, "facetIndices": [0], "quote": "first rule"},
            {"evidenceId": "E004", "relevance": 2, "facetIndices": [1], "quote": "Second rule"},
        ],
    }


def test_relevance_order_is_permutation_without_changing_atomic_evidence() -> None:
    units = evidence()
    result = reorder_evidence(units, response(), mode=RerankMode.RELEVANCE)
    assert [item.node_id for item in result] == ["node-1", "node-2", "node-3", "node-0"]
    assert {item.node_id: item.model_dump() for item in result} == {
        item.node_id: item.model_dump() for item in units
    }


def test_facet_coverage_prioritizes_complementary_proof_before_duplicate() -> None:
    result = reorder_evidence(evidence(), response(), mode=RerankMode.FACET_COVERAGE)
    assert [item.node_id for item in result] == ["node-1", "node-3", "node-2", "node-0"]


@pytest.mark.parametrize("change", ["unknown", "duplicate", "quote", "facet", "extra"])
def test_invalid_model_proof_is_rejected(change: str) -> None:
    value = response()
    candidates = value["candidates"]
    assert isinstance(candidates, list)
    if change == "unknown":
        candidates[0]["evidenceId"] = "E999"
    elif change == "duplicate":
        candidates.append(candidates[0])
    elif change == "quote":
        candidates[0]["quote"] = "An invented threshold."
    elif change == "facet":
        candidates[0]["facetIndices"] = [9]
    else:
        value["answer"] = "Not allowed."
    with pytest.raises(ValueError):
        reorder_evidence(evidence(), value, mode=RerankMode.RELEVANCE)


def test_provider_failure_retains_original_order_and_reports_fallback() -> None:
    units = evidence()
    provider = FakeJsonChatProvider(model="fake", responses=[ProviderTimeoutError("timeout")])
    result = asyncio.run(EvidenceReranker(provider).rerank("Compare two rules", units))
    assert result.relevance_evidence == result.coverage_evidence == units
    assert result.status == "FALLBACK"
    assert result.error_code == "PROVIDER_REQUEST_ERROR"


def test_prompt_contains_question_and_visible_evidence_without_score_or_hidden_coverage() -> None:
    provider = FakeJsonChatProvider(model="fake", responses=[json.dumps(response())])
    result = asyncio.run(EvidenceReranker(provider).rerank("Compare two rules", evidence()))
    assert result.status == "APPLIED"
    user = json.loads(provider.calls[0][1].content)
    assert set(user) == {"question", "evidence"}
    assert set(user["evidence"][0]) == {"evidenceId", "documentId", "path", "text"}
    assert "point-0" not in provider.calls[0][1].content


def test_duplicate_input_unit_ids_fail_before_provider_call() -> None:
    provider = FakeJsonChatProvider(model="fake", responses=[])
    with pytest.raises(ValueError):
        asyncio.run(EvidenceReranker(provider).rerank("Question", (evidence()[0],) * 2))
    assert provider.calls == ()


def test_rejected_output_is_preserved_for_diagnosis_without_accepting_it() -> None:
    invalid = response()
    invalid["candidates"][0]["quote"] = "Invented source quote."
    invalid["candidates"] = invalid["candidates"][:1]
    content = json.dumps(invalid)
    provider = FakeJsonChatProvider(model="fake", responses=[content])
    result = asyncio.run(EvidenceReranker(provider).rerank("Compare", evidence()))
    assert result.status == "FALLBACK"
    assert result.raw_output == content
    assert result.failure_detail == "Reranker proof is not visible or facet index is invalid"
    assert result.relevance_evidence == evidence()


def test_valid_proofs_survive_bad_proof_and_repeated_annotations_do_not_duplicate_units() -> None:
    value = response()
    value["candidates"].extend(
        [
            {"evidenceId": "E999", "relevance": 3, "facetIndices": [0], "quote": "First rule"},
            {"evidenceId": "E002", "relevance": 3, "facetIndices": [1], "quote": "and exception."},
            {"evidenceId": "E003", "relevance": 3, "facetIndices": [0], "quote": "Invented text."},
        ]
    )
    provider = FakeJsonChatProvider(model="fake", responses=[json.dumps(value)])
    result = asyncio.run(EvidenceReranker(provider).rerank("Compare", evidence()))
    assert result.status == "APPLIED"
    assert len(result.coverage_evidence) == len(evidence())
    assert result.coverage_evidence[0].node_id == "node-1"
    assert {e.node_id for e in result.coverage_evidence} == {e.node_id for e in evidence()}
    assert result.proof_audit["rejectedProofCount"] == 2
    assert result.proof_audit["mergedDuplicateCount"] == 1
    assert result.decision["candidates"][0]["relevance"] == 3
    assert result.decision["candidates"][0]["facetIndices"] == [0, 1]


@pytest.mark.parametrize("mode", [RerankMode.DISABLED, RerankMode.FACET_COVERAGE])
def test_hierarchical_rag_opt_in_preserves_context_and_candidate_pool(mode: RerankMode) -> None:
    units = evidence()
    provider = FakeJsonChatProvider(
        model="fake",
        responses=[
            json.dumps({"category": "SINGLE_HOP", "subqueries": ["Compare"], "entities": []}),
            json.dumps(response()),
        ],
    )
    operators = SimpleNamespace(
        embeddings=SimpleNamespace(encode_queries=lambda _: None),
        retrieve=lambda *a, **k: {
            "rankedNodeIds": ["unselected", "node-1"],
            "selectionTrace": {"selectedFamilies": []},
        },
    )
    retriever = HierarchicalRAGRetriever(
        operators, QueryPlanner(provider), reranker=EvidenceReranker(provider), rerank_mode=mode
    )
    retriever.evidence_for_result = lambda _: units
    result = asyncio.run(retriever.retrieve_prepared(RetrievalRequest(question="Compare")))
    assert result.candidate_ids == ("unselected", "node-1")
    assert result.context_bytes == sum(len(item.text.encode()) for item in units)
    assert set(result.evidence) == set(units)
    if mode is RerankMode.DISABLED:
        assert result.evidence == units
        assert len(provider.calls) == 1
    else:
        assert result.evidence[1].node_id == "node-3"
        assert result.diagnostics["evidenceReranking"]["status"] == "APPLIED"
        assert result.diagnostics["evidenceReranking"]["inputEvidenceIds"] == [
            item.node_id for item in units
        ]


def test_runtime_rejects_invalid_rerank_mode_before_network(tmp_path) -> None:
    from edu_law_rag.providers.chat import ProviderSettingsError
    from edu_law_rag.workflow.runtime import build_workflow_runtime

    with pytest.raises(ProviderSettingsError, match="HIERARCHICAL_RAG_EVIDENCE_RERANK_MODE"):
        build_workflow_runtime(tmp_path, {"HIERARCHICAL_RAG_EVIDENCE_RERANK_MODE": "bad-mode"})
