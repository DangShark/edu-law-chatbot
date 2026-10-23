"""T161 G0 graph gate: the connectivity metric, version checks and S-label coverage (0 LLM)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from edu_law_eval import t161_graph_gate as gate
from edu_law_rag.retrieval.rule_graph.contracts_v2 import (
    ChangeAspect,
    RuleLink,
    VersionEdge,
)
from edu_law_rag.retrieval.rule_graph.release import RuleGraph, load_rule_graph
from edu_law_rag.retrieval.rule_graph.tree import TreeIndex

ROOT = Path(__file__).resolve().parents[3]
D10, D14, D22 = "vnu_qd_3079_2010", "vnu_qd_5115_2014", "vnu_qd_3626_2022"
F_RETAKE = f"node:{D22}:attached_regulation:article_21:clause_4:point_a"
DOWNGRADE = f"node:{D22}:attached_regulation:article_47:clause_7"


def n(document: str, path: str) -> str:
    return f"node:{document}:attached_regulation:{path}"


def load(path: Path) -> object:
    return json.loads((ROOT / path).read_text("utf-8"))


@pytest.fixture(scope="module")
def tree() -> TreeIndex:
    return TreeIndex.from_citation_tree(ROOT / gate.TREE)


@pytest.fixture(scope="module")
def graph() -> RuleGraph:
    return load_rule_graph(ROOT / "data/indexes/legal-rule-graph-v1-20261018")


def test_v1_baseline_is_reproduced(graph: RuleGraph) -> None:
    rules = list({r.rule_id: r for c in graph.rules_by_node.values() for r in c}.values())
    stop = frozenset(c.concept_id for c in graph.vocabulary.concepts if c.stop)
    result = gate.connectivity(gate.gold_groups(load(gate.GOLD)),  # type: ignore[arg-type]
                               gate.rules_at(rules), gate.naive_successors(rules, stop))
    assert (result["connected"], result["groups"], result["withoutRules"]) == (60, 169, 18)


def test_groups_are_per_case_and_regulation() -> None:
    case = {"caseId": "c", "evidence": [{"nodeId": n(D14, "article_1")},
                                        {"nodeId": n(D22, "article_1")},
                                        {"nodeId": n(D22, "article_2")}, {"nodeId": None}]}
    assert gate.gold_groups([case]) == [
        gate.GoldGroup("c", D22, (n(D22, "article_1"), n(D22, "article_2")))]


def test_a_rule_link_connects_the_f_retake_downgrade_group(graph: RuleGraph) -> None:
    rules = list({r.rule_id: r for c in graph.rules_by_node.values() for r in c}.values())
    index = gate.rules_at(rules)
    group = gate.GoldGroup("pilot-561", D22, (F_RETAKE, DOWNGRADE))
    assert gate.connected(group, index, {}) is False
    source = graph.rules_by_node[F_RETAKE][0].rule_id
    target = graph.rules_by_node[DOWNGRADE][0].rule_id
    link = RuleLink.model_construct(source_rule_id=source, target_rule_id=target)
    assert gate.connected(group, index, gate.link_successors([link])) is True
    assert gate.connected(gate.GoldGroup("x", D22, (F_RETAKE, n(D22, "article_99"))),
                          index, {}) is None


def test_dev_cases_use_both_dev_splits() -> None:
    gold = [{"caseId": "a"}, {"caseId": "b"}]
    chain = [{"caseId": "c"}, {"caseId": "d"}]
    manifest = {"cases": {"c": {"split": "DEV"}, "d": {"split": "HELD_OUT"}}}
    picked = gate.dev_cases(gold, {"devCaseIds": ["b"]}, chain, manifest)
    assert [c["caseId"] for c in picked] == ["b", "c"]


def edge(older: str | None, newer: str | None, structure: str, normative: str | None,
         **extra: object) -> VersionEdge:
    def ref(node: str) -> dict[str, str]:
        return {"nodeId": node, "documentId": node.split(":")[1]}
    data: dict[str, object] = {"edgeId": f"{older}>{newer}", "level": "CLAUSE",
                               "structure": structure, "normative": normative, "derived": True,
                               "candidateSource": "test", **extra}
    if older:
        data["older"] = ref(older)
    if newer:
        data["newer"] = ref(newer)
    return VersionEdge.model_validate(data)


def amended(older: str, newer: str, aspect: str) -> VersionEdge:
    return edge(older, newer, "SAME_SLOT", "AMENDED", changes=[{
        "aspect": aspect, "direction": "REPLACED",
        "before": {"nodeId": older, "text": "7.", "start": 0, "end": 2}}])


def test_version_checks_need_the_right_unit_and_aspect(tree: TreeIndex) -> None:
    older, newer = n(D14, "article_44:clause_7"), n(D22, "article_47:clause_7")
    check = {"id": "x", "kind": "UNIT_AMENDED", "older": older, "newer": newer,
             "aspects": ["CONDITION"]}
    assert gate.version_check(check, [amended(older, newer, "CONDITION")], tree)["passed"]
    assert not gate.version_check(check, [amended(older, newer, "THRESHOLD")], tree)["passed"]
    elsewhere = amended(n(D14, "article_44:clause_6"), n(D22, "article_47:clause_6"), "CONDITION")
    assert not gate.version_check(check, [elsewhere], tree)["passed"]
    stable = {"id": "s", "kind": "ARTICLE_STABLE", "older": n(D14, "article_44"),
              "newer": n(D22, "article_47")}
    identical = edge(n(D14, "article_44:clause_4"), n(D22, "article_47:clause_4"), "SAME_SLOT",
                     "IDENTICAL")
    assert gate.version_check(stable, [identical], tree)["passed"]
    assert not gate.version_check(stable, [identical, amended(older, newer, "CONDITION")],
                                  tree)["passed"]
    moved = {"id": "m", "kind": "MOVED", "older": n(D14, "article_20:clause_6"),
             "newer": n(D22, "article_22")}
    shifted = edge(n(D14, "article_20:clause_6"), n(D22, "article_22:clause_1"), "MOVED",
                   "UNCERTAIN")
    assert gate.version_check(moved, [shifted], tree)["passed"]


def test_coverage_counts_added_against_each_regulation(tree: TreeIndex) -> None:
    family = DOWNGRADE
    assert family in tree.families
    only_2014 = [edge(None, family, "ADDED", None, counterpartDocument=D14)]
    result = gate.structure_coverage(only_2014, tree, [family])
    assert (result["expected"], result["missing"]) == (2, 1)
    assert result["missingSample"] == [f"{family}|{D10}"]
    both = [*only_2014, edge(None, family, "ADDED", None, counterpartDocument=D10)]
    assert gate.structure_coverage(both, tree, [family])["missing"] == 0


def test_version_checks_fixture_is_well_formed(tree: TreeIndex) -> None:
    data = load(gate.CHECKS)
    assert isinstance(data, dict)
    checks = data["checks"]
    assert len({c["id"] for c in checks}) == len(checks) == 26
    aspects = {a.value for a in ChangeAspect}
    for check in checks:
        assert check["kind"] in data["kinds"]
        assert check["older"] in tree.nodes and check["newer"] in tree.nodes
        assert set(check.get("aspects", [])) <= aspects
        years = [int(check[end].split(":")[1][-4:]) for end in ("older", "newer")]
        assert years[0] < years[1]


def test_l2_widens_concept_equality_by_one_relation(graph: RuleGraph) -> None:
    from edu_law_rag.retrieval.rule_graph.chains import neighbours
    from edu_law_rag.retrieval.rule_graph.contracts import Provenance
    from edu_law_rag.retrieval.rule_graph.contracts_v2 import (
        ConceptRelation,
        ConceptRelationKind,
    )

    rules = list({r.rule_id: r for c in graph.rules_by_node.values() for r in c}.values())
    stop = frozenset(c.concept_id for c in graph.vocabulary.concepts if c.stop)
    source = graph.rules_by_node[F_RETAKE][0].rule_id
    target = {r.rule_id for r in graph.rules_by_node[DOWNGRADE]}
    assert not gate.naive_successors(rules, stop)[source] & target
    retake = ConceptRelation(
        relation_id="r", kind=ConceptRelationKind.RELATED_PROCESS,
        source="course_retake_registration", target="retake_course", candidate_source="t",
        provenance=Provenance(model="t", prompt_sha256="0" * 64, response_sha256="0" * 64,
                              ledger_id="t"))
    widened = gate.naive_successors(rules, stop, neighbours([retake]))
    assert widened[source] & target
    report = gate.connectivity_report(
        [gate.GoldGroup("pilot-561", D22, (F_RETAKE, DOWNGRADE)),
         gate.GoldGroup("x", D22, (n(D22, "article_7:clause_1"), n(D22, "article_7:clause_2")))],
        rules, stop, [retake], [], 0.60)
    assert report["l2PlusL3"]["connected"] >= 1
    tree_view = report["diagnostics"]["sameArticleJoinedByTree"]
    assert tree_view["connected"] == 2 and "not ADR-0112" in tree_view["note"]
