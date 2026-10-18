import asyncio
import json

from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.workflow.answer_requirements import RequirementPlan, freeze_requirements
from edu_law_rag.workflow.contracts import QuestionContext, VerificationStatus
from edu_law_rag.workflow.verification import CitationVerifier
from test_rule_bound_verification import SyntheticSources, draft, evidence


def frozen():
    item = evidence()[0]
    return freeze_requirements(
        question="May the applicant request review?",
        context=QuestionContext(),
        question_parts=(),
        sources=(
            {
                "evidenceId": "E1",
                "nodeId": item.node_id,
                "documentId": item.document_id,
                "excerpt": item.text,
            },
        ),
        plan=RequirementPlan.model_validate(
            {
                "items": [
                    {
                        "questionId": "Q1",
                        "scope": "Permission to request, not automatic approval",
                        "target": "PERMISSION",
                        "ruleAnchors": [0],
                        "inputAnchors": [],
                        "dependsOn": [],
                        "missingInputs": [],
                        "missingRules": [],
                    }
                ]
            }
        ),
    )


def verify(provider, ledger=None):
    return asyncio.run(
        CitationVerifier(provider, SyntheticSources(), frozen_requirement_review=True).verify(
            frozen().question,
            QuestionContext(),
            evidence(),
            draft(),
            requirements=ledger or frozen(),
            caller_context=QuestionContext(),
        )
    )


def content(verdict="SUPPORTED", **overrides):
    row = {
        "requirementId": "R1",
        "verdict": verdict,
        "claimIndices": [0],
        "application": "The rule permits a request, not approval.",
        "derivedValues": [],
    }
    row.update(overrides)
    return json.dumps({"items": [row], "claims": [True], "applicable": True, "granular": True})


def test_requirements_review_replaces_old_claim_and_holistic_loops():
    provider = FakeJsonChatProvider(model="fake", responses=[content()])
    result = verify(provider)
    assert result.status is VerificationStatus.PASS
    assert len(provider.calls) == 1
    assert "frozenRequirements" in provider.calls[0][1].content


def test_semantic_missing_has_one_call_and_preserves_obligation():
    provider = FakeJsonChatProvider(model="fake", responses=[content("MISSING", claimIndices=[])])
    result = verify(provider)
    assert result.status is VerificationStatus.FAIL
    assert "REQUIREMENT_MISSING:R1" in result.issues
    assert len(provider.calls) == 1


def test_drift_or_missing_frozen_requirements_is_not_replanned():
    provider = FakeJsonChatProvider(model="fake", responses=[])
    result = asyncio.run(
        CitationVerifier(provider, SyntheticSources(), frozen_requirement_review=True).verify(
            "Changed question", QuestionContext(), evidence(), draft(), requirements=frozen()
        )
    )
    assert result.status is VerificationStatus.FAIL
    assert "REQUIREMENTS_BINDING_MISMATCH" in result.issues
    assert not provider.calls


def test_default_does_not_require_new_ledger():
    provider = FakeJsonChatProvider(
        model="fake",
        responses=[
            json.dumps(
                {
                    "claims": [{"supported": True}],
                    "complete": True,
                    "applicable": True,
                    "granular": True,
                }
            )
        ],
    )
    result = asyncio.run(
        CitationVerifier(provider, SyntheticSources()).verify(
            "May the applicant request review?", QuestionContext(), evidence(), draft()
        )
    )
    assert result.status is VerificationStatus.PASS
