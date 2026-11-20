from __future__ import annotations

import json
from pathlib import Path

import pytest
from edu_law_rag.retrieval.rule_graph import graph_v3 as g
from edu_law_rag.retrieval.rule_graph import graph_v3_links as links
from edu_law_rag.retrieval.rule_graph import graph_v3_release as release
from edu_law_rag.retrieval.rule_graph import graph_v3_verify as verify
from edu_law_rag.retrieval.rule_graph.calls import OutputRejected
from edu_law_rag.retrieval.rule_graph.contracts import Provenance
from edu_law_rag.retrieval.rule_graph.tree import TreeIndex

ROOT = Path(__file__).resolve().parents[4]
TREE = ROOT / "data/indexes/hierarchical-rag-aiteamvn-2048-v2-aligned-20261017/citation-tree.json"
D10 = "node:vnu_qd_3079_2010:attached_regulation:"
D22 = "node:vnu_qd_3626_2022:attached_regulation:"


@pytest.fixture(scope="module")
def tree() -> TreeIndex:
    return TreeIndex.from_citation_tree(TREE)


@pytest.fixture(scope="module")
def refs(tree: TreeIndex) -> list[g.GraphEdge]:
    return g.reference_edges(tree)


def _targets_of(refs: list[g.GraphEdge], source: str) -> set[str]:
    return {edge.target for edge in refs if edge.source == source}


def test_reference_edges_resolve_enumerations_to_points(refs: list[g.GraphEdge]) -> None:
    assert _targets_of(refs, D10 + "article_15:clause_1:point_a") >= {
        D10 + "article_32:clause_1:point_c", D10 + "article_32:clause_2:point_b",
        D10 + "article_7:clause_1"}
    assert _targets_of(refs, D10 + "article_34:clause_3:point_a") == {
        D10 + f"article_34:clause_2:point_{p}" for p in "cdfg"}
    assert _targets_of(refs, D10 + "article_34:clause_6:point_c") == {
        D10 + f"article_34:clause_{n}" for n in (2, 3, 4)}


def test_carve_out_letters_are_not_targets(refs: list[g.GraphEdge]) -> None:
    assert _targets_of(refs, D10 + "article_34:clause_4") >= {D10 + "article_34:clause_2"}
    assert D10 + "article_34:clause_2:point_b" not in _targets_of(refs, D10 + "article_34:clause_4")


def test_reference_edges_are_valid_deterministic_and_unique(tree: TreeIndex,
                                                            refs: list[g.GraphEdge]) -> None:
    assert 60 <= len(refs) <= 200
    assert len({e.edge_id for e in refs}) == len(refs)
    for edge in refs:
        assert edge.method is g.EdgeMethod.DETERMINISTIC and edge.provenance is None
        assert g.validate_edge(edge, tree) == []
        assert edge.target not in tree.subtree(edge.source)
    assert all(not edge.quote.startswith("Điều") or "khoản" not in edge.quote
               for edge in refs if edge.source.endswith(":article_13"))


def test_edge_contract_rejects_self_loops_and_misplaced_provenance(tree: TreeIndex) -> None:
    node = D22 + "article_44:clause_1"
    with pytest.raises(ValueError):
        g.GraphEdge(edge_id="e", relation=g.EdgeRelation.LEADS_TO, source=node, target=node,
                    method=g.EdgeMethod.DETERMINISTIC, quote="x")
    with pytest.raises(ValueError):
        g.GraphEdge(edge_id="e", relation=g.EdgeRelation.LEADS_TO, source=node,
                    target=D22 + "article_28:clause_1", method=g.EdgeMethod.MODEL, quote="x")
    provenance = Provenance(model="m", prompt_sha256="0" * 64, response_sha256="1" * 64,
                            ledger_id="l")
    with pytest.raises(ValueError):
        g.GraphEdge(edge_id="e", relation=g.EdgeRelation.LEADS_TO, source=node,
                    target=D22 + "article_28:clause_1", method=g.EdgeMethod.DETERMINISTIC,
                    quote="x", provenance=provenance)
    cross = g.GraphEdge(edge_id="e", relation=g.EdgeRelation.LEADS_TO, source=node,
                        target=D10 + "article_49:clause_1", method=g.EdgeMethod.DETERMINISTIC,
                        quote="Cảnh báo học vụ")
    assert any("CORRESPONDS_TO" in p for p in g.validate_edge(cross, tree))
    missing = cross.model_copy(update={"target": D22 + "article_28:clause_1", "quote": "không có"})
    assert any("quote" in p for p in g.validate_edge(missing, tree))


