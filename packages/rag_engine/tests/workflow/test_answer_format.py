from edu_law_eval.legacy_workflow.engine import AdaptiveWorkflow
from edu_law_rag.workflow.answer_format import render_grounded_answer
from edu_law_rag.workflow.contracts import Citation, Route, WorkflowTrace
from edu_law_rag.workflow.grounded import ClaimReference, GroundedClaim, GroundedDraft


def _citation(evidence_id: str, document_id: str, document_number: str) -> Citation:
    return Citation(
        evidence_id=evidence_id,
        node_id=f"node-{evidence_id}",
        document_id=document_id,
        document_number=document_number,
        hierarchy_path=("Điều 21", "Khoản 5"),
        canonical_page=12,
    )


def _claim(text: str, evidence_id: str) -> GroundedClaim:
    return GroundedClaim(
        text=text,
        references=(ClaimReference(evidence_id=evidence_id, node_id=f"node-{evidence_id}"),),
    )


def test_single_document_answer_has_stable_conclusion_and_inline_citations() -> None:
    claims = (
        _claim("Được học cải thiện khi đạt D hoặc D+.", "E1"),
        _claim("Điểm học phần cũ được thay bằng điểm mới nếu đăng ký được chấp nhận.", "E1"),
    )

    answer = render_grounded_answer(claims, (_citation("E1", "doc-2022", "3626/2022"),))

    assert answer == (
        "Được học cải thiện khi đạt D hoặc D+. [E1]\n\n"
        "Điểm học phần cũ được thay bằng điểm mới nếu đăng ký được chấp nhận. [E1]"
    )
    assert "Tính toán" not in answer
    assert "Không phát sinh phép tính" not in answer


def test_multi_document_answer_labels_source_without_claiming_personal_applicability() -> None:
    claims = (
        _claim("Năm 2010 cho phép từ D trở lên.", "E1"),
        _claim("Năm 2014 chỉ nêu D và D+.", "E2"),
        _claim("Năm 2022 chỉ nêu D và D+.", "E3"),
    )
    citations = (
        _citation("E1", "doc-2010", "3079/2010"),
        _citation("E2", "doc-2014", "5115/2014"),
        _citation("E3", "doc-2022", "3626/2022"),
    )

    answer = render_grounded_answer(claims, citations)

    assert answer == (
        "Năm 2010 cho phép từ D trở lên. [E1]\n\n"
        "Năm 2014 chỉ nêu D và D+. [E2]\n\n"
        "Năm 2022 chỉ nêu D và D+. [E3]"
    )
    assert "Văn bản áp dụng" not in answer


def test_arithmetic_step_only_appears_when_claim_contains_explicit_calculation() -> None:
    claims = (
        _claim("Bạn còn thiếu 36 tín chỉ theo dữ liệu đã cho.", "E1"),
        _claim("Phép tính: 128 - 92 = 36 tín chỉ.", "E1"),
    )

    answer = render_grounded_answer(claims, (_citation("E1", "doc-2022", "3626/2022"),))

    assert answer == (
        "Bạn còn thiếu 36 tín chỉ theo dữ liệu đã cho. [E1]\n\n"
        "Phép tính: 128 - 92 = 36 tín chỉ. [E1]"
    )


def test_public_grounded_answer_uses_verified_claim_renderer_without_api_shape_change() -> None:
    claim = _claim("Được học cải thiện khi đạt D hoặc D+.", "E1")
    citation = _citation("E1", "doc-2022", "3626/2022")
    draft = GroundedDraft(answer=claim.text, claims=(claim,), citations=(citation,))

    response = AdaptiveWorkflow._answer_response(
        "request-1", Route.STANDARD_RAG, draft, WorkflowTrace()
    )

    assert response.type == "ANSWER"
    assert response.answer == "Được học cải thiện khi đạt D hoặc D+. [E1]"
    assert response.citations == (citation,)


def test_distinct_nodes_with_same_evidence_label_keep_both_readable_sources() -> None:
    first = _citation("E1", "doc-2022", "3626/2022").model_copy(
        update={"hierarchy_path": ("3626/2022", "Quy chế", "Chương III", "Điều 21", "Khoản 5")}
    )
    second = first.model_copy(
        update={"node_id": "other-node", "hierarchy_path": ("Điều 21", "Khoản 6", "Điểm a")}
    )
    claim = GroundedClaim(
        text="Kết luận tổng hợp từ hai khoản.",
        references=tuple(
            ClaimReference(evidence_id=item.evidence_id, node_id=item.node_id)
            for item in (first, second)
        ),
    )
    answer = render_grounded_answer((claim,), (first, second))
    assert answer == "Kết luận tổng hợp từ hai khoản. [E1]"


def test_renderer_preserves_calculation_between_its_premise_and_conclusion() -> None:
    claims = (
        _claim("Số tín chỉ còn thiếu được tính từ tổng và đã tích lũy.", "E1"),
        _claim("Phép tính: 128 - 92 = 36 tín chỉ.", "E1"),
        _claim("Còn thiếu 36 tín chỉ; chưa suy ra đã đủ các điều kiện khác.", "E1"),
    )
    answer = render_grounded_answer(claims, (_citation("E1", "doc", "3626/2022"),))
    positions = [answer.index(claim.text) for claim in claims]
    assert positions == sorted(positions)


def test_locked_document_mention_is_completed_with_its_year() -> None:
    citation = _citation("E1", "vnu_qd_3079_2010", "3079/QĐ-ĐHQGHN")
    answer = render_grounded_answer(
        (_claim("Theo Quy chế 3079/QĐ-ĐHQGHN, sinh viên được học cải thiện.", "E1"),),
        (citation,),
    )
    assert answer == (
        "Theo Quy chế 3079/QĐ-ĐHQGHN (2010), sinh viên được học cải thiện. [E1]"
    )


def test_existing_document_year_is_not_duplicated() -> None:
    citation = _citation("E1", "vnu_qd_3626_2022", "3626/QĐ-ĐHQGHN")
    answer = render_grounded_answer(
        (_claim("Theo Quy chế 3626/QĐ-ĐHQGHN (2022), áp dụng điều kiện X.", "E1"),),
        (citation,),
    )
    assert answer.count("(2022)") == 1
