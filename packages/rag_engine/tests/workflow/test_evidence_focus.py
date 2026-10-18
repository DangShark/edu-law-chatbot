import asyncio
import json

from edu_law_eval.legacy_workflow.engine import AdaptiveWorkflow
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod, RetrievalRequest
from edu_law_rag.retrieval.sources import CitationMetadata
from edu_law_rag.workflow.contracts import QuestionContext
from edu_law_rag.workflow.evidence_focus import focus_heading_clause_evidence
from edu_law_rag.workflow.question_scope import DOCUMENTS


class FakeSources:
    def __init__(self, clauses: dict[str, CitationMetadata]) -> None:
        self.clauses = clauses

    def resolve(self, node_id: str) -> CitationMetadata:
        return self.clauses[node_id]


def _article(document_id: str, number: int) -> Evidence:
    article_id = f"node:{document_id}:article_{number}"
    return Evidence(
        node_id=article_id,
        document_id=document_id,
        text=(
            "Whole article with unrelated rules. "
            "5. Đăng ký học cải thiện điểm. Điểm D được đăng ký lại."
        ),
        hierarchy_path=(f"Điều {number}",),
        page_start=10,
        page_end=12,
        covered_node_ids=(article_id, f"{article_id}:clause_5"),
        retrieval_methods=(RetrievalMethod.DENSE,),
        score=0.8,
    )


def _clause(article: Evidence) -> CitationMetadata:
    return CitationMetadata(
        node_id=f"{article.node_id}:clause_5",
        document_id=article.document_id,
        document_number=article.document_id,
        document_title="Quy chế",
        hierarchy_path=(*article.hierarchy_path, "Khoản 5"),
        excerpt="5. Đăng ký học cải thiện điểm. Điểm D được đăng ký lại.",
        canonical_path="data/main_data/canonical/source.pdf",
        canonical_page_start=11,
        canonical_page_end=11,
    )


def test_focus_uses_one_exact_heading_clause_per_required_document() -> None:
    articles = (_article("doc-2010", 28), _article("doc-2014", 20), _article("doc-2022", 21))
    clauses = {f"{item.node_id}:clause_5": _clause(item) for item in articles}

    focused = focus_heading_clause_evidence(
        "Điểm nào được học cải thiện?",
        articles,
        FakeSources(clauses),
        required_document_ids=tuple(item.document_id for item in articles),
    )

    assert len(focused) == 3
    assert {item.document_id for item in focused} == {item.document_id for item in articles}
    assert all(item.node_id.endswith(":clause_5") for item in focused)
    assert all(item.text == clauses[item.node_id].excerpt for item in focused)
    assert all(item.page_start == item.page_end == 11 for item in focused)
    assert all(item.covered_node_ids == (item.node_id,) for item in focused)


def test_focus_uses_one_exact_heading_clause_for_single_document() -> None:
    article = _article("doc-2022", 21)
    clause = _clause(article)

    focused = focus_heading_clause_evidence(
        "Điểm nào được học cải thiện?",
        (article,),
        FakeSources({clause.node_id: clause}),
        required_document_ids=(article.document_id,),
    )

    assert focused == (
        article.model_copy(
            update={
                "node_id": clause.node_id,
                "text": clause.excerpt,
                "covered_node_ids": (clause.node_id,),
                "hierarchy_path": clause.hierarchy_path,
                "page_start": clause.canonical_page_start,
                "page_end": clause.canonical_page_end,
            }
        ),
    )


def test_focus_keeps_full_evidence_for_compound_question_or_missing_heading() -> None:
    articles = (_article("doc-2010", 28), _article("doc-2014", 20), _article("doc-2022", 21))
    clauses = {f"{item.node_id}:clause_5": _clause(item) for item in articles}
    sources = FakeSources(clauses)
    required = tuple(item.document_id for item in articles)

    assert (
        focus_heading_clause_evidence(
            "So sánh học cải thiện và học lại?",
            articles,
            sources,
            required_document_ids=required,
        )
        == articles
    )

    clauses[f"{articles[1].node_id}:clause_5"] = clauses[
        f"{articles[1].node_id}:clause_5"
    ].model_copy(update={"excerpt": "5. Quy định khác."})
    assert (
        focus_heading_clause_evidence(
            "Điểm nào được học cải thiện?",
            articles,
            sources,
            required_document_ids=required,
        )
        == articles
    )


