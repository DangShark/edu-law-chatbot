"""F66 (user 08/12/2026): the live console of the demo prints each processing step of a question
— and only prints; the answer is the same with the console on or off."""

from __future__ import annotations

import asyncio
import io
import json
import logging
from collections.abc import Iterator

import pytest
from edu_law_rag.providers.telemetry import (
    PROGRESS_LOGGER_NAME,
    ProviderCallMetric,
    capture_workflow_telemetry,
    measure_stage,
    provider_call_line,
    record_provider_call,
    vietnamese_number,
)
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod, RetrievalRequest
from edu_law_rag.retrieval.sources import CitationMetadata
from edu_law_rag.workflow import scope_guard
from edu_law_rag.workflow.answer_consistency import ConsistencySelector
from edu_law_rag.workflow.contracts import (
    QuestionContext,
    Route,
    RouteDecision,
    RouteReason,
    WorkflowTrace,
)
from edu_law_rag.workflow.engine import AdaptiveWorkflow
from edu_law_rag.workflow.evidence_selection import ReasoningMode
from edu_law_rag.workflow.grounded import GroundedAnswerProfile
from edu_law_rag.workflow.progress_log import (
    consistency_line,
    document_name,
    enable_console,
    evidence_label,
    outcome_line,
    question_line,
    route_line,
    verification_line,
)
from edu_law_rag.workflow.scope_guard import ScopeGuardProfile

DOC = "vnu_qd_3626_2022"
PACK = tuple(Evidence(node_id=f"n{i}", document_id=DOC, text=f"Quy định số {i}.",
                      hierarchy_path=("3626/QĐ-ĐHQGHN", "Chương II", f"Điều {i}", "Khoản 1"),
                      page_start=1, page_end=1, retrieval_methods=(RetrievalMethod.DENSE,),
                      score=1.0)
             for i in range(1, 11))
CLARIFICATION = '{"required":false,"missingSlots":[],"question":null}'
HYBRID = '{"route":"HYBRID_RAG","confidence":0.9,"reason":"DIRECT_PROVISION"}'
SUPPORTED = '{"claims":[{"supported":true}],"complete":true,"applicable":true,"granular":true}'


def draft_json(text: str) -> str:
    return json.dumps({"sections": [{"questionId": "Q1", "status": "ANSWERED", "claims": [
        {"text": text, "references": [{"evidenceId": "E1", "nodeId": "n1"}]}],
        "missingInformation": None}]}, ensure_ascii=False)


class Retriever:
    def __init__(self, pack: tuple[Evidence, ...] = PACK[:2]) -> None:
        self.pack = pack

    async def retrieve(self, request: RetrievalRequest) -> tuple[Evidence, ...]:
        return self.pack


class Sources:
    def resolve(self, node_id: str) -> CitationMetadata:
        return CitationMetadata(
            node_id=node_id, document_id=DOC, document_number="3626/2022",
            document_title="Quy chế", hierarchy_path=("Điều 1",), excerpt="Quy định số 1.",
            canonical_path="data/main_data/canonical/3626.pdf",
            canonical_page_start=1, canonical_page_end=1)


class _Lines(logging.Handler):
    def __init__(self) -> None:
        super().__init__()
        self.lines: list[str] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.lines.append(record.getMessage())


@pytest.fixture
def console() -> Iterator[list[str]]:
    logger = logging.getLogger(PROGRESS_LOGGER_NAME)
    handler, level = _Lines(), logger.level
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    yield handler.lines
    logger.removeHandler(handler)
    logger.setLevel(level)


def _hybrid_workflow(*drafts: str, consistency: bool = False) -> AdaptiveWorkflow:
    # The self-consistency orders need a pack longer than its kept head (answer_consistency.KEEP).
    retriever = Retriever(PACK if consistency else PACK[:2])
    responses = (CLARIFICATION, HYBRID, *drafts,
                 *(('{"choice":"A1"}',) if consistency else ()), SUPPORTED)
    provider = FakeJsonChatProvider(model="fake", responses=responses)
    return AdaptiveWorkflow(
        provider=provider, retriever=retriever, hybrid_retriever=retriever, sources=Sources(),
        answer_profile=GroundedAnswerProfile.COMPACT_V2,
        consistency_selector=ConsistencySelector(provider) if consistency else None,
        consistency_routes=(Route.HYBRID_RAG,) if consistency else (Route.HIERARCHICAL_RAG,))


