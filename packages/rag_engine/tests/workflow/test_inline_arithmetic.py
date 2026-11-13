"""Inline presentation must not weaken the exact, bounded arithmetic checks."""

import pytest
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod
from edu_law_rag.workflow.arithmetic import calculation_issues
from edu_law_rag.workflow.grounded import ClaimReference, GroundedClaim


def claim(text):
    return GroundedClaim(text=text, references=(ClaimReference(evidence_id="E1", node_id="rule"),))


def sources():
    return (
        Evidence(
            node_id="rule",
            document_id="synthetic",
            text="The applicable threshold is 5%.",
            hierarchy_path=("Article 1",),
            page_start=1,
            page_end=1,
            retrieval_methods=(RetrievalMethod.LEXICAL,),
            score=1,
        ),
    )


@pytest.mark.parametrize(
    "numerator,total,result", [(9, 180, "5,00"), (4, 160, "2.50"), (3, 75, "4")]
)
@pytest.mark.parametrize(
    "presentation",
    [
        "Reasons. Phép tính: {numerator} / {total} * 100 = {result}%. No threshold violation.",
        "Reasons. Phép tính: {numerator} / {total} * 100 = {result} %. No threshold violation.",
        "Phép tính: {numerator} / {total} * 100 = {result} %. Additional conclusion follows.",
    ],
)
def test_inline_equation_is_checked_without_requiring_a_separate_claim(
    numerator,
    total,
    result,
    presentation,
):
    question = (
        f"The student repeated {numerator} credits in a {total}-credit program. Which rule applies?"
    )
    text = presentation.format(numerator=numerator, total=total, result=result)
    assert calculation_issues(question, sources(), (claim(text),), allow_inline=True) == ()


@pytest.mark.parametrize(
    "text,error",
    [
        ("Reasons. Phép tính: 9 / 180 * 100 = 6%. Conclusion.", "CALCULATION_MISMATCH_1"),
        (
            "Reasons. Phép tính: 10 / 180 * 100 = 50/9 %. Conclusion.",
            "CALCULATION_UNSOURCED_INPUT_1",
        ),
        ("Reasons. Phép tính: round(9 / 180 * 100) = 5%. Conclusion.", "CALCULATION_INVALID_1"),
        ("Reasons. Phép tính: 9 / 0 = 0. Conclusion.", "CALCULATION_INVALID_1"),
        ("Reasons. Phép tính: 9 / 180 * 100 = . Conclusion.", "CALCULATION_INVALID_1"),
        # T164-R: a chain is checked step by step, so the wrong last step is a mismatch.
        ("Reasons. Phép tính: 9 / 180 * 100 = 5 = 6. Conclusion.", "CALCULATION_MISMATCH_1"),
        ("Reasons. Phép tính: 9 / 180 * 100 = 5 + 1 %. Conclusion.", "CALCULATION_INVALID_1"),
        ("Reasons. Phép tính: 9 / 180 ** 100 = 0 %. Conclusion.", "CALCULATION_INVALID_1"),
    ],
)
def test_inline_presentation_cannot_hide_invalid_arithmetic(text, error):
    assert calculation_issues(
        "The program has 180 credits and 9 repeated credits.",
        sources(),
        (claim(text),),
        allow_inline=True,
    ) == (error,)


def test_default_still_rejects_inline_equation_without_new_opt_in():
    text = "Reasons. Phép tính: 9 / 180 * 100 = 5 %. Conclusion."
    assert calculation_issues(
        "The program has 180 credits and 9 repeated credits.",
        sources(),
        (claim(text),),
    ) == ("CALCULATION_INVALID_1",)


def test_inline_mode_does_not_accept_a_missing_explicit_calculation():
    assert calculation_issues(
        "Tính tỷ lệ 9 tín chỉ trong 180 tín chỉ.",
        sources(),
        (claim("Tỷ lệ là 5%."),),
        allow_inline=True,
    ) == ("CALCULATION_MISSING",)


def test_second_label_does_not_hide_an_invalid_equation_after_a_valid_one():
    text = "Phép tính: 9 / 180 * 100 = 5 %. Phép tính: 9 + 180 = 200."
    result = calculation_issues(
        "The program has 180 credits and 9 repeated credits.",
        sources(),
        (claim(text),),
        allow_inline=True,
    )
    assert result
    assert any(
        issue.startswith(("CALCULATION_MISMATCH", "CALCULATION_INVALID")) for issue in result
    )
