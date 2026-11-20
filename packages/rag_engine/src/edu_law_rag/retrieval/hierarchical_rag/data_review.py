"""Publish explicitly reviewed graph corrections without changing source or vectors."""

from __future__ import annotations

import json
import shutil
import tempfile
from copy import deepcopy
from pathlib import Path
from typing import Any

from edu_law_rag.retrieval.hierarchical_rag.bundle import (
    HierarchicalRAGConfig,
    load_bundle,
    read_json,
    sha256,
)
from edu_law_rag.retrieval.hierarchical_rag.data_audit import audit_records


def review_graph(graph: dict[str, Any], decisions: list[dict[str, Any]]) -> dict[str, Any]:
    """Apply an audit ledger, checking old bindings; never infer legal relations."""
    result = deepcopy(graph)
    edges = {e["key"]: e for e in result["edges"]}
    entities = {n["id"]: n for n in result["nodes"]}
    seen = set()
    for decision in decisions:
        key = decision["edgeKey"]
        if key in seen or key not in edges:
            raise ValueError("Unknown or duplicate review edge")
        seen.add(key)
        edge = edges[key]
        if (
            edge["layer"] != "semantic"
            or edge["source"] != decision["expectedSource"]
            or edge["target"] != decision["expectedTarget"]
            or edge["relation_name"] != decision["expectedRelation"]
            or set(decision["sourceNodeIds"]) != {e["node_id"] for e in edge["evidence"]}
            or not decision["canonicalPages"]
            or not decision["reason"].strip()
            or decision["reviewer"] != "USER_DELEGATED_AI"
        ):
            raise ValueError("Review is stale or lacks source-bound audit metadata")
        if decision["action"] == "REJECT":
            edge["review_status"] = "REJECTED"
        elif decision["action"] == "RETARGET":
            target = decision["newTarget"]
            if target not in entities or target == edge["source"]:
                raise ValueError("Review target is missing or self-referential")
            old, new = entities[edge["target"]], entities[target]
            if (old["entity_type"], old.get("document_id")) != (
                new["entity_type"], new.get("document_id")
            ):
                raise ValueError("Retarget must preserve target type and document")
            edge["target"] = edge["tgt_entity_name"] = target
            edge["review_status"] = "USER_DELEGATED_AI_REVIEWED"
        else:
            raise ValueError("Review action must be REJECT or RETARGET")
        edge["review_record"] = deepcopy(decision)
    return result


def publish_graph_review(
    root: Path, config: HierarchicalRAGConfig, ledger: Path, destination: Path
) -> dict[str, Any]:
    """Create a new immutable release. This does not activate any consumer config."""
    root = root.resolve()
    original = (root / config.bundle_path).resolve()
    destination = destination.resolve()
    if (
        not destination.is_relative_to(root / "data/indexes")
        or destination.exists() or destination.is_relative_to(original)
    ):
        raise ValueError("Reviewed release requires a new directory under data/indexes")
    records, _, _ = load_bundle(root, config)
    manifest: dict[str, Any] = read_json(original / "manifest.json")
    review = read_json(ledger)
    if review["sourceGraphSha256"] != sha256(original / "source/graph.json"):
        raise ValueError("Review graph hash is stale")
    graph = review_graph(read_json(original / "source/graph.json"), review["decisions"])
    mapping = read_json(original / "source/mapping.json")
    crosswalk = read_json(original / "source/crosswalk.json")
    findings = audit_records(records, graph, mapping, crosswalk)
    if findings:
        raise ValueError("Reviewed release fails data integrity audit")
    for decision in review["decisions"]:
        pages: set[int] = set()
        for node in decision["sourceNodeIds"]:
            p = records[node]["provenance"]
            pages.update(range(p["canonical_page_start"], p["canonical_page_end"] + 1))
        if not pages <= set(decision["canonicalPages"]):
            raise ValueError("Review does not cover source provenance pages")
    manifest["releaseId"] = destination.name
    manifest["parentReleaseId"] = read_json(original / "manifest.json")["releaseId"]
    manifest["parentManifestSha256"] = sha256(original / "manifest.json")
    manifest["activationDecision"] = "User delegated source review and correction on 2026-10-15"
    manifest["semanticReviewPolicy"] = (
        "Only ledger decisions reviewed by delegated AI; original unreviewed statuses preserved"
    )
    manifest["counts"]["activeSemanticEdges"] = sum(
        e["layer"] == "semantic" and e.get("review_status") not in {"REJECTED", "UNRESOLVED"}
        for e in graph["edges"]
    )
    updates = {
        "source/graph.json": (json.dumps(graph, ensure_ascii=False, indent=2) + "\n").encode(),
        "source/review.json": (json.dumps(review, ensure_ascii=False, indent=2) + "\n").encode(),
    }
    return publish_review_release(root, config, destination, manifest, updates)


def publish_review_release(
    root: Path, config: HierarchicalRAGConfig, destination: Path,
    manifest: dict[str, Any], updates: dict[str, bytes],
) -> dict[str, Any]:
    """Shared atomic staging for reviewed data releases, never config activation."""
    root, destination = root.resolve(), destination.resolve()
    original = (root / config.bundle_path).resolve()
    if (
        not destination.is_relative_to(root / "data/indexes")
        or destination.exists() or destination.is_relative_to(original)
    ):
        raise ValueError("Reviewed release requires a new directory under data/indexes")
    if any(Path(p).anchor or ".." in Path(p).parts for p in updates):
        raise ValueError("Review update must stay inside the release")
    manifest = deepcopy(manifest)
    # A newly created sibling is the only cleanup target. Never leave an authorized
    # manifest at the final path when copy or final validation fails.
    with tempfile.TemporaryDirectory(prefix=".graph-review-", dir=root / "data/indexes") as temp:
        stage = Path(temp) / "release"
        stage.mkdir()
        for relative in manifest["files"]:
            target = stage / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(original / relative, target)
        for relative, content in updates.items():
            target = stage / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(content)
            manifest["files"][relative] = sha256(target)
        manifest["sourceGraphSha256"] = sha256(stage / "source/graph.json")
        (stage / "manifest.json").write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        load_bundle(root, config.model_copy(update={"bundle_path": stage.relative_to(root)}))
        destination.parent.mkdir(parents=True, exist_ok=True)
        stage.rename(destination)
    return manifest
