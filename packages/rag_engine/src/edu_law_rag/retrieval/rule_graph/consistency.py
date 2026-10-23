"""Deterministic consistency checks added after the first T150F audit (rule cards v2).

The audit found fields that were verbatim but stated the wrong thing: a unit or a
deadline anchor the quote does not support, a subject quote that does not name the
subject, a threshold torn out of a multi-column table, a two-word "exception". Each
check below rejects such a record; nothing is corrected automatically.
"""

from __future__ import annotations

import re

from edu_law_rag.retrieval.rule_graph.contracts import (
    ConceptMention,
    ConceptVocabulary,
    Quote,
    RuleCard,
    Unit,
    normalize_term,
)
from edu_law_rag.retrieval.rule_graph.tree import TreeIndex

ANCHORS = ("BEFORE_SEMESTER", "SEMESTER_START", "SEMESTER_END", "BEFORE_EXAM", "AFTER_EXAM",
           "AFTER_TEACHING_END", "AFTER_RESULT", "FROM_DECISION", "FROM_APPLICATION",
           "BEFORE_ADMISSION", "ADMISSION", "BEFORE_GRADUATION", "OTHER")
# A unit must be named next to its number, i.e. inside the threshold/deadline quote.
UNIT_WORDS: dict[Unit, tuple[str, ...]] = {
    Unit.CREDIT: ("tín chỉ",), Unit.PERCENT: ("%", "phần trăm"), Unit.SEMESTER: ("học kỳ", "kỳ"),
    Unit.ACADEMIC_YEAR: ("năm học",), Unit.YEAR: ("năm",), Unit.MONTH: ("tháng",),
    Unit.WEEK: ("tuần",), Unit.DAY: ("ngày",), Unit.WORKING_DAY: ("ngày làm việc",),
    Unit.PERIOD: ("tiết",), Unit.HOUR: ("giờ",), Unit.TIMES: ("lần",),
    Unit.STUDENTS: ("sinh viên", "người"),
}  # score units are governed by the scale rule below, not by a keyword
# The scale of a score is stated by the text, or fixed by what the quantity is: averages
# are on the 4-point scale and course/exam scores on the 10-point scale in all three
# regulations. Anything else uses the scale-free POINT.
SCALE_WORDS = {Unit.POINT_4: ("thang điểm 4", "thang 4", "hệ 4"),
               Unit.POINT_10: ("thang điểm 10", "thang 10", "hệ 10")}
SCALE_QUANTITIES = {
    Unit.POINT_4: frozenset({"cumulative_gpa", "semester_gpa", "grade_point_average"}),
    Unit.POINT_10: frozenset({"course_grade", "component_grade", "course_final_assessment",
                              "exam_score", "thesis_score", "practical_component_score"}),
}
ANCHOR_WORDS: dict[str, tuple[str, ...]] = {
    "BEFORE_SEMESTER": ("học kỳ",), "SEMESTER_START": ("học kỳ",), "SEMESTER_END": ("học kỳ",),
    "BEFORE_EXAM": ("thi", "kiểm tra"), "AFTER_EXAM": ("thi", "kiểm tra"),
    "AFTER_TEACHING_END": ("kết thúc giảng dạy", "kết thúc học"),
    "AFTER_RESULT": ("kết quả", "điểm"), "FROM_DECISION": ("quyết định",),
    "FROM_APPLICATION": ("đơn", "hồ sơ", "đề nghị"),
    "BEFORE_ADMISSION": ("tuyển sinh", "nhập học", "trúng tuyển"),
    "ADMISSION": ("tuyển sinh", "nhập học", "trúng tuyển"), "BEFORE_GRADUATION": ("tốt nghiệp",),
    "OTHER": (),
}
RELATION_CELLS = {"tương ứng với", "quan hệ"}
MIN_EXCEPTION_WORDS = 3


def _says(text: str, words: tuple[str, ...]) -> bool:
    haystack = normalize_term(text)
    return any(re.search(rf"(?<!\w){re.escape(w)}(?!\w)", haystack) if w[0].isalnum()
               else w in haystack for w in words)


