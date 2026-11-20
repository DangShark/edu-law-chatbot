from __future__ import annotations

import json
from pathlib import Path

import pytest
from edu_law_rag.retrieval.rule_graph import release
from edu_law_rag.retrieval.rule_graph.audit_sheet import render
from edu_law_rag.retrieval.rule_graph.contracts import Concept, ConceptVocabulary, Quote
from edu_law_rag.retrieval.rule_graph.references import mentions
from edu_law_rag.retrieval.rule_graph.tree import TreeIndex

ROOT = Path(__file__).resolve().parents[4]
TREE = ROOT / "data/indexes/hierarchical-rag-aiteamvn-2048-v2-aligned-20261017/citation-tree.json"
PROVENANCE = {"model": "deepseek-flash", "promptSha256": "0" * 64, "responseSha256": "1" * 64,
              "ledgerId": "t:1"}
VOCABULARY = ConceptVocabulary(concepts=(
    Concept(concept_id="cumulative_gpa", label="điểm trung bình chung tích lũy",
            category="METRIC"),
    Concept(concept_id="rare", label="hiếm", category="METRIC"),
))
NEEDLE = "không dưới 2,00"


@pytest.fixture(scope="module")
def tree() -> TreeIndex:
    return TreeIndex.from_citation_tree(TREE)


def _quote(tree: TreeIndex, node_id: str, text: str) -> dict[str, object]:
    start = tree.text(node_id).index(text)
    return Quote(node_id=node_id, text=text, start=start,
                 end=start + len(text)).model_dump(by_alias=True)


def _rule(tree: TreeIndex, index: int, value: float = 2.0) -> dict[str, object]:
    family_id, node_id = next((f, n) for f, fam in sorted(tree.families.items())
                              for n in fam.member_ids if NEEDLE in tree.text(n))
    quote = _quote(tree, node_id, NEEDLE)
    return {"ruleId": f"rule:t:r{index}",
            "provision": {"nodeId": node_id, "documentId": tree.nodes[node_id].document_id},
            "familyNodeId": family_id, "ruleType": "THRESHOLD", "statement": quote,
            "about": ["cumulative_gpa"],
            "thresholds": [{"quantity": "cumulative_gpa", "comparator": "GTE", "value": value,
                            "unit": "POINT_4", "quote": quote}], "provenance": PROVENANCE}


def _write(path: Path, rows: list[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), "utf-8")


@pytest.fixture
def build(tmp_path: Path, tree: TreeIndex) -> Path:
    family = _rule(tree, 1)["familyNodeId"]
    _write(tmp_path / release.RULES_RAW, [
        {"familyId": family, "status": "FAILED", "rules": []},
        {"familyId": family, "status": "OK",
         "rules": [_rule(tree, 1), _rule(tree, 2), _rule(tree, 3, value=9.0)]},
    ])
    mention = mentions(tree)[0]
    _write(tmp_path / release.REFERENCES_RAW, [{
        "source": mention.source, "status": "OK", "edges": [{
            "edgeId": "ref:1", "relation": "REFERS_TO",
            "source": {"nodeId": mention.source,
                       "documentId": tree.nodes[mention.source].document_id},
            "target": {"nodeId": mention.target,
                       "documentId": tree.nodes[mention.target].document_id},
            "quote": _quote(tree, mention.source, mention.text),
            "resolution": "EXPLICIT_SAME_DOCUMENT", "provenance": PROVENANCE}]}])
    old, new = (next(f for f, fam in sorted(tree.families.items()) if fam.document_id == d
                     and tree.nodes[f].node_type == "CLAUSE")
                for d in ("vnu_qd_5115_2014", "vnu_qd_3626_2022"))
    _write(tmp_path / release.ALIGNMENTS_RAW, [{
        "unitId": "u1", "status": "OK", "alignment": {
            "alignmentId": "align:1", "level": "CLAUSE", "changeType": "UNCHANGED",
            "older": {"nodeId": old, "documentId": "vnu_qd_5115_2014"},
            "newer": {"nodeId": new, "documentId": "vnu_qd_3626_2022"},
            "candidateSource": "test", "provenance": PROVENANCE}},
        {"unitId": "u2", "status": "OK", "alignment": None}])
    return tmp_path


def test_collect_keeps_latest_rows_and_drops_invalid_records(build: Path,
                                                             tree: TreeIndex) -> None:
    staging = release.collect(build, VOCABULARY, tree)
    assert [r.rule_id for r in staging.rules] == ["rule:t:r1", "rule:t:r2"]
    assert staging.counts["rulesDropped"] == 1 and staging.counts["familiesFailed"] == 0
    assert staging.counts["alignmentUnitsNoMatch"] == 1
    assert release.apply_degree_stop(staging) == ["cumulative_gpa"]
    assert {c.concept_id: c.stop for c in staging.vocabulary.concepts} == {
        "cumulative_gpa": True, "rare": False}


def test_publish_requires_a_full_passing_audit_and_is_immutable(build: Path, tree: TreeIndex,
                                                               tmp_path: Path) -> None:
    staging = release.collect(build, VOCABULARY, tree)
    sample = release.audit_sample(staging)
    assert "## rules" in render(staging, sample, tree)
    ok = {layer: {i: "OK" for i in ids} for layer, ids in sample.items()}
    with pytest.raises(ValueError, match="misses"):
        release.publish(staging, sample, {"rules": {}}, tmp_path / "r0", {})
    failing = {**ok, "rules": {i: "WRONG" for i in sample["rules"]}}
    with pytest.raises(ValueError, match="below"):
        release.publish(staging, sample, failing, tmp_path / "r1", {})
    manifest = release.publish(staging, sample, ok, tmp_path / "r2", {"decision": "test"})
    assert manifest["counts"] == {"concepts": 2, "rules": 2, "references": 1, "alignments": 1}
    with pytest.raises(ValueError, match="immutable"):
        release.publish(staging, sample, ok, tmp_path / "r2", {})
    graph = release.load_rule_graph(tmp_path / "r2")
    node = staging.rules[0].provision.node_id
    assert len(graph.rules_by_node[node]) == 2
    assert all(r.review_status == "AUDITED_OK" for r in graph.rules_by_node[node])
    compiled = json.loads((tmp_path / "r2/graph.json").read_text("utf-8"))
    assert {n["type"] for n in compiled["nodes"]} == {"CONCEPT", "RULE", "PROVISION"}
    (tmp_path / "r2/rules.jsonl").write_text("", encoding="utf-8")
    with pytest.raises(ValueError, match="hash mismatch"):
        release.load_rule_graph(tmp_path / "r2")
