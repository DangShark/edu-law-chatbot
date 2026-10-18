import asyncio
import json

from edu_law_eval.legacy_workflow.engine import AdaptiveWorkflow
from edu_law_rag.providers.chat import ProviderTimeoutError
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod, RetrievalRequest
from edu_law_rag.retrieval.sources import CitationMetadata
from edu_law_rag.workflow.contracts import (
    ContextSlot,
    QuestionContext,
    RetrievalStrategy,
    Route,
    VerificationStatus,
)


class FakeRetriever:
    def __init__(self, evidence: tuple[Evidence, ...]) -> None:
        self.evidence = evidence
        self.calls: list[RetrievalRequest] = []

    async def retrieve(self, request: RetrievalRequest) -> tuple[Evidence, ...]:
        self.calls.append(request)
        return self.evidence


class FakeSources:
    def __init__(self, evidence: tuple[Evidence, ...] = ()) -> None:
        self.overrides = {item.node_id: item for item in evidence}

    def resolve(self, node_id: str) -> CitationMetadata:
        if node_id in self.overrides:
            item = self.overrides[node_id]
            return CitationMetadata(
                node_id=node_id, document_id=item.document_id,
                document_number="Synthetic", document_title="Synthetic rule",
                hierarchy_path=item.hierarchy_path, excerpt=item.text,
                canonical_path="data/main_data/canonical/synthetic.pdf",
                canonical_page_start=item.page_start, canonical_page_end=item.page_end,
            )
        if node_id.startswith("noise-"):
            _, year, index = node_id.split("-", 2)
            document_id = {
                "2010": "vnu_qd_3079_2010",
                "2014": "vnu_qd_5115_2014",
                "2022": "vnu_qd_3626_2022",
            }[year]
            return CitationMetadata(
                node_id=node_id,
                document_id=document_id,
                document_number={
                    "2010": "3079/2010",
                    "2014": "5115/2014",
                    "2022": "3626/2022",
                }[year],
                document_title="Quy chế",
                hierarchy_path=(f"Điều {index}",),
                excerpt=f"Quy định nhiễu {index}.",
                canonical_path=f"data/main_data/canonical/{year}.pdf",
                canonical_page_start=int(index),
                canonical_page_end=int(index),
            )
        if node_id == "node-47":
            return CitationMetadata(
                node_id="node-47",
                document_id="vnu_qd_3626_2022",
                document_number="3626/2022",
                document_title="Quy chế",
                hierarchy_path=("Điều 47",),
                excerpt="Được đề nghị xét sau khi bổ sung điều kiện.",
                canonical_path="data/main_data/canonical/3626.pdf",
                canonical_page_start=47,
                canonical_page_end=47,
            )
        if node_id == "node-2010":
            return CitationMetadata(
                node_id="node-2010",
                document_id="vnu_qd_3079_2010",
                document_number="3079/2010",
                document_title="Quy chế",
                hierarchy_path=("Điều 29",),
                excerpt="Quy định học cải thiện.",
                canonical_path="data/main_data/canonical/3079.pdf",
                canonical_page_start=29,
                canonical_page_end=29,
            )
        if node_id == "node-2014":
            return CitationMetadata(
                node_id="node-2014",
                document_id="vnu_qd_5115_2014",
                document_number="5115/2014",
                document_title="Quy chế",
                hierarchy_path=("Điều 20",),
                excerpt="Quy định năm 2014.",
                canonical_path="data/main_data/canonical/5115.pdf",
                canonical_page_start=20,
                canonical_page_end=20,
            )
        if node_id != "node-1":
            raise KeyError(node_id)
        return CitationMetadata(
            node_id="node-1",
            document_id="vnu_qd_3626_2022",
            document_number="3626/2022",
            document_title="Quy chế",
            hierarchy_path=("Điều 5",),
            excerpt="Điều kiện X.",
            canonical_path="data/main_data/canonical/3626.pdf",
            canonical_page_start=5,
            canonical_page_end=5,
        )


EVIDENCE = (
    Evidence(
        node_id="node-1",
        document_id="vnu_qd_3626_2022",
        text="Điều kiện X.",
        hierarchy_path=("Điều 5",),
        page_start=5,
        page_end=5,
        retrieval_methods=(RetrievalMethod.DENSE,),
        score=0.9,
    ),
)
EVIDENCE_47 = (
    Evidence(
        node_id="node-47",
        document_id="vnu_qd_3626_2022",
        text="Được đề nghị xét sau khi bổ sung điều kiện.",
        hierarchy_path=("Điều 47",),
        page_start=47,
        page_end=47,
        retrieval_methods=(RetrievalMethod.DENSE,),
        score=0.8,
    ),
)
EVIDENCE_2010 = (
    Evidence(
        node_id="node-2010",
        document_id="vnu_qd_3079_2010",
        text="Quy định học cải thiện.",
        hierarchy_path=("Điều 29",),
        page_start=29,
        page_end=29,
        retrieval_methods=(RetrievalMethod.DENSE,),
        score=0.9,
    ),
)
EVIDENCE_ALL = (
    EVIDENCE_2010[0],
    Evidence(
        node_id="node-2014",
        document_id="vnu_qd_5115_2014",
        text="Quy định năm 2014.",
        hierarchy_path=("Điều 20",),
        page_start=20,
        page_end=20,
        retrieval_methods=(RetrievalMethod.DENSE,),
        score=0.85,
    ),
    EVIDENCE[0],
)

