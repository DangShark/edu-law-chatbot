import hashlib
import json
from pathlib import Path

import pytest
from edu_law_eval.baseline_inventory import BaselinePaths, audit_baseline_inventory
from edu_law_rag.retrieval.hierarchical_rag.bundle import MODEL_ID, MODEL_REVISION


def write_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")


@pytest.fixture
def inputs(tmp_path: Path) -> tuple[BaselinePaths, Path]:
    paths = BaselinePaths.from_root(tmp_path / "baselines")
    paths.shared_library.mkdir(parents=True)
    (paths.shared_library / "runtime.py").write_text("def load_pipeline(): pass\n")
    for repo, package, script in (
        (paths.hybrid_repo, "hybrid_rag", "hybrid-rag"),
        (paths.graph_repo, "kg_rag", "kg-rag"),
    ):
        (repo / package).mkdir(parents=True)
        (repo / package / "runtime.py").write_text("def load_pipeline(): pass\n")
        (repo / "pyproject.toml").write_text(
            f'[project.scripts]\n{script} = "{package}.cli:main"\n'
        )
    records = [
        {"id": f"chunk-{index}", "text": text, "metadata": {"document_id": doc}}
        for index, (doc, text) in enumerate(
            (
                ("vnu_qd_3079_2010", "Điều 1. Một quy định."),
                ("vnu_qd_5115_2014", "Một quy định khác."),
                ("vnu_qd_3626_2022", "Chưa được ánh xạ."),
            )
        )
    ]
    paths.dense_index.mkdir(parents=True)
    lines = "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in records)
    (paths.dense_index / "chunks.jsonl").write_text(lines, encoding="utf-8")
    (paths.dense_index / "vectors.npy").write_bytes(b"fixture vectors, not inference")
    documents = []
    for row in records:
        name = row["metadata"]["document_id"] + ".md"
        source = paths.corpus_dir / name
        source.parent.mkdir(parents=True, exist_ok=True)
        source.write_text(row["text"], encoding="utf-8")
        documents.append(
            {
                "document_id": row["metadata"]["document_id"],
                "source": name,
                "sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
            }
        )
    write_json(
        paths.dense_index / "manifest.json",
        {
            "embedding_model": MODEL_ID,
            "embedding_revision": MODEL_REVISION,
            "embedding_dimension": 1024,
            "embedding_query_prefix": "",
            "embedding_passage_prefix": "",
            "embedding_max_sequence_length": 2048,
            "chunk_count": 3,
            "corpus_fingerprint": "same",
            "documents": documents,
        },
    )
    write_json(
        paths.bm25_index / "manifest.json",
        {
            "chunk_count": 3,
            "corpus_fingerprint": "same",
        },
    )
    (paths.bm25_index / "documents.jsonl").write_text("{}\n")
    write_json(paths.graph_dir / "graph.json", {"fixture": True})
    graph_hash = hashlib.sha256(b'{"fixture":true}').hexdigest()
    write_json(
        paths.graph_dir / "manifest.json",
        {
            "chunk_count": 3,
            "corpus_fingerprint": "same",
            "graph_sha256": graph_hash,
            "collection_sha256": hashlib.sha256(lines.encode()).hexdigest(),
            "status": "PUBLISHED_AUTO_REVIEWED",
            "human_reviewed": False,
        },
    )
    tree = tmp_path / "tree.json"
    write_json(
        tree,
        {
            "status": "PUBLISHED_CLEAN",
            "documents": [
                {"documentId": doc, "nodes": [{"normalizedText": text}]}
                for doc, text in (
                    ("vnu_qd_3079_2010", "Điều 1.\nMột quy định."),
                    ("vnu_qd_5115_2014", "Một quy định khác."),
                    ("vnu_qd_3626_2022", "Căn cứ chưa khớp."),
                )
            ],
        },
    )
    return paths, tree


def test_inventory_is_read_only_and_does_not_claim_canonical_mapping_or_scores(inputs):
    paths, tree = inputs
    before = {p: p.read_bytes() for p in paths.root.rglob("*") if p.is_file()}
    report = audit_baseline_inventory(paths, tree)
    assert report == audit_baseline_inventory(paths, tree)
    assert report["status"] == "INVENTORY_VERIFIED_RUNTIME_PENDING"
    assert report["canonicalTextDiagnostic"]["wholeTextMatchCount"] == 2
    assert report["canonicalTextDiagnostic"]["unmatchedChunkIds"] == ["chunk-2"]
    assert report["canonicalTextDiagnostic"]["citationBridgeReady"] is False
    assert report["methods"]["B3_GRAPH"]["usesDenseQueryEncoder"] is False
    assert report["methods"]["B3_GRAPH"]["runtimeEntryPoint"] == "kg_rag.runtime:load_pipeline"
    assert "HIERARCHICAL_RAG" not in report["methods"]
    assert set(report["methods"]) == {"B2_HYBRID", "B3_GRAPH"}
    assert report["sharedLibrary"]["role"] == "SHARED_LIBRARY_NOT_BASELINE"
    assert "hybrid_RAG/standard_rag/runtime.py" in report["fileHashes"]
    assert report["evaluationReady"] is False
    assert before == {p: p.read_bytes() for p in paths.root.rglob("*") if p.is_file()}


