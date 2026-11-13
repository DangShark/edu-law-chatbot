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
_REGULATION = re.compile(r"\b(?:quy\s*chế|qc)\s*(?:năm\s*)?(2010|2014|2022)\b", re.IGNORECASE)
_DECISION = re.compile(
    r"\b(?:quyết\s*định|qđ)\s*(3079|5115|3626)(?:\s*/\s*qđ\s*-?\s*đhqghn)?\b",
    re.IGNORECASE,
)
# F22.1 (user 09/11): the admission year written in the question decides. VNU's schools number their
# cohorts differently (K67, CN27, K65CA, khóa 65...), so a cohort label only says that the year next
# to it is an admission year and never yields a year itself. "vào năm" alone is not enough: "em nghỉ
# học vào năm 2016" dates another event. HK/TC/KỲ + number are terms and credits, not cohorts.
_COHORT_LABEL = r"(?:\b(?!HK|TC|KỲ)[^\W\d_]{1,4}-?\d{1,3}[^\W\d_]{0,4}|\bkhóa\s*\d{1,3})"
_ADMISSION = re.compile(
    r"(?:"
    r"(?:tuyển\s*sinh|trúng\s*tuyển|nhập\s*học|vào\s*trường|khóa\s*học|khóa)\s*(?:năm\s*)?"
    rf"|{_COHORT_LABEL}\s*[(,:–-]?\s*(?:vào\s*(?:trường\s*)?|nhập\s*học\s*)?(?:năm\s*)?"
    r"|\b(?:em|tôi|mình|sinh\s+viên|sv)\s+(?:là\s+)?\(?vào\s+năm\s+"
    r")(20\d{2})\b",
    re.IGNORECASE,
)
_RULE_LOOKUP = re.compile(
    r"học\s+cải\s+thiện|điểm\s+nào|buộc\s+thôi\s+học|cảnh\s+báo\s+học\s+vụ|"
    r"đăng\s+ký\s+học|rút\s+(?:học\s+phần|(?:một\s+)?môn)|tốt\s+nghiệp|điểm\s+trung\s+bình|"
    r"học\s+phần|tín\s+chỉ|chuyển\s+ngành|nghỉ\s+học|thang\s+điểm|"
    r"khối\s+lượng\s+chương\s+trình|chuyển\s+cơ\s+sở|gpa|"
    r"quy\s+đổi\s+điểm|điểm\s+(?:chữ\s+)?[ABCDF][+-]?(?![\w+-])",
    re.IGNORECASE,
)
_PROGRAM_SENSITIVE = re.compile(
    r"chuyển\s+ngành|chuyển\s+chương\s+trình|chương\s+trình\s+thứ\s+hai|"
    r"bằng\s+kép|song\s+bằng",
    re.IGNORECASE,
)
_LIMITED_CONDITION = re.compile(
    r"(?:riêng|chỉ\s+xét)\s+(?:về\s+)?điều\s+kiện",
    re.IGNORECASE,
)
_PERSONAL_ELIGIBILITY = re.compile(
    r"(?:áp\s+dụng|dành)\s+cho\s+(?:tôi|em|mình)|"
    r"\b(?:tôi|em|mình|(?:sinh\s+viên|sv)\s+(?:[a-z](?!\w)|này|đó))\b"
    r".*?(?:có\s+(?:thể|được|bị|phải|đủ)|đã\s+đủ|"
    r"đủ\s+điều\s+kiện|được\s+tốt\s+nghiệp)",
    re.IGNORECASE | re.DOTALL,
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
    personal_eligibility: bool = False
    limited_condition: bool = False
    explicit_documents: bool = False

    @property
    def applicability_resolved(self) -> bool:
        """The governing regulation is known from the question or caller context.

        Regulations apply by cohort/admission year, so a named regulation, decision
        number, cohort or admission year fixes which rules decide the answer.
        """
        return self.explicit_documents or any(
            value is not None
            for value in (
                self.context.document_id, self.context.cohort_code, self.context.admission_year,
            )
        )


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
        personal_eligibility=bool(_PERSONAL_ELIGIBILITY.search(question)),
        limited_condition=bool(_LIMITED_CONDITION.search(question)),
        explicit_documents=bool(requested_documents(question)),
    )


def requested_documents(question: str) -> tuple[str, ...]:
    """Regulations the text names by decision number or regulation year, in corpus order."""
    # Personal dates are applicability facts, not members of a regulation list.
    references = _ADMISSION.sub("", _COHORT.sub("", question))
    requested = {_BY_DECISION_NUMBER[number] for number in _DECISION.findall(references)}
    named_years = {int(year) for year in _REGULATION.findall(references)}
    locked_years = {int(year) for year in _LOCKED_YEAR.findall(references)}
    if named_years or len(locked_years) >= 2:
        named_years.update(locked_years)
    requested.update(_BY_YEAR[year] for year in named_years)
    return tuple(document for document in DOCUMENTS if document in requested)


def analyze_question(question: str, context: QuestionContext) -> QuestionAnalysis:
    """Keep requested retrieval scope separate from cohort/applicability context."""
    requested = requested_documents(question)
    if context.document_id:
        return _result(requested or (context.document_id,), context, question)
    if context.admission_year is not None:
        document = _document_for_admission(context.admission_year)
        if document:
            normalized = context.model_copy(update={"document_id": document})
            return _result(requested or (document,), normalized, question)
    cohort = _COHORT.search(context.cohort_code or question)
    if cohort:
        year = int(cohort.group(1))
        document = _document_for_admission(year)
        if document:
            normalized = context.model_copy(
                update={"cohort_code": f"QH{year}", "document_id": document}
            )
            return _result(requested or (document,), normalized, question)
    admission = _ADMISSION.search(question)
    if admission:
        year = int(admission.group(1))
        document = _document_for_admission(year)
        if document:
            normalized = context.model_copy(
                update={"admission_year": year, "document_id": document}
            )
            return _result(requested or (document,), normalized, question)
    if requested:
        normalized = context.model_copy(
            update={"document_id": requested[0] if len(requested) == 1 else None}
        )
        return _result(requested, normalized, question)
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
    "requested_documents",
]
