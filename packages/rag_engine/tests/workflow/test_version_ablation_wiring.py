"""ADR-0111 E3: the evaluation-only version ablations reach the retrieval request, nothing else."""

import asyncio

import pytest
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod, RetrievalRequest
from edu_law_rag.workflow.contracts import QuestionContext
from edu_law_rag.workflow.engine import AdaptiveWorkflow
from edu_law_rag.workflow.question_scope import DOCUMENTS
from edu_law_rag.workflow.version_plan import VersionAblation

Q2014, Q2022 = DOCUMENTS[1], DOCUMENTS[2]


class Recording:
    def __init__(self) -> None:
        self.requests: list[RetrievalRequest] = []

    async def retrieve(self, request: RetrievalRequest) -> tuple[Evidence, ...]:
        self.requests.append(request)
        return (Evidence(node_id="proof", document_id=Q2014, text="Căn cứ.",
                         hierarchy_path=("Điều 1",), page_start=1, page_end=1, score=1,
                         retrieval_methods=(RetrievalMethod.DENSE,)),)


class UnusedSources:
    def resolve(self, node_id: str) -> None:
        raise AssertionError("not used by the retrieval boundary")


def _request(question: str, ablation: VersionAblation | None) -> RetrievalRequest:
    retriever = Recording()
    options = {} if ablation is None else {"version_ablation": ablation}
    workflow = AdaptiveWorkflow(provider=FakeJsonChatProvider(model="t", responses=[]),
                                retriever=retriever, sources=UnusedSources(), **options)
    # The status depends on the fake evidence (a 2014 unit); only the request is under test.
    asyncio.run(workflow.retrieve(question, QuestionContext(), request_id="r",
                                  hierarchical_rag_only=True))
    (request,) = retriever.requests
    return request


@pytest.mark.parametrize("ablation", [None, VersionAblation.NONE])
def test_default_keeps_the_question_scope(ablation: VersionAblation | None) -> None:
    request = _request("Khóa QH2015 học cải thiện thế nào?", ablation)
    assert request.document_ids == (Q2014,)
    assert request.cohort_code == "QH2015"


def test_no_doc_filter_sends_no_scope_but_keeps_applicability_context() -> None:
    request = _request("Theo quy chế 2022, học cải thiện thế nào?", VersionAblation.NO_DOC_FILTER)
    assert request.document_ids == ()


def test_no_applicability_widens_only_inferred_scope() -> None:
    inferred = _request("Khóa QH2015 học cải thiện thế nào?", VersionAblation.NO_APPLICABILITY)
    assert inferred.document_ids == DOCUMENTS
    assert inferred.cohort_code == "QH2015"  # the context still reaches generation
    named = _request("Theo quy chế 2022, học cải thiện thế nào?",
                     VersionAblation.NO_APPLICABILITY)
    assert named.document_ids == (Q2022,)
