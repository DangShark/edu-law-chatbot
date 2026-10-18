import asyncio
import json

import pytest
from edu_law_eval.common_answer_judgment import prepare_common_judge_inputs
from edu_law_eval.common_baseline_workflow import CommonWorkflowSuite, run_common_case
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.workflow.contracts import QuestionContext
from edu_law_rag.workflow.engine import AdaptiveWorkflow
from test_common_baseline_workflow import (
    DOC,
    NODE,
    QUESTION,
    TEXT,
    AdaptiveRetriever,
    Sources,
    suite,
)


@pytest.mark.parametrize("missing", [False, True])
def test_native_and_adaptive_share_profile_and_saved_pre_post_without_method_leakage(missing):
    old, decision, _, _ = suite()
    source = Sources()
    draft = {
        "sections": [
            {
                "questionId": "Q1",
                "status": "NEEDS_FACTS" if missing else "ANSWERED",
                "claims": []
                if missing
                else [
                    {
                        "text": "Quy định đăng ký học phần.",
                        "references": [{"evidenceId": "E1", "nodeId": NODE}],
                    }
                ],
                "missingFacts": [
                    {
                        "name": "GPA",
                        "question": "GPA?",
                        "reason": "Điều kiện.",
                        "ruleReferences": [{"evidenceId": "E1", "nodeId": NODE}],
                    }
                ]
                if missing
                else [],
                "missingReason": None,
            }
        ]
    }
    review = {
        "claims": [] if missing else [{"supported": True, "applicable": True}],
        "sections": [{"questionId": "Q1", "statusJustified": True, "complete": True, "issues": []}],
        "consistent": True,
    }
    generation = FakeJsonChatProvider(
        model="fake",
        responses=[
            json.dumps(draft),
            json.dumps(review),
        ]
        * 4,
    )
    adaptive = AdaptiveWorkflow(
        provider=decision,
        reasoning_provider=generation,
        deep_reasoning_provider=generation,
        sources=source,
        retriever=AdaptiveRetriever(),
        hybrid_retriever=AdaptiveRetriever(),
        answer_workflow_profile="ANSWER_LED_V1",
    )
    runtime = CommonWorkflowSuite(
        native=old.native,
        bridge=old.bridge,
        adaptive=adaptive,
        decision=decision,
        fast=generation,
        deep=generation,
    )
    case = {
        "caseId": "synthetic",
        "caseType": "CLARIFICATION" if missing else "DIRECT",
        "question": QUESTION,
        "referenceAnswer": "Hỏi GPA." if missing else "Quy định.",
        "missingInformation": ["GPA"],
        "evidence": [
            {
                "evidenceId": "G1",
                "nodeId": NODE,
                "documentId": DOC,
                "quote": TEXT,
            }
        ],
    }
    pairs = []
    for method in runtime.methods:
        workflow = adaptive if method == "ADAPTIVE" else runtime.workflows[method]
        assert workflow.answer_workflow_profile == "ANSWER_LED_V1"
        record = asyncio.run(
            run_common_case(
                runtime,
                method=method,
                question=QUESTION,
                context=QuestionContext(document_id=DOC),
                request_id=method,
            )
        )
        assert record["preVerifier"]["draft"]["profile"] == "ANSWER_LED_V1"
        assert record["postVerifier"]["response"]["type"] == (
            "CLARIFICATION" if missing else "ANSWER"
        )
        assert record["verificationAudit"]["firstResult"]["decision"]["consistent"] is True
        pairs.append(prepare_common_judge_inputs(record, case))
    assert all(pair == pairs[0] for pair in pairs)
    if missing:
        # Existing pointwise judge is grounded-answer-only. Preserve this scorer
        # boundary, while actual clarification text/status remain in the saved run.
        assert pairs[0][0].answer is None and pairs[0][1].answer is None
        assert record["postVerifier"]["response"]["question"] == "Cần bổ sung: GPA?"
    else:
        assert (
            generation.calls[0] == generation.calls[2] == generation.calls[4] == generation.calls[6]
        )
