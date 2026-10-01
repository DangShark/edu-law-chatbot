from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Any

from edu_law_rag.providers.telemetry import measure_stage
from edu_law_rag.retrieval.bookrag.operators import PaperStyleRetriever
from edu_law_rag.retrieval.bookrag.planner import QueryPlanner
from edu_law_rag.retrieval.bookrag.vectors import query_variants
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod, RetrievalRequest


@dataclass(frozen=True)
class PreparedRetrieval:
    evidence: tuple[Evidence, ...]
    candidate_ids: tuple[str, ...]
    context_bytes: int
    plan_category: str
    diagnostics: dict[str, Any]


class BookRAGRetriever:
    def __init__(
        self, operators: PaperStyleRetriever, planner: QueryPlanner, context_bytes: int = 36000,
        *, lock: asyncio.Lock | None = None,
    ) -> None:
        self.operators = operators
        self.planner = planner
        self.context_bytes = context_bytes
        self._lock = lock or asyncio.Lock()

    def evidence_for_result(self, result: dict[str, Any]) -> tuple[Evidence, ...]:
        ranking = {key: i for i, key in enumerate(result["rankedNodeIds"])}
        output = []
        for item in result["context"]:
            record = self.operators.records[item["nodeId"]]
            provenance = record["provenance"]
            output.append(
                Evidence(
                    node_id=item["nodeId"],
                    document_id=record["document_id"],
                    text=item["text"],
                    hierarchy_path=tuple(item["path"]),
                    page_start=provenance["canonical_page_start"],
                    page_end=provenance["canonical_page_end"],
                    covered_node_ids=(item["nodeId"],),
                    retrieval_methods=(
                        RetrievalMethod.DENSE,
                        RetrievalMethod.GRAPH,
                        RetrievalMethod.TREE,
                    ),
                    score=1.0 / (1 + ranking.get(item["nodeId"], len(ranking))),
                )
            )
        return tuple(output)

    async def retrieve_prepared(self, request: RetrievalRequest) -> PreparedRetrieval:
        with measure_stage("retrieval_planning"):
            plan = await self.planner.plan(request.question)
        # Serialize encoder/cache access across concurrent requests to bound RAM/VRAM.
        async with self._lock:
            with measure_stage("query_embedding"):
                await asyncio.to_thread(
                    self.operators.embeddings.encode_queries,
                    query_variants(request.question, plan.model_dump()),
                )
            with measure_stage("graph_family_retrieval"):
                result = await asyncio.to_thread(
                    self.operators.retrieve,
                    request.question,
                    plan.model_dump(),
                    context_bytes=self.context_bytes,
                    document_ids=request.document_ids,
                )
        return PreparedRetrieval(
            evidence=self.evidence_for_result(result),
            candidate_ids=tuple(result["rankedNodeIds"]),
            context_bytes=result["contextBytes"],
            plan_category=plan.category,
            diagnostics=result,
        )

    async def retrieve(self, request: RetrievalRequest) -> tuple[Evidence, ...]:
        return (await self.retrieve_prepared(request)).evidence