NO_CLARIFICATION = '{"required":false,"missingSlots":[],"question":null}'
DIRECT = '{"route":"STANDARD_RAG","confidence":0.9,"reason":"DIRECT_PROVISION"}'
HIERARCHICAL = '{"route":"HIERARCHICAL_RAG","confidence":0.9,"reason":"TEMPORAL_COMPARISON"}'
GENERAL = '{"route":"GENERAL_LLM","confidence":0.9,"reason":"OUTSIDE_DOMAIN"}'
DRAFT = (
    '{"sections":[{"questionId":"Q1","status":"ANSWERED","claims":['
    '{"text":"Điều kiện X.","references":[{"evidenceId":"E1","nodeId":"node-1"}]}]}]}'
)
DRAFT_2010 = (
    '{"sections":[{"questionId":"Q1","status":"ANSWERED","claims":['
    '{"text":"Áp dụng quy định năm 2010.",'
    '"references":[{"evidenceId":"E1","nodeId":"node-2010"}]}]}]}'
)
SUPPORTED = '{"claims":[{"supported":true}],"complete":true,"applicable":true,"granular":true}'
SUPPORTED_THREE = (
    '{"claims":[{"supported":true},{"supported":true},{"supported":true}],'
    '"complete":true,"applicable":true,"granular":true}'
)
UNSUPPORTED = '{"claims":[{"supported":false}],"complete":true,"applicable":true,"granular":true}'
HOLISTIC_PASS_ONE = (
    '{"evidenceAudit":[{"evidenceId":"E1","relevant":true,"covered":true}],'
    '"consistent":true,"applicable":true}'
)
HOLISTIC_PASS_TWO = (
    '{"evidenceAudit":['
    '{"evidenceId":"E1","relevant":true,"covered":true},'
    '{"evidenceId":"E2","relevant":true,"covered":true}],'
    '"consistent":true,"applicable":true}'
)
HOLISTIC_PASS_THREE = (
    '{"evidenceAudit":['
    '{"evidenceId":"E1","relevant":true,"covered":true},'
    '{"evidenceId":"E2","relevant":true,"covered":true},'
    '{"evidenceId":"E3","relevant":true,"covered":true}],'
    '"consistent":true,"applicable":true}'
)


def _holistic_pass(evidence_count: int) -> str:
    return json.dumps(
        {
            "evidenceAudit": [
                {"evidenceId": f"E{index}", "relevant": False, "covered": False}
                for index in range(1, evidence_count + 1)
            ],
            "consistent": True,
            "applicable": True,
        }
    )


def _workflow(
    responses: tuple[str, ...], evidence: tuple[Evidence, ...] = EVIDENCE,
    *, sources: FakeSources | None = None,
) -> tuple[AdaptiveWorkflow, FakeRetriever, FakeRetriever]:
    standard = FakeRetriever(evidence)
    hierarchical = FakeRetriever(evidence)
    provider = FakeJsonChatProvider(model="fake", responses=responses)
    return (
        AdaptiveWorkflow(
            provider=provider,
            standard_retriever=standard,
            hierarchical_retriever=hierarchical,
            sources=sources if sources is not None else FakeSources(),
        ),
        standard,
        hierarchical,
    )


def _wide_multi_document_evidence() -> tuple[Evidence, ...]:
    bases = {
        "2010": EVIDENCE_2010[0],
        "2014": EVIDENCE_ALL[1],
        "2022": EVIDENCE[0],
    }
    items: list[Evidence] = []
    for year, base in bases.items():
        items.append(base.model_copy(update={"score": 1.0}))
        items.extend(
            base.model_copy(
                update={
                    "node_id": f"noise-{year}-{index}",
                    "text": f"Quy định nhiễu {index}.",
                    "hierarchy_path": (f"Điều {index}",),
                    "page_start": index,
                    "page_end": index,
                    "score": 1.0 / index,
                }
            )
            for index in range(2, 11)
        )
    return tuple(items)


def _with_document_coverage(content: str, claims_by_document: dict[str, tuple[int, ...]]) -> str:
    payload = json.loads(content)
    payload["documentCoverage"] = {
        document: {
            "status": "ANSWERED" if indices else "INSUFFICIENT_EVIDENCE",
            "claimIndices": list(indices),
            "missingInformation": None if indices else "No supported conclusion in this draft.",
        }
        for document, indices in claims_by_document.items()
    }
    return json.dumps(payload)


def _three_document_draft(
    evidence_ids: tuple[str, str, str] = ("E1", "E5", "E9"),
) -> str:
    first, second, third = evidence_ids
    content = (
        '{"sections":[{"questionId":"Q1","status":"ANSWERED","claims":['
        '{"text":"Quy chế 2010 có quy định tương ứng.",'
        f'"references":[{{"evidenceId":"{first}","nodeId":"node-2010"}}]}},'
        '{"text":"Quy chế 2014 có quy định tương ứng.",'
        f'"references":[{{"evidenceId":"{second}","nodeId":"node-2014"}}]}},'
        '{"text":"Quy chế 2022 có quy định tương ứng.",'
        f'"references":[{{"evidenceId":"{third}","nodeId":"node-1"}}]}}]}}]}}'
    )
    return _with_document_coverage(content, {
        "vnu_qd_3079_2010": (0,), "vnu_qd_5115_2014": (1,), "vnu_qd_3626_2022": (2,),
    })


def test_direct_multi_document_lookup_selects_context_and_stays_on_fast_provider() -> None:
    evidence = _wide_multi_document_evidence()
    fast = FakeJsonChatProvider(
        model="fast",
        responses=(_three_document_draft(), SUPPORTED_THREE, _holistic_pass(12)),
    )
    deep = FakeJsonChatProvider(model="deep", responses=())
    workflow = AdaptiveWorkflow(
        provider=fast,
        reasoning_provider=fast,
        deep_reasoning_provider=deep,
        standard_retriever=FakeRetriever(evidence),
        hierarchical_retriever=FakeRetriever(evidence),
        sources=FakeSources(),
    )

    result = asyncio.run(
        workflow.answer(
            "Điểm nào được học cải thiện?",
            QuestionContext(),
            request_id="fast-selection",
        )
    )

    assert result.type == "ANSWER"
    assert result.trace.candidate_evidence_count == 30
    assert result.trace.selected_evidence_count == 12
    assert result.trace.cited_evidence_count == 3
    assert result.trace.reasoning_mode == "FAST"
    assert result.trace.provider_call_count == 3
    assert {
        "clarification",
        "routing",
        "retrieval",
        "evidence_selection",
        "generation",
        "verification",
        "total",
    }.issubset(result.trace.stage_timings_ms)
    assert len(fast.calls) == 3
    assert deep.calls == ()