def _edge(relation: g.EdgeRelation, source: str, target: str) -> g.GraphEdge:
    return g.GraphEdge(edge_id=g.edge_id(relation, source, target), relation=relation,
                       source=source, target=target, method=g.EdgeMethod.DETERMINISTIC,
                       quote="q")


def test_connected_matches_anchors_and_respects_relations_and_length(tree: TreeIndex) -> None:
    warning = D22 + "article_44:clause_1"
    major = D22 + "article_28:clause_1"
    second = D22 + "article_26:clause_6"
    index = g.GraphIndex(tree, [_edge(g.EdgeRelation.LEADS_TO, warning, major),
                                _edge(g.EdgeRelation.LEADS_TO, major, second)])
    leads = {g.EdgeRelation.LEADS_TO}
    assert index.connected(warning + ":point_c", major + ":point_d", leads, 1)
    assert index.connected(major + ":point_d", warning + ":point_c", leads, 1)
    assert not index.connected(warning, major, {g.EdgeRelation.REFERS_TO}, 2)
    assert not index.connected(warning, second, leads, 1)
    assert index.connected(warning, second, leads, 2)


def test_connected_does_not_join_siblings_by_a_round_trip(tree: TreeIndex) -> None:
    article = D22 + "article_44"
    other = D10 + "article_49"
    index = g.GraphIndex(tree, [_edge(g.EdgeRelation.CORRESPONDS_TO, other, article)])
    assert not index.connected(article + ":clause_1", article + ":clause_2",
                               set(g.EdgeRelation), 2)


def _unit(tree: TreeIndex, article: str) -> links.LinkUnit:
    return next(u for u in links.link_units(tree) if u.article == article)


def test_link_units_cover_articles_and_exclude_own_families(tree: TreeIndex) -> None:
    units = links.link_units(tree)
    assert len(units) == 155
    unit = _unit(tree, D22 + "article_44")
    assert unit.sources[0] == D22 + "article_44"
    assert D22 + "article_44:clause_1" not in unit.targets
    assert D22 + "article_28:clause_1" in unit.targets
    assert {t.split(":")[1] for t in unit.targets} == {"vnu_qd_3626_2022"}
    assert links.select_pilot(units, 3) == links.select_pilot(list(reversed(units)), 3)


def test_link_reply_is_resolved_and_quotes_are_checked(tree: TreeIndex) -> None:
    unit = _unit(tree, D22 + "article_44")
    clause = D22 + "article_44:clause_1:point_c"
    s = unit.sources.index(clause) + 1
    t = unit.targets.index(D22 + "article_28:clause_1") + 1
    quote = "đã quá 24 tín chỉ"
    good = {"edges": [{"from": f"S{s}", "to": f"T{t}", "relation": "LEADS_TO", "quote": quote,
                       "reason": "bị cảnh báo thì không được chuyển ngành"}]}
    edges = links.edges_from(good, unit, tree, links.PENDING)
    assert [(e.source, e.target, e.relation) for e in edges] == [
        (clause, D22 + "article_28:clause_1", g.EdgeRelation.LEADS_TO)]
    assert edges[0].method is g.EdgeMethod.MODEL and edges[0].provenance is not None
    parse = links.parse_links(unit, tree)
    for bad in ({**good["edges"][0], "quote": "không có trong văn bản"},
                {**good["edges"][0], "relation": "CORRESPONDS_TO"},
                {**good["edges"][0], "to": "T99999"},
                {**good["edges"][0], "from": f"T{t}"},
                {**good["edges"][0], "to": f"S{s}"}):
        with pytest.raises(OutputRejected):
            parse(json.dumps({"edges": [bad]}))
    assert parse('{"edges": []}') == {"edges": []}


