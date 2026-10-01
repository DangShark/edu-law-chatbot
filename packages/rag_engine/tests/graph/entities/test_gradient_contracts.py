from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest
from edu_law_data.schemas import LOCKED_CANONICAL_PATHS
from edu_law_rag.graph.entities.gradient_contracts import RawInputManifest, validate_raw_input
from edu_law_rag.graph.entities.gradient_preflight import (
    audit_legacy_sources,
    write_legacy_input_audit,
)


def _inputs() -> tuple[bytes, dict[str, object]]:
    documents = []
    units = []
    for document_id, path in LOCKED_CANONICAL_PATHS.items():
        root = f"node:{document_id}"
        nodes = []
        for suffix, kind, label, parent, hierarchy in (
            ("", "DOCUMENT", "Document", None, ["Document"]),
            (":body", "DOCUMENT_PART", "Body", root, ["Document", "Body"]),
            (
                ":body:article_1",
                "ARTICLE",
                "Article 1",
                root + ":body",
                ["Document", "Body", "Article 1"],
            ),
        ):
            node_id = root + suffix
            node = {
                "nodeId": node_id,
                "documentId": document_id,
                "nodeType": kind,
                "label": label,
                "parentNodeId": parent,
                "order": 0,
                "hierarchyPath": hierarchy,
                "sourceText": "Exact evidence.",
                "normalizedText": "Exact evidence.",
                "reviewStatus": "REVIEWED",
                "provenance": {
                    "canonicalPath": path,
                    "canonicalSha256": "a" * 64,
                    "canonicalPageStart": 1,
                    "canonicalPageEnd": 1,
                    "sourceTextSha256": "b" * 64,
                    "extractionMethod": "PDF_TEXT",
                },
            }
            if kind == "DOCUMENT_PART":
                node["documentPartType"] = "DECISION_BODY"
            nodes.append(node)
            units.append(
                {
                    "contextId": "ctx:" + node_id,
                    "sourceNodeId": node_id,
                    "responseSha256": "c" * 64,
                    "entityDisposition": "EXTRACTED",
                    "relationDisposition": "NO_RELATION_REQUIRED",
                    "reason": "Fixture source assessment.",
                    "entities": [
                        {
                            "mentionId": "mention:" + node_id,
                            "entityType": "LEGAL_CONCEPT",
                            "name": "Same name at different origins",
                            "description": "Source description",
                            "confidence": 0.9,
                            "evidence": [{"nodeId": node_id, "quote": "Exact evidence."}],
                        }
                    ],
                    "relations": [],
                }
            )
        documents.append(
            {
                "documentId": document_id,
                "documentNumber": document_id,
                "title": "Fixture",
                "canonicalPath": path,
                "canonicalSha256": "a" * 64,
                "totalPages": 1,
                "nodes": nodes,
            }
        )
    tree = json.dumps(
        {
            "status": "PUBLISHED_CLEAN",
            "candidateSha256": "d" * 64,
            "auditSha256": "e" * 64,
            "reviewSha256": "f" * 64,
            "documents": documents,
        }
    ).encode()
    return tree, {
        "schemaVersion": "5.0",
        "stage": "RAW_EXTRACTION",
        "cleanTreeSha256": hashlib.sha256(tree).hexdigest(),
        "modelName": "DeepSeek-V4-Flash",
        "promptVersion": "fixture",
        "configSha256": "a" * 64,
        "units": units,
    }


def _validate(tree: bytes, payload: dict[str, object]) -> RawInputManifest:
    return validate_raw_input(tree_bytes=tree, raw_bytes=json.dumps(payload).encode())


def test_full_raw_input_preserves_occurrences_and_binds_bytes() -> None:
    tree, payload = _inputs()
    result = _validate(tree, payload)
    assert result.entity_mention_count == 9  # Same name does not consolidate raw mentions.
    assert result.source_unit_count == 9
    assert result.raw_input_sha256 == hashlib.sha256(json.dumps(payload).encode()).hexdigest()
    assert result.review_status == "UNREVIEWED"
    assert result == _validate(tree, payload)


