"""Publish a primary-reviewed graph with source-bound scope and vector corrections."""

from __future__ import annotations

import hashlib
import io
import json
from collections import Counter
from pathlib import Path
from typing import Any

import numpy as np

from edu_law_rag.retrieval.hierarchical_rag.bundle import (
    HierarchicalRAGConfig,
    load_bundle,
    read_json,
    sha256,
)
from edu_law_rag.retrieval.hierarchical_rag.data_audit import audit_records
from edu_law_rag.retrieval.hierarchical_rag.data_review import publish_review_release
from edu_law_rag.retrieval.hierarchical_rag.encoder import load_encoder
from edu_law_rag.retrieval.hierarchical_rag.full_review import (
    apply_primary_review,
    compile_primary_review,
)
from edu_law_rag.retrieval.hierarchical_rag.vectors import EmbeddingStore, stable_id


def audit_scope_metadata(nodes: list[dict[str, Any]], records: dict[str, Any]) -> list[str]:
    """Integrity only; primary decisions, not this check, establish semantic scope."""
    findings = []
    for node in nodes:
        scope = node.get("scope")
        if scope is None:
            continue
        kinds = {"SUBJECT", "PROGRAM", "COHORT", "CONDITION", "COMPOSITE"}
        if scope.get("scope_kind") not in kinds:
            findings.append(node["id"] + ": invalid scope kind")
        for field in ("program", "cohort", "condition"):
            for evidence in scope.get(field, []):
                source = records.get(evidence.get("node_id"), {})
                if (
                    not evidence.get("quote")
                    or evidence["quote"] not in source.get("source_text", "")
                    or source.get("document_id") != node.get("document_id")
                ):
                    findings.append(node["id"] + ": invalid scope quote/document binding")
    return findings


def entity_vector_inputs(graph: dict[str, Any]) -> dict[str, str]:
    """Exactly the serving loader's entity representation, including existing aliases."""
    return {
        n["id"]: " ".join([n["name"], *n.get("aliases", [])])
        for n in graph["nodes"]
        if n["entity_type"] != "DOCUMENT"
    }


def _updated_vectors(
    root: Path,
    config: HierarchicalRAGConfig,
    original: Path,
    before: dict[str, Any],
    after: dict[str, Any],
) -> tuple[bytes, dict[str, Any], dict[str, Any]]:
    old_inputs, new_inputs = entity_vector_inputs(before), entity_vector_inputs(after)
    if old_inputs.keys() != new_inputs.keys():
        raise ValueError("Reviewed graph must preserve entity identities for vector patching")
    changed = sorted(k for k in new_inputs if new_inputs[k] != old_inputs[k])
    with np.load(original / "vectors.npz", allow_pickle=False) as archive:
        arrays = {k: archive[k].copy() for k in archive.files}
    embedding = json.loads(str(arrays["manifest"].item()))
    receipt = {
        "parentVectorsSha256": sha256(original / "vectors.npz"),
        "embeddingContract": read_json(original / "manifest.json")["embedding"],
        "changedEntities": [
            {
                "id": k,
                "oldInputHash": stable_id(old_inputs[k]),
                "newInputHash": stable_id(new_inputs[k]),
                "newInput": new_inputs[k],
            }
            for k in changed
        ],
        "familyVectorsUnchanged": True,
        "unmodifiedEntityVectorsUnchanged": True,
        "retiredRows": "Inactive replay rows; excluded from the active entity catalog",
    }
    if not changed:
        return (original / "vectors.npz").read_bytes(), embedding, receipt
    encoder = load_encoder(root, config.model_cache_path)
    values: np.ndarray[Any, Any] = np.asarray(
        encoder.embed_documents([new_inputs[k] for k in changed]), dtype=np.float32
    )
    if (
        values.shape != (len(changed), 1024)
        or not np.isfinite(values).all()
        or not np.allclose(np.linalg.norm(values, axis=1), 1.0, atol=0.002)
    ):
        raise ValueError("Invalid reviewed entity embedding count/dimension/norm")
    positions = {str(k): i for i, k in enumerate(arrays["ids__entities"])}
    if not set(changed) <= positions.keys():
        raise ValueError("Reviewed entity embedding ID is missing")
    for identity, vector in zip(changed, values, strict=True):
        arrays["vectors__entities"][positions[identity]] = vector
    embedding["parentRequestHash"] = embedding.get("requestHash")
    embedding["requestHash"] = stable_id(json.dumps(receipt, ensure_ascii=False, sort_keys=True))
    embedding["reviewPatchEntities"] = len(changed)
    embedding["buildTimingScope"] = "Base timing retained; entity overlay recorded separately"
    arrays["manifest"] = np.asarray(json.dumps(embedding, ensure_ascii=False))
    stream = io.BytesIO()
    np.savez_compressed(stream, **arrays)
    return stream.getvalue(), embedding, receipt


