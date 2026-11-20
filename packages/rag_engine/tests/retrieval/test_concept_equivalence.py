"""T164 P1 (ADR-0116): concept equivalence classes and generic-only GT-Link repair."""

from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path

import pytest
from bookindex_fixture import NEW, OLD, PROVENANCE, _quote, build_tree, nid
from edu_law_rag.retrieval.hierarchical_rag.bookindex import BookIndex
from edu_law_rag.retrieval.rule_graph import concept_equivalence as ce
from edu_law_rag.retrieval.rule_graph import gt_link_repair as gl
from edu_law_rag.retrieval.rule_graph.calls import OutputRejected
from edu_law_rag.retrieval.rule_graph.contracts import (
    ConceptVocabulary,
    RuleCard,
    VersionAlignment,
)
from edu_law_rag.retrieval.rule_graph.release import RuleGraph

CONCEPTS = [
    {"conceptId": "course_withdrawal", "label": "rút bớt học phần", "category": "PROCESS"},
    {"conceptId": "course_withdrawal_2", "label": "rút bớt môn học", "category": "PROCESS"},
    {"conceptId": "grade_f", "label": "điểm F", "category": "METRIC"},
    {"conceptId": "fail_grade", "label": "loại không đạt", "category": "ACADEMIC_STATUS",
     "aliases": ["điểm chưa đạt"]},
    {"conceptId": "retake", "label": "học lại", "category": "PROCESS"},
    {"conceptId": "this_regulation", "label": "quy chế này", "category": "DOCUMENT_ARTIFACT"},
    {"conceptId": "student", "label": "sinh viên", "category": "ACTOR", "stop": True},
]


def rule(doc: str, parts: tuple[str, ...], about: list[str], n: int = 1) -> RuleCard:
    node = nid(doc, *parts)
    return RuleCard.model_validate({
        "ruleId": f"rule:{node}:r{n}", "provision": {"nodeId": node, "documentId": doc},
        "familyNodeId": node, "ruleType": "CONDITION", "statement": _quote(node, f"x{n}"),
        "about": about, "provenance": PROVENANCE})


def graph() -> RuleGraph:
    cards = [rule(OLD, ("article_10", "clause_1"), ["course_withdrawal_2", "retake"]),
             rule(NEW, ("article_10", "clause_1"), ["course_withdrawal", "retake"]),
             rule(OLD, ("article_11", "clause_1"), ["fail_grade"]),
             rule(NEW, ("article_11", "clause_1"), ["grade_f"]),
             rule(NEW, ("article_10", "clause_2"), ["this_regulation"]),
             rule(OLD, ("article_10", "clause_2"), ["this_regulation"])]
    rules: dict[str, list[RuleCard]] = {}
    for card in cards:
        rules.setdefault(card.provision.node_id, []).append(card)
    alignments = []
    for article in ("article_10", "article_11"):
        alignments.append(VersionAlignment.model_validate({
            "alignmentId": f"al-{article}", "level": "CLAUSE",
            "older": {"nodeId": nid(OLD, article, "clause_1"), "documentId": OLD},
            "newer": {"nodeId": nid(NEW, article, "clause_1"), "documentId": NEW},
            "changeType": "UNCHANGED", "candidateSource": "t", "provenance": PROVENANCE}))
    by_node: dict[str, tuple[VersionAlignment, ...]] = {}
    for alignment in alignments:
        for side in (alignment.older, alignment.newer):
            assert side is not None
            by_node[side.node_id] = (*by_node.get(side.node_id, ()), alignment)
    vocabulary = ConceptVocabulary.model_validate({"concepts": CONCEPTS})
    return RuleGraph("lrg-test", vocabulary, {k: tuple(v) for k, v in rules.items()}, {},
                     by_node)


def test_candidates_come_from_numbered_ids_course_wording_and_aligned_provisions() -> None:
    pairs = ce.candidate_pairs(graph())
    assert pairs[("course_withdrawal", "course_withdrawal_2")] == (
        "COURSE_WORDING", "NUMBERED_ID")
    # One aligned pair holds fail_grade / grade_f apart: below MIN_ALIGNED, not a candidate.
    assert ("fail_grade", "grade_f") not in pairs
    assert all("student" not in pair for pair in pairs)  # stop concepts are never paired


