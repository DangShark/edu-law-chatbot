"""FAMILY_V1 Hybrid: dense + BM25 RRF over tree legal families (ADR-0098)."""

from __future__ import annotations

import asyncio
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import numpy as np
import pytest
from edu_law_rag.retrieval.contracts import RetrievalMethod, RetrievalRequest
from edu_law_rag.retrieval.family_hybrid import FamilyHybridRetriever, FamilyHybridSettings
from edu_law_rag.retrieval.hierarchical_rag.families import (
    EvidenceFamilyIndex,
    is_bare_article_title,
)
from edu_law_rag.retrieval.sources import CitationMetadata


def _record(node_type: str, parent: str | None, doc: str, text: str, order: int) -> dict[str, Any]:
    return {"node_type": node_type, "parent_node_id": parent, "document_id": doc,
            "source_text": text, "hierarchy_path": [text.splitlines()[0]], "order": order}


RECORDS = {
    "a:1": _record("ARTICLE", None, "doc_a", "Điều 1. Học kỳ phụ\nKết quả học kỳ phụ được "
                   "tính vào kết quả học kỳ chính ngay trước học kỳ phụ.", 1),
    "a:2": _record("ARTICLE", None, "doc_a", "Điều 2. Cảnh báo học vụ", 2),
    "a:2:1": _record("CLAUSE", "a:2", "doc_a", "1. Sinh viên bị cảnh báo khi điểm trung bình "
                     "chung học kỳ dưới 1,00.", 3),
    "a:2:1:a": _record("POINT", "a:2:1", "doc_a", "a) Trừ học kỳ đầu của khóa học.", 4),
    "b:1": _record("ARTICLE", None, "doc_b", "Điều 1. Giảng viên\nGiảng viên chủ nhiệm "
                   "phải hết thời gian tập sự.", 1),
}
# Dense rows are chosen so that "b:1" is the closest family to the query vector.
VECTORS = {"a:1": [1.0, 0.0], "a:2": [0.0, 1.0], "a:2:1": [0.6, 0.8], "b:1": [0.9, 0.436]}


class Embeddings:
    def encode_queries(self, texts: list[str]) -> None:
        self.encoded = list(texts)

    def vector(self, collection: str, item_id: str) -> np.ndarray:
        assert collection == "queries"
        return np.array([0.95, 0.312], dtype=np.float32)


class Sources:
    def resolve_group(self, root: str, members: tuple[str, ...]) -> CitationMetadata:
        return CitationMetadata(
            node_id=root, document_id=RECORDS[root]["document_id"], document_number="X",
            document_title="X", hierarchy_path=("X",),
            excerpt="\n".join(RECORDS[node]["source_text"] for node in members),
            canonical_path="data/main_data/canonical/x.pdf",
            canonical_page_start=2, canonical_page_end=3,
        )


def _retriever(**kwargs: Any) -> FamilyHybridRetriever:
    index = EvidenceFamilyIndex(RECORDS, set(RECORDS), include_ancestor_text=True)
    family_ids = sorted(index.families)
    operators = SimpleNamespace(
        family_index=index, family_ids=family_ids, records=RECORDS, embeddings=Embeddings(),
        family_matrix=np.array([VECTORS[f] for f in family_ids], dtype=np.float32),
    )
    return FamilyHybridRetriever(operators, Sources(), **kwargs)  # type: ignore[arg-type]


def _ids(question: str, docs: tuple[str, ...] = (), **kwargs: Any) -> list[str]:
    request = RetrievalRequest(question=question, document_ids=docs, top_k=10)
    return [e.node_id for e in asyncio.run(_retriever(**kwargs).retrieve(request))]


def test_heading_only_article_is_not_a_unit_but_its_clause_family_is() -> None:
    retriever = _retriever()
    assert retriever.configuration["unitCount"] == 3
    request = RetrievalRequest(question="cảnh báo học vụ", top_k=10)
    evidence = asyncio.run(retriever.retrieve(request))
    clause = next(e for e in evidence if e.node_id == "a:2:1")
    assert clause.covered_node_ids == ("a:2:1", "a:2:1:a")
    assert "Trừ học kỳ đầu" in clause.text
    assert "a:2" not in [e.node_id for e in evidence]


