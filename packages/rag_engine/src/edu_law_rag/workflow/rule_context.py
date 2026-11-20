"""Rule-graph block for HierarchicalRAG-routed answers (ADR-0104 decision 6, schema §9).

Built deterministically from a verified Legal Rule Graph release and only for nodes
inside the selected evidence, always referenced by evidence label. It restates
structure that the quoted Tree text already contains (thresholds, conditions,
exceptions, version changes); the evidence text stays the source of truth.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from edu_law_rag.retrieval.contracts import Evidence
from edu_law_rag.retrieval.rule_graph.contracts import Comparator, RuleCard, Unit
from edu_law_rag.retrieval.rule_graph.release import RuleGraph

MAX_RULE_CARDS = 24
MAX_DIFF_ROWS = 12
MAX_REFERENCES = 12
MAX_QUOTE_CHARACTERS = 300
COMPARATORS = {Comparator.GT: ">", Comparator.GTE: "≥", Comparator.LT: "<",
               Comparator.LTE: "≤", Comparator.EQ: "=", Comparator.RANGE: "từ … đến"}
UNITS = {Unit.CREDIT: "tín chỉ", Unit.POINT_10: "thang 10", Unit.POINT_4: "thang 4",
         Unit.PERCENT: "%", Unit.SEMESTER: "học kỳ", Unit.ACADEMIC_YEAR: "năm học",
         Unit.YEAR: "năm", Unit.MONTH: "tháng", Unit.WEEK: "tuần", Unit.DAY: "ngày",
         Unit.WORKING_DAY: "ngày làm việc", Unit.TIMES: "lần", Unit.STUDENTS: "sinh viên",
         Unit.COUNT: "đơn vị", Unit.PERIOD: "tiết", Unit.POINT: "điểm",
         Unit.HOUR: "giờ"}


def _clip(text: str) -> str:
    if len(text) <= MAX_QUOTE_CHARACTERS:
        return text
    return text[:MAX_QUOTE_CHARACTERS].rsplit(" ", 1)[0] + " …"


def _number(value: float) -> str:
    return f"{value:g}".replace(".", ",")


def _year(document_id: str) -> str:
    return document_id[-4:]


def _card(rule: RuleCard, label: str, names: dict[str, str]) -> dict[str, Any]:
    card: dict[str, Any] = {"evidence": label, "type": rule.rule_type.value,
                            "statement": _clip(rule.statement.text)}
    if rule.subject is not None:
        card["subject"] = _clip(rule.subject.quote.text)
    if rule.conditions:
        card["conditions"] = [
            ("KHÔNG: " if c.polarity.value == "FORBIDDEN" else "") + _clip(c.quote.text)
            for c in rule.conditions]
    if rule.thresholds:
        card["thresholds"] = [{
            "quantity": names.get(t.quantity, t.quantity),
            "comparator": COMPARATORS[t.comparator],
            "value": _number(t.value) + ("" if t.value_max is None
                                         else f" – {_number(t.value_max)}"),
            "unit": UNITS[t.unit], "quote": _clip(t.quote.text)} for t in rule.thresholds]
    if rule.consequence is not None:
        card["consequence"] = _clip(rule.consequence.quote.text)
    if rule.exceptions:
        card["exceptions"] = [_clip(e.quote.text) for e in rule.exceptions]
    if rule.authority is not None:
        card["authority"] = _clip(rule.authority.quote.text)
    if rule.deadline is not None:
        card["deadline"] = _clip(rule.deadline.quote.text)
    return card


def build_rule_context(evidence: Sequence[Evidence], graph: RuleGraph) -> dict[str, Any]:
    label_of: dict[str, str] = {}
    for index, item in enumerate(evidence, 1):
        for node in (item.node_id, *item.covered_node_ids):
            label_of.setdefault(node, f"E{index}")
    names = {c.concept_id: c.label for c in graph.vocabulary.concepts}
    cards: list[dict[str, Any]] = []
    seen: set[str] = set()
    for node, label in sorted(label_of.items(), key=lambda kv: (int(kv[1][1:]), kv[0])):
        for rule in graph.rules_by_node.get(node, ()):
            if rule.rule_id not in seen and len(cards) < MAX_RULE_CARDS:
                seen.add(rule.rule_id)
                cards.append(_card(rule, label, names))
    diffs: list[tuple[int, dict[str, Any]]] = []
    seen_alignments: set[str] = set()
    references: list[tuple[int, dict[str, Any]]] = []
    seen_references: set[str] = set()
    for node in label_of:
        for alignment in graph.alignments_by_node.get(node, ()):
            older, newer = alignment.older, alignment.newer
            if (alignment.alignment_id in seen_alignments or older is None or newer is None
                    or older.node_id not in label_of or newer.node_id not in label_of):
                continue
            seen_alignments.add(alignment.alignment_id)
            row: dict[str, Any] = {
                "older": f"{label_of[older.node_id]} ({_year(older.document_id)})",
                "newer": f"{label_of[newer.node_id]} ({_year(newer.document_id)})",
                "change": alignment.change_type.value}
            if alignment.changes:
                row["aspects"] = [{"aspect": c.aspect.value,
                                   "before": _clip(c.before.text) if c.before else None,
                                   "after": _clip(c.after.text) if c.after else None}
                                  for c in alignment.changes]
            diffs.append((int(label_of[older.node_id][1:]), row))
        for edge in graph.references_by_node.get(node, ()):
            if edge.edge_id in seen_references or edge.source.node_id not in label_of:
                continue
            seen_references.add(edge.edge_id)
            target = label_of.get(edge.target.node_id, "(không có trong evidence)")
            references.append((int(label_of[edge.source.node_id][1:]), {
                "from": label_of[edge.source.node_id], "to": target,
                "relation": edge.relation.value}))
    result: dict[str, Any] = {}
    if cards:
        result["ruleCards"] = cards
    if diffs:
        result["versionDiff"] = [row for _, row in sorted(diffs, key=lambda x: x[0])][
            :MAX_DIFF_ROWS]
    if references:
        result["references"] = [row for _, row in sorted(references, key=lambda x: x[0])][
            :MAX_REFERENCES]
    return result


RULE_GRAPH_INSTRUCTIONS = """
THẺ QUY TẮC (ruleGraph): do hệ thống dựng tất định từ graph quy tắc đã kiểm; chỉ là cấu trúc
giúp suy luận, không phải căn cứ. Căn cứ và trích dẫn vẫn là text của evidence; nếu ruleGraph
khác text thì theo text.
- ruleCards: quy tắc của từng evidence (statement, chủ thể, điều kiện, ngưỡng có so sánh và đơn
  vị, hệ quả, ngoại lệ, thẩm quyền, thời hạn). Khi áp dụng vào tình huống, đối chiếu từng điều
  kiện và từng ngưỡng với dữ kiện; nêu rõ ngưỡng (≥, <, …) và đơn vị; kiểm ngoại lệ trước khi
  kết luận.
- versionDiff: cặp evidence là cùng quy định ở hai phiên bản; change = UNCHANGED/MODIFIED/
  SPLIT/MERGED; aspects nêu trích đoạn trước/sau. Khi so sánh, nêu đúng phiên bản và điểm đổi.
- references: dẫn chiếu/ngoại lệ giữa các evidence; đích "(không có trong evidence)" thì không
  được tự suy nội dung."""


RULE_CHECK_INSTRUCTIONS = """
PHÉP SO SÁNH NGƯỠNG (ruleChecks): hệ thống đã so tất định từng giá trị trong câu hỏi với các
ngưỡng trong quy chế của evidence (≥, >, <, ≤, khoảng) và ghi THỎA/KHÔNG THỎA. Khi kết luận dùng
một ngưỡng có trong ruleChecks, kết luận phải khớp kết quả đó (ví dụ "quá 24" với 24 là KHÔNG
THỎA). Phép so sánh không liên quan tới câu hỏi thì bỏ qua; căn cứ vẫn là text của evidence."""