def _answer(workflow: AdaptiveWorkflow, request_id: str = "abcdef123456") -> object:
    return asyncio.run(workflow.run(
        "Quy định là gì?", QuestionContext(document_id=DOC),
        request_id=request_id, reasoning_mode=ReasoningMode.DEEP)).response


def test_formatters_show_the_regulation_the_provision_and_vietnamese_numbers() -> None:
    assert document_name("vnu_qd_3079_2010") == "QC 3079/2010"
    assert document_name("other") == "other"
    assert evidence_label(PACK[0]) == "QC 3626/2022 Điều 1, Khoản 1"
    no_article = PACK[0].model_copy(update={"hierarchy_path": ("3626/QĐ-ĐHQGHN", "Phụ lục")})
    assert evidence_label(no_article) == "QC 3626/2022 Phụ lục"
    assert vietnamese_number(52340) == "52.340" and vietnamese_number(18.64, 1) == "18,6"
    assert question_line("  Hỏi\n  gì?  ") == "Nhận câu hỏi: «Hỏi gì?»"
    assert question_line("x" * 500).endswith("…»") and len(question_line("x" * 500)) < 200
    decision = RouteDecision(route=Route.HIERARCHICAL_RAG, confidence=0.86,
                             reason=RouteReason.DIRECT_PROVISION,
                             normalized_context=QuestionContext(admission_year=2021))
    line = route_line(decision)
    assert line.startswith("Định tuyến → HIERARCHICAL_RAG")
    assert "DIRECT_PROVISION" in line and "0,86" in line and "năm nhập học 2021" in line
    assert route_line(decision, forced=True).startswith("Nhánh cố định → HIERARCHICAL_RAG")
    issues = tuple(f"ISSUE_{i}" for i in range(6))
    assert consistency_line(1, 1, 6) == (
        "Self-consistency: gói 6 đoạn quá ngắn để đổi thứ tự đọc, viết 1 bản nháp")
    assert verification_line("FAIL", issues, attempt=2) == (
        "Sửa đáp án lần 2 → kiểm chứng: FAIL · vấn đề: ISSUE_0, ISSUE_1, ISSUE_2, ISSUE_3 (+2)")


def test_a_model_call_prints_its_step_model_tokens_and_time_under_the_request_tag(
    console: list[str],
) -> None:
    with capture_workflow_telemetry(label="req1"), measure_stage("generation"):
        record_provider_call(model="qwen3-5-4b", elapsed_ms=18640, total_tokens=8214)
    assert console == ["[req1]   LLM #1 · sinh đáp án · qwen3-5-4b · 8.214 token · 18,6 s"]
    unknown = ProviderCallMetric(stage=None, model="m", elapsed_ms=1000)
    assert provider_call_line(3, unknown) == "  LLM #3 · không rõ bước · m · ? token · 1,0 s"


