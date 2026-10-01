from __future__ import annotations

import json

import pytest
from edu_law_data.schemas import LegalNode
from edu_law_rag.graph.entities.gradient_extraction import (
    anchor_id,
    parse_extraction_response,
)
from edu_law_rag.graph.models import EntityType


def node() -> LegalNode:
    # Reuse the source contract fixture through validation, without a model/network call.
    from edu_law_data.tree_audit_workflow import PublishedCleanTreeDataset
    from test_gradient_contracts import _inputs

    tree_bytes, _ = _inputs()
    return PublishedCleanTreeDataset.model_validate_json(tree_bytes).documents[0].nodes[-1]


def response() -> dict:
    return {
        "reason": "Source supports one provision and one concept.",
        "entities": [
            {
                "localId": "e0",
                "entityType": "PROVISION",
                "name": "Article 1",
                "description": "Provision description",
                "quote": "Exact evidence.",
                "confidence": 0.9,
            },
            {
                "localId": "e1",
                "entityType": "LEGAL_CONCEPT",
                "name": "Concept",
                "description": "Concept description",
                "quote": "Exact",
                "confidence": 0.8,
            },
        ],
        "relations": [
            {
                "relationType": "REGULATES",
                "source": "e0",
                "target": "e1",
                "quote": "Exact evidence.",
                "confidence": 0.8,
            }
        ],
    }


def parse(payload):
    return parse_extraction_response(node(), json.dumps(payload), {})


def test_local_ids_are_replaced_by_origin_bound_mentions_and_relation_ids():
    result = parse(response())
    assert result.entities[0].mention_id == anchor_id(node().node_id)
    assert result.relations[0].source_mention_id == result.entities[0].mention_id
    assert result.relations[0].target_mention_id == result.entities[1].mention_id
    assert result.entities[0].evidence[0].node_id == node().node_id


def test_non_verbatim_quote_is_rejected():
    payload = response()
    payload["entities"][1]["quote"] = "Invented quote"
    with pytest.raises(ValueError, match="verbatim"):
        parse(payload)


def test_missing_provision_anchor_is_not_filled_with_a_fake_entity():
    payload = response()
    payload["entities"] = []
    payload["relations"] = []
    with pytest.raises(ValueError, match="anchor"):
        parse(payload)


def test_foreign_endpoint_is_rejected():
    payload = response()
    payload["relations"][0]["target"] = "../../escape"
    with pytest.raises(ValueError, match="endpoint"):
        parse(payload)


def test_wrong_endpoint_type_is_rejected():
    payload = response()
    payload["relations"][0]["relationType"] = "DEFINED_IN"
    with pytest.raises(ValueError, match="type"):
        parse(payload)


def test_duplicate_entity_local_id_is_rejected():
    payload = response()
    payload["entities"][1]["localId"] = "e0"
    with pytest.raises(ValueError, match="local ID"):
        parse(payload)


def test_existing_anchor_reference_is_preserved_without_copying_remote_evidence():
    payload = response()
    payload["relations"][0].update(relationType="MAPPED_TO", target="remote-root")
    result = parse_extraction_response(
        node(), json.dumps(payload), {"remote-root": (EntityType.DOCUMENT, node().document_id)}
    )
    assert result.relations[0].target_mention_id == "remote-root"
    assert result.relations[0].evidence[0].node_id == node().node_id


def test_cross_document_non_supersedes_is_rejected():
    payload = response()
    payload["relations"][0].update(relationType="MAPPED_TO", target="remote-root")
    with pytest.raises(ValueError, match="document"):
        parse_extraction_response(
            node(), json.dumps(payload), {"remote-root": (EntityType.DOCUMENT, "other-doc")}
        )
