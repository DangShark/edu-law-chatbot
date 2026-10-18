"""Real shared workflow wiring, in-process providers and isolated caller requests."""

import asyncio
import json
from types import SimpleNamespace

import pytest
from edu_law_eval.canonical_chunk_bridge import CanonicalChunkBridge
from edu_law_eval.common_baseline_workflow import CommonWorkflowSuite, run_common_case
from edu_law_eval.native_baselines import NativeRetrievers
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.workflow.contracts import QuestionContext
from edu_law_rag.workflow.engine import AdaptiveWorkflow
from edu_law_rag.workflow.evidence_selection import ReasoningMode
from test_common_baseline_workflow import (
    DOC,
    DRAFT,
    NODE,
    PASS,
    QUESTION,
    RECORD,
    ROUTE,
    TEXT,
    AdaptiveRetriever,
    Native,
    Sources,
)

FAIL = '{"claims":[{"supported":false}],"complete":true,"applicable":true,"granular":true}'


def workflow(decision, fast, deep, *, enabled=True):
    return AdaptiveWorkflow(
        provider=decision, reasoning_provider=fast, deep_reasoning_provider=deep,
        retriever=AdaptiveRetriever(), hybrid_retriever=AdaptiveRetriever(), sources=Sources(),
        question_bound_answerability=enabled, source_bound_clarification_release=True,
    )


def frames(provider):
    rows = []
    for messages in provider.calls:
        payload = json.loads(messages[1].content)
        if "questionFrame" in payload:
            assert "QUESTION_BOUND_V1" in messages[0].content
            rows.append(payload["questionFrame"])
    return rows


@pytest.mark.parametrize("mode", [ReasoningMode.FAST, ReasoningMode.DEEP])
@pytest.mark.parametrize("repair", [False, True])
def test_real_engine_routes_profile_through_fast_deep_generation_verification_and_repair(
    mode, repair,
):
    decision = FakeJsonChatProvider(model="fake", responses=[ROUTE])
    responses = [DRAFT, FAIL if repair else PASS]
    if mode is ReasoningMode.FAST:
        fast = FakeJsonChatProvider(model="fake", responses=responses)
        deep = FakeJsonChatProvider(model="fake", responses=[DRAFT, PASS] if repair else [])
    else:
        fast = FakeJsonChatProvider(model="fake", responses=[])
        deep = FakeJsonChatProvider(
            model="fake", responses=responses + ([DRAFT, PASS] if repair else []),
        )
    caller = QuestionContext(period="Synthetic caller term")
    run = asyncio.run(workflow(decision, fast, deep).run(
        QUESTION, caller, request_id="synthetic-profile", reasoning_mode=mode,
    ))
    assert run.response.type == "ANSWER"
    all_frames = frames(fast) + frames(deep)
    assert len(all_frames) == (4 if repair else 2)
    assert all(item == all_frames[0] for item in all_frames)
    current = all_frames[0]
    assert current["question"] == QUESTION
    assert current["callerContext"]["period"] == caller.period
    assert current["callerContext"]["documentId"] is None
    assert current["normalizedContext"]["documentId"] == DOC
    # Existing coverage obligations use this list only for cross-version requests.
    assert current["requiredDocumentIds"] == []
    assert current["questionParts"] == [{"questionId": "Q1", "question": QUESTION}]
    assert bool(run.response.trace.repair_attempted) is repair
    assert len(decision.calls) == 1


def test_real_engine_passes_raw_caller_scope_to_post_retrieval_clarification_release():
    question = "Tôi muốn biết quy định đăng ký học phần theo quy chế 2022."
    pending = {"required": True, "missingSlots": ["PERIOD"], "question": "Bạn học kỳ nào?"}
    release = {"required": False, "missingSlots": [], "question": None,
               "answerableConditionally": False, "requirements": [], "release": {
                   "kind": "IRRELEVANT_PENDING", "inputQuote": None,
                   "reason": "Chỉ tra cứu quy định.",
                   "evidenceRefs": [{"evidenceId": "E1", "nodeId": NODE, "quote": TEXT}],
               }}
    decision = FakeJsonChatProvider(model="fake", responses=[json.dumps(pending), ROUTE,
                                                             json.dumps(release)])
    fast = FakeJsonChatProvider(model="fake", responses=[])
    deep = FakeJsonChatProvider(model="fake", responses=[DRAFT, PASS])
    run = asyncio.run(workflow(decision, fast, deep).run(
        question, QuestionContext(), request_id="synthetic-pending",
        reasoning_mode=ReasoningMode.DEEP,
    ))
    assert run.response.type == "ANSWER"
    assert len(decision.calls) == 3
    initial, released = frames(decision)
    assert initial["callerContext"]["documentId"] is None
    assert released["callerContext"]["documentId"] is None
    assert released["normalizedContext"]["documentId"] == DOC
    assert released == frames(deep)[0] == frames(deep)[1]
    assert json.loads(decision.calls[2][1].content)["quoteCatalog"]


