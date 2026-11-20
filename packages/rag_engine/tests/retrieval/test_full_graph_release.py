from __future__ import annotations

import json
from copy import deepcopy
from typing import Any

import numpy as np
import pytest
from edu_law_rag.retrieval.hierarchical_rag import data_review, full_release
from edu_law_rag.retrieval.hierarchical_rag.bundle import load_bundle, read_json, sha256
from edu_law_rag.retrieval.hierarchical_rag.full_review import record_hash
from edu_law_rag.retrieval.hierarchical_rag.vectors import EmbeddingStore
from test_hierarchical_rag_data_review import directory_bytes, make_publish_inputs


@pytest.fixture
def full_inputs(tmp_path):
    root, config, _, destination = make_publish_inputs(tmp_path)
    original = root / config.bundle_path
    manifest = read_json(original / "manifest.json")
    graph = read_json(original / "source/graph.json")
    mapping = read_json(original / "source/mapping.json")
    first = graph["nodes"][0]
    source = mapping["graphToTree"][first["id"]][0]
    concept = {
        "id": "concept",
        "entity_type": "LEGAL_CONCEPT",
        "document_id": first["document_id"],
        "name": "old label",
        "description": "old label",
        "aliases": ["old label"],
        "source_ids": [0],
        "evidence": [{"node_id": source, "quote": "passed courses", "start": 6, "end": 20}],
    }
    graph["nodes"].append(concept)
    mapping["graphToTree"]["concept"] = [source]
    mapping["treeToGraph"][source].append("concept")
    for relative, value in (("source/graph.json", graph), ("source/mapping.json", mapping)):
        (original / relative).write_text(json.dumps(value), encoding="utf-8")
    manifest["embedding"]["requestHash"] = "base-request"
    with (original / "vectors.npz").open("wb") as stream:
        np.savez_compressed(
            stream,
            manifest=json.dumps(manifest["embedding"]),
            ids__entities=[n["id"] for n in graph["nodes"]],
            vectors__entities=np.eye(4, 1024, dtype=np.float32),
            ids__families=["family"],
            vectors__families=np.eye(1, 1024, dtype=np.float32),
        )
    for relative in manifest["files"]:
        manifest["files"][relative] = sha256(original / relative)
    (original / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    notes = {
        "reviewStatus": "COMPLETE_PRIMARY_SOURCE_REVIEW",
        "readPacketRanges": [[0, 2]],
        "defaultDisposition": "KEEP_AFTER_PRIMARY_SOURCE_REVIEW",
        "sourceGraphSha256": sha256(original / "source/graph.json"),
        "nodeRepairs": {"3": {"name": "new supported label", "reason": "Reviewed label"}},
        "edgeRejections": {"0": "Unsupported synthetic reference"},
    }
    path = root / "notes.json"
    path.write_text(json.dumps(notes), encoding="utf-8")
    return root, config, path, destination


def fake_encoder(*args: Any):
    class Encoder:
        def embed_documents(self, texts):
            assert texts == ["new supported label new supported label"]
            return tuple(tuple(row) for row in np.eye(1, 1024, k=8, dtype=np.float32))

    return Encoder()


def test_full_publication_reembeds_only_changed_entities_and_preserves_inputs(
    full_inputs,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root, config, notes, destination = full_inputs
    original = root / config.bundle_path
    before = directory_bytes(original)
    monkeypatch.setattr(full_release, "load_encoder", fake_encoder)
    manifest = full_release.publish_full_graph_review(root, config, notes, destination)
    active = config.model_copy(update={"bundle_path": destination.relative_to(root)})
    assert load_bundle(root, active)[2]["edges"] == []
    assert directory_bytes(original) == before
    assert (destination / "citation-tree.json").read_bytes() == before["citation-tree.json"]
    assert (destination / "source/mapping.json").read_bytes() == before["source/mapping.json"]
    vectors = EmbeddingStore(destination / "vectors.npz")
    base = EmbeddingStore(original / "vectors.npz")
    for name in ("families", "entities"):
        ids = ["family"] if name == "families" else list(load_bundle(root, config)[2]["entities"])
        for identity in ids:
            if identity != "concept":
                assert np.array_equal(vectors.vector(name, identity), base.vector(name, identity))
    assert not np.array_equal(
        vectors.vector("entities", "concept"), base.vector("entities", "concept")
    )
    receipt = read_json(destination / "source/vector-review.json")
    assert len(receipt["changedEntities"]) == 1
    assert receipt["changedEntities"][0]["id"] == "concept"
    assert manifest["embedding"]["requestHash"] != "base-request"
    assert manifest["semanticReview"]["nodes"] == 4
    assert manifest["semanticReview"]["edges"] == 1


def test_invalid_vectors_fail_before_publication(
    full_inputs, monkeypatch: pytest.MonkeyPatch
) -> None:
    root, config, notes, destination = full_inputs

    class BadEncoder:
        def embed_documents(self, texts):
            return ((float("nan"),),)

    monkeypatch.setattr(full_release, "load_encoder", lambda *args: BadEncoder())
    before = directory_bytes(root / config.bundle_path)
    with pytest.raises(ValueError, match="embedding"):
        full_release.publish_full_graph_review(root, config, notes, destination)
    assert not destination.exists()
    assert directory_bytes(root / config.bundle_path) == before


def test_full_review_copy_failure_is_atomic(full_inputs, monkeypatch: pytest.MonkeyPatch) -> None:
    root, config, notes, destination = full_inputs
    monkeypatch.setattr(full_release, "load_encoder", fake_encoder)
    before = set((root / "data/indexes").iterdir())

    def fail_copy(*args):
        raise OSError("injected full review copy failure")

    monkeypatch.setattr(data_review.shutil, "copyfile", fail_copy)
    with pytest.raises(OSError, match="injected"):
        full_release.publish_full_graph_review(root, config, notes, destination)
    assert set((root / "data/indexes").iterdir()) == before


def test_scope_quotes_and_document_binding_are_checked() -> None:
    records = {"r": {"source_text": "actual condition", "document_id": "doc"}}
    node = {
        "id": "s",
        "document_id": "doc",
        "scope": {
            "scope_kind": "CONDITION",
            "program": [],
            "cohort": [],
            "condition": [{"node_id": "r", "quote": "actual condition"}],
        },
    }
    assert full_release.audit_scope_metadata([node], records) == []
    bad = deepcopy(node)
    bad["scope"]["condition"][0]["quote"] = "invented"
    assert full_release.audit_scope_metadata([bad], records)
    bad = deepcopy(node)
    bad["document_id"] = "other"
    assert full_release.audit_scope_metadata([bad], records)
    assert record_hash(node) != record_hash(bad)