def test_the_served_workflow_prints_every_step_and_answers_the_same(console: list[str]) -> None:
    logger = logging.getLogger(PROGRESS_LOGGER_NAME)
    logger.setLevel(logging.WARNING)
    silent = _answer(_hybrid_workflow(draft_json("Bản duy nhất.")))
    assert console == []
    logger.setLevel(logging.INFO)
    shown = _answer(_hybrid_workflow(draft_json("Bản duy nhất.")))

    assert shown.answer == silent.answer  # type: ignore[attr-defined]
    assert all(line.startswith("[abcdef12] ") for line in console)
    lines = [line.removeprefix("[abcdef12] ") for line in console]
    assert lines[0] == "Nhận câu hỏi: «Quy định là gì?»"
    assert any(line.startswith("Định tuyến → HYBRID_RAG · lý do DIRECT_PROVISION")
               for line in lines)
    retrieval = next(i for i, line in enumerate(lines) if line.startswith("Truy xuất HYBRID_RAG"))
    assert "QC 3626/2022: 2 ứng viên → 2 đoạn gửi LLM" in lines[retrieval]
    assert lines[retrieval + 1] == (
        "  Căn cứ: QC 3626/2022 Điều 1, Khoản 1; QC 3626/2022 Điều 2, Khoản 1")
    # clarification, routing, one draft, one semantic check
    assert sum(line.startswith("  LLM #") for line in lines) == 4
    assert "Kiểm chứng: PASS" in lines
    assert lines[-1].startswith("Xong: ANSWER · HYBRID_RAG · 1 trích dẫn · 4 lượt LLM · ? token · ")


def test_self_consistency_prints_how_many_drafts_were_written(console: list[str]) -> None:
    _answer(_hybrid_workflow(draft_json("Một."), draft_json("Hai."), draft_json("Ba."),
                             consistency=True))
    assert any(line.endswith("Self-consistency: 3 bản nháp, 3 bản đạt kiểm tra nguồn")
               for line in console)


def test_a_refusal_before_routing_prints_its_reason(
    console: list[str], monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(scope_guard, "vietnam_year", lambda: 2026)
    workflow = AdaptiveWorkflow(
        provider=FakeJsonChatProvider(model="fake", responses=()), retriever=Retriever(),
        hybrid_retriever=Retriever(), sources=Sources(), scope_guard=ScopeGuardProfile.CORPUS_V2)
    response = asyncio.run(workflow.answer("Tôi nhập học năm 2029 thì học cải thiện thế nào?",
                                           QuestionContext(), request_id="f66"))
    assert response.type == "GENERAL_ANSWER"
    assert any("Từ chối trước định tuyến: FUTURE_ADMISSION" in line for line in console)
    assert console[-1].startswith(
        "[f66] Xong: GENERAL_ANSWER · ngoài phạm vi ba quy chế · 0 lượt LLM")


def test_the_outcome_line_of_an_error_names_its_code() -> None:
    from edu_law_rag.workflow.contracts import ErrorResponse

    error = ErrorResponse(request_id="r", code="PROVIDER_TIMEOUT", message="x",
                          trace=WorkflowTrace(stage_timings_ms={"total": 2500.0},
                                              provider_call_count=2))
    assert outcome_line(error) == "Xong: ERROR · PROVIDER_TIMEOUT · 2 lượt LLM · ? token · 2,5 s"


def test_enable_console_prints_with_the_time_once_per_process() -> None:
    logger = logging.getLogger(PROGRESS_LOGGER_NAME)
    level, propagate = logger.level, logger.propagate
    stream = io.StringIO()
    handler = enable_console(stream)
    try:
        assert enable_console() is handler
        with capture_workflow_telemetry(label="t"):
            logger.info("[t] dòng thử")
        assert stream.getvalue().rstrip().endswith(" [t] dòng thử")
        assert stream.getvalue()[2] == ":"  # HH:MM:SS
    finally:
        logger.removeHandler(handler)
        logger.setLevel(level)
        logger.propagate = propagate


def test_a_stream_that_cannot_encode_vietnamese_gets_question_marks_not_an_error() -> None:
    """A cp1252 pipe (stderr redirected on Windows) failed every Vietnamese line."""
    logger = logging.getLogger(PROGRESS_LOGGER_NAME)
    level, propagate = logger.level, logger.propagate
    raw = io.BytesIO()
    stream = io.TextIOWrapper(raw, encoding="cp1252")
    handler = enable_console(stream)
    try:
        logger.info("Định tuyến → HYBRID_RAG")
        stream.flush()
        assert raw.getvalue().decode("cp1252").rstrip().endswith("?nh tuy?n ? HYBRID_RAG")
    finally:
        logger.removeHandler(handler)
        logger.setLevel(level)
        logger.propagate = propagate
