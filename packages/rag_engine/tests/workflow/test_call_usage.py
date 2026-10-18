from edu_law_rag.providers.telemetry import ProviderCallMetric, WorkflowTelemetry
from edu_law_rag.workflow.contracts import ErrorResponse, WorkflowTrace
from edu_law_rag.workflow.engine import AdaptiveWorkflow, WorkflowRun


def test_trace_separates_workflow_total_from_per_call_context():
    telemetry = WorkflowTelemetry(provider_calls=[
        ProviderCallMetric('generation', 'fake', 10, 100, 20, 0, 120),
        ProviderCallMetric('verification', 'fake', 20, 200, 10, 0, 210),
    ])
    run = WorkflowRun(ErrorResponse(
        request_id='usage', code='EXAMPLE', message='Example', trace=WorkflowTrace(),
    ))
    trace = AdaptiveWorkflow._attach_telemetry(run, telemetry).response.trace
    assert trace.provider_total_tokens == 330
    assert trace.provider_max_prompt_tokens == 200
    assert trace.provider_max_total_tokens == 210
    assert [call.stage for call in trace.provider_calls] == ['generation', 'verification']
    assert trace.provider_calls[0].prompt_tokens == 100


def test_incomplete_usage_does_not_report_a_false_context_peak():
    telemetry = WorkflowTelemetry(provider_calls=[
        ProviderCallMetric('generation', 'fake', 10, 100, 20, 0, 120),
        ProviderCallMetric('verification', 'fake', 20),
    ])
    run = WorkflowRun(ErrorResponse(
        request_id='usage', code='EXAMPLE', message='Example', trace=WorkflowTrace(),
    ))
    trace = AdaptiveWorkflow._attach_telemetry(run, telemetry).response.trace
    assert trace.provider_total_tokens is None
    assert trace.provider_max_prompt_tokens is None
    assert trace.provider_max_total_tokens is None
