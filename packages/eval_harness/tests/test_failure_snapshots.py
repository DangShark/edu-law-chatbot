import asyncio
from types import SimpleNamespace

from edu_law_eval.answer_judge import AnswerStage, JudgeResult, JudgeStatus
from edu_law_eval.development_quality_check import run_candidate_answer_case
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod
from edu_law_rag.retrieval.sources import CitationMetadata
from edu_law_rag.workflow.contracts import ErrorResponse, QuestionContext
from edu_law_rag.workflow.diagnostics import ContextSnapshot
from edu_law_rag.workflow.engine import WorkflowRun
from edu_law_rag.workflow.grounded import QuestionPart


def test_failed_generation_persists_real_selected_context_and_remains_failed():
    item = Evidence(
        node_id="required",
        document_id="vnu_qd_3626_2022",
        text="Visible rule.",
        hierarchy_path=("Điều 1",),
        page_start=1,
        page_end=1,
        score=1,
        retrieval_methods=(RetrievalMethod.DENSE,),
    )
    snapshot = ContextSnapshot.capture(
        question="Question?",
        stage="generation",
        attempt=1,
        context=QuestionContext(),
        evidence=(item,),
        candidate_evidence_ids=("required",),
        question_parts=(QuestionPart(question_id="Q1", question="Question?"),),
        required_document_ids=(),
    )

    class Workflow:
        async def run(self, *args, **kwargs):
            return WorkflowRun(
                ErrorResponse(request_id="dev", code="PROVIDER_TIMEOUT", message="Tạm lỗi."),
                context_snapshots=(snapshot,),
            )

    class Sources:
        def resolve(self, node_id):
            return CitationMetadata(
                node_id=node_id,
                document_id=item.document_id,
                document_number="3626/2022",
                document_title="Quy chế",
                hierarchy_path=("Điều 1",),
                excerpt=item.text,
                canonical_path="test.pdf",
                canonical_page_start=1,
                canonical_page_end=1,
            )

    class Judge:
        def evaluate(self, value):
            assert value.answer is None and value.retrieved_evidence[0].text == item.text
            return JudgeResult(
                case_id="case",
                stage=AnswerStage.POST_VERIFIER,
                status=JudgeStatus.NO_ANSWER,
                citation_score=0,
                reasoning_score=0,
                conclusion_score=0,
            )

    case = {
        "caseId": "case",
        "caseType": "DIRECT",
        "question": "Question?",
        "candidateStatus": "CANDIDATE_UNREVIEWED",
        "referenceAnswer": "Reference.",
        "evidence": [
            {
                "evidenceId": "gold",
                "nodeId": "required",
                "documentId": item.document_id,
                "quote": item.text,
            }
        ],
        "requiredClaims": [
            {"claimId": "claim", "supportOptions": [{"allOfEvidenceIds": ["gold"]}]}
        ],
    }
    result = asyncio.run(
        run_candidate_answer_case(
            runtime=SimpleNamespace(workflow=Workflow(), sources=Sources()),
            judge=Judge(),
            case=case,
        )
    )
    assert result["actualResponseType"] == "ERROR" and result["behaviorMatched"] is False
    assert result["candidateEvidenceIds"] == ["required"]
    assert result["finalContext"][0]["text"] == item.text
    assert result["contextSnapshots"][0]["contextSha256"] == snapshot.context_sha256
    assert result["diagnosticsSchemaVersion"] == "workflow-diagnostics-v1"
    assert result["retrievalScore"]["finalContextRecall"] == 1
    assert result["judgeScore"]["status"] == "NO_ANSWER"
    assert result["judgeScore"]["conclusionScore"] == 0
    assert result["verificationAudit"] is None