def test_dense_names_add_near_pairs_above_the_floor() -> None:
    def embed(texts: Sequence[str]) -> list[list[float]]:
        return [[1.0, 0.0] if "F" in t or "không đạt" in t else [0.0, 1.0] for t in texts]

    pairs = ce.candidate_pairs(graph(), embed)
    assert "DENSE_NAMES" in pairs[("fail_grade", "grade_f")]


def unit() -> ce.PairUnit:
    return ce.PairUnit("equivalence:000",
                       (("fail_grade", "grade_f"), ("retake", "this_regulation")))


def test_parse_keeps_relations_and_maps_wrong_alias_codes_to_names() -> None:
    parse = ce.parse_pairs(unit(), graph())
    rows = parse(json.dumps({"pairs": [
        {"id": "P1", "relation": "SAME", "wrongAliases": ["A1"], "reason": "cùng nghĩa"},
        {"id": "P2", "relation": "DIFFERENT", "wrongAliases": [], "reason": "khác"}]}))
    assert rows[0] == {"a": "fail_grade", "b": "grade_f", "relation": "SAME",
                       "reason": "cùng nghĩa", "wrongAliases": [("fail_grade", "điểm chưa đạt")]}
    assert rows[1]["relation"] == "DIFFERENT"


@pytest.mark.parametrize("payload", [
    {"pairs": [{"id": "P1", "relation": "SAME", "wrongAliases": [], "reason": "x"}]},
    {"pairs": [{"id": "P1", "relation": "EQUAL", "wrongAliases": [], "reason": "x"},
               {"id": "P2", "relation": "SAME", "wrongAliases": [], "reason": "x"}]},
    {"pairs": [{"id": "P1", "relation": "SAME", "wrongAliases": ["B9"], "reason": "x"},
               {"id": "P2", "relation": "SAME", "wrongAliases": [], "reason": "x"}]},
])
def test_parse_rejects_missing_ids_unknown_relations_and_alias_codes(payload: object) -> None:
    with pytest.raises(OutputRejected):
        ce.parse_pairs(unit(), graph())(json.dumps(payload))


def test_release_joins_same_pairs_and_keeps_unsure_open_unless_decided() -> None:
    judged = [{"a": "a", "b": "b", "relation": "SAME", "wrongAliases": []},
              {"a": "b", "b": "c", "relation": "SAME", "wrongAliases": []},
              {"a": "d", "b": "e", "relation": "UNSURE", "wrongAliases": [["d", "x"]]},
              {"a": "f", "b": "g", "relation": "RELATED", "wrongAliases": []}]
    release = ce.build_release(judged)
    assert release["classes"] == [["a", "b", "c"]]
    assert [r["a"] for r in release["unsure"]] == ["d"]
    assert release["aliasRemovals"] == {"d": ["x"]}
    decided = ce.build_release(judged, {"d|e": "SAME"})
    assert decided["classes"] == [["a", "b", "c"], ["d", "e"]] and decided["unsure"] == []


def test_publish_and_load_round_trip(tmp_path: Path) -> None:
    sink = tmp_path / "raw.jsonl"
    sink.write_text(json.dumps({"unitId": "equivalence:000", "status": "OK", "pairs": [
        {"a": "course_withdrawal", "b": "course_withdrawal_2", "relation": "SAME",
         "reason": "r", "wrongAliases": [["fail_grade", "điểm chưa đạt"]]},
        {"a": "fail_grade", "b": "grade_f", "relation": "UNSURE", "reason": "r",
         "wrongAliases": []}]}) + "\n", encoding="utf-8")
    release = tmp_path / "concept-equivalence-v1-test"
    manifest = ce.publish(sink, graph(), release, {})
    assert manifest["classes"] == 1 and manifest["unsureOpen"] == 1
    loaded = ce.load_equivalence(release, graph())
    assert loaded.equivalents["course_withdrawal"] == ("course_withdrawal_2",)
    assert loaded.alias_removals == {"fail_grade": ("điểm chưa đạt",)}
    trimmed = ce.without_aliases(graph().vocabulary.concepts, loaded.alias_removals)
    assert next(c for c in trimmed if c.concept_id == "fail_grade").aliases == ()
    with pytest.raises(ValueError, match="immutable"):
        ce.publish(sink, graph(), release, {})
    ambiguous = tmp_path / "ambiguous.json"
    assert ce.write_ambiguous(sink, graph(), ambiguous) == 1
    assert json.loads(ambiguous.read_text("utf-8"))["pairs"][0]["decision"] is None


