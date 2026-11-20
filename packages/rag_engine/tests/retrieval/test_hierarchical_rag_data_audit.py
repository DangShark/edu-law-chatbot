from __future__ import annotations

from copy import deepcopy
from typing import Any

import pytest
from edu_law_rag.retrieval.hierarchical_rag.data_audit import align_fragments, audit_records


@pytest.fixture
def audit_inputs() -> tuple[dict[str, Any], dict[str, Any], dict[str, Any], dict[str, Any]]:
    """A coherent two-document bundle, independent of production artifacts."""
    text = "Rule: passed courses may be improved."
    records: dict[str, Any] = {}
    crosswalk: dict[str, Any] = {}
    for index, doc in enumerate(("doc-a", "doc-b")):
        node = f"node:{doc}:article_1"
        records[node] = {
            "node_id": node,
            "document_id": doc,
            "node_type": "ARTICLE",
            "parent_node_id": None,
            "label": "Article 1",
            "hierarchy_path": [doc, "Article 1"],
            "source_text": text,
            "source_fragments": [{"source_order": 1, "text": text, "canonical_page": 2}],
            "provenance": {"canonical_page_start": 2, "canonical_page_end": 2},
        }
        crosswalk[node] = {"documentId": doc, "nativeId": 1, "globalId": index + 10}
    graph = {
        "nodes": [
            {
                "id": "entity:a", "entity_name": "entity:a", "entity_type": "PROVISION",
                "document_id": "doc-a", "name": "doc-a / Article 1", "source_ids": [10],
                "evidence": [],
            },
            {
                "id": "entity:b", "entity_name": "entity:b", "entity_type": "PROVISION",
                "document_id": "doc-b", "name": "doc-b / Article 1", "source_ids": [11],
                "evidence": [],
            },
        ],
        "edges": [{
            "key": "edge:ab", "source": "entity:a", "target": "entity:b",
            "src_entity_name": "entity:a", "tgt_entity_name": "entity:b",
            "layer": "semantic", "relation_name": "REFERS_TO", "source_ids": [10],
            "evidence": [{
                "node_id": "node:doc-a:article_1", "quote": "passed courses",
                "start": 6, "end": 20,
            }],
        }],
    }
    mapping = {
        "graphToTree": {"entity:a": ["node:doc-a:article_1"], "entity:b": ["node:doc-b:article_1"]},
        "treeToGraph": {"node:doc-a:article_1": ["entity:a"], "node:doc-b:article_1": ["entity:b"]},
    }
    return records, graph, mapping, crosswalk


def finding_codes(inputs: tuple[dict[str, Any], ...]) -> set[str]:
    findings = audit_records(*inputs)
    assert all(set(item) >= {"code", "subject", "detail"} for item in findings)
    assert all(item["subject"] and item["detail"] for item in findings)
    return {item["code"] for item in findings}


def test_coherent_records_graph_mapping_and_crosswalk_have_no_findings(audit_inputs: Any) -> None:
    assert audit_records(*audit_inputs) == []


def test_evidence_offsets_must_point_to_quote_not_merely_quote_present(audit_inputs: Any) -> None:
    _, graph, _, _ = audit_inputs
    graph["edges"][0]["evidence"][0].update(start=0, end=14)
    assert "EVIDENCE_OFFSET_MISMATCH" in finding_codes(audit_inputs)


def test_node_source_ids_must_match_mapped_global_ids(audit_inputs: Any) -> None:
    _, graph, _, _ = audit_inputs
    graph["nodes"][0]["source_ids"] = [11]
    assert "NODE_SOURCE_IDS_MISMATCH" in finding_codes(audit_inputs)


def test_edge_source_ids_must_match_evidence_global_ids(audit_inputs: Any) -> None:
    _, graph, _, _ = audit_inputs
    graph["edges"][0]["source_ids"] = [11]
    assert "EDGE_SOURCE_IDS_MISMATCH" in finding_codes(audit_inputs)


def test_bidirectional_mapping_still_detects_wrong_document(audit_inputs: Any) -> None:
    _, _, mapping, _ = audit_inputs
    mapping["graphToTree"]["entity:a"] = ["node:doc-b:article_1"]
    mapping["treeToGraph"]["node:doc-a:article_1"] = []
    mapping["treeToGraph"]["node:doc-b:article_1"].append("entity:a")
    assert "PROVISION_DOCUMENT_MISMATCH" in finding_codes(audit_inputs)


def test_provision_name_must_describe_mapped_hierarchy(audit_inputs: Any) -> None:
    _, graph, _, _ = audit_inputs
    graph["nodes"][0]["name"] = "doc-a / Article 99"
    assert "PROVISION_HIERARCHY_MISMATCH" in finding_codes(audit_inputs)


def test_fragment_text_must_reconstruct_source_text(audit_inputs: Any) -> None:
    records, _, _, _ = audit_inputs
    records["node:doc-a:article_1"]["source_fragments"][0]["text"] = "A different legal rule."
    assert "FRAGMENT_TEXT_MISMATCH" in finding_codes(audit_inputs)


def test_fragment_page_must_be_within_node_provenance(audit_inputs: Any) -> None:
    records, _, _, _ = audit_inputs
    records["node:doc-a:article_1"]["source_fragments"][0]["canonical_page"] = 3
    assert "FRAGMENT_PAGE_OUT_OF_RANGE" in finding_codes(audit_inputs)


def test_edge_exported_endpoint_alias_must_match_actual_endpoint(audit_inputs: Any) -> None:
    _, graph, _, _ = audit_inputs
    graph["edges"][0]["src_entity_name"] = "entity:b"
    assert "EDGE_ENDPOINT_ALIAS_MISMATCH" in finding_codes(audit_inputs)


def test_crosswalk_document_must_match_tree_record(audit_inputs: Any) -> None:
    _, _, _, crosswalk = audit_inputs
    crosswalk["node:doc-a:article_1"]["documentId"] = "doc-b"
    assert "CROSSWALK_DOCUMENT_MISMATCH" in finding_codes(audit_inputs)


def test_audit_does_not_mutate_inputs(audit_inputs: Any) -> None:
    before = deepcopy(audit_inputs)
    audit_records(*audit_inputs)
    assert audit_inputs == before


def test_empty_page_separator_does_not_expand_node_citation(audit_inputs: Any) -> None:
    records, _, _, _ = audit_inputs
    records["node:doc-a:article_1"]["source_fragments"].append(
        {"source_order": 2, "text": "", "canonical_page": 3}
    )
    assert audit_records(*audit_inputs) == []


def test_alignment_preserves_decomposed_vietnamese_accents(audit_inputs: Any) -> None:
    import unicodedata

    records, _, _, _ = audit_inputs
    record = records["node:doc-a:article_1"]
    record["source_fragments"][0]["text"] = "Đào tạo và kết quả"
    result = align_fragments(
        {record["node_id"]: record},
        {("doc-a", 2): unicodedata.normalize("NFD", "Đào tạo và kết quả")},
    )
    assert result == {"checkedFragments": 1, "nonmatchingFragments": []}
