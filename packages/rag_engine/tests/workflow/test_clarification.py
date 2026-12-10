import asyncio
import json
from pathlib import Path

import pytest
from edu_law_rag.providers.chat import ProviderResponseCode, ProviderResponseError
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.workflow.clarification import ClarificationAgent
from edu_law_rag.workflow.contracts import ContextSlot, QuestionContext


@pytest.mark.parametrize(
    "question",
    [
        "Quy định khối lượng chương trình đào tạo kỹ sư khác nhau giữa 2014 và 2022 thế nào?",
        "Khi nào sinh viên chương trình thứ hai được xét tốt nghiệp theo các quy chế?",
        "Theo quy chế, rút một môn ở tuần thứ 5 thì học phí và kết quả xử lý thế nào?",
        "Riêng điều kiện năm học để chuyển cơ sở, sinh viên năm thứ nhất có đủ không?",
        "Chỉ xét điều kiện GPA và đầu vào của chương trình thứ hai, GPA 2,40 đạt không?",
    ],
)
def test_rule_or_limited_condition_lookup_does_not_require_full_personal_file(question):
    provider = FakeJsonChatProvider(model="fake", responses=())
    decision = asyncio.run(ClarificationAgent(provider).evaluate(question, QuestionContext()))
    assert not decision.required
    assert provider.calls == ()


@pytest.mark.parametrize(
    "question",
    [
        "Em đang học chương trình thứ hai, em đã đủ điều kiện tốt nghiệp chưa?",
        "Tôi có thể chuyển ngành không?",
        "Quy chế 2022 có áp dụng cho tôi không?",
    ],
)
def test_personal_eligibility_keeps_clarification_when_essential_context_missing(question):
    provider = FakeJsonChatProvider(
        model="fake",
        responses=(
            '{"required":true,"missingSlots":["PROGRAM"],"question":"Bạn học chương trình nào?"}',
        ),
    )
    decision = asyncio.run(ClarificationAgent(provider).evaluate(question, QuestionContext()))
    assert decision.required


@pytest.mark.parametrize(
    "question",
    [
        "Điểm B+ tương ứng với điểm số bao nhiêu?",
        "Điểm chữ D+ quy đổi sang thang điểm 4 thế nào?",
        "Thang điểm chữ của quy chế là gì?",
    ],
)
def test_grade_rule_lookup_does_not_require_a_regulation_choice_or_llm(question):
    provider = FakeJsonChatProvider(model="fake", responses=())
    decision = asyncio.run(ClarificationAgent(provider).evaluate(question, QuestionContext()))
    assert decision.required is False
    assert decision.normalized_context.document_id is None
    assert provider.calls == ()


def test_clarification_does_not_ask_year_by_default() -> None:
    provider = FakeJsonChatProvider(
        model="fake",
        responses=('{"required":false,"missingSlots":[],"question":null}',),
    )
    decision = asyncio.run(
        ClarificationAgent(provider).evaluate(
            "Điều kiện đăng ký học cải thiện là gì?", QuestionContext()
        )
    )
    assert decision.required is False
    assert decision.missing_slots == ()


def test_clarification_can_ask_non_temporal_slot_without_answer() -> None:
    provider = FakeJsonChatProvider(
        model="fake",
        responses=(
            '{"required":true,"missingSlots":["PROGRAM"],'
            '"question":"Bạn đang học chương trình nào?"}',
        ),
    )
    decision = asyncio.run(
        ClarificationAgent(provider).evaluate("Tôi có thể chuyển ngành không?", QuestionContext())
    )
    assert decision.required is True
    assert decision.missing_slots == (ContextSlot.PROGRAM,)
    assert decision.question == "Bạn đang học chương trình nào?"


def test_clarification_can_ask_admission_year_for_temporal_applicability() -> None:
    provider = FakeJsonChatProvider(
        model="fake",
        responses=(
            '{"required":true,"missingSlots":["ADMISSION_YEAR"],'
            '"question":"Bạn tuyển sinh năm nào?"}',
        ),
    )
    decision = asyncio.run(
        ClarificationAgent(provider).evaluate(
            "Quy chế 2022 có áp dụng cho tôi không?", QuestionContext()
        )
    )
    assert decision.required is True
    assert decision.missing_slots == (ContextSlot.ADMISSION_YEAR,)
    assert decision.question == "Bạn tuyển sinh năm nào?"


def test_clarification_drops_a_missing_slot_already_supplied() -> None:
    """F70 (user 10/12): the supplied slot is not asked again; before, the request failed."""
    provider = FakeJsonChatProvider(
        model="fake",
        responses=(
            '{"required":true,"missingSlots":["COHORT"],"question":"Bạn nhập học khóa nào?"}',
        ),
    )
    decision = asyncio.run(
        ClarificationAgent(provider).evaluate(
            "Quy định áp dụng cho tôi?", QuestionContext(cohort_code="QH2022")
        )
    )
    assert decision.required is False
    assert decision.missing_slots == ()
    assert decision.question is None
    assert decision.normalized_context.cohort_code == "QH2022"


