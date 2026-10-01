import json

import pytest
from edu_law_rag.graph.entities.gradient_candidate import build_gradient_candidate
from edu_law_rag.graph.entities.gradient_contracts import RawExtractionArtifact
from edu_law_rag.graph.entities.gradient_state import GradientState, resolve_source_unit
from edu_law_rag.graph.models import SupportingEvidence
from test_gradient_contracts import _inputs
from test_gradient_state import Backend


def inputs():
    tree, payload = _inputs()
    raw_bytes = json.dumps(payload).encode()
    raw = RawExtractionArtifact.model_validate_json(raw_bytes)
    state = GradientState()
    for u in raw.units:
        doc_id = u.source_node_id.split(":")[1]
        state = resolve_source_unit(state, u, document_id=doc_id, backend=Backend())
    return tree, raw_bytes, state


def test_candidate_mapping_is_exact_union_of_original_evidence():
    tree, raw, state = inputs()
    result = build_gradient_candidate(tree_bytes=tree, raw_bytes=raw, state=state)
    assert result.review_status == "UNREVIEWED"
    assert len(result.graph.entities) == 3  # Same name merges only within each document.
    assert all(len(m.supporting_node_ids) == 3 for m in result.mapping.entity_mappings)
    assert all(e.review_status.value == "UNREVIEWED" for e in result.graph.entities)


def test_missing_completed_context_blocks_candidate_build():
    tree, raw, state = inputs()
    state = state.model_copy(update={"completed_context_ids": state.completed_context_ids[:-1]})
    with pytest.raises(ValueError, match="coverage"):
        build_gradient_candidate(tree_bytes=tree, raw_bytes=raw, state=state)


def test_added_evidence_is_not_accepted_as_model_generated_provenance():
    tree, raw, state = inputs()
    original = state.entities[0]
    altered = original.model_copy(
        update={
            "evidence": (
                *original.evidence,
                SupportingEvidence(node_id=original.evidence[0].node_id, quote="Fake evidence"),
            )
        }
    )
    state = state.model_copy(update={"entities": (altered, *state.entities[1:])})
    with pytest.raises(ValueError, match="evidence union"):
        build_gradient_candidate(tree_bytes=tree, raw_bytes=raw, state=state)


def test_same_inputs_produce_identical_candidate_bytes():
    tree, raw, state = inputs()
    first = build_gradient_candidate(tree_bytes=tree, raw_bytes=raw, state=state)
    second = build_gradient_candidate(tree_bytes=tree, raw_bytes=raw, state=state)
    assert first.model_dump_json() == second.model_dump_json()


def test_duplicate_relations_union_evidence_and_keep_every_raw_relation_redirect():
    tree, payload = _inputs()
    for i in range(0, len(payload["units"]), 3):
        root, body, article = payload["units"][i : i + 3]
        root["entities"][0]["entityType"] = "DOCUMENT"
        article["entities"][0]["entityType"] = "PROVISION"
        article["relationDisposition"] = "EXTRACTED"
        article["relations"] = [
            {
                "relationId": f"r:{i}:{j}",
                "relationType": "REGULATES",
                "sourceMentionId": article["entities"][0]["mentionId"],
                "targetMentionId": body["entities"][0]["mentionId"],
                "confidence": 0.8,
                "evidence": [{"nodeId": article["sourceNodeId"], "quote": quote}],
            }
            for j, quote in enumerate(("Exact evidence.", "Exact"))
        ]
    raw_bytes = json.dumps(payload).encode()
    raw = RawExtractionArtifact.model_validate_json(raw_bytes)
    state = GradientState()
    for unit in raw.units:
        state = resolve_source_unit(
            state, unit, document_id=unit.source_node_id.split(":")[1], backend=Backend()
        )
    result = build_gradient_candidate(tree_bytes=tree, raw_bytes=raw_bytes, state=state)
    assert len(result.graph.relations) == 3
    assert len(result.relation_lineage) == 6
    assert all(len(r.evidence) == 2 for r in result.graph.relations)
    assert all(len(r.supporting_node_ids) == 1 for r in result.mapping.relation_mappings)
