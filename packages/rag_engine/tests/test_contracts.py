import asyncio

import pytest
from edu_law_rag.retrieval.contracts import (
    Evidence,
    RetrievalMethod,
    RetrievalRequest,
    RetrievalTraceStep,
    Retriever,
)
from pydantic import ValidationError


class FakeStandardRetriever:
    async def retrieve(self, request: RetrievalRequest) -> tuple[Evidence, ...]:
        return (_evidence(RetrievalMethod.LEXICAL),)[: request.top_k]


class FakeHierarchicalRetriever:
    async def retrieve(self, request: RetrievalRequest) -> tuple[Evidence, ...]:
        return (_evidence(RetrievalMethod.GRAPH),)[: request.top_k]


def _evidence(method: RetrievalMethod) -> Evidence:
    return Evidence(
        node_id="node:vnu_qd_3626_2022:attached_regulation:article_10",
        document_id="vnu_qd_3626_2022",
        text="Điều 10. Quy định mẫu",
        hierarchy_path=("3626/QĐ-ĐHQGHN", "Điều 10"),
        page_start=9,
        page_end=9,
        retrieval_methods=(method,),
        score=0.75,
        trace=(RetrievalTraceStep(method=method, rank=1, score=0.75),),
    )


@pytest.mark.parametrize("retriever", [FakeStandardRetriever(), FakeHierarchicalRetriever()])
def test_standard_and_hierarchical_retrievers_share_one_contract(
    retriever: Retriever,
) -> None:
    request = RetrievalRequest(question="Điều kiện học cải thiện là gì?", top_k=3)

    result = asyncio.run(retriever.retrieve(request))

    assert isinstance(retriever, Retriever)
    assert result[0].trace[0].rank == 1
    assert result[0].retrieval_methods


def test_retrieval_contracts_are_immutable_and_validate_boundaries() -> None:
    request = RetrievalRequest(question="  Điểm nào được học cải thiện?  ", top_k=5)

    assert request.question == "Điểm nào được học cải thiện?"
    with pytest.raises(ValidationError, match="frozen"):
        request.top_k = 10
    with pytest.raises(ValidationError):
        RetrievalRequest(question=" ", top_k=5)
    with pytest.raises(ValidationError):
        Evidence(
            node_id="node:example",
            document_id="document:example",
            text="Nội dung",
            hierarchy_path=("Điều 1",),
            page_start=2,
            page_end=1,
            retrieval_methods=(RetrievalMethod.DENSE,),
            score=0.5,
        )
