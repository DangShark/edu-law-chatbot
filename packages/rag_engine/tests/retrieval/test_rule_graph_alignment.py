from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest
from edu_law_rag.retrieval.rule_graph import alignment as a
from edu_law_rag.retrieval.rule_graph.calls import CallLedger, OutputRejected, RuleGraphCaller
from edu_law_rag.retrieval.rule_graph.tree import TreeIndex

ROOT = Path(__file__).resolve().parents[4]
TREE = ROOT / "data/indexes/hierarchical-rag-aiteamvn-2048-v2-aligned-20261017/citation-tree.json"


@pytest.fixture(scope="module")
def tree() -> TreeIndex:
    return TreeIndex.from_citation_tree(TREE)


def clause(tree: TreeIndex, document: str, skip: int = 0) -> str:
    found = [f for f, fam in sorted(tree.families.items())
             if fam.document_id == document and tree.nodes[f].node_type == "CLAUSE"
             and len(tree.text(f).strip()) > 40]
    return found[skip]


NEWER = "node:vnu_qd_3626_2022:attached_regulation:article_23:clause_2"
OLDER = "node:vnu_qd_5115_2014:attached_regulation:article_21:clause_2"  # same rule (audit 1)
SENTENCE = "Việc rút bớt học phần chỉ được chấp nhận trong 2 tuần kể từ đầu học kỳ chính"


@pytest.fixture(scope="module")
def unit(tree: TreeIndex) -> a.AlignmentUnit:
    unrelated = clause(tree, "vnu_qd_5115_2014")
    return a.AlignmentUnit(f"{NEWER}|vnu_qd_5115_2014", NEWER, "vnu_qd_5115_2014",
                           (OLDER, unrelated))


ANCHOR = {"before": SENTENCE, "after": SENTENCE}


def head(tree: TreeIndex, family_id: str) -> str:
    return tree.text(family_id).strip()[:30].strip()


def test_candidates_are_same_level_older_and_top_k(tree: TreeIndex) -> None:
    ids = [clause(tree, d, i) for d in ("vnu_qd_3079_2010", "vnu_qd_3626_2022") for i in range(4)]
    vectors = np.eye(len(ids)) + 0.9
    units = a.alignment_units(tree, ids, vectors)
    assert units and all(u.older_document == "vnu_qd_3079_2010" for u in units)
    assert all(len(u.candidates) <= a.TOP_K for u in units)
    assert all(tree.families[c].document_id == "vnu_qd_3079_2010"
               for u in units for c in u.candidates)


def test_verbatim_match_is_accepted_and_null_means_no_counterpart(tree: TreeIndex,
                                                                 unit: a.AlignmentUnit) -> None:
    parse = a.parse_alignment(unit, tree)
    payload = {"match": "O1", "changeType": "MODIFIED", "anchor": ANCHOR, "changes": [{
        "aspect": "OTHER", "before": head(tree, unit.candidates[0]),
        "after": head(tree, unit.newer)}]}
    assert parse(json.dumps(payload)) == payload
    unchanged = {"match": "O1", "changeType": "UNCHANGED", "anchor": ANCHOR, "changes": []}
    assert parse(json.dumps(unchanged)) == unchanged
    assert parse(json.dumps({"match": None})) is None


@pytest.mark.parametrize("payload", [
    {"match": "O9", "changeType": "UNCHANGED", "changes": []},
    {"match": "O1", "changeType": "MODIFIED", "changes": [
        {"aspect": "OTHER", "before": "câu không có trong văn bản", "after": None}]},
    {"match": "O1", "changeType": "MODIFIED", "changes": []},
    {"match": "O1", "changeType": "UNCHANGED", "changes": []},  # no anchor pair
    {"match": "O2", "changeType": "UNCHANGED", "anchor": ANCHOR, "changes": []},  # unrelated
])
def test_invented_quotes_and_bad_shapes_are_rejected(tree: TreeIndex, unit: a.AlignmentUnit,
                                                     payload: dict[str, object]) -> None:
    with pytest.raises(OutputRejected):
        a.parse_alignment(unit, tree)(json.dumps(payload))


