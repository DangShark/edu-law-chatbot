"""F29: the router's Article list and the wider Hybrid pool come from one retrieval, no LLM call."""

import asyncio

from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod, RetrievalRequest
from edu_law_rag.workflow.contracts import QuestionContext
from edu_law_rag.workflow.engine import AdaptiveWorkflow

D22 = "vnu_qd_3626_2022"


def _unit(article: int, clause: int, score: float) -> Evidence:
    return Evidence(
        node_id=f"node:{D22}:attached_regulation:article_{article}:clause_{clause}",
        document_id=D22, text=f"Điều {article} khoản {clause}.",
        hierarchy_path=("3626/QĐ-ĐHQGHN", f"Điều {article}", f"Khoản {clause}"),
        page_start=1, page_end=1, score=score, retrieval_methods=(RetrievalMethod.DENSE,))


class _Pool:
    def __init__(self) -> None:
        self.requests: list[RetrievalRequest] = []

    async def retrieve(self, request: RetrievalRequest) -> tuple[Evidence, ...]:
        self.requests.append(request)
        # Twelve Articles; Article 12 has the best clause, Article 1 two clauses.
        units = [_unit(article, 1, 1.0 - article / 100) for article in range(1, 12)]
        return (*units, _unit(1, 2, 0.5), _unit(12, 1, 1.5))


class _UnusedSources:
    def resolve(self, node_id: str) -> None:
        raise AssertionError("not used")


def _workflow(retriever: _Pool) -> tuple[AdaptiveWorkflow, FakeJsonChatProvider]:
    provider = FakeJsonChatProvider(model="t", responses=[])
    return AdaptiveWorkflow(provider=provider, retriever=retriever, sources=_UnusedSources(),
                            hybrid_retriever=retriever), provider


def test_the_pool_ranks_every_article_once_best_first_without_a_call() -> None:
    retriever = _Pool()
    workflow, provider = _workflow(retriever)
    pool = asyncio.run(workflow.router_article_pool("Câu hỏi?", QuestionContext()))
    prefix = f"node:{D22}:attached_regulation:article_"
    assert pool == tuple(f"{prefix}{n}" for n in (12, *range(1, 12)))
    assert not provider.calls


def test_router_articles_are_a_prefix_view_of_the_same_retrieval() -> None:
    retriever = _Pool()
    workflow, provider = _workflow(retriever)
    shown = asyncio.run(workflow.router_articles("Câu hỏi?", QuestionContext()))
    pool = asyncio.run(workflow.router_article_pool("Câu hỏi?", QuestionContext()))
    assert [article.node_key for article in shown] == list(pool[:len(shown)])
    assert retriever.requests[0] == retriever.requests[1]
    assert not provider.calls
