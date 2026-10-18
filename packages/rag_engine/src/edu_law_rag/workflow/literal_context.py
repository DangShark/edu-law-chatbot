"""Exact grade-conversion lookup over complete retrieved articles.

Keep the broad candidate pool for audit. A grade symbol is a query anchor,
never an answer or applicability rule; uncertain/compound lookups keep the full
context. No thresholds or legal conclusions are embedded here.
"""

import re
import unicodedata

from edu_law_rag.retrieval.contracts import Evidence

_GRADE = re.compile(r"\bđiểm\s+(?:chữ\s+)?([ABCDF][+-]?)(?![\w+-])", re.IGNORECASE)
_CONVERSION = re.compile(r"tương\s+ứng|quy\s+đổi|thang\s+điểm", re.IGNORECASE)
_DEPENDENT = re.compile(
    r"học\s+(?:lại|cải\s+thiện)|tốt\s+nghiệp|cảnh\s+báo|nếu|ngoại\s+lệ|"
    r"được\s+phép|có\s+được|tính\s+điểm|xếp\s+(?:hạng|loại)|\bvà\b|\bhoặc\b",
    re.IGNORECASE,
)


def conversion_grade_anchor(question: str) -> str | None:
    grades = tuple(dict.fromkeys(match.group(1).upper() for match in _GRADE.finditer(question)))
    if (
        len(grades) != 1 or len(question) > 160 or not _CONVERSION.search(question)
        or _DEPENDENT.search(question)
    ):
        return None
    return grades[0]


def contains_grade_anchor(text: str, grade: str) -> bool:
    anchor = re.compile(rf"(?<!\w){re.escape(grade)}(?![\w+-])", re.IGNORECASE)
    return bool(anchor.search(unicodedata.normalize("NFKC", text)))


def literal_conversion_context(
    question: str, evidence: tuple[Evidence, ...], document_ids: tuple[str, ...],
) -> tuple[Evidence, ...]:
    grade = conversion_grade_anchor(question)
    if grade is None:
        return evidence
    selected = tuple(
        item for item in evidence if contains_grade_anchor(item.text, grade)
    )
    required = set(document_ids or tuple(item.document_id for item in evidence))
    if not selected or required - {item.document_id for item in selected}:
        return evidence
    return selected
