from __future__ import annotations

import asyncio

from qdrant_client import QdrantClient, models

from edu_law_rag.retrieval.contracts import (
    Evidence,
    RetrievalMethod,
    RetrievalRequest,
    RetrievalTraceStep,
)
from edu_law_rag.retrieval.ranking import RankedHit, reciprocal_rank_fusion
from edu_law_rag.retrieval.standard.embeddings import DenseEncoder, SparseEncoder
from edu_law_rag.retrieval.standard.index import DENSE_VECTOR_NAME, LEXICAL_VECTOR_NAME


class HybridRetriever:
    def __init__(
        self,
        *,
        client: QdrantClient,
        collection_name: str,
        dense_encoder: DenseEncoder,
        sparse_encoder: SparseEncoder,
        candidate_limit: int = 20,
        dense_weight: float = 1.0,
        lexical_weight: float = 10.0,
        lock: asyncio.Lock | None = None,
    ) -> None:
        if candidate_limit < 1 or dense_weight <= 0 or lexical_weight <= 0:
            raise ValueError("invalid Standard retriever configuration")
        self._lock = lock or asyncio.Lock()
        self._client = client
        self._collection_name = collection_name
        self._dense_encoder = dense_encoder
        self._sparse_encoder = sparse_encoder
        self._candidate_limit = candidate_limit
        self._weights = {"DENSE": dense_weight, "LEXICAL": lexical_weight}

    async def retrieve(self, request: RetrievalRequest) -> tuple[Evidence, ...]:
        async with self._lock:
            return await asyncio.to_thread(self._retrieve, request)

    def _retrieve(self, request: RetrievalRequest) -> tuple[Evidence, ...]:
        document_scopes: tuple[str | None, ...] = request.document_ids or (None,)
        dense_vector = list(self._dense_encoder.embed_query(request.search_query))
        sparse_vector = self._sparse_encoder.embed_query(request.search_query)
        dense_groups = []
        lexical_groups = []
        for document_id in document_scopes:
            query_filter = self._document_filter(document_id)
            dense_groups.append(
                self._client.query_points(
                    collection_name=self._collection_name,
                    query=dense_vector,
                    using=DENSE_VECTOR_NAME,
                    query_filter=query_filter,
                    limit=self._candidate_limit,
                    with_payload=True,
                ).points
            )
            lexical_groups.append(
                self._client.query_points(
                    collection_name=self._collection_name,
                    query=sparse_vector,
                    using=LEXICAL_VECTOR_NAME,
                    query_filter=query_filter,
                    limit=self._candidate_limit,
                    with_payload=True,
                ).points
            )
        dense_points = self._round_robin(dense_groups)
        lexical_points = self._round_robin(lexical_groups)
        dense = tuple(
            RankedHit(node_id=str(point.payload["nodeId"]), rank=rank, score=point.score)
            for rank, point in enumerate(dense_points, 1)
            if point.payload is not None
        )
        lexical = tuple(
            RankedHit(node_id=str(point.payload["nodeId"]), rank=rank, score=point.score)
            for rank, point in enumerate(lexical_points, 1)
            if point.payload is not None
        )
        fused = reciprocal_rank_fusion(
            {
                "DENSE": tuple(hit.node_id for hit in dense),
                "LEXICAL": tuple(hit.node_id for hit in lexical),
            },
            method_weights=self._weights,
            limit=request.top_k,
        )
        payload_by_node = {
            str(point.payload["nodeId"]): point.payload
            for point in (*dense_points, *lexical_points)
            if point.payload is not None
        }
        dense_by_node = {hit.node_id: hit for hit in dense}
        lexical_by_node = {hit.node_id: hit for hit in lexical}
        evidence: list[Evidence] = []
        for fused_hit in fused:
            payload = payload_by_node[fused_hit.node_id]
            methods = tuple(RetrievalMethod(method) for method in fused_hit.methods)
            trace: list[RetrievalTraceStep] = []
            if dense_hit := dense_by_node.get(fused_hit.node_id):
                trace.append(
                    RetrievalTraceStep(
                        method=RetrievalMethod.DENSE,
                        rank=dense_hit.rank,
                        score=dense_hit.score,
                    )
                )
            if lexical_hit := lexical_by_node.get(fused_hit.node_id):
                trace.append(
                    RetrievalTraceStep(
                        method=RetrievalMethod.LEXICAL,
                        rank=lexical_hit.rank,
                        score=lexical_hit.score,
                    )
                )
            evidence.append(
                Evidence(
                    node_id=fused_hit.node_id,
                    document_id=str(payload["documentId"]),
                    text=str(payload["text"]),
                    covered_node_ids=tuple(payload.get("coveredNodeIds", ())),
                    hierarchy_path=tuple(str(item) for item in payload["hierarchyPath"]),
                    page_start=int(payload["pageStart"]),
                    page_end=int(payload["pageEnd"]),
                    retrieval_methods=methods,
                    score=fused_hit.score,
                    trace=tuple(trace),
                )
            )
        return tuple(evidence)

    @staticmethod
    def _document_filter(document_id: str | None) -> models.Filter | None:
        if document_id is None:
            return None
        return models.Filter(
            must=[
                models.FieldCondition(
                    key="documentId", match=models.MatchValue(value=document_id)
                )
            ]
        )

    @staticmethod
    def _round_robin(groups: list[list[models.ScoredPoint]]) -> tuple[models.ScoredPoint, ...]:
        points: list[models.ScoredPoint] = []
        max_length = max((len(group) for group in groups), default=0)
        for index in range(max_length):
            points.extend(group[index] for group in groups if index < len(group))
        return tuple(points)


__all__ = ["HybridRetriever"]
