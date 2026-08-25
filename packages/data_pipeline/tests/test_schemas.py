import copy
import json
from pathlib import Path

import pytest
from edu_law_data.schemas import (
    CleanDocument,
    DocumentPartType,
    ExtractionMethod,
    LegalNode,
    NodeType,
)
from pydantic import TypeAdapter, ValidationError

FIXTURE_PATH = Path(__file__).parent / "fixtures" / "clean" / "golden_documents.json"


def _fixture_payload() -> dict[str, object]:
    return json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))


def test_golden_fixture_covers_locked_documents_and_extraction_routes() -> None:
    payload = _fixture_payload()

    documents = TypeAdapter(tuple[CleanDocument, ...]).validate_python(payload["documents"])

    assert {document.document_id for document in documents} == {
        "vnu_qd_3079_2010",
        "vnu_qd_5115_2014",
        "vnu_qd_3626_2022",
    }
    assert {
        node.provenance.extraction_method
        for document in documents
        for node in document.nodes
    } == {
        ExtractionMethod.PDF_TEXT,
        ExtractionMethod.QWEN_VL,
        ExtractionMethod.SUPPORT_TEXT,
    }

    support_node = next(
        node
        for document in documents
        for node in document.nodes
        if node.provenance.extraction_method is ExtractionMethod.SUPPORT_TEXT
    )
    assert support_node.document_id == "vnu_qd_3626_2022"
    assert support_node.provenance.canonical_page_start == 2
    assert support_node.provenance.support_page_start == 1
    assert support_node.provenance.canonical_path.endswith("_ban_scan.pdf")
    assert support_node.provenance.support_path is not None
    assert support_node.provenance.support_path.endswith("_ban_text.pdf")


def test_golden_fixture_contains_document_part_and_nested_legal_nodes() -> None:
    payload = _fixture_payload()
    documents = TypeAdapter(tuple[CleanDocument, ...]).validate_python(payload["documents"])
    nodes = [node for document in documents for node in document.nodes]

    assert any(
        node.node_type is NodeType.DOCUMENT_PART
        and node.document_part_type is DocumentPartType.DECISION_BODY
        for node in nodes
    )
    assert any(
        node.node_type is NodeType.DOCUMENT_PART
        and node.document_part_type is DocumentPartType.ATTACHED_REGULATION
        for node in nodes
    )
    assert {NodeType.ARTICLE, NodeType.CLAUSE, NodeType.POINT}.issubset(
        {node.node_type for node in nodes}
    )


def test_schema_rejects_missing_canonical_hash() -> None:
    payload = _fixture_payload()
    invalid_node = copy.deepcopy(payload["documents"][0]["nodes"][0])  # type: ignore[index]
    del invalid_node["provenance"]["canonicalSha256"]  # type: ignore[index]

    with pytest.raises(ValidationError, match="canonicalSha256"):
        LegalNode.model_validate(invalid_node)


def test_schema_rejects_incomplete_support_mapping() -> None:
    payload = _fixture_payload()
    support_node = copy.deepcopy(payload["documents"][2]["nodes"][1])  # type: ignore[index]
    del support_node["provenance"]["supportPageStart"]  # type: ignore[index]

    with pytest.raises(
        ValidationError,
        match="support provenance fields must be provided together",
    ):
        LegalNode.model_validate(support_node)


def test_schema_rejects_extraction_support_as_canonical_source() -> None:
    payload = _fixture_payload()
    invalid_node = copy.deepcopy(payload["documents"][2]["nodes"][1])  # type: ignore[index]
    invalid_node["provenance"]["canonicalPath"] = (  # type: ignore[index]
        "data/main_data/extraction_support/3626_2022_quy_che_ban_text.pdf"
    )

    with pytest.raises(ValidationError, match="canonicalPath must be inside"):
        LegalNode.model_validate(invalid_node)


def test_schema_rejects_node_id_from_another_document() -> None:
    payload = _fixture_payload()
    invalid_node = copy.deepcopy(payload["documents"][0]["nodes"][1])  # type: ignore[index]
    invalid_node["nodeId"] = "node:vnu_qd_5115_2014:decision_body"  # type: ignore[index]

    with pytest.raises(ValidationError, match="nodeId must belong to documentId"):
        LegalNode.model_validate(invalid_node)


def test_schema_rejects_parent_id_with_only_a_matching_document_prefix() -> None:
    payload = _fixture_payload()
    invalid_node = copy.deepcopy(payload["documents"][0]["nodes"][1])  # type: ignore[index]
    invalid_node["parentNodeId"] = "node:vnu_qd_3079_2010_other"  # type: ignore[index]

    with pytest.raises(ValidationError, match="parentNodeId must belong to documentId"):
        LegalNode.model_validate(invalid_node)


def test_schema_serializes_with_public_camel_case_field_names() -> None:
    payload = _fixture_payload()
    node = LegalNode.model_validate(payload["documents"][0]["nodes"][0])  # type: ignore[index]

    serialized = node.model_dump(mode="json", by_alias=True)

    assert serialized["nodeId"] == "node:vnu_qd_3079_2010"
    assert serialized["provenance"]["canonicalPageStart"] == 1  # type: ignore[index]
    assert "node_id" not in serialized
