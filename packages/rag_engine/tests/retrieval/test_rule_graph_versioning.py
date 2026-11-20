"""ADR-0112 L4: version edges with two axes (T161A) on real Tree pairs."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from edu_law_rag.retrieval.rule_graph import versioning as v
from edu_law_rag.retrieval.rule_graph.calls import OutputRejected
from edu_law_rag.retrieval.rule_graph.contracts_v2 import (
    NormativeLabel,
    RewordReason,
    StructureLabel,
    VersionEdge,
    aggregate_normative,
)
from edu_law_rag.retrieval.rule_graph.tree import TreeIndex

ROOT = Path(__file__).resolve().parents[4]
TREE = ROOT / "data/indexes/hierarchical-rag-aiteamvn-2048-v2-aligned-20261017/citation-tree.json"
D10, D14, D22 = "vnu_qd_3079_2010", "vnu_qd_5115_2014", "vnu_qd_3626_2022"


def n(doc: str, path: str) -> str:
    return f"node:{doc}:attached_regulation:{path}"


PAIRS = frozenset({(n(D14, "article_44"), n(D22, "article_47")),
                   (n(D14, "article_20"), n(D22, "article_21")),
                   (n(D14, "article_38"), n(D22, "article_41")),
                   (n(D10, "article_29"), n(D14, "article_21"))})


@pytest.fixture(scope="module")
def tree() -> TreeIndex:
    return TreeIndex.from_citation_tree(TREE)


def text(tree: TreeIndex, node: str) -> str:
    return v._family_text(tree, node)


def test_surface_rules_separate_identical_reworded_and_amended(tree: TreeIndex) -> None:
    identical = v.classify_surface(text(tree, n(D10, "article_10:clause_2")),
                                   text(tree, n(D14, "article_11:clause_2")))
    assert identical == v.SurfaceMatch(NormativeLabel.IDENTICAL, ())
    terms = v.classify_surface(text(tree, n(D10, "article_25:clause_5")),
                               text(tree, n(D14, "article_17:clause_6")))
    assert terms == v.SurfaceMatch(NormativeLabel.REWORDED, (RewordReason.TERMINOLOGY,))
    renumbered = v.classify_surface(tree.text(n(D14, "article_41:clause_2:point_b")),
                                    tree.text(n(D22, "article_44:clause_2:point_b")))
    assert renumbered is not None
    assert RewordReason.REFERENCE_RENUMBER in renumbered.reasons
    # 4 weeks -> 2 weeks is a rule change; surface steps must not hide it.
    assert v.classify_surface(text(tree, n(D10, "article_29:clause_2")),
                              text(tree, n(D14, "article_21:clause_2"))) is None


def test_reference_numbers_are_not_rule_numbers() -> None:
    assert not v.numbers_differ("theo khoản 1, Điều 16", "theo khoản 1, Điều 17")
    assert v.numbers_differ("chậm nhất 4 tuần", "trong 2 tuần")


def test_structure_axis_from_article_map_and_numbers(tree: TreeIndex) -> None:
    same = v.structure_of(tree, n(D14, "article_44:clause_7"), n(D22, "article_47:clause_7"), PAIRS)
    assert same is StructureLabel.SAME_SLOT
    renumbered = v.structure_of(tree, n(D14, "article_20:clause_7"),
                                n(D22, "article_21:clause_6"), PAIRS)
    assert renumbered is StructureLabel.RENUMBERED
    # 2014 Article 20 clause 6 became its own Article 22 in 2022 (T160 appendix B).
    moved = v.structure_of(tree, n(D14, "article_20:clause_6"), n(D22, "article_22:clause_1"),
                           PAIRS)
    assert moved is StructureLabel.MOVED


def unit(older: str, newer: str, extra: tuple[str, ...] = ()) -> v.VersionUnit:
    return v.VersionUnit(f"{newer}|{older.split(':')[1]}", newer, older.split(":")[1],
                         (older, *extra))


def payload(normative: str, changes: list[dict], anchor: tuple[str, str],
            **extra: object) -> str:
    return json.dumps({"match": "O1", "match2": None, "normative": normative,
                       "rewordReasons": [], "delegated": False,
                       "anchor": {"before": anchor[0], "after": anchor[1]},
                       "changes": changes, **extra}, ensure_ascii=False)


SENTENCE = "Những sinh viên có kết quả học tập toàn khóa đạt hạng xuất sắc hoặc giỏi"


def test_amended_with_verbatim_change_is_accepted(tree: TreeIndex) -> None:
    u = unit(n(D14, "article_44:clause_7"), n(D22, "article_47:clause_7"))
    content = payload("AMENDED", [{
        "aspect": "CONDITION", "direction": "ADDED_ITEM", "before": None,
        "after": "khối lượng của các học phần phải học lại vượt quá 5% so với tổng số tín chỉ "
                 "quy định cho toàn chương trình"}], (SENTENCE, SENTENCE))
    parsed = v.parse_version(u, tree, PAIRS)(content)
    assert parsed is not None
    [edge] = v.model_edges(parsed, u, tree, PAIRS, v.PENDING)
    assert edge.structure is StructureLabel.SAME_SLOT
    assert edge.normative is NormativeLabel.AMENDED and edge.changes[0].after is not None


def test_reworded_is_refused_when_numbers_differ(tree: TreeIndex) -> None:
    u = unit(n(D10, "article_29:clause_2"), n(D14, "article_21:clause_2"))
    anchor = ("và được trả lại học phí", "và được trả lại học phí")
    with pytest.raises(OutputRejected, match="con số"):
        v.parse_version(u, tree, PAIRS)(payload("REWORDED", [], anchor,
                                                rewordReasons=["STYLE"]))


def test_paraphrased_quote_and_unsupported_delegation_are_refused(tree: TreeIndex) -> None:
    u = unit(n(D14, "article_44:clause_7"), n(D22, "article_47:clause_7"))
    bad_quote = payload("AMENDED", [{"aspect": "CONDITION", "direction": "ADDED_ITEM",
                                     "before": None, "after": "học lại quá năm phần trăm"}],
                        (SENTENCE, SENTENCE))
    with pytest.raises(OutputRejected, match="nguyên văn"):
        v.parse_version(u, tree, PAIRS)(bad_quote)
    delegated = payload("AMENDED", [{"aspect": "CONDITION", "direction": "ADDED_ITEM",
                                     "before": None, "after": "trong thời gian học"}],
                        (SENTENCE, SENTENCE), delegated=True)
    with pytest.raises(OutputRejected, match="delegated"):
        v.parse_version(u, tree, PAIRS)(delegated)


def test_points_are_derived_inside_a_clause_pair(tree: TreeIndex) -> None:
    # 2022 inserted the pass-only grade P as point b of Article 41 clause 2 (T160 §6.2).
    u = unit(n(D14, "article_38:clause_2"), n(D22, "article_41:clause_2"))
    content = payload("AMENDED", [{
        "aspect": "ENUMERATION", "direction": "ADDED_ITEM", "before": None,
        "after": "P: từ 5,0 trở lên"}], ("Điểm học phần là tổng của điểm đánh giá bộ phận",
                                          "Điểm học phần là tổng của điểm đánh giá bộ phận"))
    parsed = v.parse_version(u, tree, PAIRS)(content)
    assert parsed is not None
    [edge] = v.model_edges(parsed, u, tree, PAIRS, v.PENDING)
    points = v.derive_points(edge, tree)
    p_point = n(D22, "article_41:clause_2:point_b")
    touched = [p for p in points if p.newer is not None and p.newer.node_id == p_point]
    assert touched and touched[0].structure in (StructureLabel.ADDED, StructureLabel.SAME_SLOT,
                                                StructureLabel.RENUMBERED)
    assert all(p.derived and p.level.value == "POINT" for p in points)
    assert {p.structure for p in points} & {StructureLabel.ADDED, StructureLabel.RENUMBERED}


def edge(older: str | None, newer: str | None, structure: StructureLabel,
         normative: NormativeLabel | None, **extra: object) -> VersionEdge:
    docs = {D10, D14, D22}
    data: dict = {"edgeId": f"e:{older}:{newer}", "level": "CLAUSE", "structure": structure,
                  "normative": normative, "derived": True, "candidateSource": "test", **extra}
    if older:
        data["older"] = {"nodeId": older, "documentId": next(d for d in docs if d in older)}
    if newer:
        data["newer"] = {"nodeId": newer, "documentId": next(d for d in docs if d in newer)}
    if structure is StructureLabel.ADDED:
        data.setdefault("counterpartDocument", D14)
    if structure is StructureLabel.REMOVED:
        data.setdefault("counterpartDocument", D22)
    if normative is NormativeLabel.REWORDED:
        data.setdefault("rewordReasons", ["STYLE"])
    return VersionEdge.model_validate(data)


def test_article_label_aggregates_children_unlike_v1(tree: TreeIndex) -> None:
    a, b = n(D14, "article_44"), n(D22, "article_47")
    clauses = [edge(f"{a}:clause_4", f"{b}:clause_4", StructureLabel.SAME_SLOT,
                    NormativeLabel.IDENTICAL)]
    assert v.article_summary(clauses, tree, a, b).normative is NormativeLabel.IDENTICAL
    amended = VersionEdge.model_validate({
        "edgeId": "x", "level": "CLAUSE", "older": {"nodeId": f"{a}:clause_7", "documentId": D14},
        "newer": {"nodeId": f"{b}:clause_7", "documentId": D22}, "structure": "SAME_SLOT",
        "normative": "AMENDED", "derived": True, "candidateSource": "test",
        "changes": [{"aspect": "CONDITION", "direction": "REPLACED",
                     "before": {"nodeId": f"{a}:clause_7", "text": "7.", "start": 0, "end": 2}}]})
    assert v.article_summary([*clauses, amended], tree, a, b).normative is NormativeLabel.AMENDED
    added = edge(None, f"{b}:clause_9", StructureLabel.ADDED, None)
    assert aggregate_normative([clauses[0], added]) is NormativeLabel.AMENDED


def test_failed_units_leave_gaps_instead_of_guessed_labels(tree: TreeIndex) -> None:
    newer, older = n(D22, "article_47:clause_7"), n(D14, "article_44:clause_7")
    families = [newer, older]
    failed = {f"{newer}|{D14}": [older]}
    out = v.unpaired_edges(tree, families, [], failed)
    assert not any(e.newer is not None and e.newer.node_id == newer and e.structure is
                   StructureLabel.ADDED and e.edge_id == v._edge_id(f"none:{D14}", newer)
                   for e in out)
    assert not any(e.older is not None and e.older.node_id == older
                   and e.structure is StructureLabel.REMOVED
                   and e.edge_id == v._edge_id(older, f"none:{D22}") for e in out)


def test_contract_rejects_inconsistent_labels() -> None:
    with pytest.raises(ValueError, match="AMENDED needs"):
        edge(n(D14, "article_44:clause_7"), n(D22, "article_47:clause_7"),
             StructureLabel.SAME_SLOT, NormativeLabel.AMENDED)
    with pytest.raises(ValueError, match="no normative"):
        edge(None, n(D22, "article_47:clause_7"), StructureLabel.ADDED, NormativeLabel.IDENTICAL)
    with pytest.raises(ValueError, match="counterpart regulation"):
        edge(None, n(D22, "article_47:clause_7"), StructureLabel.ADDED, None,
             counterpartDocument=None)
    with pytest.raises(ValueError, match="earlier regulation"):
        edge(None, n(D14, "article_44:clause_7"), StructureLabel.ADDED, None,
             counterpartDocument=D22)
    with pytest.raises(ValueError, match="REWORDED needs"):
        edge(n(D14, "article_44:clause_7"), n(D22, "article_47:clause_7"),
             StructureLabel.SAME_SLOT, NormativeLabel.REWORDED, rewordReasons=[])


class _NoMatchCaller:
    """Answers every unit with ``match: null`` (no counterpart); counts calls, no network."""

    def __init__(self) -> None:
        self.calls = 0
        self.units: list[str] = []

    def call(self, stage: str, unit_id: str, messages: object, parse: object) -> object:
        self.calls += 1
        self.units.append(unit_id)
        return None, None


def test_retry_failed_reruns_only_failed_units(tree: TreeIndex, tmp_path: Path) -> None:
    newer = n(D22, "article_47:clause_7")
    failed = v.VersionUnit(f"{newer}|{D14}", newer, D14, (n(D14, "article_44:clause_7"),))
    done = v.VersionUnit(f"{newer}|{D10}", newer, D10, ())
    sink = tmp_path / "versions-raw.jsonl"
    sink.write_text(json.dumps({"unitId": failed.unit_id, "status": "FAILED", "edges": []}) + "\n"
                    + json.dumps({"unitId": done.unit_id, "status": "OK", "edges": []}) + "\n",
                    encoding="utf-8")
    caller = _NoMatchCaller()
    v.extract_versions(caller, [failed, done], tree, PAIRS, sink, cap=5,  # type: ignore[arg-type]
                       progress=lambda _: None)
    assert caller.units == []
    v.extract_versions(caller, [failed, done], tree, PAIRS, sink, cap=5,  # type: ignore[arg-type]
                       retry_failed=True, progress=lambda _: None)
    assert caller.units == [failed.unit_id]
    rows = [json.loads(x) for x in sink.read_text("utf-8").splitlines()]
    assert rows[-1]["unitId"] == failed.unit_id and rows[-1]["status"] == "OK"