def test_audit_sample_takes_all_references_and_stratifies_model_edges(tree: TreeIndex,
                                                                      refs: list[g.GraphEdge]
                                                                      ) -> None:
    provenance = Provenance(model="m", prompt_sha256="0" * 64, response_sha256="1" * 64,
                            ledger_id="l")
    model = [g.GraphEdge(edge_id=f"m{i}", relation=g.EdgeRelation.LEADS_TO,
                         source=D22 + "article_44:clause_1", target=D22 + f"article_{i}",
                         method=g.EdgeMethod.MODEL, quote="x", provenance=provenance)
             for i in range(1, 31)]
    sample = g.audit_sample([*refs, *model])
    assert sorted(sample["deterministic"]) == sorted(e.edge_id for e in refs)
    assert len(sample["model"]) == g.MODEL_AUDIT_PER_RELATION
    assert sample == g.audit_sample([*reversed(model), *refs])
    review = {"model": {i: True for i in sample["model"]}}
    assert g.precision(sample, review)["model"] == 1.0
    assert g.precision(sample, review)["deterministic"] is None


def test_points_naming_sibling_points_are_owned_by_their_clause(refs: list[g.GraphEdge]) -> None:
    # Đ36.3/2022: "điểm a, b,c khoản 3, Điều này" is the Clause's closing paragraph that the Tree
    # keeps inside point d. Owned by the Clause, its targets are the Clause's own subtree, which the
    # Tree already joins, so no edge is made (audit 1 rejected the point d → a/b/c edges).
    clause = D22 + "article_36:clause_3"
    assert not _targets_of(refs, clause + ":point_d")
    assert not _targets_of(refs, clause)


def _verify_unit(tree: TreeIndex) -> verify.VerifyUnit:
    provenance = Provenance(model="m", prompt_sha256="0" * 64, response_sha256="1" * 64,
                            ledger_id="l")
    source = D22 + "article_28:clause_1:point_c"
    proposal = g.GraphEdge(
        edge_id=g.edge_id(g.EdgeRelation.REQUIRES, source, D22 + "article_43:clause_1"),
        relation=g.EdgeRelation.REQUIRES, source=source, target=D22 + "article_43:clause_1",
        method=g.EdgeMethod.MODEL, quote="Điểm trung bình chung các học phần",
        provenance=provenance)
    units = verify.verify_units([proposal], tree)
    assert [u.article for u in units] == [D22 + "article_28"]
    return units[0]


def test_verify_units_show_every_node_of_target_articles(tree: TreeIndex) -> None:
    unit = _verify_unit(tree)
    assert D22 + "article_43:clause_2" in unit.targets
    assert all(t.startswith(D22 + "article_43") for t in unit.targets)
    assert "Điểm trung bình chung" in verify.verify_messages(unit, tree)[1].content


def test_verify_decisions_keep_retarget_relabel_and_reject(tree: TreeIndex) -> None:
    unit = _verify_unit(tree)
    n = {node: f"N{i}" for i, node in enumerate(unit.targets, start=1)}
    formula = D22 + "article_43:clause_2"
    quote = "được tính theo công thức sau"
    retarget = {"items": [{"edge": "E1", "decision": "RETARGET", "to": n[formula],
                           "targetQuote": quote, "reason": "công thức ở khoản 2"}]}
    edges, counts = verify.edges_from(retarget, unit, tree, links.PENDING)
    assert [(e.target, e.relation) for e in edges] == [(formula, g.EdgeRelation.REQUIRES)]
    assert counts["RETARGET"] == 1 and edges[0].quote == unit.proposals[0].quote
    reject = {"items": [{"edge": "E1", "decision": "REJECT"}]}
    assert verify.edges_from(reject, unit, tree, links.PENDING)[0] == []
    relabel = {"items": [{"edge": "E1", "decision": "RELABEL", "relation": "PARAMETER_OF",
                          "targetQuote": "A+"}]}
    assert verify.edges_from(relabel, unit, tree, links.PENDING)[0][0].relation is \
        g.EdgeRelation.PARAMETER_OF
    parse = verify.parse_verify(unit, tree)
    for bad in ({"items": []},
                {"items": [{"edge": "E1", "decision": "KEEP", "targetQuote": "không có"}]},
                {"items": [{"edge": "E1", "decision": "RETARGET", "to": "N999",
                            "targetQuote": quote}]},
                {"items": [{"edge": "E1", "decision": "RELABEL", "relation": "REQUIRES",
                            "targetQuote": "A+"}]},
                {"items": [{"edge": "E2", "decision": "REJECT"}]}):
        with pytest.raises(OutputRejected):
            parse(json.dumps(bad))


