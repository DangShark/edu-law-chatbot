"""Grouped evidence must preserve the selected source text and honest coverage."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from edu_law_rag.retrieval.hierarchical_rag.families import EvidenceFamilyIndex
from edu_law_rag.retrieval.hierarchical_rag.retriever import HierarchicalRAGRetriever
from edu_law_rag.retrieval.sources import SourceResolver


def _fixture() -> tuple[HierarchicalRAGRetriever, dict[str, Any]]:
    records: dict[str, Any] = {}
    for node_id, kind, parent, text, start, end in (
        ("article", "ARTICLE", None, "Article heading: training conditions", 1, 1),
        ("clause", "CLAUSE", "article", "Clause: all conditions must hold.", 2, 2),
        ("point-a", "POINT", "clause", "Point a: prerequisite condition.", 2, 3),
        ("point-b", "POINT", "clause", "Point b: additional exception.", 4, 5),
        ("unselected-clause", "CLAUSE", "article", "Unselected: a separate condition.", 6, 6),
    ):
        records[node_id] = {
            "node_id": node_id,
            "document_id": "doc-a",
            "node_type": kind,
            "parent_node_id": parent,
            "source_text": text,
            "hierarchy_path": ["doc-a", node_id],
            "order": len(records),
            "provenance": {
                "canonical_page_start": start,
                "canonical_page_end": end,
            },
        }
    operators = SimpleNamespace(
        records=records,
        allowed=set(records),
        family_index=EvidenceFamilyIndex(records, set(records)),
    )
    retriever = HierarchicalRAGRetriever(operators, SimpleNamespace())
    return retriever, records


def _result(records: dict[str, Any], selected: tuple[str, ...]) -> dict[str, Any]:
    return {
        "rankedNodeIds": ["point-a", "clause", "point-b", "article", "unselected-clause"],
        "context": [
            {
                "nodeId": node_id,
                "text": records[node_id]["source_text"],
                "path": records[node_id]["hierarchy_path"],
                "provenance": records[node_id]["provenance"],
            }
            for node_id in selected
        ],
        "selectionTrace": {
            "selectedFamilies": ["clause"],
            "partialFamilies": [],
            "deferredFamilies": [],
            "missingTargetDocuments": [],
        },
    }


def test_complete_clause_and_points_form_one_ranked_evidence_unit() -> None:
    retriever, records = _fixture()
    result = _result(records, ("clause", "point-a", "point-b", "article"))

    evidence = retriever.evidence_for_result(result)

    assert [item.node_id for item in evidence] == ["clause", "article"]
    group = evidence[0]
    assert group.covered_node_ids == ("clause", "point-a", "point-b")
    assert group.hierarchy_path == ("doc-a", "clause")
    assert group.document_id == "doc-a"
    assert group.page_start == 2
    assert group.page_end == 5
    for node_id in group.covered_node_ids:
        assert records[node_id]["source_text"] in group.text
    assert records["article"]["source_text"] not in group.text
    assert records["unselected-clause"]["source_text"] not in group.text
    assert group.score >= evidence[1].score


def test_supporting_article_heading_never_claims_unselected_descendants() -> None:
    retriever, records = _fixture()
    result = _result(records, ("clause", "point-a", "point-b", "article"))

    evidence = retriever.evidence_for_result(result)

    heading = next(item for item in evidence if item.node_id == "article")
    assert heading.covered_node_ids == ("article",)
    assert heading.text == records["article"]["source_text"]
    assert heading.page_start == heading.page_end == 1
    assert all("unselected-clause" not in item.covered_node_ids for item in evidence)


def test_inconsistent_complete_family_trace_rejects_missing_selected_point() -> None:
    retriever, records = _fixture()
    result = _result(records, ("clause", "point-a", "article"))

    with pytest.raises(ValueError):
        retriever.evidence_for_result(result)


def test_partial_result_cannot_claim_or_supply_unselected_point() -> None:
    retriever, records = _fixture()
    result = _result(records, ("clause", "point-a", "article"))
    result["selectionTrace"]["selectedFamilies"] = []
    result["selectionTrace"]["partialFamilies"] = ["clause"]

    # Rejecting legacy partial results is valid; if supported, their coverage is exact.
    try:
        evidence = retriever.evidence_for_result(result)
    except ValueError:
        return

    selected = {"clause", "point-a", "article"}
    assert evidence
    assert all(set(item.covered_node_ids) <= selected for item in evidence)
    assert all(records["point-b"]["source_text"] not in item.text for item in evidence)


def test_runtime_sources_preserve_clause_fragments_interleaved_with_points(tmp_path: Path) -> None:
    retriever, records = _fixture()
    records["clause"]["source_text"] = "Clause opening. Clause ending."
    fragments = {
        "article": [(1, records["article"]["source_text"])],
        "clause": [(2, "Clause opening."), (5, "Clause ending.")],
        "point-a": [(3, records["point-a"]["source_text"])],
        "point-b": [(4, records["point-b"]["source_text"])],
        "unselected-clause": [(6, records["unselected-clause"]["source_text"])],
    }
    canonical_path = "data/main_data/canonical/fixture.pdf"
    canonical = tmp_path / canonical_path
    canonical.parent.mkdir(parents=True)
    canonical.write_bytes(b"synthetic source existence fixture")
    document_root = {
        "nodeId": "document",
        "nodeType": "DOCUMENT",
        "normalizedText": "Synthetic training regulation",
        "hierarchyPath": ["doc-a"],
        "provenance": {
            "canonicalPath": canonical_path,
            "canonicalPageStart": 1,
            "canonicalPageEnd": 6,
        },
    }
    nodes = [document_root]
    for node_id, record in records.items():
        nodes.append(
            {
                "nodeId": node_id,
                "nodeType": record["node_type"],
                "normalizedText": record["source_text"],
                "hierarchyPath": record["hierarchy_path"],
                "provenance": {
                    "canonicalPath": canonical_path,
                    "canonicalPageStart": record["provenance"]["canonical_page_start"],
                    "canonicalPageEnd": record["provenance"]["canonical_page_end"],
                },
                "sourceFragments": [
                    {"sourceOrder": order, "text": text} for order, text in fragments[node_id]
                ],
            }
        )
    tree_path = tmp_path / "tree.json"
    tree_path.write_text(
        json.dumps(
            {
                "status": "PUBLISHED_CLEAN",
                "documents": [
                    {
                        "documentId": "doc-a",
                        "documentNumber": "fixture",
                        "canonicalPath": canonical_path,
                        "nodes": nodes,
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    retriever.sources = SourceResolver(
        clean_tree_path=tree_path, repository_root=tmp_path, aggregate_articles=False
    )

    evidence = retriever.evidence_for_result(
        _result(records, ("clause", "point-a", "point-b", "article"))
    )

    group = evidence[0]
    expected_parts = [
        "Clause opening.",
        records["point-a"]["source_text"],
        records["point-b"]["source_text"],
        "Clause ending.",
    ]
    positions = [group.text.index(part) for part in expected_parts]
    assert positions == sorted(positions)
    assert group.covered_node_ids == ("clause", "point-a", "point-b")
    assert records["unselected-clause"]["source_text"] not in group.text
    assert group.page_start == 2
    assert group.page_end == 5