def test_focus_keeps_full_evidence_when_clause_has_nested_points() -> None:
    article = _article("doc-2010", 28)
    clause = _clause(article)
    with_point = article.model_copy(
        update={"covered_node_ids": (*article.covered_node_ids, f"{clause.node_id}:point_a")}
    )

    assert focus_heading_clause_evidence(
        "Điểm nào được học cải thiện?",
        (with_point,),
        FakeSources({clause.node_id: clause}),
        required_document_ids=(article.document_id,),
    ) == (with_point,)


def test_focus_does_not_promote_a_matching_clause_from_lower_ranked_article() -> None:
    top = _article("doc-2022", 10).model_copy(update={"score": 0.95})
    top_clause = _clause(top)
    top_with_point = top.model_copy(
        update={"covered_node_ids": (*top.covered_node_ids, f"{top_clause.node_id}:point_a")}
    )
    lower = _article("doc-2022", 99).model_copy(update={"score": 0.20})
    lower_clause = _clause(lower)

    evidence = (top_with_point, lower)
    focused = focus_heading_clause_evidence(
        "Điểm nào được học cải thiện?",
        evidence,
        FakeSources({top_clause.node_id: top_clause, lower_clause.node_id: lower_clause}),
        required_document_ids=("doc-2022",),
    )

    assert focused == evidence


def test_focus_ignores_phrases_that_only_identify_the_regulation_scope() -> None:
    document_id = "vnu_qd_3079_2010"
    article_id = f"node:{document_id}:article_99"
    clause_id = f"{article_id}:clause_3"
    clause_text = "3. Đơn vị có trách nhiệm kiểm tra việc thực hiện quy chế đào tạo tại đơn vị."
    article = Evidence(
        node_id=article_id,
        document_id=document_id,
        text=f"Điều 99. Tổ chức thực hiện\n{clause_text}",
        hierarchy_path=("Điều 99",),
        page_start=50,
        page_end=50,
        covered_node_ids=(article_id, clause_id),
        retrieval_methods=(RetrievalMethod.LEXICAL,),
        score=0.5,
    )
    clause = CitationMetadata(
        node_id=clause_id,
        document_id=document_id,
        document_number="3079/QĐ-ĐHQGHN",
        document_title="Quy chế",
        hierarchy_path=("Điều 99", "Khoản 3"),
        excerpt=clause_text,
        canonical_path="data/main_data/canonical/source.pdf",
        canonical_page_start=50,
        canonical_page_end=50,
    )

    focused = focus_heading_clause_evidence(
        "Theo Quy chế đào tạo năm 2010, nội dung nào được áp dụng?",
        (article,),
        FakeSources({clause_id: clause}),
        required_document_ids=(document_id,),
    )

    assert focused == (article,)