@pytest.mark.parametrize(
    "field,value",
    [
        ("embedding_model", "old-model"),
        ("embedding_revision", "different"),
        ("embedding_dimension", 768),
        ("embedding_query_prefix", "query: "),
        ("embedding_passage_prefix", "passage: "),
        ("embedding_max_sequence_length", 512),
    ],
)
def test_encoder_drift_fails_closed(inputs, field, value):
    paths, tree = inputs
    manifest_path = paths.dense_index / "manifest.json"
    manifest = json.loads(manifest_path.read_text("utf-8"))
    manifest[field] = value
    write_json(manifest_path, manifest)
    with pytest.raises(ValueError, match="Encoder contract"):
        audit_baseline_inventory(paths, tree)


@pytest.mark.parametrize("artifact", ["dense", "bm25", "graph"])
def test_count_and_corpus_drift_are_rejected(inputs, artifact):
    paths, tree = inputs
    folder = {"dense": paths.dense_index, "bm25": paths.bm25_index, "graph": paths.graph_dir}[
        artifact
    ]
    manifest_path = folder / "manifest.json"
    manifest = json.loads(manifest_path.read_text("utf-8"))
    manifest["chunk_count"] = 999
    write_json(manifest_path, manifest)
    with pytest.raises(ValueError, match="Chunk count"):
        audit_baseline_inventory(paths, tree)


def test_graph_chunk_collection_hash_is_checked(inputs):
    paths, tree = inputs
    target = paths.graph_dir / "manifest.json"
    manifest = json.loads(target.read_text("utf-8"))
    manifest["collection_sha256"] = "0" * 64
    write_json(target, manifest)
    with pytest.raises(ValueError, match="Graph chunk collection"):
        audit_baseline_inventory(paths, tree)


def test_document_path_escape_is_rejected_without_reading_target(inputs):
    paths, tree = inputs
    target = paths.dense_index / "manifest.json"
    manifest = json.loads(target.read_text("utf-8"))
    manifest["documents"][0]["source"] = "../.env"
    write_json(target, manifest)
    with pytest.raises(ValueError, match="Document file set"):
        audit_baseline_inventory(paths, tree)


def test_wrong_graph_checkout_identity_is_not_accepted(inputs):
    paths, tree = inputs
    (paths.graph_repo / "pyproject.toml").write_text(
        '[project.scripts]\nkg-rag = "hierarchical_rag.cli:main"\n'
    )
    with pytest.raises(ValueError, match="CLI identity"):
        audit_baseline_inventory(paths, tree)


def test_source_hashes_change_when_native_retriever_source_changes(inputs):
    paths, tree = inputs
    before = audit_baseline_inventory(paths, tree)
    (paths.graph_repo / "kg_rag/runtime.py").write_text("def load_pipeline(): return 1\n")
    after = audit_baseline_inventory(paths, tree)
    assert before["fileHashes"] != after["fileHashes"]


def test_document_identity_uses_native_decoded_text_hash_but_pins_file_bytes(inputs):
    paths, tree = inputs
    source = paths.corpus_dir / "vnu_qd_3079_2010.md"
    text = "Điều 1.\nMột quy định.\n"
    source.write_bytes(b"\xef\xbb\xbf" + text.replace("\n", "\r\n").encode("utf-8"))
    target = paths.dense_index / "manifest.json"
    manifest = json.loads(target.read_text("utf-8"))
    manifest["documents"][0]["sha256"] = hashlib.sha256(text.encode()).hexdigest()
    write_json(target, manifest)
    report = audit_baseline_inventory(paths, tree)
    assert report["fileHashes"]["data/documents/vnu_qd_3079_2010.md"].lower() == (
        hashlib.sha256(source.read_bytes()).hexdigest()
    )


def test_missing_shared_library_fails_closed(inputs):
    paths, tree = inputs
    (paths.shared_library / "runtime.py").unlink()
    with pytest.raises(ValueError, match="shared standard_rag library"):
        audit_baseline_inventory(paths, tree)
