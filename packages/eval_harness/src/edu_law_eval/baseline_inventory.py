"""Read-only inventory of native baselines, not approval of evaluation parity."""

from __future__ import annotations

import hashlib
import json
import re
import tomllib
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from edu_law_rag.retrieval.hierarchical_rag.bundle import MODEL_ID, MODEL_REVISION, sha256

DOCUMENT_IDS = ("vnu_qd_3079_2010", "vnu_qd_5115_2014", "vnu_qd_3626_2022")
ENCODER_CONTRACT = {
    "embedding_model": MODEL_ID,
    "embedding_revision": MODEL_REVISION,
    "embedding_dimension": 1024,
    "embedding_query_prefix": "",
    "embedding_passage_prefix": "",
    "embedding_max_sequence_length": 2048,
}


@dataclass(frozen=True)
class BaselinePaths:
    """Explicit operator-selected checkout root; never populated from a question."""

    root: Path

    @classmethod
    def from_root(cls, root: Path) -> BaselinePaths:
        return cls(root=root.resolve())

    @property
    def hybrid_repo(self) -> Path:
        return self.root / "hybrid_RAG"

    @property
    def shared_library(self) -> Path:
        """Reconstructed ``standard_rag`` library (16/10/2026); shared, not a baseline."""
        return self.hybrid_repo / "standard_rag"

    @property
    def graph_repo(self) -> Path:
        return self.root / "Graph_RAG"

    @property
    def corpus_dir(self) -> Path:
        return self.root / "data/documents"

    @property
    def dense_index(self) -> Path:
        """Shared chunk store/vectors used by HybridRAG (dense branch) and GraphRAG."""
        return self.hybrid_repo / "artifacts/index-vietnamese-embedding"

    @property
    def bm25_index(self) -> Path:
        return self.hybrid_repo / "artifacts/bm25-vietnamese-embedding"

    @property
    def graph_dir(self) -> Path:
        return self.root / "data/kg_rag"


def _object(path: Path) -> dict[str, Any]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError("Baseline JSON metadata must be an object")
    return payload


def _text_key(text: str) -> str:
    return re.sub(r"\s+", "", unicodedata.normalize("NFC", text)).casefold()


