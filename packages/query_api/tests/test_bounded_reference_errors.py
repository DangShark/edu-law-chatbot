"""Malformed model references stay controlled across both branches and REST/SSE."""

import json
from types import SimpleNamespace

import pytest
from edu_law_api.app import create_app
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod
from edu_law_rag.retrieval.sources import CitationMetadata
from edu_law_rag.workflow.engine import AdaptiveWorkflow
from fastapi.testclient import TestClient


@pytest.mark.parametrize("route", ["HYBRID_RAG", "HIERARCHICAL_RAG"])
@pytest.mark.parametrize("streaming", [False, True])
def test_oversized_model_id_is_provider_error_not_internal_error(route, streaming, caplog):
    label = "E" + "9" * 5000
    doc = "vnu_qd_3626_2022"
    shown = Evidence(node_id="root", document_id=doc, text="Visible anchor.",
                     hierarchy_path=("Synthetic",), page_start=7, page_end=7,
                     score=1, retrieval_methods=(RetrievalMethod.TREE,))

    class Sources:
        def resolve(self, node_id):
            return CitationMetadata(
                node_id=node_id, document_id=doc, document_number="SYNTHETIC",
                document_title="Synthetic", hierarchy_path=("Synthetic",),
                excerpt=shown.text, canonical_path="data/main_data/canonical/synthetic.pdf",
                canonical_page_start=7, canonical_page_end=7,
            )

    class Retriever:
        async def retrieve(self, request):
            return (shown,)

    bad = {"sections": [{"questionId": "Q1", "status": "ANSWERED", "claims": [{
        "text": shown.text, "references": [{"evidenceId": label, "nodeId": "root"}],
    }]}]}
    provider = FakeJsonChatProvider(model="offline", responses=[json.dumps(x) for x in [
        {"required": False, "missingSlots": [], "question": None},
        {"route": route, "confidence": 1, "reason": "DIRECT_PROVISION"}, bad, bad,
    ]])
    sources = Sources()
    workflow = AdaptiveWorkflow(provider=provider, sources=sources,
                                retriever=Retriever(), hybrid_retriever=Retriever())
    runtime = SimpleNamespace(workflow=workflow, sources=sources, close=lambda: None)
    path = "/api/v1/answer-streams" if streaming else "/api/v1/answers"
    with TestClient(create_app(runtime_factory=lambda: runtime)) as client:
        response = client.post(path, json={"question": "Explain.", "context": {"documentId": doc}})
    assert response.status_code == (200 if streaming else 503)
    assert "PROVIDER_OUTPUT_ERROR" in response.text
    assert "category=SOURCE_BINDING reason=SOURCE_EVIDENCE" in caplog.text
    assert "INTERNAL_ERROR" not in response.text
    if streaming:
        assert "event: error" in response.text and "event: done" in response.text
    assert label not in response.text and label not in caplog.text
    assert "ValueError" not in caplog.text
    assert len(provider.calls) == 4  # Two generation attempts, not an unbounded retry.