def test_fast_verification_failure_escalates_repair_to_deep_provider() -> None:
    evidence = _wide_multi_document_evidence()
    fast = FakeJsonChatProvider(
        model="fast",
        responses=(
            _three_document_draft(),
            '{"claims":[{"supported":false},{"supported":true},{"supported":true}],'
            '"complete":true,"applicable":true,"granular":true}',
        ),
    )
    deep = FakeJsonChatProvider(
        model="deep",
        responses=(
            _three_document_draft(("E1", "E11", "E21")),
            SUPPORTED_THREE,
            _holistic_pass(30),
        ),
    )
    workflow = AdaptiveWorkflow(
        provider=fast,
        reasoning_provider=fast,
        deep_reasoning_provider=deep,
        standard_retriever=FakeRetriever(evidence),
        hierarchical_retriever=FakeRetriever(evidence),
        sources=FakeSources(),
    )

    result = asyncio.run(
        workflow.answer(
            "Điểm nào được học cải thiện?",
            QuestionContext(),
            request_id="fast-to-deep",
        )
    )

    assert result.type == "ANSWER"
    assert result.trace.repair_attempted is True
    assert result.trace.reasoning_mode == "FAST_TO_DEEP"
    assert result.trace.provider_call_count == 5
    assert "repair_generation" in result.trace.stage_timings_ms
    assert "repair_verification" in result.trace.stage_timings_ms
    assert len(fast.calls) == 2
    assert len(deep.calls) == 3


def test_direct_question_uses_standard_and_returns_grounded_citation() -> None:
    workflow, standard, hierarchical = _workflow((NO_CLARIFICATION, DIRECT, DRAFT, SUPPORTED))
    result = asyncio.run(
        workflow.answer(
            "Điều kiện?",
            QuestionContext(document_id="vnu_qd_3626_2022"),
            request_id="req-1",
        )
    )
    assert result.type == "ANSWER"
    assert result.route is Route.STANDARD_RAG
    assert result.citations[0].node_id == "node-1"
    assert len(standard.calls) == 1
    assert hierarchical.calls == []


def test_repair_receives_the_failed_draft_with_original_reference_ids() -> None:
    provider = FakeJsonChatProvider(
        model="fake", responses=(NO_CLARIFICATION, DIRECT, DRAFT, UNSUPPORTED, DRAFT, SUPPORTED)
    )
    workflow = AdaptiveWorkflow(
        provider=provider,
        standard_retriever=FakeRetriever(EVIDENCE),
        hierarchical_retriever=FakeRetriever(EVIDENCE),
        sources=FakeSources(),
    )
    result = asyncio.run(
        workflow.answer(
            "Điều kiện?", QuestionContext(document_id="vnu_qd_3626_2022"), request_id="repair-draft"
        )
    )
    assert result.type == "ANSWER"
    assert result.trace.repair_attempted is True
    initial = json.loads(provider.calls[2][1].content)
    repair = json.loads(provider.calls[4][1].content)
    assert initial.get("previousSections") is None
    assert repair["previousSections"] == json.loads(DRAFT)["sections"]
    assert repair["evidence"] == initial["evidence"]
    assert "UNSUPPORTED_CLAIM_1" in repair["repairFeedback"]


def test_multi_question_uses_facet_retrieval_to_cover_both_provisions() -> None:
    class FacetRetriever(FakeRetriever):
        async def retrieve(self, request: RetrievalRequest) -> tuple[Evidence, ...]:
            self.calls.append(request)
            return EVIDENCE_47 if request.question.startswith("Sau khi") else EVIDENCE

    standard = FakeRetriever(EVIDENCE)
    hierarchical = FacetRetriever(EVIDENCE)
    draft = (
        '{"sections":['
        '{"questionId":"Q1","status":"ANSWERED","claims":['
        '{"text":"Chưa đủ điều kiện.","references":[{"evidenceId":"E1","nodeId":"node-1"}]}]},'
        '{"questionId":"Q2","status":"CONDITIONAL","claims":['
        '{"text":"Sau khi bổ sung có thể đề nghị xét.",'
        '"references":[{"evidenceId":"E2","nodeId":"node-47"}]}]}]}'
    )
    provider = FakeJsonChatProvider(
        model="fake",
        responses=(
            HIERARCHICAL,
            draft,
            '{"claims":[{"supported":true},{"supported":true}],'
            '"complete":true,"applicable":true,"granular":true}',
            HOLISTIC_PASS_TWO,
        ),
    )
    workflow = AdaptiveWorkflow(
        provider=provider,
        standard_retriever=standard,
        hierarchical_retriever=hierarchical,
        sources=FakeSources(),
    )
    result = asyncio.run(
        workflow.answer(
            "Sinh viên khóa QH-2022: Điều kiện tốt nghiệp là gì? "
            "Sau khi bổ sung ngoại ngữ có được xét không?",
            QuestionContext(),
            request_id="multi-question",
        )
    )
    assert result.type == "ANSWER"
    assert result.answer.startswith("1. Chưa đủ điều kiện. [E1]")
    assert "2. Sau khi bổ sung có thể đề nghị xét. [E2]" in result.answer
    assert {citation.node_id for citation in result.citations} == {"node-1", "node-47"}
    assert standard.calls == []
    assert [call.question for call in hierarchical.calls] == [
        "Sinh viên khóa QH-2022: Điều kiện tốt nghiệp là gì? "
        "Sau khi bổ sung ngoại ngữ có được xét không?",
        "Sinh viên khóa QH-2022: Điều kiện tốt nghiệp là gì?",
        "Sau khi bổ sung ngoại ngữ có được xét không?",
    ]
    assert all(call.document_ids == ("vnu_qd_3626_2022",) for call in hierarchical.calls)


