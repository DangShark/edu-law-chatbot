"""Presentation changes must preserve arithmetic checks and input ownership."""

import pytest
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod
from edu_law_rag.workflow.arithmetic import calculation_issues
from edu_law_rag.workflow.grounded import ClaimReference, GroundedClaim


def check(text: str, *, question: str = "Chương trình 120 tín chỉ, học lại 7 tín chỉ.",
          source: str = "Ngưỡng học lại là 5%.", inline: bool = False) -> tuple[str, ...]:
    evidence = Evidence(
        node_id="rule", document_id="synthetic", text=source, hierarchy_path=("Điều 1",),
        page_start=1, page_end=1, score=1, retrieval_methods=(RetrievalMethod.LEXICAL,),
    )
    claim = GroundedClaim(
        text=text, references=(ClaimReference(evidence_id="E1", node_id="rule"),),
    )
    return calculation_issues(question, (evidence,), (claim,), allow_inline=inline)


@pytest.mark.parametrize("suffix", (
    ". Khối lượng vượt ngưỡng.", "; khối lượng vượt ngưỡng.",
    "\nKhối lượng vượt ngưỡng.", " [E1]", " [E1]. Khối lượng vượt ngưỡng.",
))
def test_exact_fraction_and_suffix_layouts(suffix: str) -> None:
    assert check("Phép tính: 7 / 120 * 100 = 35/6 %" + suffix) == ()


@pytest.mark.parametrize("total,done,remainder", ((128, 92, 36), (144, 106, 38), (72, 50, 22)))
@pytest.mark.parametrize("suffix", (". Bạn còn thiếu {remainder} tín chỉ.",
                                     "\nBạn còn thiếu {remainder} tín chỉ. [E1]"))
def test_credit_result_is_checked_independently_of_prose_layout(
    total: int, done: int, remainder: int, suffix: str,
) -> None:
    question = f"Chương trình {total} tín chỉ, đã học {done}; còn thiếu bao nhiêu?"
    assert check(f"Phép tính: {total} - {done} = {remainder} tín chỉ"
                 + suffix.format(remainder=remainder), question=question) == ()


def test_conflicting_conclusion_in_same_claim_is_not_hidden_by_equation() -> None:
    assert check("Phép tính: 128 - 92 = 36 tín chỉ. Bạn còn thiếu 35 tín chỉ.",
                 question="Chương trình 128 tín chỉ, đã học 92; còn thiếu bao nhiêu?") == (
        "CALCULATION_CONCLUSION_MISMATCH_1",
    )


@pytest.mark.parametrize("text,expected", (
    ("Phép tính: 7 / 120 * 100 = 6 %. Đủ ngưỡng.", "CALCULATION_MISMATCH_1"),
    ("Phép tính: 8 / 120 * 100 = 20/3 %. Đủ ngưỡng.", "CALCULATION_UNSOURCED_INPUT_1"),
    ("Phép tính: 7 / 120 * 100 ≈ 5,83 %. Đủ ngưỡng.", "CALCULATION_ROUNDING_UNSUPPORTED_1"),
    ("Phép tính: 7 / 0 = 0. Đủ ngưỡng.", "CALCULATION_INVALID_1"),
    ("Phép tính: __import__('os').system('echo x') = 0. Đủ ngưỡng.", "CALCULATION_INVALID_1"),
    ("Phép tính: 7 / 120 * 100 = 35/6 %. Phép tính: 7 + 120 = 0.", "CALCULATION_INVALID_1"),
    ("Phép tính: 7 / 120 * 100 = 35/6 %. 7 + 120 = 0.", "CALCULATION_INVALID_1"),
    ("Phép tính: 7 / 120 * 100 = 35/6 + 1 %. Đủ ngưỡng.", "CALCULATION_INVALID_1"),
    ("Phép tính: 7 / 120 * 100 = 35/6 % + 1. Đủ ngưỡng.", "CALCULATION_INVALID_1"),
))
def test_prose_cannot_mask_invalid_or_unsourced_equations(text: str, expected: str) -> None:
    assert check(text) == (expected,)


def test_inline_mode_accepts_same_exact_fraction_with_citation() -> None:
    assert check("Tỷ lệ được tính như sau. Phép tính: 7 / 120 * 100 = 35/6 % [E1].",
                 inline=True) == ()


def test_inline_prefix_cannot_hide_an_unchecked_equation() -> None:
    assert check("7 + 120 = 0. Phép tính: 7 / 120 * 100 = 35/6 %.", inline=True) == (
        "CALCULATION_INVALID_1",
    )


def test_decimal_fraction_and_rounding_checks_survive_layout_changes() -> None:
    assert check("Phép tính: 3 / 4 = 1.5/2. Kết quả chính xác.",
                 question="Tính 3 / 4.") == ()
    assert check("Phép tính: 7 / 120 * 100 ≈ 5,83 %. Đối chiếu ngưỡng.",
                 source="Tỷ lệ làm tròn đến hai chữ số thập phân.") == ()


def test_unknown_unit_is_not_consumed_as_unchecked_prose() -> None:
    assert check("Phép tính: 7 / 120 * 100 = 35/6 bananas. Đủ ngưỡng.") == (
        "CALCULATION_INVALID_1",
    )
