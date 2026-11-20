"""Exact legal wording must survive dense truncation without escaping scope."""

from __future__ import annotations

from typing import Any

import numpy as np
from edu_law_rag.retrieval.hierarchical_rag.families import EvidenceFamilyIndex
from edu_law_rag.retrieval.hierarchical_rag.operators import PaperStyleRetriever
from edu_law_rag.retrieval.hierarchical_rag.profile import QueryProfile
from edu_law_rag.retrieval.hierarchical_rag.selection import CoverageAwareSelector, FamilyCandidate


class _Embeddings:
    def matrix(self, collection: str, ids: list[str]) -> np.ndarray:
        return np.zeros((len(ids), 2))


class _ControlledDenseOperator(PaperStyleRetriever):
    def _dense_scores(
        self, query: str, collection: str, ids: list[str], matrix: np.ndarray
    ) -> dict[str, float]:
        scores = {"dense": 0.99, "lexical": 0.01, "outside": 0.5, "unrelated": 0.02}
        return {node_id: scores[node_id] for node_id in ids}


def _record(node_id: str, document: str, text: str) -> dict[str, Any]:
    return {
        "node_id": node_id,
        "document_id": document,
        "node_type": "CLAUSE",
        "parent_node_id": None,
        "source_text": text,
        "hierarchy_path": [document, node_id],
        "order": 0,
        "provenance": {"canonical_page_start": 1, "canonical_page_end": 1},
    }


def _operator() -> PaperStyleRetriever:
    records = {
        "dense": _record("dense", "doc-a", "Thủ tục bảo lưu kết quả học tập."),
        "lexical": _record("lexical", "doc-a", "Rút học phần trong tuần thứ năm."),
        "outside": _record("outside", "doc-b", "Rút học phần trong tuần thứ năm."),
        "unrelated": _record("unrelated", "doc-a", "Lịch nghỉ hè và nghỉ lễ."),
    }
    return _ControlledDenseOperator(
        records,
        set(records),
        {"entities": {}, "mapping": {}, "edges": []},
        _Embeddings(),
    )


def test_exact_vietnamese_lexical_candidate_survives_dense_top_one_cutoff() -> None:
    operator = _operator()

    ranking = operator.rank_families(
        "rút học phần tuần thứ năm",
        "rút học phần",
        {"dense", "lexical"},
        dense_limit=1,
        output_limit=2,
    )

    assert "lexical" in ranking.family_ids
    assert "dense" in ranking.family_ids
    assert ranking.seed_entities == ()
    assert ranking.scope_entities == ()


def test_lexical_candidate_union_respects_requested_document_scope() -> None:
    operator = _operator()
    allowed = {"dense", "lexical", "unrelated"}

    ranking = operator.rank_families(
        "rút học phần tuần thứ năm",
        "rút học phần",
        allowed,
        dense_limit=1,
        output_limit=10,
        enforce_graph_scope=True,
    )

    assert "lexical" in ranking.family_ids
    assert set(ranking.family_ids) <= allowed
    assert "outside" not in ranking.family_ids
    assert "unrelated" not in ranking.family_ids


def test_zero_lexical_overlap_does_not_admit_all_scoped_families() -> None:
    ranking = _operator().rank_families(
        "zxqv unrelatedtoken",
        "zxqv",
        {"dense", "lexical", "unrelated"},
        dense_limit=1,
        output_limit=10,
    )

    assert ranking.family_ids == ("dense",)


def test_nonleaf_article_heading_cannot_precede_its_selected_direct_clause() -> None:
    records = {
        "article": {
            **_record("article", "doc-a", "Rút học phần và đăng ký học phần."),
            "node_type": "ARTICLE",
        },
        "clause": {
            **_record("clause", "doc-a", "Rút học phần trong tuần thứ năm."),
            "parent_node_id": "article",
        },
    }
    selector = CoverageAwareSelector(records, EvidenceFamilyIndex(records, set(records)))
    candidates = [
        FamilyCandidate("article", "doc-a", 10.0, 1, 1, ("article",)),
        FamilyCandidate("clause", "doc-a", 9.0, 2, 2, ("clause",)),
    ]
    profile = QueryProfile(
        target_documents=("doc-a",),
        comparison=False,
        enumeration=False,
        threshold=False,
        exception=False,
    )

    result = selector.select(candidates, profile, "rút học phần tuần thứ năm", 10000)

    assert result["context"][0]["nodeId"] == "clause"
    assert {item["nodeId"] for item in result["context"]} == {"clause", "article"}