def test_document_scope_is_respected() -> None:
    assert set(_ids("học kỳ phụ giảng viên", ("doc_a",))) <= {"a:1", "a:2:1"}


def test_rrf_weights_change_the_order_between_lexical_and_dense_evidence() -> None:
    lexical_first = _ids("học kỳ phụ", lexical_weight=10.0)
    dense_first = _ids("học kỳ phụ", dense_weight=100.0)
    assert lexical_first[0] == "a:1"
    assert dense_first[0] == "b:1"


def test_evidence_records_both_methods_and_trace() -> None:
    request = RetrievalRequest(question="học kỳ phụ", top_k=10)
    top = asyncio.run(_retriever().retrieve(request))[0]
    assert set(top.retrieval_methods) <= {RetrievalMethod.DENSE, RetrievalMethod.LEXICAL}
    assert top.trace and top.page_start == 2


def test_invalid_configuration_is_rejected() -> None:
    with pytest.raises(ValueError):
        _retriever(candidate_limit=0)


def test_repository_settings_file_is_valid() -> None:
    root = Path(__file__).resolve().parents[4]
    settings = FamilyHybridSettings.load(root)
    assert settings.rank_constant == 60


@pytest.mark.parametrize(
    ("text", "bare"),
    [
        ("Điều 46. Cách tính điểm đánh giá bộ phận, điểm môn học", True),
        ("Điều 13. Tổ chức xây dựng, ban hành chương trình đào tạo và giao nhiệm vụ tổ\n"
         "chức đào tạo", True),
        ("Điều 10. Nguyên tắc xây dựng ngành học mới\nĐơn vị đào tạo xây dựng đề án "
         "theo nguyên tắc:", False),
        ("Điều 49. Xử lý học vụ\nSau mỗi học kỳ chính, đơn vị đào tạo thực hiện xử lý "
         "học vụ.", False),
        ("1. Khoản không phải Điều.", False),
    ],
)
def test_bare_article_titles_include_wrapped_titles(text: str, bare: bool) -> None:
    assert is_bare_article_title(text) is bare


class _FakeFamilyHybrid:
    rank_constant = 60

    def rank(self, query, document_ids, limit):
        from edu_law_rag.retrieval.ranking import FusedHit

        order = {"Q": ["a", "b"], "sub": ["b", "c"]}[query]
        return (tuple(FusedHit(node_id=n, score=1.0, methods=("DENSE",)) for n in order),
                {n: () for n in order})

    def evidence(self, hits, traces):
        return tuple(hit.node_id for hit in hits)


class _Planner:
    def __init__(self, fail: bool) -> None:
        self.fail = fail

    async def plan(self, question):
        from types import SimpleNamespace

        from edu_law_rag.providers.chat import ProviderResponseError

        if self.fail:
            raise ProviderResponseError("bad plan")
        return SimpleNamespace(subqueries=[question, "sub"])


def _multi(fail: bool):
    import asyncio

    from edu_law_rag.retrieval.contracts import RetrievalRequest
    from edu_law_rag.retrieval.family_hybrid import MultiQueryHybridRetriever

    retriever = MultiQueryHybridRetriever(_FakeFamilyHybrid(), _Planner(fail))  # type: ignore[arg-type]
    result = asyncio.run(retriever.retrieve(RetrievalRequest(question="Q", top_k=3)))
    return result, retriever.fallbacks


def test_multi_query_fuses_subqueries_with_question_weighted_highest() -> None:
    result, fallbacks = _multi(fail=False)
    assert result == ("b", "a", "c") and fallbacks == 0


def test_multi_query_falls_back_to_the_question_when_the_plan_is_unusable() -> None:
    result, fallbacks = _multi(fail=True)
    assert result == ("a", "b") and fallbacks == 1
