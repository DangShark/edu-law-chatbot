"""Mapping integrity and inherited source-review lineage, not automatic legal approval."""

from __future__ import annotations

from collections import Counter
from pathlib import Path
from typing import Any

from edu_law_rag.retrieval.bookrag.bundle import BookRAGConfig, load_bundle, read_json, sha256
from edu_law_rag.retrieval.bookrag.data_audit import audit_records
from edu_law_rag.retrieval.bookrag.full_review import apply_primary_review, record_hash


def inspect_mapping_alignment(
    records: dict[str, Any], graph: dict[str, Any], mapping: dict[str, Any],
    crosswalk: dict[str, Any], ledger: dict[str, Any], parent_graph: dict[str, Any],
) -> dict[str, Any]:
    """Account for every pair and replay T128 decisions without changing any input.

    Hash/source correspondence establishes reuse of an existing review, not a
    fresh semantic judgment. Rejected-node mappings remain historical records;
    the serving loader, checked separately, must exclude those entities.
    """
    replay = apply_primary_review(parent_graph, ledger["decisions"])
    expected_nodes = {n["id"]: n for n in replay["nodes"]}
    nodes = {n["id"]: n for n in graph["nodes"]}
    decisions = {d["id"]: d for d in ledger["decisions"] if d["kind"] == "nodes"}
    findings = audit_records(records, graph, mapping, crosswalk)

    def add(code: str, subject: str, detail: str) -> None:
        findings.append({"code": code, "subject": subject, "detail": detail})

    forward = mapping["graphToTree"]
    reverse = mapping["treeToGraph"]
    native = mapping["nativeGlobalTreeToGraph"]
    pairs = {(entity, node) for entity, linked in forward.items() for node in linked}
    if pairs != {(entity, node) for node, linked in reverse.items() for entity in linked}:
        add("MAPPING_REVERSE_MISMATCH", "treeToGraph", "Pair sets differ")
    expected_native: dict[str, set[str]] = {}
    for entity, source in pairs:
        if source in crosswalk:
            expected_native.setdefault(str(crosswalk[source]["globalId"]), set()).add(entity)
    if expected_native != {key: set(value) for key, value in native.items()}:
        add("MAPPING_GLOBAL_REVERSE_MISMATCH", "nativeGlobalTreeToGraph", "Global pair sets differ")
    for view, entries in mapping.items():
        for key, values in entries.items():
            if len(values) != len(set(values)):
                add("MAPPING_DUPLICATE", view + ":" + key, "Repeated mapped ID")
    for entity in set(forward) - nodes.keys():
        add("MAPPING_UNKNOWN_ENTITY", entity, "Mapping entity is absent from graph")
    if nodes.keys() != expected_nodes.keys():
        add("MAPPING_REVIEW_ENTITY_SET_MISMATCH", "graph", "T128 entity identities differ")
    for key, node in nodes.items():
        linked = set(forward.get(key, []))
        if not linked:
            add("MAPPING_UNMAPPED_ENTITY", key, "Raw graph entity has no provenance mapping")
        if node != expected_nodes.get(key):
            add("MAPPING_REVIEW_ENTITY_MISMATCH", key, "Current entity differs from T128 replay")
        if node["entity_type"] in {"LEGAL_CONCEPT", "APPLICABILITY_SCOPE"}:
            if linked != {e["node_id"] for e in node.get("evidence", [])}:
                add("MAPPING_EVIDENCE_NODE_MISMATCH", key, "Mapping and entity evidence differ")
        elif len(linked) != 1:
            add("MAPPING_STRUCTURAL_CARDINALITY", key, "Document/provision needs one own source")
        for source in linked:
            record = records.get(source)
            if record is None:
                add("MAPPING_UNKNOWN_SOURCE", key, source)
                continue
            if node.get("document_id") != record["document_id"]:
                add("MAPPING_DOCUMENT_MISMATCH", key, source)
            if node["entity_type"] == "DOCUMENT" and record["node_type"] != "DOCUMENT":
                add("MAPPING_DOCUMENT_ROOT_MISMATCH", key, source)
            if node["entity_type"] == "PROVISION" and record["node_type"] not in {
                "ARTICLE", "CLAUSE", "POINT",
            }:
                add("MAPPING_PROVISION_TYPE_MISMATCH", key, source)
            decision = decisions.get(key, {})
            if decision.get("sourceRecordHashes", {}).get(source) != record_hash(record):
                add("MAPPING_REVIEW_SOURCE_MISMATCH", key, source)
    pair_rows = []
    for entity, source in sorted(pairs):
        if entity not in nodes or source not in records:
            continue
        node = nodes[entity]
        inactive = node.get("review_status") in {"REJECTED", "UNRESOLVED"}
        inherited = node == expected_nodes.get(entity) and decisions.get(entity, {}).get(
            "sourceRecordHashes", {}).get(source) == record_hash(records[source])
        pair_rows.append({
            "entityId": entity, "nodeId": source, "entityType": node["entity_type"],
            "entityRecordHash": record_hash(node), "sourceRecordHash": record_hash(records[source]),
            "reviewBasis": "INHERITED_T128_SOURCE_REVIEW" if inherited
                           else "UNVERIFIED_REVIEW_BINDING",
            "inheritedVerdict": decisions.get(entity, {}).get("verdict"),
            "consumerPolicy": "HISTORICAL_ONLY" if inactive else "ACTIVE_PROVENANCE",
        })
    return {
        "schemaVersion": "edu-law-mapping-alignment/1.0",
        "freshSemanticApproval": False,
        "counts": {"mappingPairs": len(pairs), "graphEntities": len(nodes),
                   "pairsByEntityType": dict(Counter(p["entityType"] for p in pair_rows)),
                   "inactiveHistoricalPairs": sum(p["consumerPolicy"] == "HISTORICAL_ONLY"
                                                  for p in pair_rows)},
        "findings": findings, "pairs": pair_rows,
    }