def test_workflow_keeps_candidate_audit_but_bounds_context_when_focus_has_no_match() -> None:
    document_id = "vnu_qd_3079_2010"
    articles = tuple(
        Evidence(
            node_id=f"node:{document_id}:article_{number}",
            document_id=document_id,
            text=(
                "Quy định trực tiếp về điểm thi kết thúc học phần."
                if number == 102
                else f"Quy định không liên quan số {number}."
            ),
            hierarchy_path=(f"Điều {number}",),
            page_start=number,
            page_end=number,
            covered_node_ids=(f"node:{document_id}:article_{number}",),
            retrieval_methods=(RetrievalMethod.DENSE,),
            score=1 - number / 1000,
        )
        for number in range(101, 107)
    )
    outside_article = articles[-1]
    outside_clause_id = f"{outside_article.node_id}:clause_3"
    outside_clause_text = "3. Điểm thi kết thúc học phần được lưu trữ theo quy trình."
    articles = (
        *articles[:-1],
        outside_article.model_copy(
            update={
                "text": f"Điều 106. Lưu trữ\n{outside_clause_text}",
                "covered_node_ids": (outside_article.node_id, outside_clause_id),
            }
        ),
    )
    sources = {
        item.node_id: CitationMetadata(
            node_id=item.node_id,
            document_id=document_id,
            document_number="3079/QĐ-ĐHQGHN",
            document_title="Quy chế",
            hierarchy_path=item.hierarchy_path,
            excerpt=item.text,
            canonical_path="data/main_data/canonical/source.pdf",
            canonical_page_start=item.page_start,
            canonical_page_end=item.page_end,
        )
        for item in articles
    }
    sources[outside_clause_id] = CitationMetadata(
        node_id=outside_clause_id,
        document_id=document_id,
        document_number="3079/QĐ-ĐHQGHN",
        document_title="Quy chế",
        hierarchy_path=(*articles[-1].hierarchy_path, "Khoản 3"),
        excerpt=outside_clause_text,
        canonical_path="data/main_data/canonical/source.pdf",
        canonical_page_start=articles[-1].page_start,
        canonical_page_end=articles[-1].page_end,
    )

    class Retriever:
        async def retrieve(self, _: RetrievalRequest) -> tuple[Evidence, ...]:
            return articles

    draft = {
        "sections": [
            {
                "questionId": "Q1",
                "status": "ANSWERED",
                "claims": [
                    {
                        "text": "Quy định trực tiếp nằm trong evidence đã xếp hạng.",
                        "references": [{"evidenceId": "E2", "nodeId": articles[1].node_id}],
                    }
                ],
            }
        ]
    }
    verification = {
        "claims": [{"supported": True}],
        "complete": True,
        "applicable": True,
        "granular": True,
    }
    routing = {
        "route": "STANDARD_RAG",
        "confidence": 0.95,
        "reason": "DIRECT_PROVISION",
        "normalizedContext": {"documentId": document_id},
    }
    provider = FakeJsonChatProvider(
        model="fake",
        responses=(
            json.dumps(routing), json.dumps(draft), json.dumps(verification),
            json.dumps({
                "evidenceAudit": [
                    {"evidenceId": f"E{index}", "relevant": index == 2, "covered": index == 2}
                    for index in range(1, 5)
                ], "consistent": True, "applicable": True,
            }),
        ),
    )
    workflow = AdaptiveWorkflow(
        provider=provider,
        standard_retriever=Retriever(),
        hierarchical_retriever=Retriever(),
        sources=FakeSources(sources),
    )

    result = asyncio.run(
        workflow.answer(
            "Theo Quy chế đào tạo năm 2010, điểm thi kết thúc học phần được quy định ra sao?",
            QuestionContext(),
            request_id="focus-final-budget",
        )
    )

    assert result.type == "ANSWER"
    assert result.trace.candidate_evidence_count == len(articles)
    assert result.trace.selected_evidence_count == 4
    assert result.trace.evidence_ids == tuple(item.node_id for item in articles[:4])
    assert outside_clause_id not in result.trace.evidence_ids
    prompt_evidence = json.loads(provider.calls[1][-1].content)["evidence"]
    assert [item["nodeId"] for item in prompt_evidence] == [
        item.node_id for item in articles[:4]
    ]


