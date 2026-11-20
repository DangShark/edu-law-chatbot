from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest
from edu_law_rag.retrieval.rule_graph import vocabulary as v
from edu_law_rag.retrieval.rule_graph.calls import CallLedger, OutputRejected, RuleGraphCaller
from edu_law_rag.retrieval.rule_graph.tree import TreeIndex

ROOT = Path(__file__).resolve().parents[4]
TREE = ROOT / "data/indexes/hierarchical-rag-aiteamvn-2048-v2-aligned-20261017/citation-tree.json"
UNIT = v.ArticleUnit("node:a", "vnu_qd_3626_2022",
                     "Điều 9. Cảnh báo học vụ\nSinh viên bị cảnh báo học vụ nếu điểm trung bình "
                     "chung học kỳ dưới 1,0.")


@pytest.fixture(scope="module")
def tree() -> TreeIndex:
    return TreeIndex.from_citation_tree(TREE)


def test_article_units_cover_every_article_in_reading_order(tree: TreeIndex) -> None:
    units = v.article_units(tree)
    assert len(units) == sum(n.node_type == "ARTICLE" for n in tree.nodes.values())
    first = units[0]
    assert first.text.startswith(tree.text(first.article_id).strip()[:10])


def test_terms_must_be_verbatim_and_invalid_items_are_dropped() -> None:
    parse = v.parse_terms(UNIT)
    result = parse(json.dumps({"terms": [
        {"surface": "cảnh báo học vụ", "category": "ACADEMIC_STATUS"},
        {"surface": "Cảnh báo  học vụ", "category": "ACADEMIC_STATUS"},
        {"surface": "điểm trung bình chung học kỳ", "category": "METRIC"},
        {"surface": "sinh viên", "category": "ACTOR"},
        {"surface": "học bổng", "category": "PROGRAM"},
    ]}))
    assert [t["surface"] for t in result["terms"]] == [
        "cảnh báo học vụ", "điểm trung bình chung học kỳ", "sinh viên"]
    assert result["invalid"] == 1


def test_too_many_invented_terms_reject_the_output() -> None:
    with pytest.raises(OutputRejected):
        v.parse_terms(UNIT)(json.dumps({"terms": [
            {"surface": "học bổng", "category": "PROGRAM"},
            {"surface": "sinh viên", "category": "WRONG"},
        ]}))


GROUPS = [["điểm trung bình chung tích lũy", "điểm tbc tích lũy"], ["học kỳ phụ"]]


def test_consolidation_must_assign_every_term_exactly_once() -> None:
    parse = v.parse_consolidation(GROUPS)
    ok = parse(json.dumps({"concepts": [
        {"conceptId": "gpa_cumulative", "label": "điểm trung bình chung tích lũy",
         "aliases": ["điểm TBC tích lũy"], "category": "METRIC", "generic": False},
    ], "dropped": ["học kỳ phụ"]}))
    assert ok["concepts"][0]["aliases"] == ["điểm TBC tích lũy"]
    for bad in (
        {"concepts": [{"conceptId": "gpa", "label": "điểm trung bình chung tích lũy",
                       "aliases": [], "category": "METRIC"}], "dropped": ["học kỳ phụ"]},
        {"concepts": [{"conceptId": "Bad-Id", "label": "học kỳ phụ", "aliases": [],
                       "category": "TIME_PERIOD"}], "dropped": GROUPS[0]},
        {"concepts": [{"conceptId": "x", "label": "học kỳ phụ", "aliases": ["học kỳ hè"],
                       "category": "TIME_PERIOD"}], "dropped": GROUPS[0]},
    ):
        with pytest.raises(OutputRejected):
            parse(json.dumps(bad))


