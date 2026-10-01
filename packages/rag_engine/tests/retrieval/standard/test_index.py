from __future__ import annotations

import asyncio
from collections.abc import Sequence

from edu_law_eval.legacy_retrieval.standard import StandardRetriever
from edu_law_rag.retrieval.content import ContentUnit
from edu_law_rag.retrieval.contracts import RetrievalMethod, RetrievalRequest
from edu_law_rag.retrieval.standard.index import build_content_index
from qdrant_client import QdrantClient
from qdrant_client.models import SparseVector


class FakeDenseEncoder:
    model_name = "fake-dense"

    def embed_documents(self, texts: Sequence[str]) -> tuple[tuple[float, ...], ...]:
        return tuple(self.embed_query(text) for text in texts)

    def embed_query(self, query: str) -> tuple[float, ...]:
        return (1.0, 0.0) if "học phí" in query else (0.0, 1.0)


class FakeSparseEncoder:
    model_name = "fake-sparse"

    def embed_documents(self, texts: Sequence[str]) -> tuple[SparseVector, ...]:
        return tuple(self.embed_query(text) for text in texts)

    def embed_query(self, query: str) -> SparseVector:
        index = 101 if "học phí" in query else 202
        return SparseVector(indices=[index], values=[1.0])


def _unit(number: int, document_id: str, text: str) -> ContentUnit:
    return ContentUnit(
        node_id=f"node:{document_id}:article_{number}",
        document_id=document_id,
        node_type="ARTICLE",
        text=text,
        hierarchy_path=(f"Điều {number}",),
        page_start=number,
        page_end=number,
        canonical_path=f"data/main_data/canonical/{document_id}.pdf",
    )


def test_index_rebuild_is_idempotent_and_standard_retriever_has_trace() -> None:
    units = (
        _unit(1, "vnu_qd_3079_2010", "Điều 1 học phí"),
        _unit(2, "vnu_qd_5115_2014", "Điều 2 học bổng"),
        _unit(3, "vnu_qd_3626_2022", "Điều 3 học bổng"),
    )
    client = QdrantClient(location=":memory:")
    kwargs = {
        "client": client,
        "collection_name": "standard_test",
        "units": units,
        "dense_encoder": FakeDenseEncoder(),
        "sparse_encoder": FakeSparseEncoder(),
        "clean_tree_sha256": "a" * 64,
        "config_sha256": "b" * 64,
    }

    first = build_content_index(**kwargs)  # type: ignore[arg-type]
    second = build_content_index(**kwargs)  # type: ignore[arg-type]

    assert first == second
    assert first.point_count == 3
    stored, _ = client.scroll(
        collection_name="standard_test", limit=3, with_payload=True, with_vectors=False
    )
    assert {point.payload["applicability"] for point in stored if point.payload} == {"UNKNOWN"}
    retriever = StandardRetriever(
        client=client,
        collection_name="standard_test",
        dense_encoder=FakeDenseEncoder(),
        sparse_encoder=FakeSparseEncoder(),
    )
    evidence = asyncio.run(retriever.retrieve(RetrievalRequest(question="học phí", top_k=2)))

    assert evidence[0].node_id == "node:vnu_qd_3079_2010:article_1"
    assert evidence[0].retrieval_methods == (
        RetrievalMethod.DENSE,
        RetrievalMethod.LEXICAL,
    )
    assert {step.method for step in evidence[0].trace} == {
        RetrievalMethod.DENSE,
        RetrievalMethod.LEXICAL,
    }
    client.close()


def test_standard_retriever_returns_empty_tuple_when_both_methods_have_no_hits() -> None:
    client = QdrantClient(location=":memory:")
    # Empty-result behavior is represented by a strict score threshold in an empty collection.
    client.create_collection(
        collection_name="empty",
        vectors_config={"dense": {"size": 2, "distance": "Cosine"}},
        sparse_vectors_config={"lexical": {}},
    )
    retriever = StandardRetriever(
        client=client,
        collection_name="empty",
        dense_encoder=FakeDenseEncoder(),
        sparse_encoder=FakeSparseEncoder(),
    )

    assert asyncio.run(retriever.retrieve(RetrievalRequest(question="học phí"))) == ()
    client.close()


def test_standard_retriever_filters_to_requested_document_scope() -> None:
    units = (
        _unit(1, "vnu_qd_3079_2010", "Điều 1 học phí"),
        _unit(2, "vnu_qd_5115_2014", "Điều 2 học phí"),
        _unit(3, "vnu_qd_3626_2022", "Điều 3 học phí"),
    )
    client = QdrantClient(location=":memory:")
    build_content_index(
        client=client,
        collection_name="scoped",
        units=units,
        dense_encoder=FakeDenseEncoder(),
        sparse_encoder=FakeSparseEncoder(),
        clean_tree_sha256="a" * 64,
        config_sha256="b" * 64,
    )
    retriever = StandardRetriever(
        client=client,
        collection_name="scoped",
        dense_encoder=FakeDenseEncoder(),
        sparse_encoder=FakeSparseEncoder(),
    )
    evidence = asyncio.run(
        retriever.retrieve(
            RetrievalRequest(
                question="học phí",
                document_ids=("vnu_qd_3079_2010", "vnu_qd_3626_2022"),
                top_k=3,
            )
        )
    )
    assert {item.document_id for item in evidence} == {
        "vnu_qd_3079_2010",
        "vnu_qd_3626_2022",
    }
    client.close()