def test_extract_writes_alignment_with_provenance(tmp_path: Path, tree: TreeIndex,
                                                  unit: a.AlignmentUnit) -> None:
    class Client:
        model = "deepseek-flash"

        def complete_json(self, messages: object) -> str:
            return json.dumps({"match": "O1", "changeType": "UNCHANGED", "anchor": ANCHOR,
                               "changes": []})

    sink = tmp_path / "alignments.jsonl"
    a.extract_alignments(RuleGraphCaller(Client(), CallLedger(tmp_path)), [unit], tree, sink,
                         progress=lambda _: None)
    row = json.loads(sink.read_text("utf-8"))
    assert row["alignment"]["older"]["nodeId"] == OLDER
    assert row["alignment"]["provenance"]["ledgerId"] == "alignment-v2:000001"


def test_prompt_brackets_node_labels_and_rejects_cross_node_quotes(
        tree: TreeIndex, unit: a.AlignmentUnit) -> None:
    prompt = a.alignment_messages(unit, tree)[1].content
    assert "MỘT dòng" in prompt and "\n[" in prompt
    member = tree.families[unit.candidates[0]].member_ids[0]
    label = " / ".join(tree.nodes[member].path[-2:])
    with_label = f"{label}: {head(tree, unit.candidates[0])}"
    payload = {"match": "O1", "changeType": "MODIFIED",
               "changes": [{"aspect": "OTHER", "before": with_label, "after": None}]}
    with pytest.raises(OutputRejected):
        a.parse_alignment(unit, tree)(json.dumps(payload))


def test_similarity_ignores_renumbering_and_terminology_but_not_rule_changes() -> None:
    old = "8. Đề thi của môn học phải được lưu trữ ít nhất hai năm."
    assert a.similarity(old, "6. Đề thi của học phần phải được lưu trữ ít nhất hai năm.") == 1.0
    assert a.similarity(old, "Sinh viên được hưởng học bổng khuyến khích học tập.") < 0.5


def test_anchor_overlap_accepts_rewrites_and_rejects_unrelated_provisions() -> None:
    long = ("7. Phát huy được hiệu quả hợp tác quốc tế để hoàn thiện chương trình đào tạo và "
            "phương thức quản lý, tổ chức đào tạo, nâng cao trình độ giảng viên")
    shared, overlap = a.anchor_overlap(long, "5. Phát huy hiệu quả hợp tác quốc tế.")
    assert shared >= a.MIN_ANCHOR_SHARED and overlap == 1.0
    unrelated = a.anchor_overlap(
        "2. Sinh viên là người Việt Nam hoặc sinh viên người nước ngoài đang học tại trường "
        "đại học ngoài Đại học Quốc gia Hà Nội được chuyển về học",
        "4. Trường hợp đặc biệt, Giám đốc Đại học Quốc gia Hà Nội xem xét, quyết định.")
    assert unrelated[1] < a.MIN_ANCHOR_OVERLAP


def test_article_renumbering_does_not_count_as_a_change() -> None:
    assert a.similarity("Điều 24. Khóa học", "Điều 16. Khóa học") == 1.0


def test_short_heading_anchor_needs_only_its_own_words(tree: TreeIndex) -> None:
    older = "node:vnu_qd_3079_2010:attached_regulation:article_34"
    newer = "node:vnu_qd_3626_2022:attached_regulation:article_29"
    unit = a.AlignmentUnit(f"{newer}|vnu_qd_3079_2010", newer, "vnu_qd_3079_2010", (older,))
    payload = {"match": "O1", "changeType": "UNCHANGED", "changes": [],
               "anchor": {"before": "Điều 34. Chuyển trường", "after": "Điều 29. Chuyển trường"}}
    assert a.parse_alignment(unit, tree)(json.dumps(payload)) == payload