def write_mapping_audit(root: Path, config: BookRAGConfig, destination: Path) -> dict[str, Any]:
    """Export a hash-bound inventory and unabridged priority packets, never activate data."""
    import json

    root, destination = root.resolve(), destination.resolve()
    if not destination.is_relative_to(root / "data/reports") or destination.exists():
        raise ValueError("Mapping audit requires a new directory under data/reports")
    records, allowed, serving = load_bundle(root, config)
    base = (root / config.bundle_path).resolve()
    manifest = read_json(base / "manifest.json")
    parent = (base.parent / manifest["parentReleaseId"]).resolve()
    if not parent.is_relative_to(root / "data/indexes") or (
        sha256(parent / "manifest.json") != manifest["parentManifestSha256"]
    ):
        raise ValueError("Mapping review parent lineage differs")
    graph = read_json(base / "source/graph.json")
    mapping = read_json(base / "source/mapping.json")
    ledger = read_json(base / "source/full-review.json")
    if sha256(parent / "source/graph.json") != ledger["sourceGraphSha256"]:
        raise ValueError("Mapping review graph lineage differs")
    result = inspect_mapping_alignment(
        records, graph, mapping, read_json(base / "source/crosswalk.json"),
        ledger, read_json(parent / "source/graph.json"),
    )
    expected_active = {(p["entityId"], p["nodeId"]) for p in result["pairs"]
                       if p["consumerPolicy"] == "ACTIVE_PROVENANCE" and p["nodeId"] in allowed}
    actual_active = {(key, source) for key, linked in serving["mapping"].items()
                     for source in linked}
    if actual_active != expected_active:
        result["findings"].append({"code": "MAPPING_CONSUMER_MISMATCH",
                                   "subject": "serving", "detail": "Active pair sets differ"})
    result["counts"]["activeServingPairs"] = len(actual_active)
    protected = {str(config.bundle_path / name).replace("\\", "/"): sha256(base / name)
                 for name in ["manifest.json", *manifest["files"]]}
    protected.update(manifest["canonicalFiles"])
    result.update(releaseId=manifest["releaseId"], protectedHashes=protected,
                  scope="Integrity plus inherited T128 review; fresh primary review pending")
    packets: list[dict[str, Any]] = []
    for node in graph["nodes"]:
        linked = mapping["graphToTree"].get(node["id"], [])
        if len(linked) > 1 or node["full_review_record"]["verdict"] != "KEEP":
            packets.append({"index": len(packets), "entity": node,
                            "sources": [records[key] for key in linked]})
    result["counts"]["priorityEntities"] = len(packets)
    result["counts"]["priorityPairs"] = sum(len(p["sources"]) for p in packets)
    destination.mkdir(parents=True, exist_ok=False)
    for name, value in (("alignment.json", result), ("primary-review-packets.json", packets)):
        (destination / name).write_text(
            json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {"counts": result["counts"], "findings": result["findings"],
            "alignmentSha256": sha256(destination / "alignment.json"),
            "packetSha256": sha256(destination / "primary-review-packets.json")}
