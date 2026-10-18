"""Failure snapshots must survive before an answer/verifier audit exists."""

import asyncio
import json

import pytest
from edu_law_rag.providers.chat import ProviderRequestError
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod
from edu_law_rag.retrieval.sources import CitationMetadata
from edu_law_rag.workflow.contracts import QuestionContext
from edu_law_rag.workflow.engine import AdaptiveWorkflow

QUESTION = "Theo quy chế 2022, điều kiện đăng ký học là gì?"
SECRET = "test-credential-not-for-diagnostics"
DRAFT = json.dumps(
    {
        "sections": [
            {
                "questionId": "Q1",
                "status": "ANSWERED",
                "claims": [
                    {
                        "text": "Điều kiện có căn cứ.",
                        "references": [{"evidenceId": "E1", "nodeId": "node"}],
                    }
                ],
            }
        ]
    }
)
FAIL = '{"claims":[{"supported":false}],"complete":true,"applicable":true,"granular":true}'
PASS = FAIL.replace("false", "true")
EVIDENCE = (
    Evidence(
        node_id="node",
        document_id="vnu_qd_3626_2022",
        text="Điều kiện có căn cứ.",
        hierarchy_path=("Điều 1",),
        page_start=1,
        page_end=1,
        score=1,
        retrieval_methods=(RetrievalMethod.DENSE,),
    ),
)


class Retriever:
    async def retrieve(self, request):
        return EVIDENCE


class Sources:
    def resolve(self, node_id):
        return CitationMetadata(
            node_id=node_id,
            document_id="vnu_qd_3626_2022",
            document_number="3626/2022",
            document_title="Quy chế",
            hierarchy_path=("Điều 1",),
            excerpt=EVIDENCE[0].text,
            canonical_path="data/main_data/canonical/test.pdf",
            canonical_page_start=1,
            canonical_page_end=1,
        )


def run(responses):
    workflow = AdaptiveWorkflow(
        provider=FakeJsonChatProvider(
            model="fake",
            responses=[
                '{"route":"HYBRID_RAG","confidence":0.9,"reason":"DIRECT_PROVISION"}',
                *responses,
            ],
        ),
        retriever=Retriever(),
        hybrid_retriever=Retriever(),
        sources=Sources(),
    )
    return asyncio.run(
        workflow.run(
            QUESTION, QuestionContext(document_id="vnu_qd_3626_2022"), request_id="failure-test"
        )
    )


@pytest.mark.parametrize(
    ("stage", "prefix"),
    [
        ("generation", []),
        ("verification", [DRAFT]),
        ("repair_generation", [DRAFT, FAIL]),
        ("repair_verification", [DRAFT, FAIL, DRAFT]),
    ],
)
def test_failure_retains_selected_context_and_stage_without_raw_error(stage, prefix):
    result = run([*prefix, ProviderRequestError(SECRET, status_code=503)])
    assert result.response.type == "ERROR"
    assert result.response.code == "PROVIDER_REQUEST_ERROR"
    snapshot = result.context_snapshots[-1]
    assert snapshot.stage == stage and snapshot.evidence == EVIDENCE
    assert snapshot.candidate_evidence_ids == ("node",)
    assert len(snapshot.context_sha256) == 64
    assert snapshot.question_sha256 == result.context_snapshots[0].question_sha256
    if stage != "generation":
        assert snapshot.input_draft is not None
    failure = result.response.trace.failures[-1]
    assert failure.stage == stage and failure.status_code == 503
    assert failure.error_code == "PROVIDER_REQUEST_ERROR"
    assert result.response.trace.repair_attempted is stage.startswith("repair_")
    assert SECRET not in result.response.model_dump_json()
    assert SECRET not in snapshot.model_dump_json()


def test_repair_history_retains_each_attempt_not_only_latest_audit():
    result = run([DRAFT, FAIL, DRAFT, FAIL, DRAFT, ProviderRequestError(SECRET, status_code=503)])
    assert [(item.stage, item.attempt) for item in result.context_snapshots] == [
        ("generation", 1),
        ("verification", 1),
        ("repair_generation", 1),
        ("repair_verification", 1),
        ("repair_generation", 2),
        ("repair_verification", 2),
    ]
    assert result.context_snapshots[-1].input_draft is not None
    assert result.response.trace.failures[-1].stage == "repair_verification"


def test_snapshots_are_private_and_isolated_between_runs():
    failed, success = run([ProviderRequestError(SECRET)]), run([DRAFT, PASS])
    assert failed.response.type == "ERROR" and success.response.type == "ANSWER"
    assert not success.response.trace.failures
    assert len(success.context_snapshots) == 2
    public = success.response.model_dump_json()
    assert "contextSnapshots" not in public and "inputDraft" not in public
    assert "questionSha256" not in public


def test_generation_schema_failure_keeps_all_retries_and_paths():
    result = run(["{}", "{}", "{}"])
    assert result.response.type == "ERROR" and result.response.code == "PROVIDER_OUTPUT_ERROR"
    attempts = result.response.trace.output_attempts
    assert len(attempts) == 2
    assert all(item.stage == "generation" and item.error_code == "INVALID_SCHEMA"
               and "sections" in item.field_paths for item in attempts)
    assert result.context_snapshots[-1].evidence == EVIDENCE


def test_snapshot_hash_is_reproducible_and_changes_with_visible_input():
    from edu_law_rag.workflow.diagnostics import ContextSnapshot

    snapshot = run([ProviderRequestError(SECRET)]).context_snapshots[0]
    arguments = {
        "question": QUESTION, "stage": snapshot.stage, "attempt": snapshot.attempt,
        "context": snapshot.context, "candidate_evidence_ids": snapshot.candidate_evidence_ids,
        "question_parts": snapshot.question_parts,
        "required_document_ids": snapshot.required_document_ids,
    }
    same = ContextSnapshot.capture(**arguments, evidence=EVIDENCE)
    changed = ContextSnapshot.capture(**arguments, evidence=(EVIDENCE[0].model_copy(
        update={"text": "Một căn cứ khác."}),))
    assert same.context_sha256 == snapshot.context_sha256
    assert changed.context_sha256 != snapshot.context_sha256
