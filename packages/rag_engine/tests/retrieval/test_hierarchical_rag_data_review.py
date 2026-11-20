from __future__ import annotations

import hashlib
import json
from copy import deepcopy
from pathlib import Path
from typing import Any

import pytest
from edu_law_rag.retrieval.hierarchical_rag import data_review
from edu_law_rag.retrieval.hierarchical_rag.bundle import (
    DOCUMENT_IDS,
    MODEL_ID,
    MODEL_REVISION,
    HierarchicalRAGConfig,
    load_bundle,
    sha256,
)
from edu_law_rag.retrieval.hierarchical_rag.data_audit import audit_records
from edu_law_rag.retrieval.hierarchical_rag.data_review import publish_graph_review, review_graph


def fixture() -> tuple[dict[str, Any], list[dict[str, Any]]]:
    graph = {
        "nodes": [
            {"id": k, "entity_type": "PROVISION", "document_id": "doc"}
            for k in ("a", "b", "c")
        ],
        "edges": [{
            "key": "edge", "source": "a", "target": "b", "src_entity_name": "a",
            "tgt_entity_name": "b", "relation_name": "EXCEPTION_TO", "layer": "semantic",
            "review_status": "UNREVIEWED", "evidence": [{"node_id": "rule", "quote": "rule"}],
        }],
    }
    decisions = [{
        "edgeKey": "edge", "expectedSource": "a", "expectedTarget": "b",
        "expectedRelation": "EXCEPTION_TO", "action": "RETARGET", "newTarget": "c",
        "reason": "Source exception modifies the rule at c, not b.",
        "reviewer": "USER_DELEGATED_AI", "sourceNodeIds": ["rule"],
        "canonicalPages": [2],
    }]
    return graph, decisions


def test_review_retargets_with_consistent_export_alias_and_preserves_original() -> None:
    graph, decisions = fixture()
    before = deepcopy(graph)
    result = review_graph(graph, decisions)
    assert graph == before
    assert result["edges"][0]["target"] == "c"
    assert result["edges"][0]["tgt_entity_name"] == "c"
    assert result["edges"][0]["review_status"] == "USER_DELEGATED_AI_REVIEWED"
    assert result["edges"][0]["evidence"] == before["edges"][0]["evidence"]


def test_rejection_is_explicit_and_retains_edge_and_evidence_for_replay() -> None:
    graph, decisions = fixture()
    decisions[0].update(action="REJECT")
    del decisions[0]["newTarget"]
    result = review_graph(graph, decisions)
    assert len(result["edges"]) == 1
    assert result["edges"][0]["review_status"] == "REJECTED"
    assert result["edges"][0]["target"] == "b"


@pytest.mark.parametrize("field,value", [
    ("expectedTarget", "c"), ("expectedSource", "b"),
    ("expectedRelation", "REFERS_TO"), ("sourceNodeIds", ["other"]),
    ("reason", ""), ("canonicalPages", []), ("newTarget", "missing"),
    ("newTarget", "a"), ("action", "DELETE"),
])
def test_stale_unbound_or_unreviewed_decisions_are_rejected(field: str, value: Any) -> None:
    graph, decisions = fixture()
    decisions[0][field] = value
    with pytest.raises(ValueError):
        review_graph(graph, decisions)


def test_duplicate_decisions_cannot_overwrite_each_other() -> None:
    graph, decisions = fixture()
    with pytest.raises(ValueError):
        review_graph(graph, decisions * 2)


def test_cross_document_exception_retarget_is_rejected() -> None:
    graph, decisions = fixture()
    graph["nodes"][2]["document_id"] = "other"
    with pytest.raises(ValueError):
        review_graph(graph, decisions)


