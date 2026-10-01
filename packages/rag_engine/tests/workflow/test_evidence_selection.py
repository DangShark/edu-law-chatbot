from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod
from edu_law_rag.workflow.contracts import RouteReason
from edu_law_rag.workflow.evidence_selection import (
    ReasoningMode,
    select_answer_evidence,
)

DOCUMENTS = ("doc-2010", "doc-2014", "doc-2022")


def _evidence(document_id: str, index: int) -> Evidence:
    return Evidence(
        node_id=f"{document_id}-node-{index}",
        document_id=document_id,
        text=f"Quy định {index} của {document_id}.",
        hierarchy_path=(f"Điều {index}",),
        page_start=index,
        page_end=index,
        retrieval_methods=(RetrievalMethod.DENSE, RetrievalMethod.LEXICAL),
        score=1.0 / index,
    )


def _candidate_pool(per_document: int = 20) -> tuple[Evidence, ...]:
    return tuple(
        _evidence(document_id, index)
        for document_id in DOCUMENTS
        for index in range(1, per_document + 1)
    )


def test_direct_cross_document_lookup_keeps_wide_candidates_but_selects_bounded_context() -> None:
    candidates = _candidate_pool()

    selection = select_answer_evidence(
        "Điểm nào được học cải thiện?",
        candidates,
        required_document_ids=DOCUMENTS,
        facets=(),
        route_reason=RouteReason.MULTI_PROVISION,
    )

    assert selection.reasoning_mode is ReasoningMode.FAST
    assert selection.candidate_count == 60
    assert selection.selected_count == 12
    assert {
        document_id: sum(item.document_id == document_id for item in selection.evidence)
        for document_id in DOCUMENTS
    } == {document_id: 4 for document_id in DOCUMENTS}


def test_multi_part_or_calculation_question_uses_deep_budget_without_losing_documents() -> None:
    candidates = _candidate_pool()

    selection = select_answer_evidence(
        "Nếu đủ tín chỉ thì xếp hạng thế nào? Phép tính tỷ lệ học lại là bao nhiêu?",
        candidates,
        required_document_ids=DOCUMENTS,
        facets=("Điều kiện xếp hạng?", "Tính tỷ lệ học lại?"),
        route_reason=RouteReason.MULTI_PROVISION,
    )

    assert selection.reasoning_mode is ReasoningMode.DEEP
    assert selection.selected_count == 36
    assert set(item.document_id for item in selection.evidence) == set(DOCUMENTS)


def test_low_confidence_or_exception_route_uses_deep_mode() -> None:
    candidates = _candidate_pool(per_document=3)

    for reason in (RouteReason.LOW_CONFIDENCE_FALLBACK, RouteReason.AMENDMENT_OR_EXCEPTION):
        selection = select_answer_evidence(
            "Quy định áp dụng thế nào?",
            candidates,
            required_document_ids=DOCUMENTS,
            facets=(),
            route_reason=reason,
        )
        assert selection.reasoning_mode is ReasoningMode.DEEP
        assert selection.selected_count == 9


def test_selection_rejects_missing_required_document_instead_of_hiding_coverage_gap() -> None:
    candidates = tuple(
        item for item in _candidate_pool(per_document=2) if item.document_id != "doc-2014"
    )

    selection = select_answer_evidence(
        "Quy định áp dụng thế nào?",
        candidates,
        required_document_ids=DOCUMENTS,
        facets=(),
        route_reason=RouteReason.MULTI_PROVISION,
    )

    assert selection.missing_document_ids == ("doc-2014",)
    assert selection.evidence == ()