def test_multi_question_keeps_supported_section_when_another_lacks_evidence() -> None:
    partial = (
        '{"sections":['
        '{"questionId":"Q1","status":"ANSWERED","claims":['
        '{"text":"Vế đầu có thể kết luận.",'
        '"references":[{"evidenceId":"E1","nodeId":"node-1"}]}]},'
        '{"questionId":"Q2","status":"INSUFFICIENT_EVIDENCE","claims":[],'
        '"missingInformation":"Chưa có quy định về mốc thời gian được hỏi."}'
        ']}'
    )
    workflow, _, _ = _workflow(
        (
            NO_CLARIFICATION,
            HIERARCHICAL,
            partial,
            '{"claims":[{"supported":true}],"complete":true,'
            '"applicable":true,"granular":true}',
        )
    )

    result = asyncio.run(
        workflow.answer(
            "Điều kiện là gì? Thời hạn giải quyết là bao lâu?",
            QuestionContext(document_id="vnu_qd_3626_2022"),
            request_id="partial-sections",
        )
    )

    assert result.type == "ANSWER"
    assert result.answer == (
        "1. Vế đầu có thể kết luận. [E1]\n\n"
        "2. Chưa đủ căn cứ: Chưa có quy định về mốc thời gian được hỏi."
    )


def test_all_insufficient_sections_become_public_abstention() -> None:
    no_answer = (
        '{"sections":[{"questionId":"Q1","status":"INSUFFICIENT_EVIDENCE",'
        '"claims":[],"missingInformation":"Thiếu căn cứ cần thiết."}]}'
    )
    workflow, _, _ = _workflow(
        (
            NO_CLARIFICATION,
            DIRECT,
            no_answer,
            '{"claims":[],"complete":true,"applicable":true,"granular":true}',
            no_answer,
            '{"claims":[],"complete":true,"applicable":true,"granular":true}',
            no_answer,
            '{"claims":[],"complete":true,"applicable":true,"granular":true}',
        )
    )

    result = asyncio.run(
        workflow.answer(
            "Điều kiện chưa được corpus quy định là gì?",
            QuestionContext(document_id="vnu_qd_3626_2022"),
            request_id="all-insufficient",
        )
    )

    assert result.type == "ABSTENTION"
    assert result.citations == ()
    assert result.trace.repair_eligible is True
    assert result.trace.repair_attempted is True
    assert result.trace.final_verification is VerificationStatus.PASS


def test_verified_empty_draft_gets_one_answerability_repair() -> None:
    no_answer = (
        '{"sections":[{"questionId":"Q1","status":"INSUFFICIENT_EVIDENCE",'
        '"claims":[],"missingInformation":"Thiếu căn cứ cần thiết."}]}'
    )
    workflow, _, _ = _workflow(
        (
            NO_CLARIFICATION,
            DIRECT,
            no_answer,
            '{"claims":[],"complete":true,"applicable":true,"granular":true}',
            DRAFT,
            SUPPORTED,
        )
    )

    result = asyncio.run(
        workflow.answer(
            "Điều kiện được quy định thế nào?",
            QuestionContext(document_id="vnu_qd_3626_2022"),
            request_id="repair-empty-draft",
        )
    )

    assert result.type == "ANSWER"
    assert result.trace.first_verification is VerificationStatus.PASS
    assert result.trace.repair_eligible is True
    assert result.trace.repair_attempted is True
    assert result.trace.final_verification is VerificationStatus.PASS


def test_question_facets_recognize_separators_without_splitting_decimal_facts() -> None:
    assert AdaptiveWorkflow._question_facets(
        "Em có GPA 3,68. Điều kiện nghỉ tạm thời là gì; thời gian nghỉ tính thế nào?"
    ) == (
        "Em có GPA 3,68. Điều kiện nghỉ tạm thời là gì;",
        "thời gian nghỉ tính thế nào?",
    )
    assert AdaptiveWorkflow._question_facets(
        "Em học năm 2014:\n1) Khi nào được rút học phần\n2) Điểm nào được học cải thiện"
    ) == ("Khi nào được rút học phần", "Điểm nào được học cải thiện")
    assert AdaptiveWorkflow._question_facets("Điểm nào được học cải thiện?") == ()
    assert (
        AdaptiveWorkflow._question_facets(
            "Chương trình 120 tín chỉ; điều kiện xét tốt nghiệp là gì?"
        )
        == ()
    )
    assert AdaptiveWorkflow._question_facets(
        "Điểm nào được học cải thiện; khi nào được rút học phần"
    ) == ("Điểm nào được học cải thiện;", "khi nào được rút học phần")
    assert AdaptiveWorkflow._question_facets(
        "1) Tính số tín chỉ còn thiếu\n2) Xác định điều kiện tốt nghiệp"
    ) == ("Tính số tín chỉ còn thiếu", "Xác định điều kiện tốt nghiệp")


def test_multi_document_facet_retrieval_preserves_both_regulations() -> None:
    class FacetRetriever(FakeRetriever):
        async def retrieve(self, request: RetrievalRequest) -> tuple[Evidence, ...]:
            self.calls.append(request)
            if request.document_ids == ("vnu_qd_3626_2022",):
                return EVIDENCE
            if request.document_ids == ("vnu_qd_3079_2010",):
                return EVIDENCE_2010
            return ()

    standard = FakeRetriever(())
    hierarchical = FacetRetriever(())
    draft = (
        '{"sections":['
        '{"questionId":"Q1","status":"ANSWERED","claims":['
        '{"text":"Năm 2010 áp dụng quy định thứ nhất.",'
        '"references":[{"evidenceId":"E1","nodeId":"node-2010"}]}]},'
        '{"questionId":"Q2","status":"ANSWERED","claims":['
        '{"text":"Năm 2022 áp dụng quy định thứ hai.",'
        '"references":[{"evidenceId":"E2","nodeId":"node-1"}]}]}]}'
    )
    draft = _with_document_coverage(draft, {
        "vnu_qd_3079_2010": (0,), "vnu_qd_3626_2022": (1,),
    })
    provider = FakeJsonChatProvider(
        model="fake",
        responses=(
            draft,
            '{"claims":[{"supported":true},{"supported":true}],'
            '"complete":true,"applicable":true,"granular":true}',
            HOLISTIC_PASS_TWO,
        ),
    )
    workflow = AdaptiveWorkflow(
        provider=provider,
        standard_retriever=standard,
        hierarchical_retriever=hierarchical,
        sources=FakeSources(),
    )
    result = asyncio.run(
        workflow.answer(
            "So sánh quy chế 2010 và 2022: Điểm nào được học cải thiện? "
            "Quy định năm 2022 có khác không?",
            QuestionContext(),
            request_id="multi-document-facets",
        )
    )
    assert result.type == "ANSWER"
    assert {citation.document_id for citation in result.citations} == {
        "vnu_qd_3079_2010",
        "vnu_qd_3626_2022",
    }
    assert len(hierarchical.calls) == 6
    assert len(standard.calls) == 6
    assert [call.document_ids for call in hierarchical.calls].count(
        ("vnu_qd_3079_2010",)
    ) == 3
    assert [call.document_ids for call in hierarchical.calls].count(
        ("vnu_qd_3626_2022",)
    ) == 3


