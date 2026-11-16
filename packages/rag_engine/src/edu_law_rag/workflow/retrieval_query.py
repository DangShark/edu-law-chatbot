"""F38.1: the text the retrievers search with, without applicability phrases already resolved.

On capability-v1 (dev, F37) the cohort phrase "Em khóa tuyển sinh 2013" pulled the admission
provision (QC2010 Điều 18 khoản 1, 5.2 KB) into the context of 10/10 cohort-2010 questions that
wrote it and 0/10 of those that did not; "Theo Quy chế 2010" pulled provisions whose only match
is the word "Quy chế". The admission year and the named regulation already fix the searched
documents (``RetrievalRequest.document_ids``), so the search text drops them. Only the search
sees this text: routing, structure/version operators, selectors and the answer keep the
question as written. A phrase is removed only when the analysis consumed it (its year is the
resolved admission year; its regulation is the single searched document). No model call.
"""

from __future__ import annotations

import re
from enum import StrEnum

from edu_law_rag.workflow.question_scope import DocumentScope, QuestionAnalysis

_BY_REGULATION_YEAR = {"2010": "vnu_qd_3079_2010", "2014": "vnu_qd_5115_2014",
                       "2022": "vnu_qd_3626_2022"}
_BY_DECISION = {"3079": "vnu_qd_3079_2010", "5115": "vnu_qd_5115_2014",
                "3626": "vnu_qd_3626_2022"}
# "Em khóa tuyển sinh 2013", "tôi là sinh viên khóa 2012", "em nhập học năm 2023", "khóa học 2011".
_ADMISSION_PHRASE = re.compile(
    r"(?:\b(?:em|tôi|mình)\s+(?:là\s+)?(?:sinh\s+viên\s+|sv\s+)?)?"
    r"(?:\bkhóa\s+(?:tuyển\s+sinh|học)\s+|\bkhóa\s+|\btuyển\s+sinh\s+|\btrúng\s+tuyển\s+"
    r"|\bnhập\s+học\s+|\bvào\s+trường\s+)"
    r"(?:(?:từ\s+)?năm\s+)?(?P<year>20\d{2})\b",
    re.IGNORECASE,
)
# "Theo Quy chế 2010", "của QC 2014", "Quyết định 3626/QĐ-ĐHQGHN".
_REGULATION_PHRASE = re.compile(
    r"(?:\b(?:theo|của|trong)\s+)?"
    r"(?:\b(?:quy\s*chế|qc)\s*(?:năm\s*)?(?P<year>2010|2014|2022)"
    r"|\b(?:quyết\s*định|qđ)\s*(?P<number>3079|5115|3626)(?:\s*/\s*qđ\s*-?\s*đhqghn)?)\b",
    re.IGNORECASE,
)
_LEADING = re.compile(r"^[\s,.;:–-]+")
_SPACE_BEFORE_PUNCT = re.compile(r"\s+([,.;:?!])")
_REPEATED_PUNCT = re.compile(r"([,;:])(?:\s*[,;:])+")
_PUNCT_BEFORE_STOP = re.compile(r"[,;:]\s*([.?!])")
_SPACES = re.compile(r"\s{2,}")
MIN_WORDS = 3


class RetrievalQueryProfile(StrEnum):
    OFF = "OFF"
    APPLICABILITY_STRIPPED_V1 = "APPLICABILITY_STRIPPED_V1"


def _tidy(text: str) -> str:
    text = _SPACE_BEFORE_PUNCT.sub(r"\1", text)
    text = _REPEATED_PUNCT.sub(r"\1", text)
    text = _PUNCT_BEFORE_STOP.sub(r"\1", text)
    text = _SPACES.sub(" ", text)
    return _LEADING.sub("", text).strip()


def search_text(question: str, analysis: QuestionAnalysis) -> str | None:
    """The question without the consumed applicability phrases, or ``None`` when nothing was
    removed or too little would remain (the retrievers then search with the question)."""
    year = analysis.context.admission_year
    single = (analysis.document_ids[0] if analysis.scope is DocumentScope.SINGLE
              and len(analysis.document_ids) == 1 else None)

    def admission(match: re.Match[str]) -> str:
        return " " if year is not None and int(match.group("year")) == year else match.group(0)

    def regulation(match: re.Match[str]) -> str:
        named = (_BY_REGULATION_YEAR.get(match.group("year") or "")
                 or _BY_DECISION.get(match.group("number") or ""))
        return " " if single is not None and named == single else match.group(0)

    stripped = _REGULATION_PHRASE.sub(regulation, _ADMISSION_PHRASE.sub(admission, question))
    if stripped == question:
        return None
    stripped = _tidy(stripped)
    if len(stripped.split()) < MIN_WORDS:
        return None
    return stripped


def retrieval_search_text(profile: RetrievalQueryProfile, question: str,
                          analysis: QuestionAnalysis) -> str | None:
    """``RetrievalRequest.search_text`` for ``profile`` (``None`` when OFF)."""
    if profile is RetrievalQueryProfile.OFF:
        return None
    return search_text(question, analysis)


def strip_subqueries(profile: RetrievalQueryProfile, subqueries: tuple[str, ...],
                     analysis: QuestionAnalysis) -> tuple[str, ...]:
    """Router/direct-plan subqueries carry the same phrases; strip them the same way."""
    if profile is RetrievalQueryProfile.OFF:
        return subqueries
    return tuple(dict.fromkeys(search_text(item, analysis) or item for item in subqueries))


__all__ = ["MIN_WORDS", "RetrievalQueryProfile", "retrieval_search_text", "search_text",
           "strip_subqueries"]