def test_audit_sample_of_a_rebuild_skips_earlier_audited_edges(tree: TreeIndex) -> None:
    provenance = Provenance(model="m", prompt_sha256="0" * 64, response_sha256="1" * 64,
                            ledger_id="l")
    model = [g.GraphEdge(edge_id=f"m{i}", relation=g.EdgeRelation.LEADS_TO,
                         source=D22 + "article_44:clause_1", target=D22 + f"article_{i}",
                         method=g.EdgeMethod.MODEL, quote="x", provenance=provenance)
             for i in range(1, 31)]
    first = g.audit_sample(model)["model"]
    second = g.audit_sample(model, g.AUDIT_SEED + 1, frozenset(first))["model"]
    assert len(second) == g.MODEL_AUDIT_PER_RELATION and not set(first) & set(second)


class _StubCaller:
    def __init__(self) -> None:
        self.calls = 0
        self.units: list[str] = []

    def call(self, stage: str, unit_id: str, messages: object, parse: object) -> None:
        self.calls += 1
        self.units.append(unit_id)
        return None  # unit stays invalid → FAILED row


def test_shards_skip_units_done_elsewhere_and_loading_merges_sinks(tree: TreeIndex,
                                                                  tmp_path: Path) -> None:
    unit = _verify_unit(tree)
    other = tmp_path / "verify-raw.jsonl"
    other.write_text(json.dumps({"unitId": unit.unit_id, "status": "OK", "decisions": {"KEEP": 0},
                                 "edges": []}) + "\n", encoding="utf-8")
    caller = _StubCaller()
    shard = tmp_path / "verify-raw.shard-0-of-2.jsonl"
    verify.verify_edges(caller, [unit], tree, shard, cap=10,  # type: ignore[arg-type]
                        done_elsewhere=[other], progress=lambda _: None)
    assert caller.units == [] and not shard.exists()
    verify.verify_edges(caller, [unit], tree, shard, cap=10,  # type: ignore[arg-type]
                        progress=lambda _: None)
    assert caller.units == [unit.unit_id]
    edges, totals = verify.load_verified([other, shard])
    assert edges == [] and totals["unitsFailed"] == 1  # the later FAILED row wins


def test_taxonomy_rubric_matches_benchmark_relation_meanings(tree: TreeIndex) -> None:
    unit = _verify_unit(tree)
    strict = verify.verify_messages(unit, tree)[1].content
    taxonomy = verify.verify_messages(unit, tree, "taxonomy")[1].content
    assert "đích dùng trực tiếp" in strict and "đích dùng trực tiếp" not in taxonomy
    assert "cung cấp ngưỡng/hệ số/công thức dùng trong phép tính ở đích" in taxonomy
    assert "điều kiện kích hoạt" in taxonomy


def test_retarget_onto_the_source_is_rejected_not_raised(tree: TreeIndex) -> None:
    # Rebuild 2 shard 0 crashed: a RETARGET to the source node raised a pydantic error instead
    # of OutputRejected, so the model got no retry and the call left no ledger row.
    provenance = Provenance(model="m", prompt_sha256="0" * 64, response_sha256="1" * 64,
                            ledger_id="l")
    source = D22 + "article_28:clause_1:point_c"
    proposal = g.GraphEdge(
        edge_id=g.edge_id(g.EdgeRelation.REQUIRES, source, D22 + "article_28:clause_2"),
        relation=g.EdgeRelation.REQUIRES, source=source, target=D22 + "article_28:clause_2",
        method=g.EdgeMethod.MODEL, quote="Điểm trung bình chung các học phần",
        provenance=provenance)
    unit = verify.verify_units([proposal], tree)[0]
    n = {node: f"N{i}" for i, node in enumerate(unit.targets, start=1)}
    reply = {"items": [{"edge": "E1", "decision": "RETARGET", "to": n[source],
                        "targetQuote": "Điểm trung bình chung các học phần"}]}
    with pytest.raises(OutputRejected):
        verify.parse_verify(unit, tree)(json.dumps(reply))