def test_fused_evidence_retains_required_document_within_top_k() -> None:
    first = EVIDENCE_2010[0]
    dominant = tuple(first.model_copy(update={"node_id": f"2010-{index}"}) for index in range(5))
    fused = AdaptiveWorkflow._fuse_evidence(
        {"FULL": dominant, "FACET": (*dominant, EVIDENCE[0])},
        limit=5,
        required_document_ids=("vnu_qd_3079_2010", "vnu_qd_3626_2022"),
    )
    assert len(fused) == 5
    assert {item.document_id for item in fused} == {
        "vnu_qd_3079_2010",
        "vnu_qd_3626_2022",
    }


def test_fused_evidence_uses_relevance_scores_not_structural_tuple_order() -> None:
    structurally_ordered = tuple(
        EVIDENCE_2010[0].model_copy(
            update={
                "node_id": f"node-structural-{index}",
                "score": score,
            }
        )
        for index, score in enumerate((0.1, 0.9, 0.2, 0.8), 1)
    )

    fused = AdaptiveWorkflow._fuse_evidence(
        {"STRUCTURAL_CONTEXT": structurally_ordered},
        limit=2,
    )

    assert tuple(item.node_id for item in fused) == (
        "node-structural-2",
        "node-structural-4",
    )


def test_runtime_context_groups_evidence_by_document_then_relevance() -> None:
    items = (
        EVIDENCE_ALL[2].model_copy(update={"score": 0.99}),
        EVIDENCE_ALL[0].model_copy(update={"score": 0.4}),
        EVIDENCE_ALL[1].model_copy(update={"score": 0.8}),
        EVIDENCE_ALL[0].model_copy(update={"node_id": "node-2010-high", "score": 0.9}),
    )

    ordered = AdaptiveWorkflow._order_evidence_by_document(
        items,
        ("vnu_qd_3079_2010", "vnu_qd_5115_2014", "vnu_qd_3626_2022"),
    )

    assert tuple(item.node_id for item in ordered) == (
        "node-2010-high",
        "node-2010",
        "node-2014",
        "node-1",
    )


def test_focus_replaces_its_parent_but_keeps_other_retrieved_evidence() -> None:
    parent = EVIDENCE[0].model_copy(
        update={"node_id": "article", "covered_node_ids": ("clause",)}
    )
    clause = EVIDENCE[0].model_copy(
        update={"node_id": "clause", "covered_node_ids": ("clause",)}
    )
    other = EVIDENCE_47[0]

    merged = AdaptiveWorkflow._merge_focused_evidence((clause,), (parent, other))

    assert tuple(item.node_id for item in merged) == ("clause", "node-47")


def test_numbered_facets_work_for_a_2014_cohort_without_question_marks() -> None:
    workflow, standard, hierarchical = _workflow(
        (
            HIERARCHICAL,
            '{"sections":['
            '{"questionId":"Q1","status":"ANSWERED","claims":['
            '{"text":"Điểm cải thiện áp dụng theo quy chế 2014.",'
            '"references":[{"evidenceId":"E1","nodeId":"node-2014"}]}]},'
            '{"questionId":"Q2","status":"ANSWERED","claims":['
            '{"text":"Việc rút học phần áp dụng theo quy chế 2014.",'
            '"references":[{"evidenceId":"E1","nodeId":"node-2014"}]}]}]}',
            '{"claims":[{"supported":true},{"supported":true}],'
            '"complete":true,"applicable":true,"granular":true}',
            HOLISTIC_PASS_ONE,
        ),
        (EVIDENCE_ALL[1],),
    )
    result = asyncio.run(
        workflow.answer(
            "Khóa QH-2014:\n1) Điểm nào được học cải thiện\n2) Khi nào được rút học phần",
            QuestionContext(),
            request_id="numbered-2014",
        )
    )
    assert result.type == "ANSWER"
    assert standard.calls == []
    assert len(hierarchical.calls) == 3
    assert all(call.document_ids == ("vnu_qd_5115_2014",) for call in hierarchical.calls)


def test_too_many_subquestions_keep_bounded_single_full_query() -> None:
    question = " ".join(f"Câu {index}: điều kiện gì?" for index in range(5))
    assert AdaptiveWorkflow._question_facets(question) == ()


def test_wrong_credit_arithmetic_is_repaired_once_before_answer() -> None:
    wrong = (
        '{"sections":[{"questionId":"Q1","status":"ANSWERED","claims":['
        '{"text":"Phép tính: 128 - 92 = 34 tín chỉ.",'
        '"references":[{"evidenceId":"E1","nodeId":"node-1"}]}]}]}'
    )
    corrected = (
        '{"sections":[{"questionId":"Q1","status":"ANSWERED","claims":['
        '{"text":"Bạn còn thiếu 36 tín chỉ.",'
        '"references":[{"evidenceId":"E1","nodeId":"node-1"}]},'
        '{"text":"Phép tính: 128 - 92 = 36 tín chỉ.",'
        '"references":[{"evidenceId":"E1","nodeId":"node-1"}]}]}]}'
    )
    supported_two = (
        '{"claims":[{"supported":true},{"supported":true}],'
        '"complete":true,"applicable":true,"granular":true}'
    )
    workflow, _, _ = _workflow((DIRECT, wrong, corrected, supported_two, HOLISTIC_PASS_ONE))

    result = asyncio.run(
        workflow.answer(
            "CTĐT 128 tín chỉ, tôi tích lũy 92 tín chỉ; còn thiếu bao nhiêu?",
            QuestionContext(document_id="vnu_qd_3626_2022"),
            request_id="calc-repair",
        )
    )

    assert result.type == "ANSWER"
    assert result.trace.first_issues == ("CALCULATION_MISMATCH_1",)
    assert result.trace.repair_attempted is True
    assert "128 - 92 = 36 tín chỉ" in result.answer
    assert "34 tín chỉ" not in result.answer


