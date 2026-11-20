from __future__ import annotations

from copy import deepcopy

import pytest
from edu_law_rag.retrieval.hierarchical_rag.full_review import (
    apply_primary_review,
    build_review_queue,
    build_source_packets,
    compile_primary_review,
    record_hash,
    validate_coverage,
)


def review_fixture():
    graph = {
        "nodes": [
            {"id": "p", "entity_type": "PROVISION", "name": "Article 1", "evidence": []},
            {
                "id": "c",
                "entity_type": "LEGAL_CONCEPT",
                "name": "wrong input standard",
                "description": "wrong input standard",
                "aliases": ["wrong input standard"],
                "evidence": [{"node_id": "r", "quote": "Output B1", "start": 0, "end": 9}],
            },
            {
                "id": "s",
                "entity_type": "APPLICABILITY_SCOPE",
                "name": "Second year",
                "scope": {
                    "scope_kind": "COHORT",
                    "program": [],
                    "cohort": [{"node_id": "r", "quote": "Second year"}],
                    "condition": [],
                },
                "evidence": [{"node_id": "r", "quote": "Second year", "start": 11, "end": 22}],
            },
        ],
        "edges": [
            {
                "key": "e",
                "source": "p",
                "target": "c",
                "src_entity_name": "p",
                "tgt_entity_name": "c",
                "layer": "semantic",
                "relation_name": "REGULATES",
                "evidence": [{"node_id": "r", "quote": "Output B1", "start": 0, "end": 9}],
            }
        ],
    }
    records = {
        "r": {
            "source_text": "Output B1. Second year",
            "provenance": {"canonical_page_start": 2, "canonical_page_end": 2},
        }
    }
    notes = {
        "reviewStatus": "COMPLETE_PRIMARY_SOURCE_REVIEW",
        "defaultDisposition": "KEEP_AFTER_PRIMARY_SOURCE_REVIEW",
        "sourceGraphSha256": "pinned",
        "readPacketRanges": [[0, 0]],
        "nodeRepairs": {"1": {"name": "Output standard B1", "reason": "Output, not input"}},
        "scopeMoveCohortToCondition": [2],
        "scopeRepairReason": "Training year, not cohort",
        "edgeDefinitionRetypes": {"0": "Direct definition, reverse the predicate"},
    }
    return graph, records, notes


def test_compile_requires_completed_personal_review_and_pinned_source() -> None:
    graph, records, notes = review_fixture()
    for invalid in (
        {**notes, "reviewStatus": "IN_PROGRESS"},
        {**notes, "readPacketRanges": []},
        {**notes, "sourceGraphSha256": "stale"},
    ):
        with pytest.raises(ValueError):
            compile_primary_review(graph, records, {"p": ["r"]}, invalid, "pinned")


def test_full_review_repairs_names_scope_and_predicate_without_mutating_input() -> None:
    graph, records, notes = review_fixture()
    before = deepcopy(graph)
    ledger = compile_primary_review(graph, records, {"p": ["r"]}, notes, "pinned")
    result = apply_primary_review(graph, ledger["decisions"])
    assert graph == before
    assert result["nodes"][1]["aliases"] == ["Output standard B1"]
    assert result["nodes"][1]["description"] == "Output standard B1"
    assert result["nodes"][2]["scope"]["cohort"] == []
    assert result["nodes"][2]["scope"]["condition"][0]["quote"] == "Second year"
    assert result["nodes"][2]["scope"]["scope_kind"] == "CONDITION"
    edge = result["edges"][0]
    assert (edge["source"], edge["target"], edge["relation_name"]) == ("c", "p", "DEFINED_IN")
    assert (edge["src_entity_name"], edge["tgt_entity_name"]) == ("c", "p")
    assert edge["evidence"] == before["edges"][0]["evidence"]


