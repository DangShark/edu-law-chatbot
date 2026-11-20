"""Import an immutable HierarchicalRAG release with verified local citation provenance."""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

import numpy as np
from pydantic.alias_generators import to_camel

from edu_law_rag.retrieval.hierarchical_rag.bundle import (
    DOCUMENT_IDS,
    MODEL_ID,
    MODEL_REVISION,
    HierarchicalRAGConfig,
    load_bundle,
    read_json,
    sha256,
)


def import_release(root: Path, source: Path, vectors: Path, destination: Path) -> dict[str, Any]:
    root, source, destination = root.resolve(), source.resolve(), destination.resolve()
    if not destination.is_relative_to(root / "data/indexes") or destination.exists():
        raise ValueError("Import requires a new directory inside data/indexes")
    tree_path = root / "data/processed/clean-tree-v1-1.json"
    clean = read_json(tree_path)
    if clean["status"] != "PUBLISHED_CLEAN":
        raise ValueError("Import requires the published local citation tree")
    old = {node["nodeId"]: node for doc in clean["documents"] for node in doc["nodes"]}
    records = {
        record["node_id"]: record
        for doc in sorted(DOCUMENT_IDS)
        for record in read_json(source / f"trees/{doc}/legal-records.json")
    }
    if set(old) != set(records):
        raise ValueError("Imported tree node IDs differ from the canonical local tree")
    for key, record in records.items():
        node = old[key]
        for field in (
            "document_id",
            "node_type",
            "parent_node_id",
            "order",
            "hierarchy_path",
            "source_text",
            "normalized_text",
        ):
            if record[field] != node[to_camel(field)]:
                raise ValueError(f"Imported tree differs at {key}: {field}")
        for field, value in record["provenance"].items():
            local = node["provenance"][to_camel(field)]
            if (value.upper() if isinstance(value, str) and "sha256" in field else value) != (
                local.upper() if isinstance(local, str) and "sha256" in field else local
            ):
                raise ValueError(f"Imported tree provenance differs at {key}: {field}")
    for doc in clean["documents"]:
        if (
            not (root / doc["canonicalPath"])
            .resolve()
            .is_relative_to((root / "data/main_data/canonical").resolve())
        ):
            raise ValueError("Citation tree source is outside the canonical corpus")
    canonical = {
        doc["canonicalPath"]: sha256(root / doc["canonicalPath"]) for doc in clean["documents"]
    }
    for doc in clean["documents"]:
        if canonical[doc["canonicalPath"]] != doc["canonicalSha256"].upper():
            raise ValueError("Canonical PDF hash differs from the published tree")
    with np.load(vectors, allow_pickle=False) as data:
        embedding = json.loads(str(data["manifest"].item()))
        if (embedding["modelId"], embedding["revision"], embedding["maxLength"]) != (
            MODEL_ID,
            MODEL_REVISION,
            2048,
        ):
            raise ValueError("Import requires the approved AITeamVN 2048 vectors")
        # Benchmark questions and cached query vectors never enter the serving bundle.
        arrays = {
            key: data[key].copy()
            for key in ("ids__families", "vectors__families", "ids__entities", "vectors__entities")
        }
    destination.mkdir(parents=True)
    for doc in sorted(DOCUMENT_IDS):
        target = destination / f"source/trees/{doc}"
        target.mkdir(parents=True)
        for name in ("legal-records.json", "tree.json"):
            shutil.copyfile(source / f"trees/{doc}/{name}", target / name)
    candidate = source / "candidate-leaf-explicit-exception-v3"
    for name in ("graph.json", "mapping.json", "audit.json"):
        shutil.copyfile(candidate / name, destination / "source" / name)
    shutil.copyfile(source / "crosswalk.json", destination / "source/crosswalk.json")
    shutil.copyfile(tree_path, destination / "citation-tree.json")
    embedding = {
        key: value for key, value in embedding.items() if key not in {"loadPath", "cacheHash"}
    }
    embedding["counts"] = {key: embedding["counts"][key] for key in ("families", "entities")}
    np.savez_compressed(destination / "vectors.npz", manifest=json.dumps(embedding), **arrays)
    files = {
        file.relative_to(destination).as_posix(): sha256(file)
        for file in sorted(destination.rglob("*"))
        if file.is_file()
    }
    graph = read_json(destination / "source/graph.json")
    manifest = {
        "schemaVersion": "edu-law-hierarchical-rag-release/1.0",
        "releaseId": destination.name,
        "documentIds": sorted(DOCUMENT_IDS),
        "activationAuthorized": True,
        "activationDecision": (
            "User authorized HierarchicalRAG migration with AITeamVN 2048 on 2026-10-01"
        ),
        "semanticReviewPolicy": (
            "Original source statuses preserved; activation is not per-edge review"
        ),
        "sourceGraphSha256": sha256(candidate / "graph.json"),
        "sourceMappingSha256": sha256(candidate / "mapping.json"),
        "embedding": embedding,
        "files": files,
        "canonicalFiles": canonical,
        "counts": {
            "treeNodes": len(records),
            "graphNodes": len(graph["nodes"]),
            "semanticEdges": sum(edge["layer"] == "semantic" for edge in graph["edges"]),
        },
    }
    (destination / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    load_bundle(root, HierarchicalRAGConfig(bundle_path=destination.relative_to(root)))
    return manifest