def publish_full_graph_review(
    root: Path,
    config: HierarchicalRAGConfig,
    notes_path: Path,
    destination: Path,
) -> dict[str, Any]:
    """Compile explicit primary decisions, validate, re-embed labels and atomically publish.

    Does not activate runtime config or call any remote inference provider.
    """
    root, destination = root.resolve(), destination.resolve()
    original = (root / config.bundle_path).resolve()
    if (
        not destination.is_relative_to(root / "data/indexes")
        or destination.exists()
        or destination.is_relative_to(original)
    ):
        raise ValueError("Reviewed release requires a new directory under data/indexes")
    records, _, _ = load_bundle(root, config)
    manifest = read_json(original / "manifest.json")
    old_graph = read_json(original / "source/graph.json")
    mapping = read_json(original / "source/mapping.json")
    notes = read_json(notes_path)
    ledger = compile_primary_review(
        old_graph, records, mapping["graphToTree"], notes, sha256(original / "source/graph.json")
    )
    graph = apply_primary_review(old_graph, ledger["decisions"])
    findings = audit_records(records, graph, mapping, read_json(original / "source/crosswalk.json"))
    if findings or audit_scope_metadata(graph["nodes"], records):
        raise ValueError("Full graph review fails source/scope integrity audit")
    EmbeddingStore(original / "vectors.npz")
    vectors, embedding, vector_receipt = _updated_vectors(root, config, original, old_graph, graph)
    graph["full_review"] = {
        "task": "T128",
        "reviewer": ledger["reviewer"],
        "ledger": "source/full-review.json",
        "humanLegalCertification": False,
    }
    old_manifest_hash = sha256(original / "manifest.json")
    manifest.update(
        releaseId=destination.name,
        parentReleaseId=manifest["releaseId"],
        parentManifestSha256=old_manifest_hash,
        semanticReviewPolicy=(
            "Full per-record source review by delegated primary AI; not human legal certification"
        ),
        activationDecision="User delegated exhaustive source review on 2026-10-15",
        embedding=embedding,
    )
    counts = Counter((d["kind"], d["verdict"]) for d in ledger["decisions"])
    manifest["semanticReview"] = {
        "reviewer": ledger["reviewer"],
        "nodes": len(graph["nodes"]),
        "edges": len(graph["edges"]),
        "semanticEdges": sum(e["layer"] == "semantic" for e in graph["edges"]),
        "nodeRepairs": counts["nodes", "REPAIR"],
        "nodeRejections": counts["nodes", "REJECT"],
        "edgeRepairs": counts["edges", "REPAIR"],
        "edgeRejections": counts["edges", "REJECT"],
        "unresolved": counts["nodes", "UNRESOLVED"] + counts["edges", "UNRESOLVED"],
        "humanLegalCertification": False,
    }
    manifest["counts"]["activeGraphNodes"] = sum(
        n["review_status"] not in {"REJECTED", "UNRESOLVED"} for n in graph["nodes"]
    )
    manifest["counts"]["activeSemanticEdges"] = sum(
        e["layer"] == "semantic" and e["review_status"] not in {"REJECTED", "UNRESOLVED"}
        for e in graph["edges"]
    )

    def json_bytes(value: Any) -> bytes:
        return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8")

    updates = {
        "source/graph.json": json_bytes(graph),
        "source/full-review.json": json_bytes(ledger),
        "source/full-review-notes.json": json_bytes(notes),
        "source/vector-review.json": json_bytes(vector_receipt),
        "vectors.npz": vectors,
    }
    # A vector artifact must pass its real reader before the atomic publication.
    # np.load supports BytesIO, but EmbeddingStore's public contract takes a path;
    # validate the patched arrays here with the same invariants.
    with np.load(io.BytesIO(vectors), allow_pickle=False) as patched:
        for collection in ("families", "entities"):
            ids = patched[f"ids__{collection}"]
            matrix = patched[f"vectors__{collection}"].astype(np.float32)
            if (
                len(set(map(str, ids))) != len(ids)
                or matrix.shape != (len(ids), 1024)
                or not np.isfinite(matrix).all()
                or not np.allclose(np.linalg.norm(matrix, axis=1), 1.0, atol=0.002)
            ):
                raise ValueError("Invalid patched embedding artifact")
    manifest["reviewLedgerSha256"] = (
        hashlib.sha256(updates["source/full-review.json"]).hexdigest().upper()
    )
    return publish_review_release(root, config, destination, manifest, updates)
