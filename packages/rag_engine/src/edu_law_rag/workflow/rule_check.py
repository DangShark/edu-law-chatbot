"""RULE_CHECK_V1: deterministic threshold checks from the Legal Rule Graph (T150K).

T150I showed the 4B generator misreading thresholds it was given ("đúng 24 tín chỉ" judged
as exceeding "quá 24 tín chỉ"). This module compares every value stated in the question
(with its unit) to the thresholds of the rule cards of the presented evidence, and
states the result, so the model does not compute it. After generation, a claim that
names both numbers but asserts the opposite ("đã vượt" when the value is not above, or
"đủ" when it is below a minimum) is reported for one repair. Nothing here edits an answer.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING

from edu_law_rag.retrieval.contracts import Evidence
from edu_law_rag.retrieval.rule_graph.contracts import Comparator, Threshold, Unit, normalize_term
from edu_law_rag.retrieval.rule_graph.numbers import contains_value
from edu_law_rag.retrieval.rule_graph.release import RuleGraph
from edu_law_rag.workflow.rule_context import COMPARATORS, UNITS

if TYPE_CHECKING:  # grounded imports the augmentation that imports rule_context
    from edu_law_rag.workflow.grounded import GroundedDraft

MAX_CHECKS = 12
SCORE = "SCORE"
# Unit words after a number in the question, longest first.
_UNIT_WORDS: tuple[tuple[str, str], ...] = (
    ("ngày làm việc", Unit.WORKING_DAY), ("năm học", Unit.ACADEMIC_YEAR),
    ("tín chỉ", Unit.CREDIT), ("học kỳ", Unit.SEMESTER), ("phần trăm", Unit.PERCENT),
    ("%", Unit.PERCENT), ("tháng", Unit.MONTH), ("tuần", Unit.WEEK), ("ngày", Unit.DAY),
    ("tiết", Unit.PERIOD), ("giờ", Unit.HOUR), ("lần", Unit.TIMES), ("năm", Unit.YEAR),
)
_NUMBER = re.compile(r"(?<![\w,.])(\d+(?:,\d+)?)(?!\w|[,.]\d)\s*("
                     + "|".join(re.escape(w) for w, _ in _UNIT_WORDS) + r")?", re.IGNORECASE)
_SCORE_UNITS = frozenset({Unit.POINT, Unit.POINT_4, Unit.POINT_10})
# A number right after one of these restates the rule ("mức tối thiểu 14 tín chỉ"), not a fact.
_RULE_WORDS = ("tối thiểu", "tối đa", "mức", "ngưỡng", "quá", "dưới", "trên", "ít nhất", "từ")
_EXCEED = ("đã vượt", "bị vượt", "vượt quá", "vượt ngưỡng", "đã quá", "vượt mức")
_NOT_EXCEED = ("chưa vượt", "không vượt", "chưa quá", "không quá")
_ENOUGH = ("đã đủ", "đủ điều kiện", "đã đạt", "đạt mức", "đạt yêu cầu")
_NOT_ENOUGH = ("chưa đủ", "không đủ", "chưa đạt", "không đạt")


@dataclass(frozen=True)
class FactValue:
    value: float
    family: str
    text: str


@dataclass(frozen=True)
class RuleCheck:
    evidence: str
    fact: FactValue
    threshold: Threshold
    satisfied: bool

    def describe(self) -> str:
        t = self.threshold
        if t.comparator is Comparator.RANGE and t.value_max is not None:
            upper = "dưới " if _upper_exclusive(t) else ""
            bound = f"từ {_number(t.value)} đến {upper}{_number(t.value_max)}"
        else:
            bound = f"{COMPARATORS[t.comparator]} {_number(t.value)}"
        verdict = "THỎA" if self.satisfied else "KHÔNG THỎA"
        return (f"{self.fact.text} so với ngưỡng {bound} {UNITS[t.unit]} "
                f"({self.evidence}: «{t.quote.text[:160]}») → {verdict}")


def _number(value: float) -> str:
    return f"{value:g}".replace(".", ",")


def _restates_rule(question: str, start: int) -> bool:
    before = " ".join(question[max(0, start - 24):start].casefold().split())
    return any(before == w or before.endswith(" " + w) for w in _RULE_WORDS)


def question_values(question: str) -> list[FactValue]:
    """Stated facts with a unit, plus decimal scores (``2,3``).

    Years, article numbers and numbers that restate the rule itself are skipped.
    """
    found: list[FactValue] = []
    for match in _NUMBER.finditer(question):
        if _restates_rule(question, match.start()):
            continue
        raw, unit_word = match.group(1), (match.group(2) or "").casefold()
        value = float(raw.replace(",", "."))
        if unit_word:
            family = next(str(u) for w, u in _UNIT_WORDS if w == unit_word)
        elif "," in raw and value <= 10:
            family = SCORE
        else:
            continue
        found.append(FactValue(value, family, match.group(0).strip()))
    return found


def _family(unit: Unit) -> str:
    return SCORE if unit in _SCORE_UNITS else str(unit)


def _upper_exclusive(threshold: Threshold) -> bool:
    """Grade bands are written "từ 0,80 đến dưới 0,85"; the quote decides the upper bound."""
    return "đến dưới" in normalize_term(threshold.quote.text)


def holds(value: float, threshold: Threshold) -> bool:
    bound = threshold.value
    if threshold.comparator is Comparator.RANGE:
        upper = threshold.value_max if threshold.value_max is not None else bound
        return bound <= value and (value < upper if _upper_exclusive(threshold)
                                   else value <= upper)
    return {
        Comparator.GT: value > bound, Comparator.GTE: value >= bound,
        Comparator.LT: value < bound, Comparator.LTE: value <= bound,
        Comparator.EQ: abs(value - bound) < 1e-9,
    }[threshold.comparator]


def evaluate(question: str, evidence: Sequence[Evidence], graph: RuleGraph) -> list[RuleCheck]:
    facts = question_values(question)
    if not facts:
        return []
    label_of: dict[str, str] = {}
    for index, item in enumerate(evidence, 1):
        for node in (item.node_id, *item.covered_node_ids):
            label_of.setdefault(node, f"E{index}")
    names = {c.concept_id: (c.label, *c.aliases) for c in graph.vocabulary.concepts}
    asked = normalize_term(question)
    checks: list[tuple[int, int, RuleCheck]] = []
    seen: set[tuple[str, float, str]] = set()
    for node, label in label_of.items():
        for rule in graph.rules_by_node.get(node, ()):
            for threshold in rule.thresholds:
                terms = names.get(threshold.quantity, ())
                relevant = any(normalize_term(n) in asked for n in terms)
                for fact in facts:
                    key = (label, fact.value, threshold.quote.text)
                    if fact.family != _family(threshold.unit) or key in seen:
                        continue
                    seen.add(key)
                    check = RuleCheck(label, fact, threshold, holds(fact.value, threshold))
                    checks.append((0 if relevant else 1, int(label[1:]), check))
    checks.sort(key=lambda item: (item[0], item[1]))
    return [check for _, _, check in checks[:MAX_CHECKS]]


def _says(text: str, phrases: tuple[str, ...]) -> bool:
    return any(phrase in text for phrase in phrases)


def contradictions(draft: GroundedDraft, checks: Sequence[RuleCheck]) -> list[str]:
    """Claims naming a checked value and its threshold but asserting the opposite."""
    found: list[str] = []
    for index, claim in enumerate(draft.claims, 1):
        text = normalize_term(claim.text)
        for check in checks:
            bound = check.threshold.value
            if not (contains_value(claim.text, check.fact.value)
                    and contains_value(claim.text, bound)):
                continue
            above = check.fact.value > bound
            wrong = (
                (_says(text, _NOT_EXCEED) and above)
                or (not _says(text, _NOT_EXCEED) and _says(text, _EXCEED) and not above)
            )
            if check.threshold.comparator in (Comparator.GT, Comparator.GTE):
                enough = holds(check.fact.value, check.threshold)
                if _says(text, _NOT_ENOUGH):
                    wrong = wrong or enough
                elif _says(text, _ENOUGH):
                    wrong = wrong or not enough
            if wrong:
                found.append(f"Nhận định {index} trái với phép so sánh của hệ thống: "
                             f"{check.describe()}. Sửa kết luận cho khớp.")
                break
    return found