def make_publish_inputs(tmp_path: Path) -> tuple[Path, HierarchicalRAGConfig, Path, Path]:
    """A loader-valid synthetic release with no production data or external I/O."""
    bundle = tmp_path / "data/indexes/original"
    bundle.mkdir(parents=True)

    def write_json(relative: str, value: Any) -> None:
        target = bundle / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")

    canonical_files = {}
    nodes = []
    crosswalk = {}
    forward = {}
    reverse = {}
    all_records = {}
    text = "Rule: passed courses may be improved."
    for index, doc in enumerate(sorted(DOCUMENT_IDS)):
        canonical = f"data/main_data/canonical/{doc}.pdf"
        canonical_file = tmp_path / canonical
        canonical_file.parent.mkdir(parents=True, exist_ok=True)
        canonical_file.write_bytes(f"Synthetic canonical {doc}".encode())
        canonical_files[canonical] = sha256(canonical_file)
        node_id = f"node:{doc}:article_1"
        entity_id = f"entity:{doc}"
        record = {
            "node_id": node_id, "document_id": doc, "node_type": "ARTICLE",
            "parent_node_id": None, "hierarchy_path": [doc, "Article 1"],
            "source_text": text,
            "source_fragments": [{"source_order": 1, "text": text, "canonical_page": 2}],
            "provenance": {
                "canonical_path": canonical, "canonical_sha256": canonical_files[canonical],
                "canonical_page_start": 2, "canonical_page_end": 2,
                "source_text_sha256": hashlib.sha256(text.encode()).hexdigest(),
            },
        }
        write_json(f"source/trees/{doc}/legal-records.json", [record])
        all_records[node_id] = record
        nodes.append({
            "id": entity_id, "entity_name": entity_id, "entity_type": "PROVISION",
            "document_id": doc, "name": f"{doc} / Article 1", "source_ids": [index],
            "review_status": "UNREVIEWED", "evidence": [],
        })
        crosswalk[node_id] = {"documentId": doc, "nativeId": 1, "globalId": index}
        forward[entity_id] = [node_id]
        reverse[node_id] = [entity_id]
    source, target = nodes[0]["id"], nodes[1]["id"]
    evidence_node = forward[source][0]
    graph = {
        "nodes": nodes,
        "edges": [{
            "key": "edge:reference", "source": source, "target": target,
            "src_entity_name": source, "tgt_entity_name": target,
            "layer": "semantic", "relation_name": "REFERS_TO", "source_ids": [0],
            "review_status": "UNREVIEWED",
            "evidence": [{"node_id": evidence_node, "quote": "passed courses",
                          "start": 6, "end": 20}],
        }],
    }
    mapping = {"graphToTree": forward, "treeToGraph": reverse}
    assert audit_records(all_records, graph, mapping, crosswalk) == []
    write_json("source/graph.json", graph)
    write_json("source/mapping.json", mapping)
    write_json("source/crosswalk.json", crosswalk)
    write_json("citation-tree.json", {"fixture": "immutable citation tree"})
    # The bundle loader checks vector integrity; it does not deserialize embeddings.
    (bundle / "vectors.npz").write_bytes(b"opaque synthetic vector artifact")
    files = {
        p.relative_to(bundle).as_posix(): sha256(p)
        for p in bundle.rglob("*") if p.is_file()
    }
    write_json("manifest.json", {
        "releaseId": "original", "documentIds": sorted(DOCUMENT_IDS),
        "activationAuthorized": True, "files": files, "canonicalFiles": canonical_files,
        "embedding": {
            "modelId": MODEL_ID, "revision": MODEL_REVISION, "maxLength": 2048,
            "dimension": 1024, "queryPrefix": "", "passagePrefix": "",
        },
        "counts": {"activeSemanticEdges": 1},
    })
    ledger = tmp_path / "review.json"
    ledger.write_text(json.dumps({
        "sourceGraphSha256": sha256(bundle / "source/graph.json"),
        "decisions": [{
            "edgeKey": "edge:reference", "expectedSource": source, "expectedTarget": target,
            "expectedRelation": "REFERS_TO", "action": "REJECT",
            "reason": "Synthetic review confirms this relation is not supported.",
            "reviewer": "USER_DELEGATED_AI", "sourceNodeIds": [evidence_node],
            "canonicalPages": [2],
        }],
    }), encoding="utf-8")
    config = HierarchicalRAGConfig(bundle_path=bundle.relative_to(tmp_path))
    return tmp_path, config, ledger, tmp_path / "data/indexes/reviewed"


@pytest.fixture
def publish_inputs(tmp_path: Path) -> tuple[Path, HierarchicalRAGConfig, Path, Path]:
    return make_publish_inputs(tmp_path)


def directory_bytes(path: Path) -> dict[str, bytes]:
    return {p.relative_to(path).as_posix(): p.read_bytes() for p in path.rglob("*") if p.is_file()}