def test_two_serial_engine_requests_do_not_reuse_first_caller_frame():
    decision = FakeJsonChatProvider(model="fake", responses=[ROUTE, ROUTE])
    fast = FakeJsonChatProvider(model="fake", responses=[])
    deep = FakeJsonChatProvider(model="fake", responses=[DRAFT, PASS, DRAFT, PASS])
    engine = workflow(decision, fast, deep)
    for index, period in enumerate(("Synthetic first term", "Synthetic second term")):
        run = asyncio.run(engine.run(
            QUESTION, QuestionContext(period=period), request_id=f"synthetic-{index}",
            reasoning_mode=ReasoningMode.DEEP,
        ))
        assert run.response.type == "ANSWER"
    observed = frames(deep)
    assert len(observed) == 4
    assert [item["callerContext"]["period"] for item in observed] == [
        "Synthetic first term", "Synthetic first term",
        "Synthetic second term", "Synthetic second term",
    ]
    assert "Synthetic first term" not in deep.calls[2][1].content


def test_all_native_common_workflows_inherit_actual_adaptive_profile():
    decision = FakeJsonChatProvider(model="fake", responses=[ROUTE] * 4)
    generation = FakeJsonChatProvider(model="fake", responses=[DRAFT, PASS] * 4)
    adaptive = workflow(decision, generation, generation)
    native = {method: Native() for method in ("B1_DENSE", "B2_HYBRID", "B3_GRAPH")}
    suite = CommonWorkflowSuite(
        native=NativeRetrievers(native),
        bridge=CanonicalChunkBridge(chunks=[RECORD], node_ids=[NODE], sources=Sources()),
        adaptive=adaptive, decision=decision, fast=generation, deep=generation,
    )
    assert all(item.question_bound_answerability for item in suite.workflows.values())
    results = [asyncio.run(run_common_case(
        suite, method=method, question=QUESTION, context=QuestionContext(), request_id=method,
    )) for method in suite.methods]
    assert all(row["postVerifier"]["response"]["type"] == "ANSWER" for row in results)
    observed = frames(generation)
    assert len(observed) == 8
    assert all(value == observed[0] for value in observed)
    assert len(decision.calls) == 4


@pytest.mark.parametrize("conflict", [
    "sources_first_presentation", "development_source_review", "development_source_first_review",
    "development_premise_review", "development_requirements_review",
])
def test_runtime_rejects_conflict_before_any_provider_or_artifact_loading(
    tmp_path, monkeypatch, conflict,
):
    import edu_law_rag.workflow.runtime as runtime

    def forbidden(*args, **kwargs):
        pytest.fail("Profile conflict crossed runtime loader boundary")

    monkeypatch.setattr(runtime, "_build_runtime", forbidden)
    with pytest.raises(ValueError):
        runtime.build_workflow_runtime(
            tmp_path, {}, question_bound_answerability=True, **{conflict: True},
        )
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("explicit", [None, False, True])
def test_runtime_flag_defaults_off_and_cannot_be_activated_by_environment(
    tmp_path, monkeypatch, explicit,
):
    import edu_law_rag.workflow.runtime as runtime

    observed = []

    def capture(root, providers, resources, **kwargs):
        observed.append(kwargs["question_bound_answerability"])
        return runtime.WorkflowRuntime(workflow=None, sources=None, resources=resources.pop_all())

    monkeypatch.setattr(runtime, "_build_runtime", capture)
    options = {} if explicit is None else {"question_bound_answerability": explicit}
    runtime.build_workflow_runtime(
        tmp_path, {"QUESTION_BOUND_ANSWERABILITY": "1",
                   "QUESTION_BOUND_PROFILE": "QUESTION_BOUND_V1"},
        providers=SimpleNamespace(), **options,
    ).close()
    assert observed == [explicit is True]
