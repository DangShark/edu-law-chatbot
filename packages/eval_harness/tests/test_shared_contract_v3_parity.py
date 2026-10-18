import pytest
from edu_law_eval.common_baseline_workflow import COMMON_WORKFLOW_PROFILE, CommonWorkflowSuite
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.workflow.engine import AdaptiveWorkflow
from test_common_baseline_workflow import AdaptiveRetriever, Sources, suite


@pytest.mark.parametrize("sources_first", [False, True])
def test_native_workflows_share_new_metadata_and_readiness_without_r1(sources_first):
    old_suite, _, _, _ = suite()
    provider = FakeJsonChatProvider(model="fake", responses=[])
    adaptive = AdaptiveWorkflow(
        provider=provider, sources=Sources(), retriever=AdaptiveRetriever(),
        server_owned_document_coverage=True, source_bound_clarification_release=True,
        sources_first_presentation=sources_first,
    )
    shared = CommonWorkflowSuite(
        native=old_suite.native, bridge=old_suite.bridge, adaptive=adaptive,
        decision=provider, fast=provider, deep=provider,
    )
    assert COMMON_WORKFLOW_PROFILE["schemaVersion"] == "native-common-workflow-v3"
    for workflow in (shared.adaptive, *shared.workflows.values()):
        assert workflow.answer_contract_profile == (True, False, False)
        assert workflow.source_bound_clarification_release is True
        assert workflow.sources_first_presentation is sources_first
        assert workflow.frozen_requirement_review is False
        assert workflow.premise_bound_rule_review is False
        assert workflow.source_first_rule_review is False
