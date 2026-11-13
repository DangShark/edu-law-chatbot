"""F21.7: the "new number" rule and the two-way check after a Hybrid attempt."""

from __future__ import annotations

import asyncio
import json

import pytest
from edu_law_rag.providers.chat import ProviderRequestError
from edu_law_rag.providers.output_schema import current_output_schema
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod
from edu_law_rag.workflow.contracts import AnswerResponse, Citation, ReasoningType, Route
from edu_law_rag.workflow.route_adjudication import (
    ADJUDICATION_PROMPT_SHA256,
    AnswerRouteAdjudicator,
    RouteVerdict,
    other_articles,
)
from edu_law_rag.workflow.route_escalation import ArticleRelation, derives_number


def cite(evidence: str, article: int) -> Citation:
    return Citation(evidence_id=evidence, node_id=f"node:d:reg:article_{article}", document_id="d",
                    document_number="n", hierarchy_path=("p", f"Điều {article}"), canonical_page=1)


def unit(article: int, text: str, score: float = 0.5) -> Evidence:
    return Evidence(node_id=f"node:d:reg:article_{article}", document_id="d", text=text,
                    hierarchy_path=("p", f"Điều {article}"), page_start=1, page_end=1,
                    retrieval_methods=(RetrievalMethod.DENSE,), score=score)


def answered(text: str, *citations: Citation) -> AnswerResponse:
    return AnswerResponse(request_id="r", route=Route.HYBRID_RAG, answer=text,
                          citations=citations or (cite("E1", 1),))


@pytest.mark.parametrize(("question", "answer", "source", "fires"), [
    ("Em được học tối đa bao nhiêu học kỳ?", "Tối đa 14 học kỳ. [E1]", "gấp đôi thời gian", True),
    ("Em được học tối đa bao nhiêu học kỳ?", "Tối đa 14 học kỳ. [E1]", "không quá 14 kỳ", False),
    ("Tối đa bao nhiêu?", "Tối đa 20. [E1]", "gấp 2 lần", True),  # 20 is not the 2 in the source
    ("Điểm 3,5 có đạt không?", "Có đạt, cao hơn 2. [E1]", "tối thiểu 2", False),
    ("Thủ tục gồm gì?", "Nộp 3 bản. [E1]", "nộp đơn", False),  # asks no number
    ("Được tính bao nhiêu điểm?", "Được 0,50 điểm. [E1]", "cộng 0,5 điểm", False),
    ("Tối đa bao nhiêu tín chỉ?", "Theo Điều 20 khoản 3 là 25. [E1]", "không quá 25", False),
    ("Tối đa bao nhiêu tín chỉ?", "Không quá 25 tín chỉ. [E1]", "theo khoản 2", True),
    ("Tối đa bao nhiêu tín chỉ khi em có 25?", "Không quá 25 tín chỉ. [E1]", "theo khoản 2", False),
])
def test_a_number_the_answer_worked_out(question: str, answer: str, source: str,
                                        fires: bool) -> None:
    assert derives_number(question, answered(answer), (unit(1, source),)) is fires


def test_a_citation_outside_the_context_cannot_break_the_rule() -> None:
    response = answered("Tối đa 14. [E2]", cite("E2", 1))
    assert derives_number("Tối đa bao nhiêu?", response, (unit(1, "x"),)) is True


def test_other_articles_leave_out_every_clause_of_a_cited_article() -> None:
    evidence = (Evidence(node_id="node:d:reg:article_1:clause_2", document_id="d", text="đã dẫn",
                         hierarchy_path=("p",), page_start=1, page_end=1,
                         retrieval_methods=(RetrievalMethod.DENSE,), score=0.9),
                unit(2, "khác", 0.3), unit(3, "cao hơn", 0.8))
    others = other_articles(answered("Đáp. [E1]"), evidence)
    assert [(a.id, a.text) for a in others] == [("B1", "cao hơn"), ("B2", "khác")]
    assert [a.text for a in other_articles(None, (unit(4, "x"),))] == ["x"]


def decision(relation: str, kind: str) -> str:
    return json.dumps({"reason": "vì", "relation": relation, "reasoningType": kind})


def decide(*responses: str | Exception):  # type: ignore[no-untyped-def]
    adjudicator = AnswerRouteAdjudicator(FakeJsonChatProvider(model="m", responses=responses))
    return asyncio.run(adjudicator.decide("Hỏi?", answered("Đáp. [E1]"), (unit(1, "x"),)))


@pytest.mark.parametrize(("relation", "kind", "verdict"), [
    ("INDEPENDENT", "L1_LOOKUP", RouteVerdict.HYBRID),
    ("INDEPENDENT", "L2_LIGHT_REASONING", RouteVerdict.HYBRID),
    ("DEPENDENT", "L1_LOOKUP", RouteVerdict.HIERARCHICAL),
    ("INDEPENDENT", "R4_CALCULATION", RouteVerdict.HIERARCHICAL),
    ("DEPENDENT", "R3_MULTI_HOP_CHAIN", RouteVerdict.HIERARCHICAL),
])
def test_the_verdict_follows_the_declared_flow(relation: str, kind: str,
                                               verdict: RouteVerdict) -> None:
    made = decide(decision(relation, kind))
    assert made.verdict is verdict
    assert made.relation is ArticleRelation(relation)
    assert made.reasoning_type is ReasoningType(kind)


@pytest.mark.parametrize("content", [
    "not json", "[]", json.dumps({"reason": "vì"}), decision("MAYBE", "L1_LOOKUP"),
    decision("DEPENDENT", "R9"), decision("INDEPENDENT", "OUT_OF_SCOPE"),
])
def test_an_invalid_output_is_no_decision(content: str) -> None:
    assert decide(content) is None


def test_a_provider_failure_propagates() -> None:
    with pytest.raises(ProviderRequestError):
        decide(ProviderRequestError("down"))


def test_an_abstaining_attempt_can_still_be_judged() -> None:
    seen: list[object] = []

    class Recording(FakeJsonChatProvider):
        async def complete_json(self, messages):  # type: ignore[no-untyped-def]
            seen.extend((messages, current_output_schema()))
            return await super().complete_json(messages)

    adjudicator = AnswerRouteAdjudicator(Recording(model="m", responses=(
        decision("INDEPENDENT", "L1_LOOKUP"),)))
    asyncio.run(adjudicator.decide("Hỏi?", None, (unit(1, "x"),)))
    messages, schema = seen
    body = json.loads(messages[-1].content)  # type: ignore[index]
    assert body["answer"] is None and body["citedArticles"] == []
    assert [a["id"] for a in body["otherRetrievedArticles"]] == ["B1"]
    assert "OUT_OF_SCOPE" not in schema["properties"]["reasoningType"]["enum"]  # type: ignore[index]
    assert schema["additionalProperties"] is False  # type: ignore[index]
    assert "không tin cậy" in messages[0].content  # type: ignore[index]
    assert len(ADJUDICATION_PROMPT_SHA256) == 64
