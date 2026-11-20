"""ADR-0100 Graph v2: cross-version CORRESPONDS_TO candidates, review and release."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import numpy as np
import pytest
from edu_law_rag.retrieval.hierarchical_rag import version_alignment as va
from edu_law_rag.retrieval.hierarchical_rag.bundle import (
    HierarchicalRAGConfig,
    load_bundle,
    read_json,
    sha256,
)
from edu_law_rag.retrieval.hierarchical_rag.operators import PaperStyleRetriever
from test_hierarchical_rag_data_review import directory_bytes, make_publish_inputs

OLD, MID, NEW = va.DOCUMENT_ORDER


def unit(*values: float) -> np.ndarray[Any, Any]:
    vector = np.array(values, dtype=np.float32)
    return vector / np.linalg.norm(vector)


def article(document: str, title: str, part: str = "Quy chế") -> dict[str, str]:
    return {"document": document, "part": part, "title": title}


def test_article_candidates_are_mutual_best_across_versions_only() -> None:
    articles = {
        "o1": article(OLD, "xử lý học vụ"), "o2": article(OLD, "học kỳ"),
        "m1": article(MID, "xử lý học vụ"), "m2": article(MID, "học kỳ"),
        "m3": article(MID, "tuyển sinh", part="Quyết định"),
    }
    vectors = {"o1": unit(1, 0), "o2": unit(0, 1), "m1": unit(1, 0.1),
               "m2": unit(0.1, 1), "m3": unit(1, 0)}
    first = va.article_candidates(articles, vectors)
    assert [(c.left, c.right) for c in first] == [("o1", "m1"), ("o2", "m2")]
    assert all(c.left_document == OLD and c.right_document == MID for c in first)
    assert first == va.article_candidates(articles, vectors)  # deterministic


def test_article_candidates_respect_the_fixed_minimum() -> None:
    articles = {"o": article(OLD, "khóa học"), "m": article(MID, "kỷ luật thi")}
    vectors = {"o": unit(1, 0), "m": unit(0, 1)}
    assert va.article_candidates(articles, vectors) == []


def test_clause_candidates_stay_inside_a_proposed_article_pair() -> None:
    pair = va.AlignmentCandidate("align:x", "ARTICLE", "o", "m", OLD, MID, 0.9, 0.1, "t")
    vectors = {"o:1": unit(1, 0), "o:2": unit(0, 1), "m:1": unit(0.05, 1),
               "m:2": unit(1, 0.05), "x:1": unit(1, 0)}
    found = va.clause_candidates(
        [pair], {"o": ["o:1", "o:2"], "m": ["m:1", "m:2"], "x": ["x:1"]}, vectors)
    assert {(c.left, c.right) for c in found} == {("o:1", "m:2"), ("o:2", "m:1")}
    assert all(c.kind == "CLAUSE" and "align:x" in c.basis for c in found)


def test_concept_candidates_need_same_name_type_and_one_entity_per_document() -> None:
    entities = {
        "a": {"type": "LEGAL_CONCEPT", "document_id": OLD, "label": "Cố vấn  học tập"},
        "b": {"type": "LEGAL_CONCEPT", "document_id": NEW, "label": "cố vấn học tập"},
        "c": {"type": "APPLICABILITY_SCOPE", "document_id": MID, "label": "cố vấn học tập"},
        "d": {"type": "LEGAL_CONCEPT", "document_id": MID, "label": "học phần"},
        "e": {"type": "LEGAL_CONCEPT", "document_id": MID, "label": "Học phần"},
        "f": {"type": "LEGAL_CONCEPT", "document_id": NEW, "label": "học phần"},
        "p": {"type": "PROVISION", "document_id": NEW, "label": "cố vấn học tập"},
    }
    found = va.concept_candidates(entities)
    assert [(c.left, c.right) for c in found] == [("a", "b")]


def ledger_for(candidates: list[va.AlignmentCandidate], root: Path,
               config: HierarchicalRAGConfig) -> dict[str, Any]:
    bundle = root / config.bundle_path
    return va.candidate_ledger(candidates, {
        "releaseId": "original", "manifestSha256": sha256(bundle / "manifest.json"),
        "sourceGraphSha256": sha256(bundle / "source/graph.json"),
    })


def review_for(ledger: dict[str, Any], verdict: str = "ACCEPT") -> dict[str, Any]:
    return {
        "schemaVersion": va.REVIEW_SCHEMA, "candidateSetSha256": ledger["candidateSetSha256"],
        "reviewer": va.REVIEWER,
        "decisions": {row["candidate_id"]: {"verdict": verdict, "reason": "Source compared."}
                      for row in ledger["candidates"]},
        "additions": [],
    }


def provision(document: str) -> str:
    return f"node:{document}:article_1"


def write(path: Path, value: Any) -> Path:
    path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")
    return path


def test_review_must_cover_every_candidate_and_bind_the_set(tmp_path: Path) -> None:
    root, config, _, _ = make_publish_inputs(tmp_path)
    candidate = va.AlignmentCandidate(
        va.candidate_id("ARTICLE", provision(OLD), provision(MID)), "ARTICLE",
        provision(OLD), provision(MID), OLD, MID, 0.9, 0.1, "test")
    ledger = ledger_for([candidate], root, config)
    review = review_for(ledger)
    assert len(va.compile_review(ledger, review)) == 1
    with pytest.raises(ValueError, match="every candidate"):
        va.compile_review(ledger, {**review, "decisions": {}})
    with pytest.raises(ValueError, match="not bound"):
        va.compile_review(ledger, {**review, "candidateSetSha256": "0" * 64})
    unreviewed = {k: {"verdict": "ACCEPT", "reason": " "} for k in review["decisions"]}
    with pytest.raises(ValueError, match="Unreviewed"):
        va.compile_review(ledger, {**review, "decisions": unreviewed})
    with pytest.raises(ValueError, match="reason"):
        va.compile_review(ledger, {**review, "additions": [
            {"kind": "ARTICLE", "left": provision(OLD), "right": provision(NEW)}]})


def test_publish_adds_reviewed_cross_version_edges_without_touching_parent(
    tmp_path: Path,
) -> None:
    root, config, _, destination = make_publish_inputs(tmp_path)
    parent = root / config.bundle_path
    before = directory_bytes(parent)
    candidate = va.AlignmentCandidate(
        va.candidate_id("ARTICLE", provision(OLD), provision(MID)), "ARTICLE",
        provision(OLD), provision(MID), OLD, MID, 0.9, 0.1, "test")
    ledger = ledger_for([candidate], root, config)
    review = review_for(ledger)
    review["additions"] = [{"kind": "ARTICLE", "left": provision(NEW), "right": provision(MID),
                            "reason": "Reviewer found the 2014-2022 pair."}]
    manifest = va.publish_alignment_release(
        root, config, write(tmp_path / "c.json", ledger), write(tmp_path / "r.json", review),
        destination)
    assert directory_bytes(parent) == before
    assert manifest["activationDecision"].startswith("Not activated")
    assert manifest["alignmentReview"]["accepted"] == 1
    assert manifest["alignmentReview"]["added"] == 1
    released = HierarchicalRAGConfig(bundle_path=destination.relative_to(root))
    _, _, bundle = load_bundle(root, released)
    links = {(s, t) for s, t, r, _ in bundle["edges"] if r == va.RELATION}
    # Edges always point from the older to the newer version.
    assert links == {(f"entity:{OLD}", f"entity:{MID}"), (f"entity:{MID}", f"entity:{NEW}")}
    graph = read_json(destination / "source/graph.json")
    edge = next(e for e in graph["edges"] if e["relation_name"] == va.RELATION)
    assert edge["alignment_record"]["task"] == "T143"
    assert (destination / "citation-tree.json").read_bytes() == (
        parent / "citation-tree.json").read_bytes()


def test_rejected_candidates_never_reach_the_graph(tmp_path: Path) -> None:
    root, config, _, destination = make_publish_inputs(tmp_path)
    candidate = va.AlignmentCandidate(
        va.candidate_id("ARTICLE", provision(OLD), provision(MID)), "ARTICLE",
        provision(OLD), provision(MID), OLD, MID, 0.9, 0.1, "test")
    ledger = ledger_for([candidate], root, config)
    va.publish_alignment_release(
        root, config, write(tmp_path / "c.json", ledger),
        write(tmp_path / "r.json", review_for(ledger, "REJECT")), destination)
    graph = read_json(destination / "source/graph.json")
    assert not [e for e in graph["edges"] if e["relation_name"] == va.RELATION]


def test_same_document_or_stale_parent_alignment_is_refused(tmp_path: Path) -> None:
    root, config, _, destination = make_publish_inputs(tmp_path)
    same = va.AlignmentCandidate(
        va.candidate_id("ARTICLE", provision(OLD), provision(OLD)), "ARTICLE",
        provision(OLD), provision(OLD), OLD, OLD, 0.9, 0.1, "test")
    ledger = ledger_for([same], root, config)
    with pytest.raises(ValueError, match="different documents"):
        va.publish_alignment_release(
            root, config, write(tmp_path / "c.json", ledger),
            write(tmp_path / "r.json", review_for(ledger)), destination)
    stale = {**ledger, "parentManifestSha256": "0" * 64}
    with pytest.raises(ValueError, match="different parent"):
        va.publish_alignment_release(
            root, config, write(tmp_path / "s.json", stale),
            write(tmp_path / "r2.json", review_for(ledger)), destination)
    assert not destination.exists()


def test_loader_refuses_a_same_document_correspondence(tmp_path: Path) -> None:
    root, config, _, _ = make_publish_inputs(tmp_path)
    bundle = root / config.bundle_path
    graph = read_json(bundle / "source/graph.json")
    graph["edges"].append({
        "key": "edge:bad", "source": f"entity:{OLD}", "target": f"entity:{OLD}",
        "src_entity_name": f"entity:{OLD}", "tgt_entity_name": f"entity:{OLD}",
        "layer": "semantic", "relation_name": va.RELATION, "source_ids": [0],
        "review_status": "USER_DELEGATED_AI_REVIEWED",
        "evidence": [{"node_id": provision(OLD)}],
    })
    write(bundle / "source/graph.json", graph)
    manifest = read_json(bundle / "manifest.json")
    manifest["files"]["source/graph.json"] = sha256(bundle / "source/graph.json")
    write(bundle / "manifest.json", manifest)
    with pytest.raises(ValueError, match="different documents"):
        load_bundle(root, config)


def test_ppr_graph_traverses_correspondence_in_both_directions() -> None:
    owner = SimpleNamespace(bundle={
        "entities": {"a": {}, "b": {}},
        "edges": [("a", "b", va.RELATION, {"node"})],
    })
    graph = PaperStyleRetriever._build_graph(owner)  # type: ignore[arg-type]
    assert graph.has_edge("a", "b") and graph.has_edge("b", "a")
    assert graph["a"]["b"]["weight"] == graph["b"]["a"]["weight"] == 1.0
