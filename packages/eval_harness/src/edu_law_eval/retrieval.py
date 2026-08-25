from __future__ import annotations

import hashlib
import statistics
import time
from pathlib import Path

from edu_law_rag.contracts import RetrievalRequest, Retriever
from edu_law_rag.embedding import FastEmbedDenseEncoder, FastEmbedSparseEncoder
from edu_law_rag.indexing import load_index_config
from edu_law_rag.standard import StandardRetriever
from pydantic import Field
from qdrant_client import QdrantClient

from edu_law_eval.contracts import Behavior, EvaluationModel
from edu_law_eval.dataset import load_reviewed_dataset
from edu_law_eval.pilot import evidence_recall_at_k


class DirectRetrievalCaseResult(EvaluationModel):
    case_id: str = Field(min_length=1)
    retrieved_node_ids: tuple[str, ...]
    recall_at_k: float = Field(ge=0, le=1)
    reciprocal_rank: float = Field(ge=0, le=1)
    latency_ms: float = Field(ge=0)


class DirectRetrievalReport(EvaluationModel):
    schema_version: str = "1.0"
    clean_tree_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    development_data_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    retrieval_config_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    evaluated_case_count: int = Field(ge=1)
    top_k: int = Field(ge=1)
    recall_at_k: float = Field(ge=0, le=1)
    mean_reciprocal_rank: float = Field(ge=0, le=1)
    median_latency_ms: float = Field(ge=0)
    cases: tuple[DirectRetrievalCaseResult, ...] = Field(min_length=1)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _reciprocal_rank(retrieved: tuple[str, ...], required: tuple[str, ...]) -> float:
    for rank, node_id in enumerate(retrieved, 1):
        if any(node_id == target or node_id.startswith(target + ":") for target in required):
            return 1 / rank
    return 0.0


async def evaluate_direct_retrieval(
    *,
    retriever: Retriever,
    clean_tree_path: Path,
    development_data_path: Path,
    development_manifest_path: Path,
    retrieval_config_path: Path,
    top_k: int,
) -> DirectRetrievalReport:
    dataset = load_reviewed_dataset(
        data_path=development_data_path,
        manifest_path=development_manifest_path,
        clean_tree_path=clean_tree_path,
    )
    grounded = tuple(
        case for case in dataset.cases if case.behavior is Behavior.GROUNDED_ANSWER
    )
    results: list[DirectRetrievalCaseResult] = []
    for case in grounded:
        started = time.perf_counter()
        evidence = await retriever.retrieve(
            RetrievalRequest(question=case.question, top_k=top_k)
        )
        latency_ms = (time.perf_counter() - started) * 1000
        retrieved = tuple(item.node_id for item in evidence)
        results.append(
            DirectRetrievalCaseResult(
                case_id=case.case_id,
                retrieved_node_ids=retrieved,
                recall_at_k=evidence_recall_at_k(
                    retrieved_node_ids=retrieved,
                    required_node_ids=case.required_evidence_node_ids,
                    k=top_k,
                ),
                reciprocal_rank=_reciprocal_rank(
                    retrieved, case.required_evidence_node_ids
                ),
                latency_ms=latency_ms,
            )
        )
    return DirectRetrievalReport(
        clean_tree_sha256=_sha256(clean_tree_path),
        development_data_sha256=_sha256(development_data_path),
        retrieval_config_sha256=_sha256(retrieval_config_path),
        evaluated_case_count=len(results),
        top_k=top_k,
        recall_at_k=sum(result.recall_at_k for result in results) / len(results),
        mean_reciprocal_rank=(
            sum(result.reciprocal_rank for result in results) / len(results)
        ),
        median_latency_ms=statistics.median(result.latency_ms for result in results),
        cases=tuple(results),
    )


async def run_local_standard_evaluation(
    *,
    repository_root: Path,
    retrieval_config_path: Path,
    development_data_path: Path,
    development_manifest_path: Path,
) -> DirectRetrievalReport:
    config = load_index_config(retrieval_config_path)

    def resolve(path: Path) -> Path:
        return path if path.is_absolute() else repository_root / path

    client = QdrantClient(path=str(resolve(config.index_path)))
    try:
        retriever = StandardRetriever(
            client=client,
            collection_name=config.collection_name,
            dense_encoder=FastEmbedDenseEncoder(
                config.dense_model, cache_dir=resolve(config.model_cache_path)
            ),
            sparse_encoder=FastEmbedSparseEncoder(
                config.sparse_model, cache_dir=resolve(config.model_cache_path)
            ),
            candidate_limit=config.candidate_limit,
            dense_weight=config.dense_rrf_weight,
            lexical_weight=config.lexical_rrf_weight,
        )
        return await evaluate_direct_retrieval(
            retriever=retriever,
            clean_tree_path=resolve(config.clean_tree_path),
            development_data_path=development_data_path,
            development_manifest_path=development_manifest_path,
            retrieval_config_path=retrieval_config_path,
            top_k=config.top_k,
        )
    finally:
        client.close()


def write_direct_retrieval_report(path: Path, report: DirectRetrievalReport) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = path.with_suffix(path.suffix + ".tmp")
    temporary_path.write_text(
        report.model_dump_json(indent=2, by_alias=True) + "\n", encoding="utf-8"
    )
    temporary_path.replace(path)


__all__ = [
    "DirectRetrievalCaseResult",
    "DirectRetrievalReport",
    "evaluate_direct_retrieval",
    "run_local_standard_evaluation",
    "write_direct_retrieval_report",
]
