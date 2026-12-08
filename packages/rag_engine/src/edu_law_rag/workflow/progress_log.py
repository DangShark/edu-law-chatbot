"""F66 (user 08/12/2026): the lines of the demo's live console.

The served API prints, while a question is answered, what the workflow does: the question, the
branch the router chose and why, the provisions retrieved, each model call, the verification and
the outcome. These are pure formatters of data the workflow already holds; they never change an
answer and never print a prompt, an evidence text or a draft. The model-call line lives in
``providers.telemetry``, which sees each call. Nothing is printed unless ``enable_console`` (or
another logging configuration) attaches a handler to the ``edu_law_rag.progress`` logger.
"""

from __future__ import annotations

import logging
import re
import sys
from collections.abc import Sequence
from typing import TextIO

from edu_law_rag.providers.telemetry import PROGRESS_LOGGER_NAME, seconds, vietnamese_number
from edu_law_rag.retrieval.contracts import Evidence
from edu_law_rag.workflow.contracts import Route, RouteDecision, WorkflowResponse

QUESTION_CHARS = 160
SHOWN_EVIDENCE = 8
SHOWN_ISSUES = 4
LABEL_CHARS = 60
_DOCUMENT_ID = re.compile(r"_(\d+)_(\d{4})$")


def request_tag(request_id: str) -> str:
    """The short tag that keeps the lines of concurrent requests apart."""
    return request_id[:8]


def document_name(document_id: str) -> str:
    """``vnu_qd_3626_2022`` → ``QC 3626/2022``; another id is shown as it is."""
    match = _DOCUMENT_ID.search(document_id)
    return f"QC {match.group(1)}/{match.group(2)}" if match else document_id


def evidence_label(evidence: Evidence) -> str:
    """The provision of one evidence unit, from its Article down, as the web citation shows it."""
    path = evidence.hierarchy_path
    article = next((index for index, part in enumerate(path) if part.startswith("Điều")), None)
    provision = ", ".join(path[article:] if article is not None else path[-1:])
    label = f"{document_name(evidence.document_id)} {provision}"
    return label if len(label) <= LABEL_CHARS else f"{label[:LABEL_CHARS - 1]}…"


def question_line(question: str) -> str:
    text = " ".join(question.split())
    if len(text) > QUESTION_CHARS:
        text = f"{text[:QUESTION_CHARS - 1]}…"
    return f"Nhận câu hỏi: «{text}»"


def refusal_line(reason: str, detail: str) -> str:
    return f"Từ chối trước định tuyến: {reason} ({detail}) — không truy xuất, không gọi LLM sinh"


def route_line(decision: RouteDecision, *, forced: bool = False) -> str:
    parts = [f"{'Nhánh cố định' if forced else 'Định tuyến'} → {decision.route.value}"]
    if not forced:
        parts.append(f"lý do {decision.reason.value}")
        parts.append(f"độ tin cậy {vietnamese_number(decision.confidence, 2)}")
        if decision.reasoning_type is not None:
            parts.append(f"loại {decision.reasoning_type.value}")
        if decision.fallback_cause is not None:
            parts.append(f"dự phòng {decision.fallback_cause}")
    context = decision.normalized_context
    if context.admission_year is not None:
        parts.append(f"năm nhập học {context.admission_year}")
    if context.cohort_code:
        parts.append(f"khóa {context.cohort_code}")
    return " · ".join(parts)


def escalation_line(source: Route, target: Route, reason: str) -> str:
    return f"Chuyển nhánh {source.value} → {target.value}: {reason}"


