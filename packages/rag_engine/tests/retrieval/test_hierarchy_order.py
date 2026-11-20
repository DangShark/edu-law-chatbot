"""HierarchyOrder (ADR-0098): only bare article titles are demoted under RELEVANCE_V1."""

from __future__ import annotations

from typing import Any

from edu_law_rag.retrieval.hierarchical_rag.families import EvidenceFamilyIndex
from edu_law_rag.retrieval.hierarchical_rag.selection import CoverageAwareSelector, HierarchyOrder


def _record(node_type: str, parent: str | None, text: str, order: int) -> dict[str, Any]:
    return {"node_type": node_type, "parent_node_id": parent, "document_id": "d",
            "source_text": text, "hierarchy_path": ["x"], "order": order}


RECORDS = {
    "lead": _record("ARTICLE", None, "Điều 9. Xử lý học vụ\nSau mỗi học kỳ chính, đơn vị "
                    "xử lý học vụ.", 1),
    "lead:1": _record("CLAUSE", "lead", "1. Cảnh báo học vụ.", 2),
    "bare": _record("ARTICLE", None, "Điều 10. Cách tính điểm", 3),
    "bare:1": _record("CLAUSE", "bare", "1. Điểm học phần.", 4),
}


def test_relevance_v1_demotes_only_bare_titles() -> None:
    index = EvidenceFamilyIndex(RECORDS, set(RECORDS))
    legacy = CoverageAwareSelector(RECORDS, index)
    relevance = CoverageAwareSelector(RECORDS, index, order=HierarchyOrder.RELEVANCE_V1)
    assert legacy.demoted("lead") and legacy.demoted("bare")
    assert not relevance.demoted("lead") and relevance.demoted("bare")
    assert not relevance.demoted("lead:1")
