"""Tree–Graph–Link HTML explorer: payload assembly, release checks and safe embedding (0 LLM)."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import pytest
from bookindex_fixture import NEW, OLD, PROVENANCE, build_graph, build_tree, nid
from edu_law_rag.cli.tree_graph_link_commands import dispatch_tree_graph_link_command
from edu_law_rag.retrieval.rule_graph import tree_graph_link_view as view
from edu_law_rag.retrieval.rule_graph.graph_v3 import GraphEdge

TREE, GRAPH = build_tree(), build_graph()
REFERS = GraphEdge.model_validate({
    "edgeId": "edge:refers_to:1", "relation": "REFERS_TO", "method": "DETERMINISTIC",
    "source": nid(NEW, "article_10", "clause_2"), "target": nid(NEW, "article_11", "clause_1"),
    "quote": "khoản 1 Điều 11"})
CORRESPONDS = GraphEdge.model_validate({
    "edgeId": "edge:corresponds_to:1", "relation": "CORRESPONDS_TO", "method": "IMPORTED_L4",
    "source": nid(OLD, "article_10", "clause_1"), "target": nid(NEW, "article_10", "clause_1"),
    "quote": "1. Sinh viên có điểm"})
LEADS = GraphEdge.model_validate({
    "edgeId": "edge:leads_to:1", "relation": "LEADS_TO", "method": "MODEL",
    "source": nid(NEW, "article_11", "clause_1"), "target": nid(NEW, "article_10", "clause_1"),
    "quote": "bị điểm F", "provenance": PROVENANCE})
DOCUMENTS = [view.DocumentInfo(OLD, "5115/QĐ-ĐHQGHN", "Quy chế 2014"),
             view.DocumentInfo(NEW, "3626/QĐ-ĐHQGHN", "Quy chế 2022")]


def assemble(**overrides: object) -> dict:
    arguments: dict = {
        "aliases": {"retake": ["thi lại môn"]},
        "repairs": {nid(NEW, "article_12"): [{"conceptId": "retake", "quote": "Nghỉ học"}]},
        "documents": DOCUMENTS, "pages": {nid(NEW, "article_11"): 7},
        "releases": {"ruleGraph": "lrg-test", "graphV3": "g3-test"},
    }
    arguments.update(overrides)
    edges = arguments.pop("edges", (LEADS, REFERS, CORRESPONDS))
    return view.assemble_view(TREE, GRAPH, edges, **arguments)


def index(payload: dict, node_id: str) -> int:
    return [row[0] for row in payload["nodes"]].index(node_id)


def test_nodes_follow_regulation_then_reading_order_with_parent_indexes() -> None:
    payload = assemble()
    ids = [row[0] for row in payload["nodes"]]
    assert len(ids) == len(TREE.nodes)
    assert [d["id"] for d in payload["documents"]] == [OLD, NEW]  # DOCUMENT_ORDER, not input order
    assert ids.index(nid(OLD, "article_12")) < ids.index(nid(NEW, "chapter_i"))
    for row in payload["nodes"]:
        parent = TREE.nodes[row[0]].parent_id
        assert row[4] == (ids.index(parent) if parent else -1)
        assert row[4] < ids.index(row[0])  # parents come first, so the page can fold subtrees
    article = payload["nodes"][index(payload, nid(NEW, "article_11"))]
    assert article[1:4] == [1, "ARTICLE", "article_11"] and article[7] == 7


def test_edges_rules_and_links_point_at_the_right_rows() -> None:
    payload = assemble()
    concepts = [row[0] for row in payload["concepts"]]
    edges = {row[2]: row for row in payload["edges"]}
    assert set(edges) == {"REFERS_TO", "CORRESPONDS_TO", "LEADS_TO"}
    refers = edges["REFERS_TO"]
    assert refers[:2] == [index(payload, REFERS.source), index(payload, REFERS.target)]
    assert refers[3:] == ["DETERMINISTIC", "khoản 1 Điều 11", ""]
    clause = index(payload, nid(NEW, "article_11", "clause_1"))
    retake_rules = [r for r in payload["rules"] if r[0] == clause]
    assert {concepts[c] for c in retake_rules[0][4]} >= {"retake", "grade_f"}
    repaired = index(payload, nid(NEW, "article_12"))
    assert payload["links"] == [[repaired, concepts.index("retake"), "Nghỉ học"]]
    retake = payload["concepts"][concepts.index("retake")]
    assert retake[4] == ["thi lại môn"]  # released aliases are merged into the vocabulary


def test_rows_outside_the_tree_or_vocabulary_are_refused() -> None:
    stray = REFERS.model_copy(update={"target": "node:missing"})
    with pytest.raises(ValueError, match="outside the Tree"):
        assemble(edges=(stray,))
    with pytest.raises(ValueError, match="unknown concept"):
        assemble(repairs={nid(NEW, "article_12"): [{"conceptId": "nope", "quote": "x"}]})


def test_embedded_payload_cannot_close_the_script_and_round_trips() -> None:
    payload = assemble()
    payload["nodes"][0][6] = "</script><script>alert(1)</script>"
    html = view.render_view_html(payload)
    assert view.PAYLOAD_MARK not in html
    assert "alert(1)</script>" not in html
    start = html.index('<script id="payload" type="application/json">') + len(
        '<script id="payload" type="application/json">')
    assert json.loads(html[start:html.index("</script>", start)]) == payload
    assert "http://" not in html and "https://" not in html  # opens offline, no CDN


def _write_repairs(path: Path, links: dict, **manifest: object) -> None:
    path.mkdir()
    raw = json.dumps(links).encode()
    (path / "links.json").write_bytes(raw)
    (path / "manifest.json").write_text(json.dumps({
        "schemaVersion": "gt-link-repair/1.0", "ruleGraph": GRAPH.release_id,
        "treeSha256": TREE.source_sha256, "linksSha256": hashlib.sha256(raw).hexdigest(),
        **manifest}))


def test_gt_link_repairs_are_checked_against_manifest_graph_and_tree(tmp_path: Path) -> None:
    links = {nid(NEW, "article_12"): [{"conceptId": "retake", "quote": "Nghỉ học"}]}
    _write_repairs(tmp_path / "ok", links)
    assert view.load_gt_link_repairs(tmp_path / "ok", GRAPH, TREE) == links
    _write_repairs(tmp_path / "hash", links, linksSha256="0" * 64)
    with pytest.raises(ValueError, match="differ from the release manifest"):
        view.load_gt_link_repairs(tmp_path / "hash", GRAPH, TREE)
    _write_repairs(tmp_path / "graph", links, ruleGraph="another")
    with pytest.raises(ValueError, match="another graph or Tree"):
        view.load_gt_link_repairs(tmp_path / "graph", GRAPH, TREE)
    _write_repairs(tmp_path / "tree", {"node:missing": []})
    with pytest.raises(ValueError, match="outside the Tree"):
        view.load_gt_link_repairs(tmp_path / "tree", GRAPH, TREE)


def test_cli_writes_only_under_output_views(tmp_path: Path) -> None:
    args = argparse.Namespace(command="visualize-tree-graph-link", output=Path("elsewhere/x.html"),
                              tree=Path("t"), rule_graph=Path("r"), graph_v3=Path("g"),
                              gt_link_repair=Path("l"), concept_aliases=Path("a"))
    with pytest.raises(ValueError, match="under output/views"):
        dispatch_tree_graph_link_command(args, tmp_path, tmp_path)
    assert dispatch_tree_graph_link_command(argparse.Namespace(command="other"), tmp_path,
                                            tmp_path) is None
