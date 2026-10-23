"""Reproducible offline inspection of the actual imported serving bundle."""

from __future__ import annotations

from collections import Counter
from pathlib import Path
from typing import Any

import pymupdf

from edu_law_rag.retrieval.bookrag.bundle import BookRAGConfig, load_bundle, read_json, sha256
from edu_law_rag.retrieval.bookrag.data_audit import align_fragments, audit_records


def inspect_release(root: Path, config: BookRAGConfig) -> dict[str, Any]:
    """Return findings and review packets. Never infer semantic approval from matches."""
    base = root / config.bundle_path
    records, allowed, serving = load_bundle(root, config)
    manifest = read_json(base / "manifest.json")
    graph = read_json(base / "source/graph.json")
    mapping = read_json(base / "source/mapping.json")
    crosswalk = read_json(base / "source/crosswalk.json")
    findings = audit_records(records, graph, mapping, crosswalk)
    citation = read_json(base / "citation-tree.json")
    citation_nodes = {n["nodeId"]: n for doc in citation["documents"] for n in doc["nodes"]}
    fields = {
        "node_id": "nodeId", "document_id": "documentId", "node_type": "nodeType",
        "parent_node_id": "parentNodeId", "order": "order", "source_text": "sourceText",
        "normalized_text": "normalizedText", "hierarchy_path": "hierarchyPath",
    }
    for key, record in records.items():
        for source, target in fields.items():
            if key not in citation_nodes or record[source] != citation_nodes[key][target]:
                findings.append({"code": "CITATION_RECORD_MISMATCH", "subject": key,
                                 "detail": source})
    native_checked = 0
    for doc in manifest["documentIds"]:
        tree = read_json(base / f"source/trees/{doc}/tree.json")
        native = {n["index_id"]: n for n in tree["nodes"]}
        for key, record in records.items():
            if record["document_id"] != doc:
                continue
            native_checked += 1
            item = native.get(crosswalk[key]["nativeId"])
            parent = record["parent_node_id"]
            expected_parent = crosswalk[parent]["nativeId"] if parent else None
            if item is None or item["parent_id"] != expected_parent or (
                item["meta_info"]["content"] != record["source_text"]
            ):
                findings.append({"code": "NATIVE_RECORD_MISMATCH", "subject": key,
                                 "detail": "Native crosswalk/content/parent mismatch"})

    markdown: dict[tuple[str, int], str] = {}
    for doc in manifest["documentIds"]:
        for path in (root / "data/interim_markdown/pages" / doc).glob("page_*.md"):
            markdown[doc, int(path.stem.split("_")[-1])] = path.read_text(encoding="utf-8-sig")
    pdf_pages: dict[tuple[str, int], str] = {}
    for doc in citation["documents"]:
        if doc["documentId"] == "vnu_qd_3079_2010":
            path, offset = root / doc["canonicalPath"], 0
        elif doc["documentId"] == "vnu_qd_3626_2022":
            path = root / "data/main_data/extraction_support" / (
                "3626_2022_quy_che_dao_tao_dai_hoc_ban_text.pdf"
            )
            offset = 1
        else:
            continue  # 2014 scan requires visual inspection, not a false empty-text match.
        with pymupdf.open(path) as pdf:
            pdf_pages.update({(doc["documentId"], i + 1 + offset): p.get_text()
                              for i, p in enumerate(pdf)})

    entities = {n["id"]: n for n in graph["nodes"]}
    priority = []
    for edge in graph["edges"]:
        if edge["layer"] != "semantic" or edge["relation_name"] not in {
            "REFERS_TO", "EXCEPTION_TO", "SUPERSEDES"
        }:
            continue
        priority.append({
            "edge": edge, "sourceName": entities[edge["source"]]["name"],
            "targetName": entities[edge["target"]]["name"],
            "sourceRecords": [records[e["node_id"]] for e in edge["evidence"]],
            "targetRecords": [records[n] for n in mapping["graphToTree"].get(edge["target"], [])],
        })
    protected = {str(config.bundle_path / relative).replace("\\", "/"): sha256(base / relative)
                 for relative in ["manifest.json", *manifest["files"]]}
    protected.update(manifest["canonicalFiles"])
    for relative in [
        "data/processed/clean-tree-v1-1.json", "data/indexes/standard-v1-3/manifest.json",
        "data/benchmarks/archive/v1/gold-300-candidates-v1.json",
    ]:
        protected[relative] = sha256(root / relative)
    return {
        "schemaVersion": "edu-law-serving-data-audit/1.0", "releaseId": manifest["releaseId"],
        "scope": ("Deterministic all-record integrity plus source alignment candidates; "
                  "not legal certification"),
        "counts": {
            "treeNodes": len(records), "provisions": len(allowed), "nativeChecked": native_checked,
            "citationNodes": len(citation_nodes), "graphNodes": len(graph["nodes"]),
            "allEdges": len(graph["edges"]), "servingSemanticEdges": len(serving["edges"]),
            "mappingPairs": sum(len(v) for v in mapping["graphToTree"].values()),
            "semanticRelations": dict(Counter(e["relation_name"] for e in graph["edges"]
                                              if e["layer"] == "semantic")),
        },
        "integrityFindings": findings, "protectedHashes": protected,
        "markdownAlignment": align_fragments(records, markdown),
        "pdfTextAlignment": align_fragments(records, pdf_pages),
        "priorityReviewPacket": priority,
    }