def retrieval_lines(
    route: Route, document_ids: Sequence[str], candidate_count: int,
    evidence: Sequence[Evidence], elapsed_ms: float,
) -> tuple[str, str]:
    documents = ", ".join(document_name(document) for document in document_ids) or "cả ba quy chế"
    summary = (f"Truy xuất {route.value} trên {documents}: {candidate_count} ứng viên → "
               f"{len(evidence)} đoạn gửi LLM · {seconds(elapsed_ms)}")
    labels = list(dict.fromkeys(evidence_label(item) for item in evidence))
    shown = "; ".join(labels[:SHOWN_EVIDENCE])
    more = f" (+{len(labels) - SHOWN_EVIDENCE})" if len(labels) > SHOWN_EVIDENCE else ""
    return summary, f"  Căn cứ: {shown or 'không có'}{more}"


def consistency_line(drafts: int, usable: int, pack_size: int) -> str:
    if drafts == 1:  # answer_consistency.orderings: a short pack has no other reading order
        return (f"Self-consistency: gói {pack_size} đoạn quá ngắn để đổi thứ tự đọc, "
                "viết 1 bản nháp")
    return f"Self-consistency: {drafts} bản nháp, {usable} bản đạt kiểm tra nguồn"


def verification_line(status: str, issues: Sequence[str], *, attempt: int | None = None) -> str:
    head = "Kiểm chứng" if attempt is None else f"Sửa đáp án lần {attempt} → kiểm chứng"
    line = f"{head}: {status}"
    if issues:
        more = f" (+{len(issues) - SHOWN_ISSUES})" if len(issues) > SHOWN_ISSUES else ""
        line += f" · vấn đề: {', '.join(issues[:SHOWN_ISSUES])}{more}"
    return line


def outcome_line(response: WorkflowResponse) -> str:
    """The last line of a request: the outcome, the model calls, the tokens and the total time."""
    if response.type == "ANSWER":
        head = f"{response.route.value} · {len(response.citations)} trích dẫn"
    elif response.type == "ABSTENTION":
        head = f"{response.route.value} · {response.reason}"
    elif response.type == "ERROR":
        head = response.code
    elif response.type == "GENERAL_ANSWER":
        head = "ngoài phạm vi ba quy chế"
    else:
        head = "hỏi lại thông tin còn thiếu"
    trace = response.trace
    tokens = ("? token" if trace.provider_total_tokens is None
              else f"{vietnamese_number(trace.provider_total_tokens)} token")
    total = trace.stage_timings_ms.get("total")
    timing = f" · {seconds(total)}" if total is not None else ""
    return (f"Xong: {response.type} · {head} · {trace.provider_call_count} lượt LLM · "
            f"{tokens}{timing}")


class _ConsoleHandler(logging.StreamHandler):  # type: ignore[type-arg]
    """Writes to the given stream, else to ``sys.stderr`` as it is when a line is written (like
    the logging module's last-resort handler, so a stderr replaced later is followed). A
    character the stream cannot encode (Vietnamese on a cp1252 pipe) becomes "?" instead of
    failing the line."""

    def __init__(self, stream: TextIO | None = None) -> None:
        logging.Handler.__init__(self)
        self._fixed = stream

    @property
    def stream(self) -> TextIO:
        return self._fixed if self._fixed is not None else sys.stderr

    def format(self, record: logging.LogRecord) -> str:
        text = super().format(record)
        encoding = getattr(self.stream, "encoding", None)
        return text.encode(encoding, "replace").decode(encoding) if encoding else text


def enable_console(stream: TextIO | None = None) -> logging.Handler:
    """Print the progress lines on ``stream`` (the current stderr by default), once per process."""
    logger = logging.getLogger(PROGRESS_LOGGER_NAME)
    for existing in logger.handlers:
        if isinstance(existing, _ConsoleHandler):
            return existing
    handler = _ConsoleHandler(stream)
    handler.setFormatter(logging.Formatter("%(asctime)s %(message)s", datefmt="%H:%M:%S"))
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False
    return handler


__all__ = [
    "consistency_line",
    "document_name",
    "enable_console",
    "escalation_line",
    "evidence_label",
    "outcome_line",
    "question_line",
    "refusal_line",
    "request_tag",
    "retrieval_lines",
    "route_line",
    "verification_line",
]
