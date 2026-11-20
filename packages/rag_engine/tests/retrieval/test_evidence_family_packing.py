"""Regression contracts for complete, scoped legal evidence-family packing."""

from __future__ import annotations

from typing import Any

from edu_law_rag.retrieval.hierarchical_rag.families import EvidenceFamilyIndex
from edu_law_rag.retrieval.hierarchical_rag.profile import QueryProfile
from edu_law_rag.retrieval.hierarchical_rag.selection import CoverageAwareSelector, FamilyCandidate


def _records(document: str, *, points: int = 0, provenance_size: int = 0) -> dict[str, Any]:
    records: dict[str, Any] = {}
    nodes = [("article", "ARTICLE", None), ("clause", "CLAUSE", "article")]
    nodes.extend((f"point-{index}", "POINT", "clause") for index in range(points))
    for order, (label, kind, parent) in enumerate(nodes):
        node_id = f"{document}:{label}"
        records[node_id] = {
            "node_id": node_id,
            "document_id": document,
            "node_type": kind,
            "parent_node_id": f"{document}:{parent}" if parent else None,
            "source_text": f"training exceptions {label}: necessary condition {order}",
            "hierarchy_path": [document, label],
            "order": order,
            "provenance": {
                "canonical_page_start": 1,
                "canonical_page_end": 2,
                "source_hash": "h" * provenance_size,
            },
        }
    return records


def _profile(*documents: str) -> QueryProfile:
    return QueryProfile(
        target_documents=documents,
        comparison=len(documents) > 1,
        enumeration=False,
        threshold=True,
        exception=True,
        explicit_document_filter=bool(documents),
    )


def _candidate(document: str, *, score: float = 1.0) -> FamilyCandidate:
    return FamilyCandidate(
        family_id=f"{document}:clause",
        document_id=document,
        score=score,
        family_rank=1,
        node_rank=1,
        anchor_node_ids=(f"{document}:clause",),
    )


def _selector(records: dict[str, Any], *, allowed: set[str] | None = None) -> CoverageAwareSelector:
    return CoverageAwareSelector(records, EvidenceFamilyIndex(records, allowed or set(records)))


def test_text_budget_keeps_evidence_with_large_provenance_intact() -> None:
    records = _records("doc-a", provenance_size=10000)
    for record in records.values():
        record["source_text"] += " điều kiện"
    text_budget = sum(len(record["source_text"].encode("utf-8")) for record in records.values())

    result = _selector(records).select(
        [_candidate("doc-a")], _profile("doc-a"), "training exceptions", text_budget
    )

    assert {item["nodeId"] for item in result["context"]} == set(records)
    assert result["contextBytes"] == sum(
        len(item["text"].encode("utf-8")) for item in result["context"]
    )
    assert all(item["provenance"]["source_hash"] == "h" * 10000 for item in result["context"])


def test_clause_family_keeps_all_six_points_for_non_enumeration_query() -> None:
    records = _records("doc-a", points=6)

    result = _selector(records).select(
        [_candidate("doc-a")], _profile("doc-a"), "training exceptions", 10000
    )

    assert {f"doc-a:point-{index}" for index in range(6)} <= {
        item["nodeId"] for item in result["context"]
    }
    assert result["selectionTrace"]["selectedFamilies"] == ["doc-a:clause"]
    assert result["selectionTrace"]["partialFamilies"] == []


def test_insufficient_budget_defers_clause_without_returning_partial_proof() -> None:
    records = _records("doc-a", points=6)
    # Enough for the old root+ancestor fallback, but not all six point texts.
    records["doc-a:point-5"]["source_text"] = "necessary exception " * 100

    result = _selector(records).select(
        [_candidate("doc-a")], _profile("doc-a"), "training exceptions", 700
    )

    assert not result["context"]
    assert result["selectionTrace"]["selectedFamilies"] == []
    assert result["selectionTrace"]["partialFamilies"] == []
    assert result["selectionTrace"]["deferredFamilies"] == ["doc-a:clause"]
    assert result["selectionTrace"]["missingTargetDocuments"] == ["doc-a"]


def test_direct_clause_precedes_relevant_supporting_article() -> None:
    records = _records("doc-a", points=1)

    result = _selector(records).select(
        [_candidate("doc-a")], _profile("doc-a"), "training exceptions", 10000
    )

    node_ids = [item["nodeId"] for item in result["context"]]
    assert node_ids[0] == "doc-a:clause"
    assert node_ids.index("doc-a:article") > node_ids.index("doc-a:point-0")


def test_optional_ancestor_does_not_displace_complete_clause_family() -> None:
    records = _records("doc-a", points=2)
    records["doc-a:article"]["source_text"] = "training exceptions broad scope " * 100
    family_nodes = {"doc-a:clause", "doc-a:point-0", "doc-a:point-1"}
    text_budget = sum(len(records[node_id]["source_text"].encode()) for node_id in family_nodes)

    result = _selector(records).select(
        [_candidate("doc-a")], _profile("doc-a"), "training exceptions", text_budget
    )

    assert {item["nodeId"] for item in result["context"]} == family_nodes
    assert result["selectionTrace"]["selectedFamilies"] == ["doc-a:clause"]
    assert result["selectionTrace"]["partialFamilies"] == []


def test_one_family_per_requested_document_precedes_higher_scoring_extras() -> None:
    records = {**_records("doc-a"), **_records("doc-b")}
    records["doc-a:extra"] = {
        **records["doc-a:clause"],
        "node_id": "doc-a:extra",
        "order": 20,
        "source_text": "training exceptions additional condition",
    }
    extra = FamilyCandidate("doc-a:extra", "doc-a", 9.0, 2, 2, ("doc-a:extra",))

    result = _selector(records).select(
        [_candidate("doc-a", score=10.0), extra, _candidate("doc-b", score=0.5)],
        _profile("doc-a", "doc-b"),
        "training exceptions",
        10000,
    )

    assert result["selectionTrace"]["selectedFamilies"][:2] == [
        "doc-a:clause",
        "doc-b:clause",
    ]
    assert result["selectionTrace"]["missingTargetDocuments"] == []


def test_family_expansion_never_escapes_allowed_source_scope() -> None:
    records = {**_records("doc-a", points=2), **_records("doc-b", points=1)}
    allowed = {"doc-a:clause", "doc-a:point-0"}
    records["doc-a:point-1"]["source_text"] = "training exceptions crucial external detail"

    result = _selector(records, allowed=allowed).select(
        [_candidate("doc-a")], _profile("doc-a"), "training exceptions", 10000
    )

    assert {item["nodeId"] for item in result["context"]} == allowed
    assert all(item["nodeId"].startswith("doc-a:") for item in result["context"])