def _round_dir(tmp_path: Path, refs: list[g.GraphEdge], model: list[g.GraphEdge]) -> Path:
    import hashlib

    build = tmp_path / "build"
    round_dir = build / "round-2"
    (round_dir / "audit").mkdir(parents=True)
    staging = round_dir / "staging-edges.jsonl"
    staging.write_bytes("".join(json.dumps(e.model_dump(mode="json", by_alias=True)) + "\n"
                                for e in [*refs, *model]).encode("utf-8"))
    (round_dir / "staging-counts.json").write_text(json.dumps({
        "auditRound": 2, "inputs": {},
        "stagingSha256": hashlib.sha256(staging.read_bytes()).hexdigest()}), encoding="utf-8")
    sample = g.audit_sample([*refs, *model], release.round_seed(2),
                            release.earlier_audited(build, 2))
    (round_dir / "audit" / "sample.json").write_text(json.dumps(sample), encoding="utf-8")
    return round_dir


def _model_edges(count: int) -> list[g.GraphEdge]:
    provenance = Provenance(model="m", prompt_sha256="0" * 64, response_sha256="1" * 64,
                            ledger_id="l")
    return [g.GraphEdge(edge_id=f"m{i}", relation=g.EdgeRelation.LEADS_TO,
                        source=D22 + "article_44:clause_1", target=D22 + f"article_{i}",
                        method=g.EdgeMethod.MODEL, quote="x", provenance=provenance)
            for i in range(1, count + 1)]


def test_publish_drops_audit_false_edges_and_load_checks_hash(tmp_path: Path,
                                                               refs: list[g.GraphEdge]) -> None:
    model = _model_edges(20)
    round_dir = _round_dir(tmp_path, refs, model)
    sample = json.loads((round_dir / "audit" / "sample.json").read_text("utf-8"))
    review = {"deterministic": {i: True for i in sample["deterministic"]},
              "model": {i: True for i in sample["model"]}}
    wrong = sample["model"][0]
    review["model"][wrong] = False
    (round_dir / "audit" / "review-template.json").write_text(json.dumps(review),
                                                              encoding="utf-8")
    manifest = release.publish(round_dir, tmp_path / "rel", {"decision": "ADR-0114"})
    assert manifest["droppedAuditFalse"] == [wrong]
    assert manifest["edges"] == len(refs) + len(model) - 1
    loaded = release.load_release(tmp_path / "rel")
    assert wrong not in {e.edge_id for e in loaded.edges}
    with pytest.raises(ValueError, match="immutable"):
        release.publish(round_dir, tmp_path / "rel", {})
    (tmp_path / "rel" / "edges.jsonl").write_text("", encoding="utf-8")
    with pytest.raises(ValueError, match="differ"):
        release.load_release(tmp_path / "rel")


def test_publish_refuses_unreviewed_low_precision_or_changed_staging(
        tmp_path: Path, refs: list[g.GraphEdge]) -> None:
    round_dir = _round_dir(tmp_path, refs, _model_edges(20))
    sample = json.loads((round_dir / "audit" / "sample.json").read_text("utf-8"))
    template = round_dir / "audit" / "review-template.json"
    template.write_text(json.dumps({"deterministic": {}, "model": {}}), encoding="utf-8")
    with pytest.raises(ValueError, match="below"):
        release.publish(round_dir, tmp_path / "a", {})
    review = {"deterministic": {i: True for i in sample["deterministic"]},
              "model": {i: i != sample["model"][0] and i != sample["model"][1]
                        for i in sample["model"]}}
    template.write_text(json.dumps(review), encoding="utf-8")
    with pytest.raises(ValueError, match="below"):  # 13/15 = 0.867 < 0.90
        release.publish(round_dir, tmp_path / "b", {})
    with (round_dir / "staging-edges.jsonl").open("a", encoding="utf-8") as stream:
        stream.write("\n")
    with pytest.raises(ValueError, match="Staging changed"):
        release.publish(round_dir, tmp_path / "c", {})