def test_generic_only_finds_provisions_whose_concepts_are_all_generic() -> None:
    index = BookIndex(build_tree(), graph())
    # "quy chế này" sits in two Articles: generic at limit 1, so clause 2 holds nothing else.
    assert gl.generic_only(index, limit=1) == [nid(NEW, "article_10", "clause_2"),
                                               nid(OLD, "article_10", "clause_2")]
    assert gl.generic_only(index) == []  # two Articles are specific at the default limit


def test_linking_one_member_links_its_whole_class_at_full_weight() -> None:
    from edu_law_rag.retrieval.hierarchical_rag import graph_anchors as ga
    from edu_law_rag.retrieval.hierarchical_rag.concept_linking import ConceptLinker

    index = BookIndex(build_tree(), graph())

    def embed(texts: Sequence[str]) -> list[list[float]]:
        return [[1.0, 0.0] for _ in texts]

    concepts = ga.ConceptIndex(index, ConceptLinker(index.graph.vocabulary.concepts), embed,
                               lambda _: [0.0, 1.0],
                               equivalents={"course_withdrawal_2": ("course_withdrawal",),
                                            "course_withdrawal": ("course_withdrawal_2",)})
    weights = concepts.link("rút bớt môn học")
    assert weights["course_withdrawal"] == weights["course_withdrawal_2"] > 0


# Revision v2 (T164, after the v1 audit 0.7091): direct links only, grounded prompt.


def test_v2_prompt_carries_located_rule_statements_and_small_batches() -> None:
    units = ce.pair_units([("a", "b")] * 7, revision="v2")
    assert [len(u.pairs) for u in units] == [5, 2] and units[0].unit_id.startswith("equivalence-v2")
    messages = ce.pair_messages(unit(), graph(), revision="v2")
    payload = json.loads(messages[1].content)["pairs"][0]
    assert messages[0].content == ce.PROMPT_V2
    assert payload["A"]["rules"] == ["[2014 Điều 11.1] x1"]  # fail_grade sits in OLD (5115/2014)


def test_v2_links_only_judged_pairs_never_their_closure(tmp_path: Path) -> None:
    sink = tmp_path / "raw.jsonl"
    sink.write_text(json.dumps({"unitId": "equivalence-v2:000", "status": "OK", "pairs": [
        {"a": "course_withdrawal", "b": "course_withdrawal_2", "relation": "SAME",
         "reason": "r", "wrongAliases": []},
        {"a": "course_withdrawal_2", "b": "retake", "relation": "SAME", "reason": "r",
         "wrongAliases": []}]}) + "\n", encoding="utf-8")
    release = tmp_path / "concept-equivalence-v2-test"
    manifest = ce.publish(sink, graph(), release, {}, revision="v2")
    assert manifest["schemaVersion"] == ce.SCHEMA_V2 and manifest["links"] == 2
    loaded = ce.load_equivalence(release, graph())
    # v1 would make course_withdrawal ⇔ retake through course_withdrawal_2; v2 does not.
    assert loaded.equivalents["course_withdrawal"] == ("course_withdrawal_2",)
    assert set(loaded.equivalents["course_withdrawal_2"]) == {"course_withdrawal", "retake"}