def test_apply_rejects_unreviewed_endpoint_retirement_and_unsafe_patch() -> None:
    graph, records, notes = review_fixture()
    notes["nodeRepairs"] = {}
    notes["nodeRejections"] = {"1": "Not a real concept"}
    notes["edgeDefinitionRetypes"] = {}
    with pytest.raises(ValueError, match="retired endpoint"):
        compile_primary_review(graph, records, {"p": ["r"]}, notes, "pinned")
    notes["edgeRejections"] = {"0": "Incident to retired concept"}
    ledger = compile_primary_review(graph, records, {"p": ["r"]}, notes, "pinned")
    result = apply_primary_review(graph, ledger["decisions"])
    assert result["nodes"][1]["review_status"] == "REJECTED"
    assert result["edges"][0]["review_status"] == "REJECTED"
    bad = deepcopy(ledger["decisions"])
    bad[0].update(verdict="REPAIR", patch={"document_id": "other"})
    assert bad[0]["recordHash"] == record_hash(graph["nodes"][0])
    with pytest.raises(ValueError, match="patch"):
        apply_primary_review(graph, bad)


def test_unknown_scope_indices_cannot_silently_disappear() -> None:
    graph, records, notes = review_fixture()
    notes["scopeMoveCohortToCondition"] = [999]
    with pytest.raises(ValueError, match="unknown"):
        compile_primary_review(graph, records, {"p": ["r"]}, notes, "pinned")


def test_source_packets_expose_full_context_and_each_evidence_binding() -> None:
    graph = {
        "nodes": [
            {"id": "p", "name": "provision", "entity_type": "PROVISION", "evidence": []},
            {
                "id": "c",
                "name": "concept",
                "entity_type": "LEGAL_CONCEPT",
                "evidence": [{"node_id": "r", "quote": "rule", "start": 0, "end": 4}],
            },
        ],
        "edges": [
            {
                "key": "e",
                "source": "p",
                "target": "c",
                "layer": "semantic",
                "relation_name": "REGULATES",
                "evidence": [{"node_id": "r", "quote": "rule", "start": 0, "end": 4}],
            }
        ],
    }
    records = {"r": {"node_id": "r", "source_text": "rule and its exception"}}
    packets = build_source_packets(graph, records, {"p": ["r"], "c": ["r"]})
    assert packets[0]["source"] == records["r"]
    assert [n["index"] for n in packets[0]["nodes"]] == [0, 1]
    assert packets[0]["edges"][0]["record"] == graph["edges"][0]
    assert packets[0]["nodes"][1]["record"]["evidence"][0]["quote"] == "rule"
    with pytest.raises(ValueError, match="missing source"):
        build_source_packets(graph, {}, {"p": ["r"]})


def test_queue_preserves_every_record_and_binds_its_complete_content() -> None:
    graph = {
        "nodes": [{"id": "a", "name": "rule"}, {"id": "b", "name": "scope"}],
        "edges": [{"key": "ab", "source": "a", "target": "b", "layer": "semantic"}],
    }
    before = deepcopy(graph)
    queue = build_review_queue(graph)
    assert len(queue["nodes"]) == 2 and len(queue["edges"]) == 1
    assert queue["nodes"][0]["record"] == graph["nodes"][0]
    assert all("verdict" not in row for row in queue["nodes"] + queue["edges"])
    assert graph == before
    changed = deepcopy(graph)
    changed["nodes"][0]["name"] = "different meaning"
    assert build_review_queue(changed)["nodes"][0]["recordHash"] != queue["nodes"][0]["recordHash"]


def test_coverage_rejects_missing_duplicate_and_stale_decisions() -> None:
    graph = {"nodes": [{"id": "a"}], "edges": [{"key": "e", "layer": "semantic"}]}
    queue = build_review_queue(graph)
    rows = [
        {
            "kind": kind,
            "id": row["id"],
            "recordHash": row["recordHash"],
            "verdict": "KEEP",
            "reason": "Direct source support reviewed",
        }
        for kind in ("nodes", "edges")
        for row in queue[kind]
    ]
    validate_coverage(queue, rows)
    for invalid in (rows[:-1], rows + rows[:1], [{**rows[0], "recordHash": "stale"}, rows[1]]):
        with pytest.raises(ValueError):
            validate_coverage(queue, invalid)
