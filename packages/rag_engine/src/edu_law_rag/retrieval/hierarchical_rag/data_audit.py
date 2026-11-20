"""Offline integrity checks beyond the serving loader; no semantic approval implied."""

from __future__ import annotations

import unicodedata
from collections import Counter
from typing import Any


def normalized_characters(text: str) -> str:
    """NFC before filtering: decomposed Vietnamese accents must not disappear."""
    return "".join(c.casefold() for c in unicodedata.normalize("NFC", text) if c.isalnum())


def audit_records(
    records: dict[str, Any],
    graph: dict[str, Any],
    mapping: dict[str, Any],
    crosswalk: dict[str, Any],
) -> list[dict[str, str]]:
    """Check identities, fragments, offsets, and mapping over already loadable data.

    Serving load_bundle owns hash/schema/endpoint/cycle checks. These additional
    checks are offline findings, not a silent change to old serving contracts.
    A blank page-separator fragment has no content and does not extend citation.
    """
    findings: list[dict[str, str]] = []

    def add(code: str, subject: str, detail: str) -> None:
        findings.append({"code": code, "subject": subject, "detail": detail})

    def evidence_checks(subject: str, evidence: list[dict[str, Any]]) -> None:
        for item in evidence:
            node = item["node_id"]
            if node not in records:
                add("EVIDENCE_UNKNOWN_NODE", subject, node)
                continue
            if "start" in item and "end" in item:
                start, end = item["start"], item["end"]
                if not (
                    isinstance(start, int) and isinstance(end, int)
                    and 0 <= start < end <= len(records[node]["source_text"])
                    and records[node]["source_text"][start:end] == item["quote"]
                ):
                    add("EVIDENCE_OFFSET_MISMATCH", subject, node)

    for key, record in records.items():
        walk = crosswalk.get(key)
        if walk is None or walk["documentId"] != record["document_id"]:
            add("CROSSWALK_DOCUMENT_MISMATCH", key, "Crosswalk document differs from record")
        fragments = record.get("source_fragments", [])
        if fragments:
            text = "\n".join(f["text"] for f in sorted(fragments, key=lambda f: f["source_order"]))
            if " ".join(text.split()) != " ".join(record["source_text"].split()):
                add("FRAGMENT_TEXT_MISMATCH", key, "Fragments do not reconstruct node text")
            provenance = record["provenance"]
            for fragment in fragments:
                if fragment["text"].strip() and not (
                    provenance["canonical_page_start"] <= fragment["canonical_page"]
                    <= provenance["canonical_page_end"]
                ):
                    add("FRAGMENT_PAGE_OUT_OF_RANGE", key, str(fragment["canonical_page"]))
        parent = record.get("parent_node_id")
        if parent in records and record["hierarchy_path"][:-1] != records[parent]["hierarchy_path"]:
            add("HIERARCHY_PARENT_MISMATCH", key, parent)

    forward = mapping["graphToTree"]
    for node in graph["nodes"]:
        key = node["id"]
        linked = forward.get(key, [])
        expected = sorted(crosswalk[n]["globalId"] for n in linked if n in crosswalk)
        if sorted(node.get("source_ids", [])) != expected:
            add("NODE_SOURCE_IDS_MISMATCH", key, "Mapped global IDs differ from source_ids")
        if node["entity_type"] == "PROVISION":
            for target in linked:
                if target not in records:
                    add("PROVISION_UNKNOWN_NODE", key, target)
                    continue
                if records[target]["document_id"] != node.get("document_id"):
                    add("PROVISION_DOCUMENT_MISMATCH", key, target)
                if node["name"] != " / ".join(records[target]["hierarchy_path"]):
                    add("PROVISION_HIERARCHY_MISMATCH", key, target)
        evidence_checks(key, node.get("evidence", []))

    for edge in graph["edges"]:
        key = edge["key"]
        if edge.get("src_entity_name") != edge["source"] or (
            edge.get("tgt_entity_name") != edge["target"]
        ):
            add("EDGE_ENDPOINT_ALIAS_MISMATCH", key, "Exported alias differs from endpoint")
        evidence = edge.get("evidence", [])
        evidence_checks(key, evidence)
        if edge["layer"] == "semantic":
            expected = sorted({crosswalk[e["node_id"]]["globalId"] for e in evidence
                               if e["node_id"] in crosswalk})
            if sorted(edge.get("source_ids", [])) != expected:
                add("EDGE_SOURCE_IDS_MISMATCH", key, "Evidence global IDs differ from source_ids")
    for field in ("id",):
        counts = Counter(n[field] for n in graph["nodes"])
        for key, count in counts.items():
            if count > 1:
                add("DUPLICATE_GRAPH_NODE", key, str(count))
    return findings


def align_fragments(
    records: dict[str, Any], page_texts: dict[tuple[str, int], str]
) -> dict[str, Any]:
    """Flag nonmatching fragments for source review; matching is not PDF certification."""
    normalized = {key: normalized_characters(value) for key, value in page_texts.items()}
    checked = 0
    missing = []
    for record in records.values():
        for fragment in record.get("source_fragments", []):
            text = normalized_characters(fragment["text"])
            if not text:
                continue
            key = record["document_id"], fragment["canonical_page"]
            if key not in normalized:
                continue
            checked += 1
            if text not in normalized[key]:
                missing.append({
                    "nodeId": record["node_id"], "page": key[1],
                    "sourceOrder": fragment["source_order"], "text": fragment["text"],
                })
    return {"checkedFragments": checked, "nonmatchingFragments": missing}