@pytest.mark.parametrize(
    "change, message",
    [
        ("hash", "tree hash"),
        ("missing", "coverage/order"),
        ("order", "coverage/order"),
        ("duplicate_unit", "coverage/order"),
        ("duplicate_mention", "duplicate mention"),
        ("duplicate_context", "duplicate context"),
        ("quote", "quote"),
        ("node", "origin node"),
        ("canonical", "RAW_EXTRACTION"),
        ("description", "description"),
        ("failure", "EXTRACTED"),
        ("review", "UNREVIEWED"),
    ],
)
def test_rejects_invalid_raw_inputs(change: str, message: str) -> None:
    tree, payload = _inputs()
    units = payload["units"]
    assert isinstance(units, list)
    if change == "hash":
        payload["cleanTreeSha256"] = "0" * 64
    elif change == "missing":
        units.pop()
    elif change == "order":
        units.reverse()
    elif change == "duplicate_unit":
        units.append(units[0])
    elif change == "duplicate_mention":
        units[1]["entities"][0]["mentionId"] = units[0]["entities"][0]["mentionId"]
    elif change == "duplicate_context":
        units[1]["contextId"] = units[0]["contextId"]
    elif change == "quote":
        units[0]["entities"][0]["evidence"][0]["quote"] = "Invented evidence"
    elif change == "node":
        units[0]["entities"][0]["evidence"][0]["nodeId"] = "node:unknown"
    elif change == "canonical":
        payload["stage"] = "CANONICAL"
    elif change == "description":
        del units[0]["entities"][0]["description"]
    elif change == "failure":
        units[0]["entityDisposition"] = "FAILED"
    elif change == "review":
        payload["reviewStatus"] = "APPROVED"
    with pytest.raises(ValueError, match=message):
        _validate(tree, payload)


def test_empty_units_require_explicit_dispositions() -> None:
    tree, payload = _inputs()
    units = payload["units"]
    assert isinstance(units, list)
    units[0]["entities"] = []
    with pytest.raises(ValueError, match="entity disposition"):
        _validate(tree, payload)
    units[0]["entityDisposition"] = "NO_ENTITY_REQUIRED"
    assert _validate(tree, payload).entity_mention_count == 8


def test_relations_require_raw_endpoints_and_matching_types() -> None:
    tree, payload = _inputs()
    units = payload["units"]
    assert isinstance(units, list)
    units[0]["entities"][0]["entityType"] = "DOCUMENT"
    units[2]["entities"][0]["entityType"] = "PROVISION"
    units[2]["relationDisposition"] = "EXTRACTED"
    relation = {
        "relationId": "raw-relation:1",
        "relationType": "MAPPED_TO",
        "sourceMentionId": units[2]["entities"][0]["mentionId"],
        "targetMentionId": units[0]["entities"][0]["mentionId"],
        "confidence": 0.9,
        "evidence": [{"nodeId": units[2]["sourceNodeId"], "quote": "Exact evidence."}],
    }
    units[2]["relations"] = [relation]
    assert _validate(tree, payload).relation_mention_count == 1
    relation["targetMentionId"] = "canonical:old"
    with pytest.raises(ValueError, match="endpoint"):
        _validate(tree, payload)
    relation["targetMentionId"] = units[1]["entities"][0]["mentionId"]
    with pytest.raises(ValueError, match="endpoint type"):
        _validate(tree, payload)


def _legacy_inputs() -> tuple[bytes, bytes, bytes]:
    tree, _ = _inputs()
    node = "node:vnu_qd_3079_2010:body:article_1"
    entity = {
        "entityId": "old:1",
        "entityType": "PROVISION",
        "canonicalName": "Old entity",
        "confidence": 0.9,
        "modelName": "DeepSeek-V4-Flash",
        "promptVersion": "fixture",
        "evidence": [{"nodeId": node, "quote": "Exact evidence."}],
    }
    base_report = {
        "cleanTreeSha256": "0" * 64,
        "canonicalEntitySetSha256": "a" * 64,
        "configSha256": "b" * 64,
        "batchSha256": "c" * 64,
        "manifestSha256": "d" * 64,
        "modelName": "DeepSeek-V4-Flash",
        "promptVersion": "fixture",
        "runKind": "FULL",
        "targetContextIds": ["ctx"],
        "successfulContextCount": 1,
        "failedContextCount": 0,
        "completed": True,
    }
    entity_report = {
        **base_report,
        "schemaVersion": "4.0",
        "completed": False,
        "targetContextIds": ["ctx", *[f"pending:{index}" for index in range(6)]],
        "results": [
            {
                "contextId": "ctx",
                "extractionPass": "PROVISION",
                "modelName": "DeepSeek-V4-Flash",
                "promptVersion": "fixture",
                "entities": [entity],
                "dispositions": [
                    {
                        "targetNodeId": node,
                        "decision": "COVERED_BY_EXISTING_ENTITY",
                        "entityIds": ["old:2"],
                        "reason": "Existing canonical coverage",
                    }
                ],
            }
        ],
    }
    relation_report = {
        **base_report,
        "schemaVersion": "2.0",
        "selectiveRepair": True,
        "results": [
            {
                "contextId": "ctx",
                "modelName": "DeepSeek-V4-Flash",
                "promptVersion": "fixture",
                "relations": [],
            }
        ],
    }
    entity_bytes = json.dumps(entity_report).encode()
    relation_bytes = json.dumps(relation_report).encode()
    return tree, entity_bytes, relation_bytes