def _row(quote: Quote, tree: TreeIndex) -> list[str] | None:
    """Cells of the table row a quote starts in, or ``None`` outside tables."""
    text = tree.text(quote.node_id)
    start = text.rfind("\n", 0, quote.start) + 1
    end = text.find("\n", quote.end)
    line = text[start:len(text) if end < 0 else end].strip()
    if not line.startswith("|"):
        return None
    return [cell.strip() for cell in line.strip("|").split("|") if cell.strip()]


def _cells(quote: Quote) -> list[str]:
    return [cell.strip() for cell in quote.text.strip().strip("|").split("|") if cell.strip()]


def _mention_errors(label: str, mention: ConceptMention | None,
                    vocabulary: ConceptVocabulary) -> list[str]:
    if mention is None or not mention.concept_ids:
        return []
    from edu_law_rag.retrieval.rule_graph.vocabulary import term_pattern

    by_id = {c.concept_id: c for c in vocabulary.concepts}
    terms = [t for cid in mention.concept_ids if cid in by_id
             for t in (by_id[cid].label, *by_id[cid].aliases)]
    quote = normalize_term(mention.quote.text)
    # A short quote inside a concept term ("đơn vị" for "đơn vị đào tạo") names it tersely.
    tersely = len(quote.split()) <= 4 and any(
        re.search(rf"(?<!\w){re.escape(quote)}(?!\w)", normalize_term(t)) for t in terms)
    if terms and not tersely and not term_pattern(terms).search(quote):
        return [f"{label}.quote không chứa tên khái niệm {list(mention.concept_ids)}"]
    return []


def consistency_errors(rule: RuleCard, tree: TreeIndex,
                       vocabulary: ConceptVocabulary) -> list[str]:
    errors = [*_mention_errors("subject", rule.subject, vocabulary),
              *_mention_errors("authority", rule.authority, vocabulary)]
    statement = rule.statement.text
    row = _row(rule.statement, tree)
    if row is not None and _cells(rule.statement) != row:
        errors.append("statement trong bảng phải là cả hàng (mọi ô của hàng)")
    for threshold in rule.thresholds:
        context = f"{threshold.quote.text} {statement}"
        if threshold.unit in UNIT_WORDS and not _says(threshold.quote.text,
                                                      UNIT_WORDS[threshold.unit]):
            errors.append(f"unit {threshold.unit.value} không được nêu trong quote của ngưỡng")
        if threshold.unit in SCALE_QUANTITIES and not (
                threshold.quantity in SCALE_QUANTITIES[threshold.unit]
                or _says(context, SCALE_WORDS[threshold.unit])):
            errors.append(f"{threshold.unit.value} chỉ dùng khi văn bản nêu thang điểm hoặc "
                          "đại lượng là điểm trung bình/điểm học phần; nếu không dùng POINT")
        cells = _row(threshold.quote, tree)
        if cells is not None and len([c for c in cells if c.casefold() not in RELATION_CELLS]) >= 3:
            errors.append("không tạo threshold từ bảng nhiều cột; dùng statement là cả hàng")
    if rule.deadline is not None:
        context = f"{rule.deadline.quote.text} {statement}"
        if rule.deadline.unit in UNIT_WORDS and not _says(rule.deadline.quote.text,
                                                          UNIT_WORDS[rule.deadline.unit]):
            errors.append(f"deadline unit {rule.deadline.unit.value} không được nêu trong quote")
        if rule.deadline.anchor not in ANCHOR_WORDS:
            errors.append(f"deadline anchor phải thuộc {list(ANCHORS)}")
        elif ANCHOR_WORDS[rule.deadline.anchor] and not _says(
                context, ANCHOR_WORDS[rule.deadline.anchor]):
            errors.append(f"deadline anchor {rule.deadline.anchor} không khớp quote; dùng mốc "
                          "đúng hoặc OTHER")
    for exception in rule.exceptions:
        words = re.sub(r"\([^)]*\)", " ", exception.quote.text).split()
        if len(words) < MIN_EXCEPTION_WORDS:
            errors.append("exception phải là mệnh đề ngoại lệ thật (≥ 3 từ ngoài ngoặc)")
    return errors