def test_workflow_generates_and_verifies_from_focused_three_document_clauses() -> None:
    articles = tuple(
        _article(document_id, number)
        for document_id, number in zip(DOCUMENTS, (28, 20, 21), strict=True)
    )
    clauses = {f"{item.node_id}:clause_5": _clause(item) for item in articles}

    class Retriever:
        async def retrieve(self, _: RetrievalRequest) -> tuple[Evidence, ...]:
            return articles

    draft = {
        "sections": [
            {
                "questionId": "Q1",
                "status": "ANSWERED",
                "claims": [
                    {
                        "text": f"Quy định {index}.",
                        "references": [
                            {
                                "evidenceId": f"E{index}",
                                "nodeId": f"{item.node_id}:clause_5",
                            }
                        ],
                    }
                    for index, item in enumerate(articles, 1)
                ],
            }
        ]
    }
    draft["documentCoverage"] = {
        document: {"status": "ANSWERED", "claimIndices": [index], "missingInformation": None}
        for index, document in enumerate(DOCUMENTS)
    }
    verification = {
        "claims": [{"supported": True} for _ in articles],
        "complete": True,
        "applicable": True,
        "granular": True,
    }
    provider = FakeJsonChatProvider(
        model="fake",
        responses=(
            json.dumps(draft),
            json.dumps(verification),
            '{"evidenceAudit":['
            '{"evidenceId":"E1","relevant":true,"covered":true},'
            '{"evidenceId":"E2","relevant":true,"covered":true},'
            '{"evidenceId":"E3","relevant":true,"covered":true}],'
            '"consistent":true,"applicable":true}',
        ),
    )
    workflow = AdaptiveWorkflow(
        provider=provider,
        standard_retriever=Retriever(),
        hierarchical_retriever=Retriever(),
        sources=FakeSources(clauses),
    )

    result = asyncio.run(
        workflow.answer("Điểm nào được học cải thiện?", QuestionContext(), request_id="focus-1")
    )

    assert result.type == "ANSWER"
    assert result.trace.evidence_count == 3
    assert {citation.document_id for citation in result.citations} == set(DOCUMENTS)
    assert len(provider.calls) == 3
    prompt_evidence = json.loads(provider.calls[0][-1].content)["evidence"]
    assert [item["nodeId"] for item in prompt_evidence] == [
        f"{item.node_id}:clause_5" for item in articles
    ]


def test_compound_question_keeps_full_evidence_and_full_output_budget() -> None:
    articles = tuple(
        _article(document_id, number).model_copy(update={"text": "Quy định liên quan. " * 350})
        for document_id, number in zip(DOCUMENTS, (28, 20, 21), strict=True)
    )
    article_sources = {
        item.node_id: CitationMetadata(
            node_id=item.node_id,
            document_id=item.document_id,
            document_number=item.document_id,
            document_title="Regulation",
            hierarchy_path=item.hierarchy_path,
            excerpt=item.text,
            canonical_path="data/main_data/canonical/source.pdf",
            canonical_page_start=item.page_start,
            canonical_page_end=item.page_end,
        )
        for item in articles
    }

    class Retriever:
        async def retrieve(self, _: RetrievalRequest) -> tuple[Evidence, ...]:
            return articles

    draft = {
        "sections": [
            {
                "questionId": "Q1",
                "status": "ANSWERED",
                "claims": [
                    {
                        "text": f"Rule {index}.",
                        "references": [{"evidenceId": f"E{index}", "nodeId": item.node_id}],
                    }
                    for index, item in enumerate(articles, 1)
                ],
            }
        ]
    }
    draft["documentCoverage"] = {
        document: {"status": "ANSWERED", "claimIndices": [index], "missingInformation": None}
        for index, document in enumerate(DOCUMENTS)
    }
    verification = {
        "claims": [{"supported": True} for _ in articles],
        "complete": True,
        "applicable": True,
        "granular": True,
    }
    provider = FakeJsonChatProvider(
        model="fake",
        responses=(
            json.dumps(draft),
            json.dumps(verification),
            '{"evidenceAudit":['
            '{"evidenceId":"E1","relevant":true,"covered":true},'
            '{"evidenceId":"E2","relevant":true,"covered":true},'
            '{"evidenceId":"E3","relevant":true,"covered":true}],'
            '"consistent":true,"applicable":true}',
        ),
    )
    workflow = AdaptiveWorkflow(
        provider=provider,
        standard_retriever=Retriever(),
        hierarchical_retriever=Retriever(),
        sources=FakeSources(article_sources),
    )

    result = asyncio.run(
        workflow.answer(
            "So sánh học cải thiện và học lại?", QuestionContext(), request_id="focus-4"
        )
    )

    assert result.type == "ANSWER"
    assert result.trace.evidence_count == 3
    assert len(provider.calls) == 3