def test_reported_2011_question_is_answered_from_2010_without_extra_clarification() -> None:
    workflow, standard, hierarchical = _workflow((DIRECT, DRAFT_2010, SUPPORTED), EVIDENCE_2010)
    result = asyncio.run(
        workflow.answer(
            "tôi học năm 2011 thì điểm nào được học cải thiện?",
            QuestionContext(),
            request_id="req-2011",
        )
    )
    assert result.type == "ANSWER"
    assert result.route is Route.STANDARD_RAG
    assert result.trace.clarification_required is False
    assert result.trace.normalized_context.document_id == "vnu_qd_3079_2010"
    assert standard.calls[0].document_ids == ("vnu_qd_3079_2010",)
    assert standard.calls[0].admission_year is None
    assert hierarchical.calls == []


def test_general_question_never_retrieves_or_cites() -> None:
    workflow, standard, hierarchical = _workflow((NO_CLARIFICATION, GENERAL))
    result = asyncio.run(
        workflow.answer("Thời tiết hôm nay thế nào?", QuestionContext(), request_id="req-2")
    )
    assert result.type == "GENERAL_ANSWER"
    assert "ngoài phạm vi hỗ trợ" in result.answer.lower()
    assert result.citations == ()
    assert standard.calls == hierarchical.calls == []


def test_grounded_clarification_stops_after_retrieval_before_answering() -> None:
    evidence = (
        EVIDENCE[0].model_copy(update={"text": "Synthetic rule: eligibility depends on cohort."}),
    )
    workflow, standard, hierarchical = _workflow(
        (
            '{"required":true,"missingSlots":["COHORT"],"question":"Bạn học khóa nào?"}',
            DIRECT,
            json.dumps(
                {
                    "required": True,
                    "missingSlots": ["COHORT"],
                    "question": "Bạn học khóa nào?",
                    "answerableConditionally": False,
                    "requirements": [
                        {
                            "slot": "COHORT",
                            "evidenceId": "E1",
                            "nodeId": "node-1",
                            "quote": "eligibility depends on cohort",
                            "reason": "The requested individual eligibility requires the cohort.",
                        }
                    ],
                }
            ),
        ),
        evidence,
        sources=FakeSources(evidence),
    )
    result = asyncio.run(
        workflow.answer(
            "Áp dụng thế nào?",
            QuestionContext(document_id="vnu_qd_3626_2022"),
            request_id="req-3",
        )
    )
    assert result.type == "CLARIFICATION"
    assert standard.calls and hierarchical.calls == []
    assert result.trace.route_decision.route is Route.HYBRID_RAG
    assert result.trace.missing_slots == (ContextSlot.COHORT,)
    assert "retrieval" in result.trace.stage_timings_ms
    assert "clarification_grounding" in result.trace.stage_timings_ms
    assert "generation" not in result.trace.stage_timings_ms


def test_clarification_trace_keeps_recognized_context_without_answering() -> None:
    evidence = (
        EVIDENCE[0].model_copy(update={"text": "Synthetic rule: eligibility depends on cohort."}),
    )
    workflow, standard, hierarchical = _workflow(
        (
            '{"required":true,"missingSlots":["COHORT"],'
            '"question":"Bạn thuộc khóa nào?",'
            '"normalizedContext":{"documentId":"vnu_qd_3626_2022"}}',
            DIRECT,
            json.dumps(
                {
                    "required": True,
                    "missingSlots": ["COHORT"],
                    "question": "Bạn thuộc khóa nào?",
                    "answerableConditionally": False,
                    "requirements": [
                        {
                            "slot": "COHORT",
                            "evidenceId": "E1",
                            "nodeId": "node-1",
                            "quote": "eligibility depends on cohort",
                            "reason": "The personal applicability request needs the cohort.",
                        }
                    ],
                }
            ),
        ),
        evidence,
        sources=FakeSources(evidence),
    )
    result = asyncio.run(
        workflow.answer("Quy chế 2022 áp dụng cho tôi?", QuestionContext(), request_id="req-3b")
    )
    assert result.type == "CLARIFICATION"
    assert result.trace.normalized_context.document_id == "vnu_qd_3626_2022"
    assert result.trace.missing_slots == (ContextSlot.COHORT,)
    assert len(standard.calls) == 1 and hierarchical.calls == []
    assert standard.calls[0].document_ids == ("vnu_qd_3626_2022",)
    assert "clarification_grounding" in result.trace.stage_timings_ms
    assert "generation" not in result.trace.stage_timings_ms


def test_recognized_clarification_context_reaches_route_trace() -> None:
    workflow, standard, _ = _workflow(
        (
            '{"required":false,"missingSlots":[],"question":null,'
            '"normalizedContext":{"program":"Chính quy"}}',
            DIRECT,
            DRAFT,
            SUPPORTED,
        )
    )
    result = asyncio.run(
        workflow.answer(
            "Điều kiện? Tôi học chương trình Chính quy.",
            QuestionContext(document_id="vnu_qd_3626_2022"),
            request_id="req-3c",
        )
    )
    assert result.type == "ANSWER"
    assert result.trace.normalized_context.program == "Chính quy"
    assert result.trace.route_decision is not None
    assert result.trace.route_decision.normalized_context.program == "Chính quy"
    assert len(standard.calls) == 1


