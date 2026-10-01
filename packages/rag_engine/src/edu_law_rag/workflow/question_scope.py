from __future__ import annotations

import re
from dataclasses import dataclass
from enum import StrEnum

from edu_law_rag.workflow.contracts import QuestionContext

DOCUMENTS = (
    "vnu_qd_3079_2010",
    "vnu_qd_5115_2014",
    "vnu_qd_3626_2022",
)
_BY_YEAR = {2010: DOCUMENTS[0], 2014: DOCUMENTS[1], 2022: DOCUMENTS[2]}
_BY_DECISION_NUMBER = {"3079": DOCUMENTS[0], "5115": DOCUMENTS[1], "3626": DOCUMENTS[2]}
_YEAR = re.compile(r"(?<!\d)(20(?:1\d|2\d))(?!\d)")
_LOCKED_YEAR = re.compile(r"(?<!\d)(2010|2014|2022)(?!\d)")
_COHORT = re.compile(r"\bQH\s*[-–]?\s*(20\d{2})\b", re.IGNORECASE)
_REGULATION = re.compile(
    r"\b(?:quy\s*chế|qc)\s*(?:năm\s*)?(2010|2014|2022)\b", re.IGNORECASE
)
_DECISION = re.compile(
    r"\b(?:quyết\s*định|qđ)\s*(3079|5115|3626)(?:\s*/\s*qđ\s*-?\s*đhqghn)?\b",
    re.IGNORECASE,
)
_COMPARISON = re.compile(r"so\s+sánh|đối\s+chiếu|khác\s+nhau", re.IGNORECASE)
_ADMISSION = re.compile(
    r"(?:tuyển\s*sinh|nhập\s*học|khóa\s*học|khóa)\s*(?:năm\s*)?(20\d{2})\b",
    re.IGNORECASE,
)
_RULE_LOOKUP = re.compile(
    r"học\s+cải\s+thiện|điểm\s+nào|buộc\s+thôi\s+học|cảnh\s+báo\s+học\s+vụ|"
    r"đăng\s+ký\s+học|rút\s+học\s+phần|tốt\s+nghiệp|điểm\s+trung\s+bình|"
    r"học\s+phần|tín\s+chỉ|chuyển\s+ngành|nghỉ\s+học",
    re.IGNORECASE,
)
_PROGRAM_SENSITIVE = re.compile(
    r"chuyển\s+ngành|chuyển\s+chương\s+trình|chương\s+trình\s+thứ\s+hai|"
    r"bằng\s+kép|song\s+bằng",
    re.IGNORECASE,
)


class DocumentScope(StrEnum):
    SINGLE = "SINGLE"
    MULTI = "MULTI"


@dataclass(frozen=True)
class QuestionAnalysis:
    scope: DocumentScope
    document_ids: tuple[str, ...]
    context: QuestionContext
    regulatory_lookup: bool
    program_sensitive: bool


def _document_for_admission(year: int) -> str | None:
    if year >= 2022:
        return DOCUMENTS[2]
    if year >= 2014:
        return DOCUMENTS[1]
    if year >= 2010:
        return DOCUMENTS[0]
    return None


def _result(ids: tuple[str, ...], context: QuestionContext, question: str) -> QuestionAnalysis:
    return QuestionAnalysis(
        scope=DocumentScope.SINGLE if len(ids) == 1 else DocumentScope.MULTI,
        document_ids=ids,
        context=context,
        regulatory_lookup=bool(_RULE_LOOKUP.search(question)),
        program_sensitive=bool(_PROGRAM_SENSITIVE.search(question)),
    )


def analyze_question(question: str, context: QuestionContext) -> QuestionAnalysis:
    """Bound document retrieval; a study year is not an admission-year assertion."""
    if context.document_id:
        return _result((context.document_id,), context, question)
    if context.admission_year is not None:
        document = _document_for_admission(context.admission_year)
        if document:
            normalized = context.model_copy(update={"document_id": document})
            return _result((document,), normalized, question)
    cohort = _COHORT.search(context.cohort_code or question)
    if cohort:
        year = int(cohort.group(1))
        document = _document_for_admission(year)
        if document:
            normalized = context.model_copy(
                update={"cohort_code": f"QH{year}", "document_id": document}
            )
            return _result((document,), normalized, question)
    decision_ids = tuple(
        dict.fromkeys(_BY_DECISION_NUMBER[number] for number in _DECISION.findall(question))
    )
    if decision_ids:
        normalized = context.model_copy(
            update={"document_id": decision_ids[0] if len(decision_ids) == 1 else None}
        )
        return _result(decision_ids, normalized, question)
    named_years = {int(year) for year in _REGULATION.findall(question)}
    locked_years = {int(year) for year in _LOCKED_YEAR.findall(question)}
    if named_years and (len(locked_years) >= 2 or _COMPARISON.search(question)):
        named_years.update(int(year) for year in _YEAR.findall(question) if int(year) in _BY_YEAR)
    named = tuple(_BY_YEAR[year] for year in _BY_YEAR if year in named_years)
    if named:
        normalized = context.model_copy(
            update={"document_id": named[0] if len(named) == 1 else None}
        )
        return _result(named, normalized, question)
    admission = _ADMISSION.search(question)
    if admission:
        year = int(admission.group(1))
        document = _document_for_admission(year)
        if document:
            normalized = context.model_copy(
                update={"admission_year": year, "document_id": document}
            )
            return _result((document,), normalized, question)
    if len(locked_years) >= 2:
        documents = tuple(_BY_YEAR[year] for year in _BY_YEAR if year in locked_years)
        return _result(documents, context.model_copy(update={"document_id": None}), question)
    years = tuple(int(year) for year in dict.fromkeys(_YEAR.findall(question)))
    if len(years) == 1 and 2010 <= years[0] < 2014:
        normalized = context.model_copy(
            update={"period": str(years[0]), "document_id": DOCUMENTS[0]}
        )
        return _result((DOCUMENTS[0],), normalized, question)
    return _result(DOCUMENTS, context, question)


_FACET_REQUEST = re.compile(
    r"\b(?:gì|nào|không|bao nhiêu|thế nào|ra sao|có được|được phép|cần phải|"
    r"tính|xác định|so sánh|đối chiếu|giải thích|liệt kê|cho biết)\b",
    re.IGNORECASE,
)


def extract_question_facets(question: str) -> tuple[str, ...]:
    """Add bounded subquestion queries without replacing the full query."""
    numbered = re.findall(
        r"(?ms)^\s*\d{1,2}[.)]\s+(.+?)(?=^\s*\d{1,2}[.)]\s+|\Z)",
        question,
    )
    if len(numbered) >= 2:
        parts = [part.strip() for part in numbered]
    else:
        punctuated = list(re.finditer(r"[^?？;；]+[?？;；]", question))
        parts = [match.group().strip() for match in punctuated]
        if punctuated:
            tail = question[punctuated[-1].end() :].strip()
            if tail and _FACET_REQUEST.search(tail):
                parts.append(tail)
    if not 2 <= len(parts) <= 4:
        return ()
    if (len(numbered) >= 2 or any(";" in part or "；" in part for part in parts)) and any(
        not _FACET_REQUEST.search(part) for part in parts
    ):
        return ()
    if len(parts[0]) > 240:
        parts[0] = re.split(r"(?<=[.!])\s+|\n\s*\n", parts[0])[-1].strip()
    return tuple(parts)


__all__ = [
    "DOCUMENTS",
    "DocumentScope",
    "QuestionAnalysis",
    "analyze_question",
    "extract_question_facets",
]
