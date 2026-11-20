"""ADR-0112 release v2: collect re-validates, the audit gates publish, the release is immutable."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from edu_law_rag.retrieval.rule_graph import release_v2
from edu_law_rag.retrieval.rule_graph.contracts import Provenance
from edu_law_rag.retrieval.rule_graph.contracts_v2 import (
    ConceptRelation,
    ConceptRelationKind,
    RuleLink,
    RuleLinkKind,
)
from edu_law_rag.retrieval.rule_graph.release import RuleGraph, load_rule_graph
from edu_law_rag.retrieval.rule_graph.rules import locate
from edu_law_rag.retrieval.rule_graph.tree import TreeIndex

ROOT = Path(__file__).resolve().parents[4]
TREE = ROOT / "data/indexes/hierarchical-rag-aiteamvn-2048-v2-aligned-20261017/citation-tree.json"
PARENT = ROOT / "data/indexes/legal-rule-graph-v1-20261018"
D14, D22 = "vnu_qd_5115_2014", "vnu_qd_3626_2022"
F_RETAKE = f"node:{D22}:attached_regulation:article_21:clause_4:point_a"
DOWNGRADE = f"node:{D22}:attached_regulation:article_47:clause_7"
PROV = Provenance(model="test", prompt_sha256="0" * 64, response_sha256="0" * 64, ledger_id="t")


@pytest.fixture(scope="module")
def tree() -> TreeIndex:
    return TreeIndex.from_citation_tree(TREE)


@pytest.fixture(scope="module")
def graph() -> RuleGraph:
    return load_rule_graph(PARENT)


def relation(rid: str, source: str, target: str,
             kind: ConceptRelationKind = ConceptRelationKind.NARROWER) -> dict:
    return ConceptRelation(relation_id=rid, kind=kind, source=source, target=target,
                           candidate_source="test", provenance=PROV).model_dump(
                               mode="json", by_alias=True)


def link(tree: TreeIndex, graph: RuleGraph, shift: int) -> dict:
    """A TRIGGERS link F → hạ hạng; ``shift`` moves the target span off the source text."""
    source_quote = locate("nếu bị điểm F, sinh viên phải đăng ký học lại học phần đó",
                          [F_RETAKE], tree)
    target_quote = locate("khối lượng của các học phần phải học lại vượt quá 5%",
                          [DOWNGRADE], tree)
    assert source_quote is not None and target_quote is not None
    target_quote = target_quote.model_copy(
        update={"start": target_quote.start + shift, "end": target_quote.end + shift})
    source_rule = graph.rules_by_node[F_RETAKE][0]
    target_rule = graph.rules_by_node[DOWNGRADE][0]
    return RuleLink(
        link_id=f"rlink:{shift}", kind=RuleLinkKind.TRIGGERS,
        source_rule_id=source_rule.rule_id, target_rule_id=target_rule.rule_id,
        source=source_rule.provision, target=target_rule.provision, source_quote=source_quote,
        target_quote=target_quote, candidate_source="test", provenance=PROV,
    ).model_dump(mode="json", by_alias=True)


def write_rows(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), "utf-8")


@pytest.fixture()
def build(tmp_path: Path, tree: TreeIndex, graph: RuleGraph) -> Path:
    write_rows(tmp_path / release_v2.RELATIONS_RAW, [
        {"batchId": "b1", "status": "OK", "relations": [
            relation("r1", "alpha_concept", "beta_concept"),
            relation("r2", "beta_concept", "alpha_concept"),
            relation("r3", "course_retake_registration", "retake_course",
                     ConceptRelationKind.RELATED_PROCESS)]},
        {"batchId": "b2", "status": "FAILED", "relations": []}])
    good, bad = link(tree, graph, 0), link(tree, graph, 1)
    write_rows(tmp_path / release_v2.CHAINS_RAW, [
        {"unitId": "u1", "status": "OK", "links": [good, bad]}])
    write_rows(tmp_path / release_v2.VERSIONS_RAW, [])
    return tmp_path


def test_collect_revalidates_and_counts_instead_of_fixing(build: Path, tree: TreeIndex) -> None:
    families = [DOWNGRADE]
    staging = release_v2.collect(build, tree, families)
    assert {r.relation_id for r in staging.relations} == {"r1", "r3"}
    assert staging.counts["narrowerCyclesDropped"] == 1
    assert staging.counts["ontologyBatchesFailed"] == 1
    assert [x.target_quote.text for x in staging.links] == [
        "khối lượng của các học phần phải học lại vượt quá 5%"]
    assert staging.counts["ruleLinksDropped"] == 1
    # No version rows: the 2022 family is ADDED towards 2010 and 2014, never silently skipped.
    assert {(e.structure.value, e.counterpart_document) for e in staging.edges} == {
        ("ADDED", "vnu_qd_3079_2010"), ("ADDED", D14)}


def test_audit_sample_is_seeded_and_stratified(build: Path, tree: TreeIndex) -> None:
    staging = release_v2.collect(build, tree, [DOWNGRADE])
    sample = release_v2.audit_sample(staging)
    assert sample == release_v2.audit_sample(staging)
    assert sample["l2"] == ["r1", "r3"] and len(sample["l3"]) == 1 and sample["l4"] == []
    with pytest.raises(ValueError, match="missing"):
        release_v2.precision(sample, {"l2": {"r1": "OK"}})


def test_publish_refuses_low_precision_and_drops_wrong_records(
        build: Path, tree: TreeIndex, tmp_path: Path) -> None:
    staging = release_v2.collect(build, tree, [DOWNGRADE])
    sample = release_v2.audit_sample(staging)
    [link_id] = sample["l3"]
    destination = tmp_path / "out" / "legal-rule-graph-v2-test"
    low = {"l2": {"r1": "WRONG", "r3": "OK"}, "l3": {link_id: "OK"}}
    with pytest.raises(ValueError, match="G0\\(c\\)"):
        release_v2.publish(staging, sample, low, PARENT, destination, {})
    assert not destination.exists()
    review = {"l2": {"r1": "OK", "r3": "OK"}, "l3": {link_id: "OK"}}
    manifest = release_v2.publish(staging, sample, review, PARENT, destination,
                                  {"model": "test"})
    assert manifest["schemaVersion"] == "legal-rule-graph/2.0"
    assert manifest["parentReleaseId"] == "legal-rule-graph-v1-20261018"
    assert set(release_v2.NEW_FILES) <= set(manifest["files"])
    loaded = release_v2.load_rule_graph_v2(destination)
    assert [x.link_id for x in loaded.links] == [link_id]
    assert len(loaded.relations) == 2 and len(loaded.version_edges) == 2
    assert loaded.core.release_id == "legal-rule-graph-v2-test"
    with pytest.raises(ValueError, match="immutable"):
        release_v2.publish(staging, sample, review, PARENT, destination, {})
    (destination / "rule-links.json").write_text("[]\n", encoding="utf-8")
    with pytest.raises(ValueError, match="hash mismatch"):
        release_v2.load_rule_graph_v2(destination)
