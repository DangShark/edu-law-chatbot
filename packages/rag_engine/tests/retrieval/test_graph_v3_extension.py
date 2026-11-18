"""F38.4: r3 + audited pair edges as a new immutable release (ADR-0127)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from edu_law_rag.retrieval.rule_graph import graph_v3 as g
from edu_law_rag.retrieval.rule_graph import graph_v3_extension as ext
from edu_law_rag.retrieval.rule_graph.contracts import Provenance
from edu_law_rag.retrieval.rule_graph.graph_v3_release import (
    EDGES,
    MANIFEST,
    GraphV3Release,
    load_release,
)

D = "node:vnu_qd_3626_2022:attached_regulation:"
P = Provenance(model="m", prompt_sha256="0" * 64, response_sha256="1" * 64, ledger_id="l")


def edge(relation: g.EdgeRelation, source: str, target: str) -> g.GraphEdge:
    return g.GraphEdge(edge_id=g.edge_id(relation, source, target), relation=relation,
                       source=source, target=target, method=g.EdgeMethod.MODEL, quote="q",
                       provenance=P)


def base_release(tmp_path: Path, edges: list[g.GraphEdge]) -> tuple[GraphV3Release, Path]:
    path = tmp_path / "r3"
    path.mkdir()
    data = "".join(json.dumps(e.model_dump(mode="json", by_alias=True), ensure_ascii=False)
                   + "\n" for e in edges).encode("utf-8")
    (path / EDGES).write_bytes(data)
    import hashlib
    manifest = {"releaseId": "r3", "schemaVersion": g.SCHEMA_VERSION,
                "edgesSha256": hashlib.sha256(data).hexdigest(),
                "staging": {"inputs": {"x/citation-tree.json": "t" * 64}}}
    (path / MANIFEST).write_text(json.dumps(manifest), encoding="utf-8")
    return load_release(path), path


OLD = edge(g.EdgeRelation.REQUIRES, D + "article_48:clause_2", D + "article_47:clause_2")
NEW = [edge(g.EdgeRelation.EXCEPTION_TO, D + f"article_{n}:clause_1", D + "article_28:clause_1")
       for n in range(30, 50)]


def test_the_extension_skips_what_the_base_already_links(tmp_path: Path) -> None:
    base, _ = base_release(tmp_path, [OLD])
    reverse = edge(g.EdgeRelation.REQUIRES, OLD.target, OLD.source)
    assert ext.extension_edges(base, [OLD, reverse, *NEW, NEW[0]]) == sorted(
        NEW, key=lambda e: e.edge_id)


def review(audit: Path, marks: dict[str, bool]) -> None:
    (audit / ext.REVIEW).write_text(json.dumps({"model": marks}), encoding="utf-8")


def test_publish_needs_the_audit_threshold_and_drops_false_edges(tmp_path: Path) -> None:
    base, base_dir = base_release(tmp_path, [OLD])
    extension = ext.extension_edges(base, NEW)
    audit = tmp_path / "audit"
    sample = ext.draw_audit(extension, audit)
    assert len(sample["model"]) == g.MODEL_AUDIT_PER_RELATION
    with pytest.raises(ValueError, match="below"):
        ext.publish_extension(base, base_dir, extension, audit, tmp_path / "r4", {})
    wrong = sample["model"][0]
    review(audit, {i: i != wrong for i in sample["model"]})  # 14/15 = 0.933
    manifest = ext.publish_extension(base, base_dir, extension, audit, tmp_path / "r4",
                                     {"status": "CANDIDATE_NOT_SERVED"})
    released = load_release(tmp_path / "r4")
    assert len(released.edges) == 1 + len(NEW) - 1 and wrong not in {e.edge_id
                                                                     for e in released.edges}
    assert manifest["extension"]["droppedAuditFalse"] == [wrong]
    assert manifest["baseRelease"]["releaseId"] == "r3" and released.tree_sha256 == "t" * 64
    with pytest.raises(ValueError, match="immutable"):
        ext.publish_extension(base, base_dir, extension, audit, tmp_path / "r4", {})


def test_a_changed_extension_must_redraw_its_audit(tmp_path: Path) -> None:
    base, base_dir = base_release(tmp_path, [OLD])
    extension = ext.extension_edges(base, NEW)
    audit = tmp_path / "audit"
    sample = ext.draw_audit(extension, audit)
    review(audit, {i: True for i in sample["model"]})
    with pytest.raises(ValueError, match="redraw"):
        ext.publish_extension(base, base_dir, extension[:-1], audit, tmp_path / "r4", {})


def curated(relation: g.EdgeRelation, source: str, target: str) -> g.GraphEdge:
    return g.GraphEdge(edge_id=g.edge_id(relation, source, target), relation=relation,
                       source=source, target=target, method=g.EdgeMethod.CURATED, quote="q",
                       note="user file #1")


def test_curated_edges_are_added_without_an_audit_and_skip_what_is_held(tmp_path: Path) -> None:
    base, base_dir = base_release(tmp_path, [OLD])
    mine = [curated(g.EdgeRelation.PARAMETER_OF, D + "article_43:clause_1",
                    D + "article_45:clause_2:point_b"),
            curated(g.EdgeRelation.REQUIRES, OLD.target, OLD.source)]  # base already links them
    manifest = ext.publish_extension(base, base_dir, [], None, tmp_path / "r4a", {}, curated=mine)
    released = load_release(tmp_path / "r4a")
    assert {e.edge_id for e in released.edges} == {OLD.edge_id, mine[0].edge_id}
    assert manifest["curated"] == {"given": 2, "added": 1,
                                   "curatedSha256": manifest["curated"]["curatedSha256"]}
    with pytest.raises(ValueError, match="CURATED"):
        ext.publish_extension(base, base_dir, [], None, tmp_path / "r4x", {}, curated=NEW)
    with pytest.raises(ValueError, match="audit"):
        ext.publish_extension(base, base_dir, NEW, None, tmp_path / "r4y", {})


def test_reviewed_wrong_base_edges_are_removed_with_their_reason(tmp_path: Path) -> None:
    """F46.6: an L4 edge a person found wrong is left out of the new release and listed."""
    wrong = edge(g.EdgeRelation.REQUIRES, D + "article_46:clause_1", D + "article_37:clause_1")
    base, base_dir = base_release(tmp_path, [OLD, wrong])
    mine = [curated(g.EdgeRelation.PARAMETER_OF, D + "article_43:clause_1",
                    D + "article_45:clause_2:point_b")]
    manifest = ext.publish_extension(base, base_dir, [], None, tmp_path / "r4d", {},
                                     curated=mine, removed={wrong.edge_id: "khác quy tắc"})
    released = load_release(tmp_path / "r4d")
    assert {e.edge_id for e in released.edges} == {OLD.edge_id, mine[0].edge_id}
    assert manifest["removed"] == [{"edgeId": wrong.edge_id, "reason": "khác quy tắc"}]
    assert manifest["baseRelease"]["edges"] == 2 and manifest["edges"] == 2


def test_removal_refuses_unknown_ids_missing_reasons_and_re_adding(tmp_path: Path) -> None:
    base, base_dir = base_release(tmp_path, [OLD])
    with pytest.raises(ValueError, match="not in the base"):
        ext.publish_extension(base, base_dir, [], None, tmp_path / "a", {},
                              removed={"edge:none": "x"})
    with pytest.raises(ValueError, match="reason"):
        ext.publish_extension(base, base_dir, [], None, tmp_path / "b", {},
                              removed={OLD.edge_id: " "})
    again = curated(OLD.relation, OLD.source, OLD.target)
    with pytest.raises(ValueError, match="removed and added"):
        ext.publish_extension(base, base_dir, [], None, tmp_path / "c", {}, curated=[again],
                              removed={OLD.edge_id: "x"})
    assert not any((tmp_path / n).exists() for n in "abc")


def test_without_removals_the_manifest_lists_none(tmp_path: Path) -> None:
    base, base_dir = base_release(tmp_path, [OLD])
    manifest = ext.publish_extension(base, base_dir, [], None, tmp_path / "r", {})
    assert manifest["removed"] == [] and manifest["baseRelease"]["edges"] == 1