def test_publish_creates_loadable_release_without_rejected_edge_and_preserves_source(
    publish_inputs: tuple[Path, HierarchicalRAGConfig, Path, Path],
) -> None:
    root, config, ledger, destination = publish_inputs
    original = root / config.bundle_path
    before = directory_bytes(original)
    assert len(load_bundle(root, config)[2]["edges"]) == 1

    manifest = publish_graph_review(root, config, ledger, destination)

    reviewed = config.model_copy(update={"bundle_path": destination.relative_to(root)})
    assert load_bundle(root, reviewed)[2]["edges"] == []
    assert directory_bytes(original) == before
    for relative in ("citation-tree.json", "vectors.npz", "source/mapping.json"):
        assert (destination / relative).read_bytes() == before[relative]
    assert manifest["parentManifestSha256"] == sha256(original / "manifest.json")
    assert manifest["parentReleaseId"] == "original"
    assert manifest["releaseId"] == "reviewed"
    assert manifest["counts"]["activeSemanticEdges"] == 0
    assert manifest["files"]["source/review.json"] == sha256(destination / "source/review.json")
    assert json.loads((destination / "source/review.json").read_text()) == json.loads(
        ledger.read_text()
    )
    graph = json.loads((destination / "source/graph.json").read_text())
    assert len(graph["edges"]) == 1
    assert graph["edges"][0]["review_status"] == "REJECTED"


def test_publish_rejects_stale_graph_hash_before_writing(
    publish_inputs: tuple[Path, HierarchicalRAGConfig, Path, Path],
) -> None:
    root, config, ledger, destination = publish_inputs
    before = directory_bytes(root / config.bundle_path)
    review = json.loads(ledger.read_text())
    review["sourceGraphSha256"] = "0" * 64
    ledger.write_text(json.dumps(review), encoding="utf-8")
    with pytest.raises(ValueError, match="hash is stale"):
        publish_graph_review(root, config, ledger, destination)
    assert not destination.exists()
    assert directory_bytes(root / config.bundle_path) == before


@pytest.mark.parametrize("destination_kind", ["original", "outside"])
def test_publish_rejects_existing_or_outside_destination_without_writing(
    publish_inputs: tuple[Path, HierarchicalRAGConfig, Path, Path], destination_kind: str,
) -> None:
    root, config, ledger, _ = publish_inputs
    original = root / config.bundle_path
    before = directory_bytes(root)
    destination = original if destination_kind == "original" else root / "outside-indexes"
    with pytest.raises(ValueError, match="new directory under data/indexes"):
        publish_graph_review(root, config, ledger, destination)
    assert directory_bytes(root) == before
    if destination_kind == "outside":
        assert not destination.exists()


def test_copy_failure_leaves_no_partial_release_or_staging_directory(
    publish_inputs: tuple[Path, HierarchicalRAGConfig, Path, Path], monkeypatch: pytest.MonkeyPatch,
) -> None:
    root, config, ledger, destination = publish_inputs
    original = root / config.bundle_path
    before = directory_bytes(original)
    indexes = root / "data/indexes"
    children_before = set(indexes.iterdir())

    def fail_copy(*args: Any, **kwargs: Any) -> None:
        raise OSError("injected copy failure")

    monkeypatch.setattr(data_review.shutil, "copyfile", fail_copy)
    with pytest.raises(OSError, match="injected copy failure"):
        publish_graph_review(root, config, ledger, destination)

    assert not destination.exists()
    assert directory_bytes(original) == before
    assert set(indexes.iterdir()) == children_before


def test_final_validation_failure_leaves_no_partial_release_or_staging_directory(
    publish_inputs: tuple[Path, HierarchicalRAGConfig, Path, Path], monkeypatch: pytest.MonkeyPatch,
) -> None:
    root, config, ledger, destination = publish_inputs
    original = root / config.bundle_path
    before = directory_bytes(original)
    indexes = root / "data/indexes"
    children_before = set(indexes.iterdir())
    calls = 0

    def fail_final_load(*args: Any, **kwargs: Any) -> Any:
        nonlocal calls
        calls += 1
        if calls == 2:
            raise ValueError("injected final validation failure")
        return load_bundle(*args, **kwargs)

    monkeypatch.setattr(data_review, "load_bundle", fail_final_load)
    with pytest.raises(ValueError, match="injected final validation failure"):
        publish_graph_review(root, config, ledger, destination)

    assert not destination.exists()
    assert directory_bytes(original) == before
    assert set(indexes.iterdir()) == children_before
