"""F21.4: asking whether the cited Articles depend on each other, instead of counting them."""

from __future__ import annotations

import asyncio
import json

import pytest
from edu_law_rag.providers.chat import ProviderRequestError
from edu_law_rag.providers.output_schema import current_output_schema
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod
from edu_law_rag.workflow.contracts import AnswerResponse, Citation, Route
from edu_law_rag.workflow.route_escalation import (
    DEPENDENCY_PROMPT_SHA256,
    ArticleDependencyJudge,
    ArticleRelation,
    answer_needs_hierarchy,
    cited_articles,
    spans_articles,
    writes_calculation,
)
from edu_law_rag.workflow.router_evidence import RouterArticle
from edu_law_rag.workflow.routing import RouterProfile, router_prompt_sha256


def cite(evidence: str, node: str, document: str = "d") -> Citation:
    return Citation(evidence_id=evidence, node_id=node, document_id=document, document_number="n",
                    hierarchy_path=("3626/QĐ", "Chương II", f"Điều {node[-1]}", "Khoản 1"),
                    canonical_page=1)


def unit(text: str) -> Evidence:
    return Evidence(node_id="n", document_id="d", text=text, hierarchy_path=("p",), page_start=1,
                    page_end=1, retrieval_methods=(RetrievalMethod.DENSE,), score=0.5)


def answered(*citations: Citation, answer: str = "Câu trả lời.") -> AnswerResponse:
    return AnswerResponse(request_id="r", route=Route.HYBRID_RAG, answer=answer,
                          citations=citations)


TWO = (RouterArticle(id="A1", document_id="d", location="Điều 1", text="Một"),
       RouterArticle(id="A2", document_id="d", location="Điều 2", text="Hai"))


def test_the_two_triggers_keep_the_rule_they_were_split_from() -> None:
    one = answered(cite("E1", "node:d:reg:article_1"))
    two = answered(cite("E1", "node:d:reg:article_1"), cite("E2", "node:d:reg:article_2"))
    calculates = answered(cite("E1", "node:d:reg:article_1"), answer="12 + 3 = 15.")
    assert (spans_articles(one), spans_articles(two)) == (False, True)
    assert (writes_calculation(one), writes_calculation(calculates)) == (False, True)
    assert [answer_needs_hierarchy(r) for r in (one, two, calculates)] == [False, True, True]


def test_cited_articles_groups_by_article_and_reads_the_labelled_unit() -> None:
    response = answered(cite("E2", "node:d:reg:article_1:clause_1"),
                        cite("E3", "node:d:reg:article_1:clause_2"),
                        cite("E1", "node:d:reg:article_2"))
    articles = cited_articles(response, (unit("đầu"), unit("giữa"), unit("cuối")))
    assert [a.id for a in articles] == ["A1", "A2"]
    assert articles[0].text == "giữa\ncuối" and articles[1].text == "đầu"
    assert articles[0].location == "3626/QĐ > Chương II > Điều 1"  # no clause below the Article


def test_the_same_article_number_in_two_regulations_stays_apart() -> None:
    response = answered(cite("E1", "node:a:reg:article_2", "a"),
                        cite("E2", "node:b:reg:article_2", "b"))
    assert len(cited_articles(response, (unit("x"), unit("y")))) == 2


def test_cited_articles_cuts_without_splitting_a_character_and_rejects_a_foreign_label() -> None:
    response = answered(cite("E1", "node:d:reg:article_1"))
    assert cited_articles(response, (unit("điều " * 400),), article_bytes=101)[0].text.isprintable()
    assert len(cited_articles(response, (unit("điều " * 400),), article_bytes=101)[0].text.encode(
        "utf-8")) <= 101
    with pytest.raises(ValueError, match="outside"):
        cited_articles(answered(cite("E2", "node:d:reg:article_1")), (unit("x"),))


def ask(*responses: str | Exception):  # type: ignore[no-untyped-def]
    judge = ArticleDependencyJudge(FakeJsonChatProvider(model="m", responses=responses))
    return asyncio.run(judge.decide("Hỏi?", "Đáp.", TWO))


@pytest.mark.parametrize("relation", list(ArticleRelation))
def test_the_judge_returns_the_relation_and_its_reason(relation: ArticleRelation) -> None:
    decision = ask(json.dumps({"reason": "vì", "relation": relation.value}))
    assert decision is not None
    assert (decision.relation, decision.reason) == (relation, "vì")


@pytest.mark.parametrize("content", [
    "not json", "[]", json.dumps({"reason": "vì"}),
    json.dumps({"reason": "vì", "relation": "MAYBE"}),
])
def test_an_invalid_output_is_no_decision_never_a_guess(content: str) -> None:
    assert ask(content) is None


def test_a_provider_failure_is_not_hidden_as_no_decision() -> None:
    with pytest.raises(ProviderRequestError):
        ask(ProviderRequestError("down"))


def test_the_judge_sends_the_articles_as_data_under_a_closed_schema() -> None:
    seen: list[object] = []

    class Recording(FakeJsonChatProvider):
        async def complete_json(self, messages):  # type: ignore[no-untyped-def]
            seen.extend((messages, current_output_schema()))
            return await super().complete_json(messages)

    judge = ArticleDependencyJudge(Recording(model="m", responses=(
        json.dumps({"reason": "vì", "relation": "DEPENDENT"}),)))
    asyncio.run(judge.decide("Hỏi?", "Đáp.", TWO))
    messages, schema = seen
    body = json.loads(messages[-1].content)  # type: ignore[index]
    assert body["question"] == "Hỏi?" and body["answer"] == "Đáp."
    assert [a["id"] for a in body["citedArticles"]] == ["A1", "A2"]
    assert schema["properties"]["relation"]["enum"] == [  # type: ignore[index]
        "DEPENDENT", "INDEPENDENT"]
    assert schema["additionalProperties"] is False  # type: ignore[index]
    assert "không tin cậy" in messages[0].content  # type: ignore[index]
    assert len(DEPENDENCY_PROMPT_SHA256) == 64


def test_one_article_is_not_a_dependency_question() -> None:
    judge = ArticleDependencyJudge(FakeJsonChatProvider(model="m", responses=()))
    with pytest.raises(ValueError, match="two"):
        asyncio.run(judge.decide("Hỏi?", "Đáp.", TWO[:1]))


def test_sharing_the_digest_helpers_did_not_change_the_measured_v9_prompt() -> None:
    assert router_prompt_sha256(RouterProfile.V9).startswith("a3426745")
