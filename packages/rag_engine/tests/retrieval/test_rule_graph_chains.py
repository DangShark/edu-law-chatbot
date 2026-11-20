"""ADR-0112 L2 concept relations and L3 rule chains on the real v1 rule cards."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from edu_law_rag.retrieval.rule_graph import chains, ontology
from edu_law_rag.retrieval.rule_graph.calls import OutputRejected
from edu_law_rag.retrieval.rule_graph.contracts import Provenance, RuleCard
from edu_law_rag.retrieval.rule_graph.contracts_v2 import ConceptRelation, ConceptRelationKind
from edu_law_rag.retrieval.rule_graph.release import RuleGraph, load_rule_graph
from edu_law_rag.retrieval.rule_graph.tree import TreeIndex

ROOT = Path(__file__).resolve().parents[4]
TREE = ROOT / "data/indexes/hierarchical-rag-aiteamvn-2048-v2-aligned-20261017/citation-tree.json"
RELEASE = ROOT / "data/indexes/legal-rule-graph-v1-20261018"
D22 = "vnu_qd_3626_2022"
F_RETAKE = f"node:{D22}:attached_regulation:article_21:clause_4:point_a"
DOWNGRADE = f"node:{D22}:attached_regulation:article_47:clause_7"
PROV = Provenance(model="test", prompt_sha256="0" * 64, response_sha256="0" * 64, ledger_id="t")


@pytest.fixture(scope="module")
def graph() -> RuleGraph:
    return load_rule_graph(RELEASE)


@pytest.fixture(scope="module")
def tree() -> TreeIndex:
    return TreeIndex.from_citation_tree(TREE)


@pytest.fixture(scope="module")
def rules(graph: RuleGraph) -> list[RuleCard]:
    return [r for cards in graph.rules_by_node.values() for r in cards]


def stop(graph: RuleGraph) -> frozenset[str]:
    return frozenset(c.concept_id for c in graph.vocabulary.concepts if c.stop)


RETAKE = ConceptRelation(relation_id="crel:t", kind=ConceptRelationKind.RELATED_PROCESS,
                         source="course_retake_registration", target="retake_course",
                         candidate_source="test", provenance=PROV)


def targets_of(units: list[chains.ChainUnit], family: str) -> set[str]:
    return {t for u in units if u.family == family for t in u.targets}


def test_l2_relation_repairs_the_f_retake_downgrade_chain(graph: RuleGraph,
                                                          rules: list[RuleCard]) -> None:
    downgrade = {r.rule_id for r in graph.rules_by_node[DOWNGRADE]}
    family = family_of(graph)
    without, _ = chains.chain_units(rules, [], stop(graph))
    assert not targets_of(without, family) & downgrade
    with_relation, stats = chains.chain_units(rules, [RETAKE], stop(graph))
    assert targets_of(with_relation, family) & downgrade
    assert all(len(u.targets) <= chains.MAX_TARGETS for u in with_relation)
    assert stats["units"] == len(with_relation)


def test_candidate_pairs_include_the_retake_pair(graph: RuleGraph, rules: list[RuleCard]) -> None:
    pairs = ontology.concept_pairs(graph.vocabulary, rules)
    assert ("course_retake_registration", "retake_course") in pairs
    assert pairs == sorted(set(pairs)) and all(a < b for a, b in pairs)
    stops = stop(graph)
    assert not any(a in stops or b in stops for a, b in pairs)


def test_ontology_direction_comes_from_the_named_label(graph: RuleGraph) -> None:
    vocabulary = graph.vocabulary
    label = {c.concept_id: c.label for c in vocabulary.concepts}
    retake, registration = "retake_course", "course_retake_registration"
    pair = (min(retake, registration), max(retake, registration))
    other = next(c.concept_id for c in vocabulary.concepts
                 if not c.stop and c.concept_id not in pair)
    batch = ontology.PairBatch("b", (pair, (other, retake)))
    parse = ontology.parse_ontology(batch, vocabulary)
    labels = parse(json.dumps({"labels": [
        {"i": 1, "label": "PROCESS_OF", "action": f"  {label[registration].upper()} "},
        {"i": 2, "label": "KIND_OF", "specific": label[other]}]}, ensure_ascii=False))
    relations = ontology.relations_from(batch, labels, PROV, vocabulary)
    assert [(r.kind, r.source, r.target) for r in relations] == [
        (ConceptRelationKind.RELATED_PROCESS, registration, retake),
        (ConceptRelationKind.NARROWER, other, retake)]
    synonym = ontology.parse_ontology(batch, vocabulary)(json.dumps({"labels": [
        {"i": 1, "label": "SYNONYM"}, {"i": 2, "label": "NONE"}]}))
    assert ontology.contained(label[retake], label[registration])
    assert ontology.relations_from(batch, synonym, PROV, vocabulary) == []
    with pytest.raises(OutputRejected, match="nguyên văn nhãn"):
        parse(json.dumps({"labels": [{"i": 1, "label": "PROCESS_OF", "action": "học"},
                                     {"i": 2, "label": "NONE"}]}))
    with pytest.raises(OutputRejected, match="specific"):
        parse(json.dumps({"labels": [{"i": 1, "label": "KIND_OF"}, {"i": 2, "label": "NONE"}]}))
    with pytest.raises(OutputRejected, match="đúng 2"):
        parse(json.dumps({"labels": [{"i": 1, "label": "NONE"}]}))
    with pytest.raises(OutputRejected, match="label"):
        parse(json.dumps({"labels": [{"i": 1, "label": "NARROWER"}, {"i": 2, "label": "NONE"}]}))


def test_narrower_cycles_are_dropped() -> None:
    def rel(rid: str, source: str, target: str) -> ConceptRelation:
        return ConceptRelation(relation_id=rid, kind=ConceptRelationKind.NARROWER, source=source,
                               target=target, candidate_source="t", provenance=PROV)
    kept, dropped = ontology.drop_narrower_cycles([rel("r1", "a", "b"), rel("r2", "b", "c"),
                                                   rel("r3", "c", "a")])
    assert [r.relation_id for r in kept] == ["r1", "r2"] and dropped == ["r3"]


def family_of(graph: RuleGraph) -> str:
    return graph.rules_by_node[F_RETAKE][0].family_node_id


def unit_for(units: list[chains.ChainUnit], family: str) -> chains.ChainUnit:
    return next(u for u in units if u.family == family)


def test_chain_link_needs_verbatim_quotes_on_both_sides(graph: RuleGraph, rules: list[RuleCard],
                                                        tree: TreeIndex) -> None:
    units, _ = chains.chain_units(rules, [RETAKE], stop(graph))
    unit = unit_for(units, family_of(graph))
    by_id = {r.rule_id: r for r in rules}
    near = chains.neighbours([RETAKE])
    j = next(i for i, t in enumerate(unit.targets, 1) if by_id[t].provision.node_id == DOWNGRADE)
    links = [{"t": i, "kind": "NONE"} for i in range(1, len(unit.targets) + 1)]
    source_label = next(f"R{i}" for i, r in enumerate(unit.sources, 1)
                        if by_id[r].provision.node_id == F_RETAKE)
    good = {"t": j, "kind": "TRIGGERS", "sourceRule": source_label,
            "sourceQuote": "nếu bị điểm F, sinh viên phải đăng ký học lại học phần đó",
            "targetQuote": "khối lượng của các học phần phải học lại vượt quá 5%"}
    links[j - 1] = good
    payload = chains.parse_chain(unit, tree, by_id, near)(json.dumps({"links": links},
                                                                      ensure_ascii=False))
    [link] = chains.links_from(payload, unit, tree, by_id, near, PROV)
    assert link.source.node_id == F_RETAKE and link.target.node_id == DOWNGRADE
    assert "course_retake_registration" in link.bridge_concepts
    links[j - 1] = {**good, "targetQuote": "học lại quá năm phần trăm"}
    with pytest.raises(OutputRejected, match="nguyên văn"):
        chains.parse_chain(unit, tree, by_id, near)(json.dumps({"links": links},
                                                               ensure_ascii=False))