def test_insufficient_evidence_does_not_fallback_to_general() -> None:
    workflow, standard, hierarchical = _workflow((NO_CLARIFICATION, HIERARCHICAL), ())
    result = asyncio.run(
        workflow.answer("So sánh quy định?", QuestionContext(), request_id="req-4")
    )
    assert result.type == "ABSTENTION"
    assert result.route is Route.HIERARCHICAL_RAG
    assert result.citations == ()
    assert len(hierarchical.calls) == 3
    assert len(standard.calls) == 3


def test_multi_document_scope_abstains_before_generation_when_coverage_is_missing() -> None:
    workflow, standard, hierarchical = _workflow((NO_CLARIFICATION, HIERARCHICAL))
    result = asyncio.run(
        workflow.answer(
            "Điểm nào được học cải thiện?", QuestionContext(), request_id="req-missing-doc"
        )
    )
    assert result.type == "ABSTENTION"
    assert result.route is Route.HIERARCHICAL_RAG
    assert result.citations == ()
    assert len(standard.calls) == 3
    assert len(hierarchical.calls) == 3


def test_explicit_document_does_not_use_evidence_from_other_regulation() -> None:
    workflow, standard, _ = _workflow((NO_CLARIFICATION, DIRECT))
    result = asyncio.run(
        workflow.answer("Điều kiện?", QuestionContext(document_id="doc-2014"), request_id="req-doc")
    )
    assert result.type == "ABSTENTION"
    assert len(standard.calls) == 1


def test_verifier_repairs_twice_with_same_evidence_then_abstains() -> None:
    workflow, standard, _ = _workflow(
        (
            NO_CLARIFICATION,
            DIRECT,
            DRAFT,
            UNSUPPORTED,
            DRAFT,
            UNSUPPORTED,
            DRAFT,
            UNSUPPORTED,
        )
    )
    result = asyncio.run(
        workflow.answer(
            "Điều kiện?",
            QuestionContext(document_id="vnu_qd_3626_2022"),
            request_id="req-5",
        )
    )
    assert result.type == "ABSTENTION"
    assert result.trace.repair_attempted is True
    assert result.trace.first_verification is VerificationStatus.FAIL
    assert result.trace.final_verification is VerificationStatus.FAIL
    assert len(standard.calls) == 1


def test_second_targeted_repair_can_succeed() -> None:
    workflow, _, _ = _workflow(
        (
            NO_CLARIFICATION,
            DIRECT,
            DRAFT,
            UNSUPPORTED,
            DRAFT,
            UNSUPPORTED,
            DRAFT,
            SUPPORTED,
        )
    )

    result = asyncio.run(
        workflow.answer(
            "Điều kiện?",
            QuestionContext(document_id="vnu_qd_3626_2022"),
            request_id="req-second-repair",
        )
    )

    assert result.type == "ANSWER"
    assert result.trace.repair_attempted is True
    assert result.trace.final_verification is VerificationStatus.PASS


def test_repair_feedback_explains_wrong_citation_and_calculation_syntax() -> None:
    feedback = AdaptiveWorkflow._repair_feedback(
        ("UNSUPPORTED_CLAIM_1", "GRANULARITY", "CALCULATION_INVALID_4")
    )
    assert "Nhận định 1" in feedback
    assert "citableSources" in feedback
    assert "hẹp nhất" in feedback
    assert "+ - * /" in feedback
    assert len(feedback) <= 500


def test_hierarchical_question_uses_hierarchical_retriever() -> None:
    workflow, standard, hierarchical = _workflow((NO_CLARIFICATION, HIERARCHICAL, DRAFT, SUPPORTED))
    result = asyncio.run(
        workflow.answer(
            "So sánh các điều kiện trong quy chế 2022?",
            QuestionContext(document_id="vnu_qd_3626_2022"),
            request_id="req-6",
        )
    )
    assert result.type == "ANSWER"
    assert result.route is Route.HIERARCHICAL_RAG
    assert standard.calls == []
    assert len(hierarchical.calls) == 1
    assert hierarchical.calls[0].document_ids == ("vnu_qd_3626_2022",)


def test_no_date_lookup_repairs_answer_until_all_three_documents_are_cited() -> None:
    incomplete_draft = (
        '{"sections":[{"questionId":"Q1","status":"ANSWERED","claims":['
        '{"text":"Quy định 2022.",'
        '"references":[{"evidenceId":"E3","nodeId":"node-1"}]}]}]}'
    )
    complete_draft = (
        '{"sections":[{"questionId":"Q1","status":"ANSWERED","claims":['
        '{"text":"Quy định 2010.","references":[{"evidenceId":"E1","nodeId":"node-2010"}]},'
        '{"text":"Quy định 2014.","references":[{"evidenceId":"E2","nodeId":"node-2014"}]},'
        '{"text":"Quy định 2022.","references":[{"evidenceId":"E3","nodeId":"node-1"}]}'
        "]}]}"
    )
    # Explicit insufficiency still reaches the verifier; typed coverage never
    # turns this incomplete first answer into a fabricated positive result.
    incomplete_draft = _with_document_coverage(
        incomplete_draft,
        {
            "vnu_qd_3079_2010": (),
            "vnu_qd_5115_2014": (),
            "vnu_qd_3626_2022": (0,),
        },
    )
    complete_draft = _with_document_coverage(
        complete_draft,
        {
            "vnu_qd_3079_2010": (0,),
            "vnu_qd_5115_2014": (1,),
            "vnu_qd_3626_2022": (2,),
        },
    )
    workflow, standard, hierarchical = _workflow(
        (incomplete_draft, complete_draft, SUPPORTED_THREE, HOLISTIC_PASS_THREE),
        EVIDENCE_ALL,
    )
    result = asyncio.run(
        workflow.answer("Điểm nào được học cải thiện?", QuestionContext(), request_id="req-all")
    )
    assert result.type == "ANSWER"
    assert result.trace.repair_attempted is True
    assert {citation.document_id for citation in result.citations} == {
        "vnu_qd_3079_2010",
        "vnu_qd_5115_2014",
        "vnu_qd_3626_2022",
    }
    assert len(hierarchical.calls) == 3
    assert len(standard.calls) == 3
    assert {call.document_ids for call in hierarchical.calls} == {
        ("vnu_qd_3079_2010",),
        ("vnu_qd_5115_2014",),
        ("vnu_qd_3626_2022",),
    }
    assert all(call.top_k == 100 for call in (*standard.calls, *hierarchical.calls))