def audit_baseline_inventory(paths: BaselinePaths, clean_tree_path: Path) -> dict[str, Any]:
    """Verify identities and pin files without importing code or opening credentials.

    Whole-text matches across a document are only a conservative diagnostic:
    they do not validate page, structural boundary, legal correctness or citation
    mapping. Native runtime validation and the canonical bridge remain separate.
    """
    files: set[Path] = set()
    methods: dict[str, Any] = {}
    # Thesis baselines are HybridRAG-only, GraphRAG-only and HierarchicalRAG-only (user,
    # 16/10/2026); B1 Dense/standard_RAG is not a comparison method. HierarchicalRAG-only
    # is the internal forced branch and is not part of this native inventory.
    if not (paths.shared_library / "runtime.py").is_file():
        raise ValueError("Missing shared standard_rag library inside hybrid_RAG")
    files.update(paths.shared_library.rglob("*.py"))
    for method, repo, package, script, algorithm, dense_query in (
        ("B2_HYBRID", paths.hybrid_repo, "hybrid_rag", "hybrid-rag", "DENSE_BM25_RRF", True),
        ("B3_GRAPH", paths.graph_repo, "kg_rag", "kg-rag", "ENTITY_GRAPH_TRAVERSAL", False),
    ):
        project_path = repo / "pyproject.toml"
        project = tomllib.loads(project_path.read_text(encoding="utf-8"))
        if project.get("project", {}).get("scripts", {}).get(script) != f"{package}.cli:main":
            raise ValueError(f"Baseline CLI identity mismatch: {method}")
        runtime_path = repo / package / "runtime.py"
        if not runtime_path.is_file():
            raise ValueError(f"Missing native runtime: {method}")
        files.add(project_path)
        files.update((repo / package).rglob("*.py"))
        methods[method] = {
            "checkout": str(repo),
            "cliEntryPoint": f"{package}.cli:main",
            "runtimeEntryPoint": f"{package}.runtime:load_pipeline",
            "retrievalAlgorithm": algorithm,
            "usesDenseQueryEncoder": dense_query,
            "retrievalUnit": "NATIVE_LEGAL_CHUNK",
            "nativeFinalTopK": 5,
        }

    dense = _object(paths.dense_index / "manifest.json")
    sparse = _object(paths.bm25_index / "manifest.json")
    graph = _object(paths.graph_dir / "manifest.json")
    if any(dense.get(key) != value for key, value in ENCODER_CONTRACT.items()):
        raise ValueError("Encoder contract differs from the pinned AITeamVN profile")
    lines = [
        line
        for line in (paths.dense_index / "chunks.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    chunks = [json.loads(line) for line in lines]
    if not chunks or len({item["id"] for item in chunks}) != len(chunks):
        raise ValueError("Native chunk collection is empty or contains duplicate IDs")
    if any(manifest.get("chunk_count") != len(chunks) for manifest in (dense, sparse, graph)):
        raise ValueError("Chunk count differs between native artifacts")
    fingerprint = dense.get("corpus_fingerprint")
    if not fingerprint or any(
        manifest.get("corpus_fingerprint") != fingerprint for manifest in (sparse, graph)
    ):
        raise ValueError("Native corpus fingerprint mismatch")
    collection_hash = hashlib.sha256(
        ("\n".join(line.strip() for line in lines) + "\n").encode("utf-8")
    ).hexdigest()
    if graph.get("collection_sha256") != collection_hash:
        raise ValueError("Graph chunk collection differs from the active Dense chunk store")
    graph_payload = _object(paths.graph_dir / "graph.json")
    graph_hash = hashlib.sha256(
        json.dumps(graph_payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode(
            "utf-8"
        )
    ).hexdigest()
    if graph.get("graph_sha256") != graph_hash:
        raise ValueError("Native graph hash mismatch")
    if graph.get("status") != "PUBLISHED_AUTO_REVIEWED":
        raise ValueError("Native graph is not published for query-time use")

    expected_names = {doc + ".md" for doc in DOCUMENT_IDS}
    documents = dense.get("documents", [])
    if (
        {item.get("source") for item in documents} != expected_names
        or {item.get("document_id") for item in documents} != set(DOCUMENT_IDS)
        or len(documents) != len(DOCUMENT_IDS)
        or {path.name for path in paths.corpus_dir.glob("*.md")} != expected_names
    ):
        raise ValueError("Document file set differs from the three locked logical documents")
    for item in documents:
        if item["source"] != item["document_id"] + ".md":
            raise ValueError("Document source/ID ownership mismatch")
        path = paths.corpus_dir / item["source"]
        if not path.resolve().is_relative_to(paths.corpus_dir.resolve()):
            raise ValueError("Document source escapes the corpus directory")
        # Native corpus.py hashes decoded utf-8-sig text (universal newlines),
        # not file bytes. Keep a separate byte hash in fileHashes for provenance.
        native_hash = hashlib.sha256(path.read_text(encoding="utf-8-sig").encode()).hexdigest()
        if native_hash != item["sha256"]:
            raise ValueError("Native document hash differs from the Dense manifest")
        files.add(path)
    if {item["metadata"]["document_id"] for item in chunks} != set(DOCUMENT_IDS):
        raise ValueError("Native chunks differ from the locked logical document set")

    tree = _object(clean_tree_path)
    if tree.get("status") != "PUBLISHED_CLEAN":
        raise ValueError("Canonical diagnostic requires a published Clean Tree")
    tree_docs = tree.get("documents", [])
    if len(tree_docs) != len(DOCUMENT_IDS) or {item["documentId"] for item in tree_docs} != set(
        DOCUMENT_IDS
    ):
        raise ValueError("Tree logical document set differs from the native corpus")
    text_by_document = {
        doc["documentId"]: _text_key("\n".join(node["normalizedText"] for node in doc["nodes"]))
        for doc in tree_docs
    }
    unmatched = [
        item["id"]
        for item in chunks
        if not item["text"].strip()
        or _text_key(item["text"]) not in text_by_document[item["metadata"]["document_id"]]
    ]
    for folder, names in (
        (paths.dense_index, ("manifest.json", "chunks.jsonl", "vectors.npy")),
        (paths.bm25_index, ("manifest.json", "documents.jsonl")),
        (paths.graph_dir, ("manifest.json", "graph.json")),
    ):
        files.update(folder / name for name in names)
    for path in files:
        if not path.resolve().is_relative_to(paths.root):
            raise ValueError("Baseline source/artifact escapes the checkout root")
    return {
        "schemaVersion": "baseline-inventory-v2",
        "status": "INVENTORY_VERIFIED_RUNTIME_PENDING",
        "evaluationReady": False,
        "baselineRoot": str(paths.root),
        "methods": methods,
        "sharedLibrary": {
            "path": paths.shared_library.relative_to(paths.root).as_posix(),
            "role": "SHARED_LIBRARY_NOT_BASELINE",
            "provenance": "RECONSTRUCTED_20261016",
        },
        "encoder": dict(ENCODER_CONTRACT),
        "nativeChunkCount": len(chunks),
        "nativeCorpusFingerprint": fingerprint,
        "nativeCollectionSha256": collection_hash,
        "treeSha256": sha256(clean_tree_path),
        "fileHashes": {
            path.relative_to(paths.root).as_posix(): sha256(path) for path in sorted(files)
        },
        "graphHumanReviewed": graph.get("human_reviewed") is True,
        "canonicalTextDiagnostic": {
            "normalization": "NFC_CASEFOLD_WHITESPACE_REMOVAL_V1",
            "wholeTextMatchCount": len(chunks) - len(unmatched),
            "unmatchedChunkIds": unmatched,
            "citationBridgeReady": False,
            "policy": "TEXT_MATCH_IS_NOT_BOUNDARY_PAGE_OR_LEGAL_APPROVAL",
        },
        "conditions": {
            "RAW_BASELINE": "Native retriever and original generator; not common Qwen workflow",
            "COMMON_WORKFLOW": "PENDING_CANONICAL_BRIDGE_AND_FAKE_PROVIDER_PARITY",
        },
    }
