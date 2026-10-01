import asyncio
import json
from pathlib import Path

import pytest
from edu_law_rag.providers.chat import ProviderResponseCode, ProviderResponseError
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.workflow.clarification import ClarificationAgent
from edu_law_rag.workflow.contracts import ContextSlot, QuestionContext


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


def test_clarification_rejects_missing_slot_already_supplied() -> None:
    provider = FakeJsonChatProvider(
        model="fake",
        responses=(
            '{"required":true,"missingSlots":["COHORT"],"question":"Bạn nhập học khóa nào?"}',
        ),
    )
    with pytest.raises(ProviderResponseError) as raised:
        asyncio.run(
            ClarificationAgent(provider).evaluate(
                "Quy định áp dụng cho tôi?", QuestionContext(cohort_code="QH2022")
            )
        )
    assert raised.value.code is ProviderResponseCode.INVALID_JSON


def test_clarification_development_cases_stop_before_legal_answer() -> None:
    root = Path(__file__).resolve().parents[4]
    rows = [
        json.loads(line)
        for line in (root / "data/benchmarks/development-v1.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
    ]
    questions = {
        row["caseId"]: row["question"]
        for row in rows
        if row["caseId"] in {"dev-017", "dev-018"}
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
    # The old development label expected a cohort question. The revised product
    # policy answers this rule lookup across all three regulations instead.
    assert first.required is False
    assert first.missing_slots == ()
    assert second.required is False
    assert second.missing_slots == ()
    assert first.question is None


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


def test_clarification_rejects_claiming_a_slot_is_both_known_and_missing() -> None:
    provider = FakeJsonChatProvider(
        model="fake",
        responses=(
            '{"required":true,"missingSlots":["COHORT"],'
            '"question":"Bạn thuộc khóa nào?",'
            '"normalizedContext":{"cohortCode":"QH2022"}}',
        ),
    )
    with pytest.raises(ProviderResponseError) as raised:
        asyncio.run(ClarificationAgent(provider).evaluate("Áp dụng cho tôi?", QuestionContext()))
    assert raised.value.code is ProviderResponseCode.INVALID_JSON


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