def test_personal_development_questions_allow_pending_context_analysis() -> None:
    root = Path(__file__).resolve().parents[4]
    rows = [
        json.loads(line)
        for line in (root / "data/benchmarks/development-v1.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
    ]
    questions = {
        row["caseId"]: row["question"] for row in rows if row["caseId"] in {"dev-017", "dev-018"}
    }
    assert len(questions) == 2
    provider = FakeJsonChatProvider(
        model="fake",
        responses=(
            '{"required":true,"missingSlots":["COHORT"],"question":"Bạn thuộc khóa nào?"}',
            '{"required":true,"missingSlots":["PERIOD"],"question":"Bạn hỏi kỳ nào?"}',
        ),
    )
    agent = ClarificationAgent(provider)
    first = asyncio.run(agent.evaluate(questions["dev-017"], QuestionContext()))
    second = asyncio.run(agent.evaluate(questions["dev-018"], QuestionContext()))
    # These ask about the speaker, not the rule alone. Pending is still a
    # proposal: the workflow retrieves before confirming it against evidence.
    assert first.required is True
    assert first.missing_slots == (ContextSlot.COHORT,)
    assert second.required is True
    assert second.missing_slots == (ContextSlot.PERIOD,)
    assert len(provider.calls) == 2


def test_clarification_preserves_explicit_and_recognized_slot_values() -> None:
    provider = FakeJsonChatProvider(
        model="fake",
        responses=(
            '{"required":true,"missingSlots":["COHORT"],'
            '"question":"Bạn thuộc khóa nào?",'
            '"normalizedContext":{"documentId":"vnu_qd_3626_2022",'
            '"program":"Khác"}}',
        ),
    )
    decision = asyncio.run(
        ClarificationAgent(provider).evaluate(
            "Theo quy chế 2022, chương trình chính quy áp dụng cho tôi?",
            QuestionContext(program="Chính quy"),
        )
    )
    assert decision.normalized_context.document_id == "vnu_qd_3626_2022"
    assert decision.normalized_context.program == "Chính quy"
    assert decision.normalized_context.cohort_code is None


def test_clarification_drops_a_slot_claimed_both_known_and_missing() -> None:
    """F70 (user 10/12): the contradicting slot is dropped instead of failing the request; the
    model's own cohort still cannot narrow the scope (it stays unknown)."""
    provider = FakeJsonChatProvider(
        model="fake",
        responses=(
            '{"required":true,"missingSlots":["COHORT"],'
            '"question":"Bạn thuộc khóa nào?",'
            '"normalizedContext":{"cohortCode":"QH2022"}}',
        ),
    )
    decision = asyncio.run(
        ClarificationAgent(provider).evaluate("Áp dụng cho tôi?", QuestionContext())
    )
    assert decision.required is False
    assert decision.missing_slots == ()
    assert decision.normalized_context.cohort_code is None


def test_clarification_accepts_null_optional_context_from_live_provider() -> None:
    provider = FakeJsonChatProvider(
        model="fake",
        responses=(
            '{"required":false,"missingSlots":[],"question":null,"normalizedContext":null}',
        ),
    )
    decision = asyncio.run(ClarificationAgent(provider).evaluate("Điều kiện?", QuestionContext()))
    assert decision.required is False
    assert decision.normalized_context == QuestionContext()


def test_2011_regulatory_lookup_ignores_provider_request_for_school_program() -> None:
    provider = FakeJsonChatProvider(
        model="fake",
        responses=(
            '{"required":true,"missingSlots":["PROGRAM"],'
            '"question":"Bạn vui lòng cho biết chương trình đào tạo và quy định của trường?"}',
        ),
    )
    decision = asyncio.run(
        ClarificationAgent(provider).evaluate(
            "tôi học năm 2011 thì điểm nào được học cải thiện?", QuestionContext()
        )
    )
    assert decision.required is False
    assert decision.normalized_context.document_id == "vnu_qd_3079_2010"
    assert decision.normalized_context.admission_year is None


def test_undated_regulatory_lookup_does_not_ask_for_cohort() -> None:
    provider = FakeJsonChatProvider(
        model="fake",
        responses=('{"required":true,"missingSlots":["COHORT"],"question":"Khóa nào?"}',),
    )
    decision = asyncio.run(
        ClarificationAgent(provider).evaluate("Điểm nào được học cải thiện?", QuestionContext())
    )
    assert decision.required is False


def test_clear_regulatory_lookup_does_not_wait_for_provider() -> None:
    provider = FakeJsonChatProvider(model="fake", responses=())

    decision = asyncio.run(
        ClarificationAgent(provider).evaluate("Điểm nào được học cải thiện?", QuestionContext())
    )

    assert decision.required is False
    assert decision.normalized_context == QuestionContext()
    assert provider.calls == ()


@pytest.mark.parametrize(
    "question",
    [
        "Em có GPA 1,72; em có bị cảnh báo học vụ không?",
        "GPA của tôi là 1,91. Tôi có phải buộc thôi học không?",
        "Sinh viên B đang học năm hai, B có đủ điều kiện chuyển ngành không?",
        "SV C có GPA 2,61. C đã đủ điều kiện tốt nghiệp chưa?",
        "Sinh viên này có được đăng ký học không?",
        "Tôi có được" + chr(10) + "đăng ký học không?",
        "Em đang học năm hai. " + "Thông tin về kỳ học. " * 15
        + "Em có bị cảnh báo học vụ không?",
    ],
)
def test_personal_outcome_is_analyzed_instead_of_topic_shortcut(question):
    provider = FakeJsonChatProvider(
        model="fake",
        responses=(
            '{"required":true,"missingSlots":["PROGRAM"],'
            '"question":"Bạn học chương trình nào?"}',
        ),
    )
    decision = asyncio.run(ClarificationAgent(provider).evaluate(question, QuestionContext()))
    assert decision.required
    assert decision.missing_slots == (ContextSlot.PROGRAM,)
    assert len(provider.calls) == 1


@pytest.mark.parametrize("cohort", [None, "QH2022"])
def test_personal_analysis_does_not_drop_explicit_multi_regulation_scope(cohort):
    from edu_law_rag.workflow.question_scope import DOCUMENTS

    provider = FakeJsonChatProvider(
        model="fake",
        responses=('{"required":false,"missingSlots":[],"question":null}',),
    )
    decision = asyncio.run(
        ClarificationAgent(provider).evaluate(
            "Em có bị cảnh báo học vụ không? Đối chiếu quy chế 2010, 2014 và 2022.",
            QuestionContext(cohort_code=cohort),
        )
    )
    assert not decision.required
    assert len(provider.calls) == 1
    data = json.loads(provider.calls[0][-1].content)
    assert data["documentScope"] == list(DOCUMENTS)
    assert data["personalEligibility"] is True
    assert decision.normalized_context.cohort_code == cohort


def test_personal_hint_does_not_force_a_clarification_decision():
    provider = FakeJsonChatProvider(
        model="fake",
        responses=('{"required":false,"missingSlots":[],"question":null}',),
    )
    context = QuestionContext(program="Synthetic program", cohort_code="QH2022")
    decision = asyncio.run(
        ClarificationAgent(provider).evaluate(
            "Em có được đăng ký học không? Chỉ xét riêng điều kiện năm học.", context
        )
    )
    assert not decision.required
    assert decision.normalized_context.program == context.program
    assert len(provider.calls) == 1


@pytest.mark.parametrize("attribute", ["subject", "program", "period"])
@pytest.mark.parametrize(
    ("value", "question"),
    [
        ("Invented value", "Điều kiện?"),
        ("   ", "Điều kiện?"),
        ("chương", "Điều kiện cho chươngtrình?"),
    ],
)
def test_unstated_model_context_is_not_promoted_to_user_fact(attribute, value, question):
    provider = FakeJsonChatProvider(
        model="fake",
        responses=(json.dumps({
            "required": False, "missingSlots": [], "question": None,
            "normalizedContext": {attribute: value},
        }),),
    )
    if not value.strip():
        with pytest.raises(ProviderResponseError) as raised:
            asyncio.run(ClarificationAgent(provider).evaluate(question, QuestionContext()))
        assert raised.value.code is ProviderResponseCode.INVALID_JSON
    else:
        decision = asyncio.run(ClarificationAgent(provider).evaluate(question, QuestionContext()))
        assert getattr(decision.normalized_context, attribute) is None


@pytest.mark.parametrize("attribute", ["subject", "program", "period"])
def test_explicit_model_context_is_preserved_after_literal_normalization(attribute):
    import unicodedata

    value = "Chương trình thử nghiệm"
    provider = FakeJsonChatProvider(
        model="fake",
        responses=(json.dumps({
            "required": False, "missingSlots": [], "question": None,
            "normalizedContext": {attribute: value},
        }),),
    )
    question = unicodedata.normalize("NFD", "Điều kiện? CHƯƠNG   TRÌNH THỬ NGHIỆM.")
    decision = asyncio.run(ClarificationAgent(provider).evaluate(question, QuestionContext()))
    assert getattr(decision.normalized_context, attribute) == value