def test_clustering_is_greedy_and_deterministic() -> None:
    stats = v.term_stats([
        {"articleId": "a1", "documentId": "d", "terms": [
            {"surface": "x", "category": "METRIC"}, {"surface": "y", "category": "METRIC"}]},
        {"articleId": "a2", "documentId": "d", "terms": [
            {"surface": "x", "category": "METRIC"}, {"surface": "z", "category": "METRIC"}]},
    ])
    table = {"x": [1.0, 0.0], "y": [0.99, 0.14], "z": [0.0, 1.0]}
    groups = v.cluster_terms(stats, lambda texts: np.asarray([table[t] for t in texts]))
    assert groups == [["x", "y"], ["z"]]


def test_vocabulary_flags_only_model_generic_concepts_as_stop(tree: TreeIndex) -> None:
    rows = [{"concepts": [
        {"conceptId": "student", "label": "sinh viên", "aliases": [], "category": "ACTOR",
         "generic": False},
        {"conceptId": "academic_warning", "label": "cảnh báo học vụ", "aliases": [],
         "category": "ACADEMIC_STATUS", "generic": False},
        {"conceptId": "training_unit", "label": "đơn vị đào tạo", "aliases": [],
         "category": "ACTOR", "generic": True},
    ]}]
    vocabulary, stats = v.build_vocabulary(rows, {}, tree)
    stop = {c.concept_id: c.stop for c in vocabulary.concepts}
    assert stop == {"student": False, "academic_warning": False, "training_unit": True}
    assert next(s for s in stats if s["conceptId"] == "academic_warning")["families"] > 0


def test_extract_terms_resumes_without_repeating_done_articles(tmp_path: Path) -> None:
    class Client:
        model = "deepseek-flash"
        calls = 0

        def complete_json(self, messages: object) -> str:
            Client.calls += 1
            return json.dumps({"terms": [{"surface": "cảnh báo học vụ",
                                          "category": "ACADEMIC_STATUS"}]})

    sink = tmp_path / "terms.jsonl"
    caller = RuleGraphCaller(Client(), CallLedger(tmp_path))
    v.extract_terms(caller, [UNIT], sink, progress=lambda _: None)
    v.extract_terms(caller, [UNIT], sink, progress=lambda _: None)
    assert Client.calls == 1
    assert json.loads(sink.read_text("utf-8"))["status"] == "OK"


def test_review_merges_drops_and_overrides_stop_by_known_ids_only() -> None:
    from edu_law_rag.retrieval.rule_graph.contracts import Concept, ConceptVocabulary

    candidate = ConceptVocabulary(concepts=(
        Concept(concept_id="gpa_cumulative", label="điểm trung bình chung tích lũy",
                category="METRIC", documents=("vnu_qd_3079_2010",)),
        Concept(concept_id="cumulative_gpa", label="điểm TBC tích lũy", aliases=("TBCTL",),
                category="METRIC", documents=("vnu_qd_3626_2022",)),
        Concept(concept_id="noise", label="nội dung", category="PROCESS"),
        Concept(concept_id="semester", label="học kỳ", category="TIME_PERIOD", stop=True),
    ))
    locked = v.apply_review(candidate, {
        "removeAliases": {"cumulative_gpa": ["TBCTL"]},
        "merge": [{"into": "gpa_cumulative", "from": ["cumulative_gpa"]}],
        "drop": ["noise"], "stop": {"semester": False}, "category": {"semester": "METRIC"}})
    by_id = {c.concept_id: c for c in locked.concepts}
    assert set(by_id) == {"gpa_cumulative", "semester"}
    assert by_id["gpa_cumulative"].aliases == ("điểm TBC tích lũy",)
    assert by_id["semester"].category == "METRIC"
    assert len(by_id["gpa_cumulative"].documents) == 2
    assert by_id["semester"].stop is False
    with pytest.raises(ValueError, match="unknown"):
        v.apply_review(candidate, {"drop": ["missing"]})


def test_family_hits_match_whole_words_only(tree: TreeIndex) -> None:
    assert v.term_pattern(["đơn"]).search("đơn vị đào tạo")  # a whole word, still ambiguous
    assert not v.term_pattern(["khoa"]).search("khoahọc")
    hits = v.family_hits(["cảnh báo học vụ"], tree)
    assert hits and all(len(docs) == 1 for docs in hits.values())
