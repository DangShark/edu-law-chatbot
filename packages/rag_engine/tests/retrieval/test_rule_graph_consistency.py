"""Regression tests for the error classes found by the first T150F audit (real Tree nodes)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from edu_law_rag.retrieval.rule_graph.consistency import consistency_errors
from edu_law_rag.retrieval.rule_graph.contracts import (
    Concept,
    ConceptVocabulary,
    Quote,
    RuleCard,
)
from edu_law_rag.retrieval.rule_graph.tree import TreeIndex

ROOT = Path(__file__).resolve().parents[4]
TREE = ROOT / "data/indexes/hierarchical-rag-aiteamvn-2048-v2-aligned-20261017/citation-tree.json"
VOCABULARY = ConceptVocabulary(concepts=(
    Concept(concept_id="student", label="sinh viên", category="ACTOR"),
    Concept(concept_id="bonus_points", label="điểm thưởng", category="METRIC"),
    Concept(concept_id="self_study_period", label="tiết tự học", category="METRIC"),
    Concept(concept_id="credit_count", label="số tín chỉ", category="METRIC"),
))
PROVENANCE = {"model": "deepseek-flash", "promptSha256": "0" * 64, "responseSha256": "1" * 64,
              "ledgerId": "t:1"}
P2010 = "node:vnu_qd_3079_2010:attached_regulation:"
P2022 = "node:vnu_qd_3626_2022:attached_regulation:"


@pytest.fixture(scope="module")
def tree() -> TreeIndex:
    return TreeIndex.from_citation_tree(TREE)


def quote(tree: TreeIndex, node: str, text: str) -> dict[str, Any]:
    source = tree.text(node)
    start = source.index(text)
    return Quote(node_id=node, text=text, start=start, end=start + len(text)).model_dump(
        by_alias=True)


def card(tree: TreeIndex, node: str, statement: str, **fields: Any) -> RuleCard:
    return RuleCard.model_validate({
        "ruleId": "rule:t:r1", "provision": {"nodeId": node,
                                             "documentId": tree.nodes[node].document_id},
        "familyNodeId": tree.family_of[node], "ruleType": "THRESHOLD",
        "statement": quote(tree, node, statement), "provenance": PROVENANCE, **fields})


def errors(tree: TreeIndex, rule: RuleCard) -> list[str]:
    return consistency_errors(rule, tree, VOCABULARY)


def test_subject_quote_must_name_the_subject(tree: TreeIndex) -> None:
    node = P2010 + "article_20:clause_2:point_d"
    text = "Có đủ khả năng tài chính đảm bảo học tập và sinh hoạt."
    wrong = card(tree, node, text, subject={"conceptIds": ["student"], "quote": quote(
        tree, node, "Có đủ khả năng tài chính đảm bảo học tập và sinh hoạt")})
    assert any("subject.quote" in e for e in errors(tree, wrong))


def test_score_scale_must_be_stated_or_fixed_by_the_quantity(tree: TreeIndex) -> None:
    node = P2010 + "article_37:clause_2:point_a"
    row = "Giải nhì | 0,15 điểm"
    threshold = {"quantity": "bonus_points", "comparator": "EQ", "value": 0.15,
                 "quote": quote(tree, node, "0,15 điểm")}
    ten = card(tree, node, row, thresholds=[{**threshold, "unit": "POINT_10"}])
    assert any("POINT_10" in e for e in errors(tree, ten))
    assert errors(tree, card(tree, node, row, thresholds=[{**threshold, "unit": "POINT"}])) == []


def test_unit_must_be_named_by_the_quote(tree: TreeIndex) -> None:
    node = P2022 + "article_4:clause_3:point_c"
    text = "Một giờ tín chỉ tự học bắt buộc bằng 3 tiết tự học bắt buộc"
    threshold = {"quantity": "self_study_period", "comparator": "EQ", "value": 3,
                 "quote": quote(tree, node, "bằng 3 tiết tự học bắt buộc")}
    credit = card(tree, node, text, thresholds=[{**threshold, "unit": "CREDIT"}])
    assert any("CREDIT" in e for e in errors(tree, credit))
    period = card(tree, node, text, thresholds=[{**threshold, "unit": "PERIOD"}])
    assert errors(tree, period) == []


def test_deadline_anchor_must_match_the_quote(tree: TreeIndex) -> None:
    node = P2010 + "article_43:clause_3"
    text = "Lịch thi của kỳ thi chính phải được thông báo trước ít nhất 1 tháng"
    deadline = {"value": 1, "unit": "MONTH", "quote": quote(tree, node, text)}
    semester = card(tree, node, text, deadline={**deadline, "anchor": "BEFORE_SEMESTER"})
    assert any("anchor" in e for e in errors(tree, semester))
    exam = card(tree, node, text, deadline={**deadline, "anchor": "BEFORE_EXAM"})
    assert errors(tree, exam) == []


def test_parenthetical_is_not_an_exception(tree: TreeIndex) -> None:
    node = P2022 + "article_50:clause_3:point_b"
    text = tree.text(node).strip()
    rule = card(tree, node, text, exceptions=[{"quote": quote(tree, node, "(nếu có)")}])
    assert any("exception" in e for e in errors(tree, rule))


def test_multi_column_table_rows_are_whole_and_carry_no_threshold(tree: TreeIndex) -> None:
    node = P2022 + "article_17:clause_2"
    cell = "Năm thứ nhất"
    row = "Năm thứ nhất | Dưới 35 tín chỉ | Dưới 40 tín chỉ | Dưới 45 tín chỉ"
    assert any("cả hàng" in e for e in errors(tree, card(tree, node, cell)))
    with_threshold = card(tree, node, row, thresholds=[{
        "quantity": "credit_count", "comparator": "LT", "value": 40, "unit": "CREDIT",
        "quote": quote(tree, node, "Dưới 40 tín chỉ")}])
    assert any("nhiều cột" in e for e in errors(tree, with_threshold))
    assert errors(tree, card(tree, node, row)) == []


def test_terse_subject_inside_the_concept_term_is_accepted(tree: TreeIndex) -> None:
    vocabulary = ConceptVocabulary(concepts=(
        Concept(concept_id="training_unit", label="đơn vị đào tạo", category="ACTOR"),))
    node = P2010 + "article_36:clause_1:point_a"
    text = tree.text(node).strip()
    terse = "đơn vị"  # the clause says "của đơn vị", meaning the training unit
    rule = card(tree, node, text, subject={"conceptIds": ["training_unit"],
                                           "quote": quote(tree, node, terse)})
    assert consistency_errors(rule, tree, vocabulary) == []


def test_after_a_test_counts_as_an_exam_anchor(tree: TreeIndex) -> None:
    node = P2022 + "article_38:clause_1"
    text = tree.text(node)
    span = "kể từ sau ngày kiểm tra"
    LIMIT = "chậm nhất 7 ngày làm việc kể từ sau ngày kiểm tra"  # noqa: N806
    if LIMIT not in text:
        pytest.skip("node wording changed")
    rule = card(tree, node, span, deadline={"value": 7, "unit": "WORKING_DAY",
                                            "anchor": "AFTER_EXAM",
                                            "quote": quote(tree, node, LIMIT)})
    assert not any("anchor" in e for e in errors(tree, rule))