def test_low_confidence_in_scope_uses_both_retrievers_then_one_generator() -> None:
    low_confidence = '{"route":"STANDARD_RAG","confidence":0.2,"reason":"DIRECT_PROVISION"}'
    workflow, standard, hierarchical = _workflow((low_confidence, DRAFT, SUPPORTED))
    result = asyncio.run(
        workflow.answer(
            "Em tuyển sinh năm 2022 thì điểm nào được học cải thiện?",
            QuestionContext(),
            request_id="req-both",
        )
    )
    assert result.type == "ANSWER"
    assert result.trace.route_decision is not None
    assert result.trace.route_decision.retrieval_strategy is RetrievalStrategy.BOTH
    assert len(standard.calls) == 1
    assert len(hierarchical.calls) == 1
    assert result.trace.evidence_count == 1


def test_repair_can_succeed_but_keeps_initial_verdict_in_audit() -> None:
    workflow, _, _ = _workflow((NO_CLARIFICATION, DIRECT, DRAFT, UNSUPPORTED, DRAFT, SUPPORTED))
    run = asyncio.run(
        workflow.run(
            "Điều kiện?",
            QuestionContext(document_id="vnu_qd_3626_2022"),
            request_id="req-7",
        )
    )
    assert run.response.type == "ANSWER"
    assert run.response.trace.repair_attempted is True
    assert run.audit is not None
    assert run.audit.first_result.status is VerificationStatus.FAIL
    assert run.audit.final_result is not None
    assert run.audit.final_result.status is VerificationStatus.PASS
    trace_payload = run.response.trace.model_dump(mode="json", by_alias=True)
    stage_timings = trace_payload.pop("stageTimingsMs")
    assert trace_payload.pop("providerCallCount") == 6
    assert trace_payload.pop("providerMaxPromptTokens") is None
    assert trace_payload.pop("providerMaxTotalTokens") is None
    call_usage = trace_payload.pop("providerCalls")
    assert len(call_usage) == 6
    assert all(call["promptTokens"] is None for call in call_usage)
    assert all(call["finishReason"] is None for call in call_usage)
    assert trace_payload.pop("failures") == []
    attempts = trace_payload.pop("outputAttempts")
    assert [item["stage"] for item in attempts] == [
        "generation", "verification", "repair_generation", "repair_verification",
    ]
    assert all(item["errorCode"] is None and item["fieldPaths"] == [] for item in attempts)
    assert all(len(item["schemaSha256"]) == len(item["inputSha256"]) == 64 for item in attempts)
    assert {
        "clarification",
        "routing",
        "retrieval",
        "evidence_selection",
        "generation",
        "verification",
        "repair_generation",
        "repair_verification",
        "total",
    }.issubset(stage_timings)
    assert trace_payload == {
        "initialRoute": "HYBRID_RAG",
        "retrievalEscalationReason": None,
        "clarificationRequired": False,
        "missingSlots": [],
        "normalizedContext": {
            "subject": None,
            "program": None,
            "documentId": "vnu_qd_3626_2022",
            "cohortCode": None,
            "admissionYear": None,
            "period": None,
        },
        "routeDecision": {
            "fallbackCause": None,
            "route": "HYBRID_RAG",
            "confidence": 0.9,
            "reason": "DIRECT_PROVISION",
            "retrievalStrategy": "HYBRID_ONLY",
            "normalizedContext": {
                "subject": None,
                "program": None,
                "documentId": "vnu_qd_3626_2022",
                "cohortCode": None,
                "admissionYear": None,
                "period": None,
            },
        },
        "evidenceCount": 1,
        "evidenceIds": ["node-1"],
        "candidateEvidenceCount": 1,
        "selectedEvidenceCount": 1,
        "citedEvidenceCount": 1,
        "reasoningMode": "FAST_TO_DEEP",
        "providerPromptTokens": None,
        "providerCompletionTokens": None,
        "providerReasoningTokens": None,
        "providerTotalTokens": None,
        "firstVerification": "FAIL",
        "firstIssues": ["UNSUPPORTED_CLAIM_1"],
        "repairEligible": True,
        "repairAttempted": True,
        "finalVerification": "PASS",
        "finalIssues": [],
    }


def test_provider_timeout_becomes_structured_error() -> None:
    provider = FakeJsonChatProvider(model="fake", responses=(ProviderTimeoutError("timed out"),))
    standard = FakeRetriever(EVIDENCE)
    workflow = AdaptiveWorkflow(
        provider=provider,
        standard_retriever=standard,
        hierarchical_retriever=FakeRetriever(EVIDENCE),
        sources=FakeSources(),
    )
    result = asyncio.run(workflow.answer("Điều kiện?", QuestionContext(), request_id="req-8"))
    assert result.type == "ERROR"
    assert result.code == "PROVIDER_TIMEOUT"


def test_generation_output_error_keeps_route_and_selected_evidence_trace() -> None:
    workflow, _, _ = _workflow((NO_CLARIFICATION, DIRECT, "bad-json", "still-bad"))

    result = asyncio.run(
        workflow.answer(
            "Điều kiện?",
            QuestionContext(document_id="vnu_qd_3626_2022"),
            request_id="req-output-error",
        )
    )

    assert result.type == "ERROR"
    assert result.code == "PROVIDER_OUTPUT_ERROR"
    assert result.trace.route_decision is not None
    assert result.trace.route_decision.route is Route.HYBRID_RAG
    assert result.trace.candidate_evidence_count == 1
    assert result.trace.selected_evidence_count == 1
    assert result.trace.evidence_ids == ("node-1",)