def test_legacy_audit_is_hash_bound_and_requires_reextraction() -> None:
    tree, entity_bytes, relation_bytes = _legacy_inputs()
    report = audit_legacy_sources(
        tree_bytes=tree,
        entity_report_bytes=entity_bytes,
        relation_report_bytes=relation_bytes,
    )
    assert report.status == "REEXTRACTION_REQUIRED"
    assert report.entity_occurrence_count == 1
    assert report.covered_by_existing_target_count == 1
    assert report.missing_entity_description_count == 1
    assert report.expected_source_unit_count == 9
    assert report.entity_report_sha256 == hashlib.sha256(entity_bytes).hexdigest()
    assert "ENTITY_TREE_HASH_MISMATCH" in report.blockers
    assert "RELATION_CANONICAL_ENDPOINTS" in report.blockers
    assert "ENTITY_RUN_INCOMPLETE" in report.blockers
    assert report.invalid_entity_evidence_count == 0


def test_audit_writer_preserves_inputs_and_refuses_conflicting_output(tmp_path: Path) -> None:
    payloads = _legacy_inputs()
    paths = [
        tmp_path / "data/processed/clean-tree-v1-1.json",
        tmp_path / "data/graph_extraction/entity-full-v4.json",
        tmp_path / "data/graph_extraction/relation-full-v4-workload-aware-sequential.json",
    ]
    for path, content in zip(paths, payloads, strict=True):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
    report = write_legacy_input_audit(tmp_path)
    assert write_legacy_input_audit(tmp_path) == report
    assert tuple(path.read_bytes() for path in paths) == payloads
    output = tmp_path / "data/reports/graph-v5-input-audit.json"
    output.write_bytes(b"preserve user report")
    with pytest.raises(FileExistsError, match="overwrite"):
        write_legacy_input_audit(tmp_path)
    assert output.read_bytes() == b"preserve user report"


def test_raw_input_rejects_an_extra_logical_document() -> None:
    tree, payload = _inputs()
    tree_data = json.loads(tree)
    tree_data["documents"].append(tree_data["documents"][0])
    tree = json.dumps(tree_data).encode()
    payload["cleanTreeSha256"] = hashlib.sha256(tree).hexdigest()
    with pytest.raises(ValueError, match="three locked documents"):
        _validate(tree, payload)


def test_rejects_duplicate_relation_and_cross_document_edges() -> None:
    tree, payload = _inputs()
    units = payload["units"]
    assert isinstance(units, list)
    units[2]["entities"][0]["entityType"] = "PROVISION"
    units[3]["entities"][0]["entityType"] = "DOCUMENT"
    units[2]["relationDisposition"] = "EXTRACTED"
    relation = {
        "relationId": "raw:edge",
        "relationType": "MAPPED_TO",
        "sourceMentionId": units[2]["entities"][0]["mentionId"],
        "targetMentionId": units[3]["entities"][0]["mentionId"],
        "confidence": 0.9,
        "evidence": [{"nodeId": units[2]["sourceNodeId"], "quote": "Exact evidence."}],
    }
    units[2]["relations"] = [relation]
    with pytest.raises(ValueError, match="cross document"):
        _validate(tree, payload)
    units[0]["entities"][0]["entityType"] = "DOCUMENT"
    relation["targetMentionId"] = units[0]["entities"][0]["mentionId"]
    units[2]["relations"].append(relation)
    with pytest.raises(ValueError, match="duplicate relation"):
        _validate(tree, payload)