def test_verification_drops_rejected_links_from_the_published_release(tmp_path: Path) -> None:
    sink = tmp_path / "raw.jsonl"
    sink.write_text(json.dumps({"unitId": "equivalence-v2:000", "status": "OK", "pairs": [
        {"a": "course_withdrawal", "b": "course_withdrawal_2", "relation": "SAME",
         "reason": "r", "wrongAliases": []},
        {"a": "fail_grade", "b": "grade_f", "relation": "SAME", "reason": "r",
         "wrongAliases": []}]}) + "\n", encoding="utf-8")
    units = ce.verify_units([("fail_grade", "grade_f"),
                             ("course_withdrawal", "course_withdrawal_2")])
    parse = ce.parse_verify(units[0])
    rows = parse(json.dumps({"pairs": [{"id": "P1", "verdict": "KEEP", "reason": "cùng"},
                                       {"id": "P2", "verdict": "REJECT", "reason": "khác"}]}))
    verified = tmp_path / "verify.jsonl"
    verified.write_text(json.dumps({"unitId": units[0].unit_id, "status": "OK", "pairs": rows})
                        + "\n", encoding="utf-8")
    assert ce.rejected_by_verify(verified) == {("fail_grade", "grade_f")}
    manifest = ce.publish(sink, graph(), tmp_path / "rel", {}, revision="v2", verified=verified)
    assert manifest["links"] == 1 and manifest["verify"]["rejected"] == 1
    assert "[2014 Điều 11.1] x1" in ce.verify_messages(units[0], graph())[1].content


def test_audit_false_links_are_left_out_and_recorded(tmp_path: Path) -> None:
    sink = tmp_path / "raw.jsonl"
    sink.write_text(json.dumps({"unitId": "equivalence-v2:000", "status": "OK", "pairs": [
        {"a": "course_withdrawal", "b": "course_withdrawal_2", "relation": "SAME",
         "reason": "r", "wrongAliases": []},
        {"a": "fail_grade", "b": "grade_f", "relation": "SAME", "reason": "r",
         "wrongAliases": []}]}) + "\n", encoding="utf-8")
    sheet = tmp_path / "review.json"
    sheet.write_text(json.dumps({"course_withdrawal|course_withdrawal_2": True,
                                 "fail_grade|grade_f": False}), encoding="utf-8")
    manifest = ce.publish(sink, graph(), tmp_path / "rel", {}, revision="v2", audit=sheet)
    assert manifest["links"] == 1 and manifest["audit"]["excluded"] == ["fail_grade|grade_f"]
    assert "fail_grade" not in ce.load_equivalence(tmp_path / "rel", graph()).equivalents
    sheet.write_text(json.dumps({"fail_grade|grade_f": None}), encoding="utf-8")
    with pytest.raises(ValueError, match="unreviewed"):
        ce.publish(sink, graph(), tmp_path / "rel2", {}, revision="v2", audit=sheet)


def test_links_can_come_from_another_judgement_run_with_this_runs_alias_removals(
        tmp_path: Path) -> None:
    def sink(name: str, pair: tuple[str, str], alias: list[list[str]]) -> Path:
        path = tmp_path / name
        path.write_text(json.dumps({"unitId": "u:000", "status": "OK", "pairs": [
            {"a": pair[0], "b": pair[1], "relation": "SAME", "reason": "r",
             "wrongAliases": alias}]}) + "\n", encoding="utf-8")
        return path

    aliases = sink("v2.jsonl", ("course_withdrawal", "course_withdrawal_2"),
                   [["fail_grade", "điểm F"]])
    links = sink("v1.jsonl", ("fail_grade", "grade_f"), [["retake", "học lại"]])
    manifest = ce.publish(aliases, graph(), tmp_path / "rel", {}, revision="v2",
                          links_sink=links)
    data = json.loads((tmp_path / "rel" / ce.EQUIVALENCE).read_text("utf-8"))
    assert data["links"] == [["fail_grade", "grade_f"]]
    assert data["aliasRemovals"] == {"fail_grade": ["điểm F"]}
    assert manifest["linksSink"]["path"].endswith("v1.jsonl")
