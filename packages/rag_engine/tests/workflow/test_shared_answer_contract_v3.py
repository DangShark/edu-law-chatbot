"""Runtime bookkeeping/readiness is independent of experimental semantic reviewers."""

from types import SimpleNamespace

import pytest
from edu_law_rag.workflow.runtime import build_workflow_runtime


@pytest.mark.parametrize("enabled", [False, True])
def test_runtime_coverage_and_release_are_explicit_independent_of_r1(
    monkeypatch, tmp_path, enabled,
):
    import edu_law_rag.workflow.runtime as module

    actual = []

    def capture(root, providers, resources, **kwargs):
        actual.append(kwargs)
        return module.WorkflowRuntime(workflow=None, sources=None, resources=resources.pop_all())

    monkeypatch.setattr(module, "_build_runtime", capture)
    runtime = build_workflow_runtime(
        tmp_path, {}, providers=SimpleNamespace(), server_owned_coverage=enabled,
        source_bound_clarification_release=enabled,
        sources_first_presentation=enabled,
    )
    runtime.close()
    assert actual[0]["server_owned_coverage"] is enabled
    assert actual[0]["source_bound_clarification_release"] is enabled
    assert actual[0]["sources_first_presentation"] is enabled
    assert actual[0]["development_source_review"] is False
    assert actual[0]["development_source_first_review"] is False
    assert actual[0]["development_premise_review"] is False
    assert actual[0]["development_requirements_review"] is False


def test_runtime_rejects_sources_first_with_research_before_loading(tmp_path):
    with pytest.raises(ValueError, match="cannot combine"):
        build_workflow_runtime(tmp_path, {}, sources_first_presentation=True,
                               development_requirements_review=True)


def test_runtime_default_enables_new_contract_not_experimental_review(monkeypatch, tmp_path):
    import edu_law_rag.workflow.runtime as module

    actual = []

    def capture(root, providers, resources, **kwargs):
        actual.append(kwargs)
        return module.WorkflowRuntime(workflow=None, sources=None, resources=resources.pop_all())

    monkeypatch.setattr(module, "_build_runtime", capture)
    build_workflow_runtime(tmp_path, {}, providers=SimpleNamespace()).close()
    assert actual[0]["server_owned_coverage"] is True
    assert actual[0]["source_bound_clarification_release"] is True
    assert actual[0]["development_source_review"] is False


@pytest.mark.parametrize("quote,document,page", [
    ("Child Alpha has a different requirement.", "synthetic", 1),
    ("Child Beta applies to this question.", "other-document", 1),
    ("Child Beta applies to this question.", "synthetic", 2),
])
def test_release_cannot_borrow_sibling_quote_or_wrong_ownership(quote, document, page):
    import asyncio
    import json

    from edu_law_rag.providers.chat import ProviderResponseError
    from edu_law_rag.providers.workflow import FakeJsonChatProvider
    from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod
    from edu_law_rag.retrieval.sources import CitationMetadata
    from edu_law_rag.workflow.clarification import ClarificationAgent, ClarificationDecision
    from edu_law_rag.workflow.contracts import ContextSlot, QuestionContext

    rule = "Child Alpha has a different requirement. Child Beta applies to this question."
    evidence = (Evidence(node_id="family", document_id="synthetic", text=rule,
                         covered_node_ids=("alpha", "beta"), hierarchy_path=("Rule",),
                         page_start=1, page_end=1,
                         retrieval_methods=(RetrievalMethod.TREE,), score=1.0),)

    class Sources:
        def resolve(self, node):
            return CitationMetadata(
                node_id=node, document_number="Synthetic", document_title="Synthetic",
                hierarchy_path=("Rule",),
                canonical_path="data/main_data/canonical/synthetic.pdf",
                excerpt="Child Beta applies to this question.", document_id=document,
                canonical_page_start=page, canonical_page_end=page,
            )

    payload = {"required": False, "missingSlots": [], "question": None,
               "answerableConditionally": False, "requirements": [], "release": {
                   "kind": "IRRELEVANT_PENDING", "inputQuote": None, "reason": "A rule applies.",
                   "evidenceRefs": [{"evidenceId": "E1", "nodeId": "beta",
                                     "quote": quote}],
               }}
    provider = FakeJsonChatProvider(model="fake", responses=[json.dumps(payload)] * 2)
    pending = ClarificationDecision(required=True, missing_slots=(ContextSlot.PERIOD,),
                                    question="Bạn học năm thứ mấy?")
    with pytest.raises(ProviderResponseError):
        agent = ClarificationAgent(provider, source_bound_release=True, sources=Sources())
        asyncio.run(agent.resolve(
            "Tôi có đáp ứng điều kiện không?", QuestionContext(), evidence, pending,
        ))
    assert len(provider.calls) == 2
