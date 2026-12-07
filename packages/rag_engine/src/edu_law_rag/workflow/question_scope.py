from __future__ import annotations

import re
import unicodedata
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


class ScopeExtractionStatus(StrEnum):
    NOT_NEEDED = "NOT_NEEDED"  # every scope cue was consumed by the regexes: no call
    EXTRACTED = "EXTRACTED"  # the model's validated mentions were merged
    FALLBACK = "FALLBACK"  # the call or its output failed: the regex result stands


@dataclass(frozen=True)
class ScopeExtraction:
    """F28.2: validated regulation mentions and admission years for one question.

    Built once per request (``scope_extraction.ScopeExtractor``) and passed to every
    :func:`analyze_question` of that request. Only code-validated values reach this object:
    regulation IDs of the locked corpus and admission years quoted from the question. Passing
    ``None`` instead keeps the measured regex behavior unchanged.
    """

    status: ScopeExtractionStatus
    named_documents: tuple[str, ...] = ()
    admission_years: tuple[int, ...] = ()
    cues: tuple[str, ...] = ()
    rejected: int = 0
    fallback_cause: str | None = None
    # Why each rejected mention was dropped (kind:value:reason), for diagnosis only.
    rejections: tuple[str, ...] = ()
    # F28.2j/F28.3: years the student was studying, quoted from the question. When nothing else
    # fixes the scope and every such year falls in 2010–2013, the student is under 3079/2010.
    study_years: tuple[int, ...] = ()

    def __post_init__(self) -> None:
        if any(document not in DOCUMENTS for document in self.named_documents):
            raise ValueError("named_documents must be locked corpus documents")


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
    # F28.2: regulations fixed by two or more admission years (a cohort comparison). The
    # normalized context holds one admission year only, so this keeps applicability resolved.
    admission_documents: tuple[str, ...] = ()

    @property
    def applicability_resolved(self) -> bool:
        """The governing regulation is known from the question or caller context.

        Regulations apply by cohort/admission year, so a named regulation, decision
        number, cohort or admission year fixes which rules decide the answer.
        """
        return self.explicit_documents or bool(self.admission_documents) or any(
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


def document_for_admission(year: int) -> str | None:
    """F22.1: the regulation that governs a cohort admitted in ``year`` (None before 2010)."""
    return _document_for_admission(year)


def _result(
    ids: tuple[str, ...], context: QuestionContext, question: str,
    *, explicit: bool | None = None, admission_documents: tuple[str, ...] = (),
) -> QuestionAnalysis:
    return QuestionAnalysis(
        scope=DocumentScope.SINGLE if len(ids) == 1 else DocumentScope.MULTI,
        document_ids=ids,
        context=context,
        regulatory_lookup=bool(_RULE_LOOKUP.search(question)),
        program_sensitive=bool(_PROGRAM_SENSITIVE.search(question)),
        personal_eligibility=bool(_PERSONAL_ELIGIBILITY.search(question)),
        limited_condition=bool(_LIMITED_CONDITION.search(question)),
        explicit_documents=(bool(requested_documents(question)) if explicit is None
                            else explicit),
        admission_documents=admission_documents,
    )


def _in_corpus_order(documents: set[str]) -> tuple[str, ...]:
    return tuple(document for document in DOCUMENTS if document in documents)


# F44.5: a regulation named as a supposition or a point of comparison ("Nếu theo Quy chế 2022 thì
# sao?", "giả sử áp QC 2014", "còn theo Quyết định 3626", "so với Quy chế 2010"), not as the one
# regulation asked about.
_REGULATION_NOUN = r"(?:quy\s*chế|qc|quyết\s*định|qđ)\b"
_COUNTERFACTUAL_REGULATION = re.compile(
    r"\b(?:nếu|giả\s*sử|giả\s*như|còn)\s+(?:như\s+)?"
    r"(?:(?:áp\s*dụng|áp|theo|xét\s*theo|tính\s*theo|chiếu\s*theo|dùng|là|ở)\s+)?"
    + _REGULATION_NOUN
    + r"|\bso\s*với\s+" + _REGULATION_NOUN,
    re.IGNORECASE,
)


def _retrieval_scope(
    requested: tuple[str, ...], applicable: tuple[str, ...], question: str,
) -> tuple[str, ...]:
    """The regulations to retrieve from, given those the question names and those that govern
    the student (cohort, admission year or caller context).

    A plainly named regulation outranks the student's own (F22.1, AGENT-SCOPE-004). F44.5: a
    counterfactual one ("Em khóa 2016 ...? Nếu theo Quy chế 2022 thì sao?") asks for the result
    under both, so the governing regulation stays in scope beside the named one."""
    if not requested:
        return applicable
    if applicable and _COUNTERFACTUAL_REGULATION.search(question):
        return _in_corpus_order({*requested, *applicable})
    return requested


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


def admission_years(
    question: str, context: QuestionContext, scope: ScopeExtraction | None = None,
) -> tuple[int, ...]:
    """F65: every admission year of the request, from the question (admission phrases and QH
    cohort codes), from the caller context and from the validated scope extraction."""
    found = {int(year) for year in _ADMISSION.findall(question)}
    found.update(int(year) for year in _COHORT.findall(f"{context.cohort_code or ''} {question}"))
    if context.admission_year is not None:
        found.add(context.admission_year)
    if scope is not None:
        found.update(scope.admission_years)
    return tuple(sorted(found))


def analyze_question(
    question: str, context: QuestionContext, scope: ScopeExtraction | None = None,
) -> QuestionAnalysis:
    """Keep requested retrieval scope separate from cohort/applicability context.

    ``scope=None`` is the measured regex behavior. With a :class:`ScopeExtraction` (F28.2),
    every admission year counts, not only the first, and the validated mentions are merged.
    """
    if scope is not None:
        return _analyze_with_scope(question, context, scope)
    requested = requested_documents(question)
    if context.document_id:
        scoped = _retrieval_scope(requested, (context.document_id,), question)
        return _result(scoped, context, question)
    if context.admission_year is not None:
        document = _document_for_admission(context.admission_year)
        if document:
            normalized = context.model_copy(update={"document_id": document})
            scoped = _retrieval_scope(requested, (document,), question)
            return _result(scoped, normalized, question)
    cohort = _COHORT.search(context.cohort_code or question)
    if cohort:
        year = int(cohort.group(1))
        document = _document_for_admission(year)
        if document:
            normalized = context.model_copy(
                update={"cohort_code": f"QH{year}", "document_id": document}
            )
            scoped = _retrieval_scope(requested, (document,), question)
            return _result(scoped, normalized, question)
    admission = _ADMISSION.search(question)
    if admission:
        year = int(admission.group(1))
        document = _document_for_admission(year)
        if document:
            normalized = context.model_copy(
                update={"admission_year": year, "document_id": document}
            )
            scoped = _retrieval_scope(requested, (document,), question)
            return _result(scoped, normalized, question)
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


def _analyze_with_scope(
    question: str, context: QuestionContext, scope: ScopeExtraction,
) -> QuestionAnalysis:
    """F28.2 rule order, same precedence as the regex path: caller context, then the admission
    years of the question, then named regulations, then a lone 2010–2013 year, then all three.
    A named regulation still decides over an admission year (AGENT-SCOPE-004), except that a
    counterfactual one keeps the student's regulation beside it (F44.5, ``_retrieval_scope``)."""
    requested = _in_corpus_order(set(requested_documents(question)) | set(scope.named_documents))
    explicit = bool(requested)
    if context.document_id:
        scoped = _retrieval_scope(requested, (context.document_id,), question)
        return _result(scoped, context, question, explicit=explicit)
    if context.admission_year is not None:
        document = _document_for_admission(context.admission_year)
        if document:
            normalized = context.model_copy(update={"document_id": document})
            scoped = _retrieval_scope(requested, (document,), question)
            return _result(scoped, normalized, question, explicit=explicit)
    if context.cohort_code:
        caller_cohort = _COHORT.search(context.cohort_code)
        cohorts = [int(caller_cohort.group(1))] if caller_cohort else []
    else:
        cohorts = [int(year) for year in _COHORT.findall(question)]
    admissions = [int(year) for year in _ADMISSION.findall(question)]
    years = [
        year for year in dict.fromkeys((*cohorts, *admissions, *scope.admission_years))
        if _document_for_admission(year)
    ]
    applicable = _in_corpus_order({_document_for_admission(year) or "" for year in years})
    if len(applicable) == 1:
        year = years[0]
        update: dict[str, object] = {"document_id": applicable[0]}
        if year in cohorts:
            update["cohort_code"] = f"QH{year}"
        else:
            update["admission_year"] = year
        normalized = context.model_copy(update=update)
        scoped = _retrieval_scope(requested, applicable, question)
        return _result(scoped, normalized, question, explicit=explicit)
    if applicable:
        # Two or more cohorts governed by different regulations: compare those regulations.
        scoped = _retrieval_scope(requested, applicable, question)
        return _result(scoped, context, question, explicit=explicit,
                       admission_documents=applicable)
    if requested:
        normalized = context.model_copy(
            update={"document_id": requested[0] if len(requested) == 1 else None}
        )
        return _result(requested, normalized, question, explicit=explicit)
    lone = tuple(int(year) for year in dict.fromkeys(_YEAR.findall(question)))
    if len(lone) == 1 and 2010 <= lone[0] < 2014:
        normalized = context.model_copy(
            update={"period": str(lone[0]), "document_id": DOCUMENTS[0]}
        )
        return _result((DOCUMENTS[0],), normalized, question, explicit=explicit)
    if scope.study_years and all(2010 <= year < 2014 for year in scope.study_years):
        # A student studying only in 2010–2013 was admitted before 2014 (F22.1).
        normalized = context.model_copy(
            update={"period": str(scope.study_years[0]), "document_id": DOCUMENTS[0]}
        )
        return _result((DOCUMENTS[0],), normalized, question, explicit=explicit)
    return _result(DOCUMENTS, context, question, explicit=explicit)


# F28.2: cues the regexes above did not use. Matched on a lower-cased copy without diacritics,
# because users also type "quy che 2022" or "nhap hoc nam 2020". Deliberately broad: a false
# positive costs one short call, a miss keeps the regex result.
_CUE_YEAR = re.compile(r"(?<!\d)(?:19|20)\d{2}(?!\d)")
_CUE_DECISION_NUMBER = re.compile(r"(?<!\d)(?:3079|5115|3626)(?!\d)")
# A word naming a regulation document (folded text).
_REGULATION_WORD = r"\b(?:quy\s*che|qc\w*|quyet\s*dinh|qd|van\s*ban)\b"
# A regulation word followed within four words by a qualifier that can single out a version.
_CUE_QUALIFIED_REGULATION = re.compile(
    _REGULATION_WORD + r"(?:\W+\w+){0,4}?\W+"
    r"(?:moi\s*nhat|moi|hien\s*hanh|hien\s*nay|hieu\s*luc|gan\s*(?:day|nhat)|cu(?!\W+the\b)|"
    r"truoc\s*(?:day|kia|do)|sau\s*nay|ban\s*hanh|sua\s*doi|thay\s*the|dau\s*tien)\b"
)


def fold_text(text: str) -> str:
    """Lower-cased text without diacritics (đ → d), for matching unaccented input."""
    decomposed = unicodedata.normalize("NFD", text.casefold().replace("đ", "d"))
    return "".join(char for char in decomposed if not unicodedata.combining(char))


def mentions_regulation(text: str) -> bool:
    """The text names a regulation document ("quy chế", "QĐ", "văn bản"...), with or without
    diacritics."""
    return bool(re.search(_REGULATION_WORD, fold_text(text)))


def unresolved_scope_cues(question: str) -> tuple[str, ...]:
    """Scope cues left once the regexes consumed what they recognise; empty means no call.

    A remaining year or decision number, two or more admission years, or a regulation word
    with a qualifier ("quy chế mới nhất") asks the extraction step for help.
    """
    cues: list[str] = []
    admissions = set(_ADMISSION.findall(question)) | set(_COHORT.findall(question))
    if len(admissions) >= 2:
        cues.append("MULTIPLE_ADMISSION_YEARS")
    rest = question
    for pattern in (_DECISION, _REGULATION, _COHORT, _ADMISSION):
        rest = pattern.sub(" ", rest)
    plain = fold_text(rest)
    cues.extend(f"YEAR:{match}" for match in dict.fromkeys(_CUE_YEAR.findall(plain)))
    cues.extend(
        f"DECISION:{match}" for match in dict.fromkeys(_CUE_DECISION_NUMBER.findall(plain))
    )
    if _CUE_QUALIFIED_REGULATION.search(plain):
        cues.append("QUALIFIED_REGULATION")
    return tuple(cues)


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
    "ScopeExtraction",
    "ScopeExtractionStatus",
    "admission_years",
    "analyze_question",
    "document_for_admission",
    "extract_question_facets",
    "fold_text",
    "mentions_regulation",
    "requested_documents",
    "unresolved_scope_cues",
]
