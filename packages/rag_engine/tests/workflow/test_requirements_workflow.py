import asyncio
import json

import pytest
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.workflow.contracts import QuestionContext, Route
from edu_law_rag.workflow.engine import AdaptiveWorkflow
from test_hybrid_dispatch import RecordingRetriever, Sources


@pytest.mark.parametrize("route", [Route.HYBRID_RAG, Route.HIERARCHICAL_RAG])
@pytest.mark.parametrize("verdict", ["SUPPORTED", "MISSING"])
def test_frozen_workflow_precedes_draft_preserves_caller_and_never_retries_semantics(
    route, verdict
):
    provider = FakeJsonChatProvider(
        model="fake",
        responses=[
            json.dumps({"route": route.value, "confidence": 0.9, "reason": "DIRECT_PROVISION"}),
            json.dumps(
                {
                    "items": [
                        {
                            "questionId": "Q1",
                            "target": "RULE",
                            "scope": "Điều kiện đăng ký học",
                            "ruleAnchors": [0],
                            "inputAnchors": [],
                            "dependsOn": [],
                            "missingInputs": [],
                            "missingRules": [],
                        }
                    ]
                }
            ),
            json.dumps(
                {
                    "sections": [
                        {
                            "questionId": "Q1",
                            "status": "ANSWERED",
                            "claims": [
                                {
                                    "text": "Điều kiện có căn cứ.",
                                    "references": [{"evidenceId": "E1", "nodeId": "proof"}],
                                }
                            ],
                        }
                    ]
                }
            ),
            json.dumps(
                {
                    "items": [
                        {
                            "requirementId": "R1",
                            "verdict": verdict,
                            "claimIndices": [0] if verdict == "SUPPORTED" else [],
                            "application": "Có căn cứ." if verdict == "SUPPORTED" else "Chưa đủ.",
                            "derivedValues": [],
                        }
                    ],
                    "claims": [True],
                    "applicable": True,
                    "granular": True,
                }
            ),
        ],
    )
    workflow = AdaptiveWorkflow(
        provider=provider,
        retriever=RecordingRetriever("proof"),
        hybrid_retriever=RecordingRetriever("proof"),
        sources=Sources(),
        frozen_requirement_review=True,
    )
    raw = QuestionContext()
    run = asyncio.run(
        workflow.run(
            "Theo quy chế 2022, điều kiện đăng ký học là gì?",
            raw,
            request_id="requirements",
            retrieval_route=route,
        )
    )
    assert run.response.type == ("ANSWER" if verdict == "SUPPORTED" else "ABSTENTION")
    assert len(provider.calls) == 4
    assert not run.response.trace.repair_attempted
    assert run.context_snapshots[0].stage == "requirements"
    ledger = run.context_snapshots[1].requirements
    assert ledger is not None and ledger.caller_context == raw
    assert "claims" not in json.loads(provider.calls[1][1].content)
    assert (
        json.loads(provider.calls[2][1].content)["frozenRequirements"]["items"][0]["requirementId"]
        == "R1"
    )
    assert run.context_snapshots[2].requirements == ledger


def test_planner_failure_still_saves_raw_caller_input_without_draft():
    provider = FakeJsonChatProvider(
        model="fake",
        responses=[
            json.dumps({"route": "HYBRID_RAG", "confidence": 0.9, "reason": "DIRECT_PROVISION"}),
            "{}",
            "{}",
        ],
    )
    raw = QuestionContext()
    workflow = AdaptiveWorkflow(
        provider=provider,
        retriever=RecordingRetriever("proof"),
        hybrid_retriever=RecordingRetriever("proof"),
        sources=Sources(),
        frozen_requirement_review=True,
    )
    run = asyncio.run(
        workflow.run(
            "Theo quy chế 2022, điều kiện đăng ký học là gì?", raw, request_id="failed-plan"
        )
    )
    assert run.response.type == "ERROR"
    assert len(provider.calls) == 3
    assert len(run.context_snapshots) == 1
    snapshot = run.context_snapshots[0]
    assert snapshot.stage == "requirements" and snapshot.caller_context == raw
    assert snapshot.requirements is None and snapshot.input_draft is None
