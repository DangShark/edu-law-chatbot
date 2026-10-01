"""Loopback-only browser fixture. All LLM calls use the scripted in-memory provider."""

from edu_law_api.app import create_app
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod, RetrievalRequest
from edu_law_rag.retrieval.sources import CitationMetadata
from edu_law_rag.workflow.contracts import QuestionContext, WorkflowResponse
from edu_law_rag.workflow.engine import AdaptiveWorkflow


class FakeRetriever:
    async def retrieve(self, request: RetrievalRequest) -> tuple[Evidence, ...]:
        return (
            Evidence(
                node_id="node-1",
                document_id="vnu_qd_3626_2022",
                text="Điều kiện X trong quy chế.",
                hierarchy_path=("Điều 5",),
                page_start=5,
                page_end=5,
                retrieval_methods=(RetrievalMethod.DENSE,),
                score=0.9,
            ),
        )


class FakeSources:
    def resolve(self, node_id: str) -> CitationMetadata:
        if node_id != "node-1":
            raise KeyError(node_id)
        return CitationMetadata(
            node_id="node-1",
            document_id="vnu_qd_3626_2022",
            document_number="3626/2022",
            document_title="Quy chế 2022",
            hierarchy_path=("Điều 5",),
            excerpt="Điều kiện X trong quy chế.",
            canonical_path="data/main_data/canonical/fake.pdf",
            canonical_page_start=5,
            canonical_page_end=5,
        )


class FakeWorkflow:
    async def answer(
        self, question: str, context: QuestionContext, *, request_id: str
    ) -> WorkflowResponse:
        provider = FakeJsonChatProvider(
            model="fake",
            responses=(
                '{"required":false,"missingSlots":[],"question":null}',
                '{"route":"HIERARCHICAL_RAG","confidence":0.9,"reason":"DIRECT_PROVISION"}',
                '{"sections":[{"questionId":"Q1","status":"ANSWERED","claims":['
                '{"text":"Điều kiện X trong quy chế.","references":'
                '[{"evidenceId":"E1","nodeId":"node-1"}]}]}]}',
                '{"claims":[{"supported":true}],"complete":true,'
                '"applicable":true,"granular":true}',
            ),
        )
        workflow = AdaptiveWorkflow(
            provider=provider,
            retriever=FakeRetriever(),
            sources=FakeSources(),
        )
        return await workflow.answer(question, context, request_id=request_id)


class FakeRuntime:
    workflow = FakeWorkflow()
    sources = FakeSources()

    def close(self) -> None:
        pass


app = create_app(runtime_factory=FakeRuntime)
