from __future__ import annotations

import hashlib
import json
import statistics
import time
from collections.abc import Sequence
from importlib.metadata import version
from pathlib import Path

from edu_law_rag.retrieval.content import ContentStrategy, load_content_units
from edu_law_rag.retrieval.ranking import (
    Bm25Index,
    DenseIndex,
    reciprocal_rank_fusion,
    token_overlap_rerank,
)
from edu_law_rag.retrieval.standard.embeddings import (
    DenseEncoder,
    SentenceTransformerDenseEncoder,
)
from pydantic import Field

from edu_law_eval.contracts import Behavior, EvaluationCase, EvaluationModel
from edu_law_eval.dataset import load_reviewed_dataset


class PilotVariantResult(EvaluationModel):
    name: str = Field(min_length=1)
    recall_at_5: float = Field(ge=0, le=1)
    mean_reciprocal_rank: float = Field(ge=0, le=1)
    median_latency_ms: float = Field(ge=0)
    complexity_rank: int = Field(ge=1)
    content_strategy: ContentStrategy | None = None
    content_unit_count: int = Field(default=0, ge=0)
    dense_rrf_weight: float | None = Field(default=None, gt=0)
    lexical_rrf_weight: float | None = Field(default=None, gt=0)
    overlap_rerank_weight: float | None = Field(default=None, ge=0, le=1)


class StandardRetrievalPilotReport(EvaluationModel):
    schema_version: str = "1.0"
    clean_tree_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    development_data_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    dense_model: str = Field(min_length=1)
    lexical_method: str = Field(min_length=1)
    qdrant_client_version: str = Field(min_length=1)
    fastembed_version: str = Field(min_length=1)
    top_k: int = Field(ge=1)
    candidate_limit: int = Field(ge=1)
    evaluated_case_count: int = Field(ge=1)
    variants: tuple[PilotVariantResult, ...] = Field(min_length=1)
    best_observed_variant: str = Field(min_length=1)
    selected_variant: str = Field(min_length=1)
    selection_constraint: str = Field(min_length=1)


def evidence_recall_at_k(
    *,
    retrieved_node_ids: Sequence[str],
    required_node_ids: Sequence[str],
    k: int,
    coverage_by_node: dict[str, tuple[str, ...]] | None = None,
) -> float:
    if k < 1 or not required_node_ids:
        raise ValueError("evidence recall requires k >= 1 and required nodes")
    retrieved = retrieved_node_ids[:k]
    hits = sum(
        any(
            required in ((node_id,) + (coverage_by_node or {}).get(node_id, ()))
            for node_id in retrieved
        )
        for required in required_node_ids
    )
    return hits / len(required_node_ids)


def select_variant(
    results: Sequence[PilotVariantResult], *, required_name_fragment: str | None = None
) -> str:
    if not results:
        raise ValueError("pilot requires at least one variant")
    eligible = tuple(
        item
        for item in results
        if required_name_fragment is None or required_name_fragment in item.name
    )
    if not eligible:
        raise ValueError("no pilot variant satisfies the selection constraint")
    return max(
        eligible,
        key=lambda item: (
            item.recall_at_5,
            item.mean_reciprocal_rank,
            -item.median_latency_ms,
            -item.complexity_rank,
            item.name,
        ),
    ).name


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while chunk := stream.read(1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


def _cached_document_vectors(
    encoder: DenseEncoder, texts: tuple[str, ...], cache_dir: Path
) -> tuple[tuple[float, ...], ...]:
    identity = hashlib.sha256()
    identity.update(encoder.model_name.encode("utf-8"))
    for text in texts:
        identity.update(b"\0")
        identity.update(text.encode("utf-8"))
    cache_path = cache_dir / f"{identity.hexdigest()}.json"
    if cache_path.is_file():
        payload = json.loads(cache_path.read_text(encoding="utf-8"))
        return tuple(tuple(float(value) for value in vector) for vector in payload)
    vectors = encoder.embed_documents(texts)
    cache_dir.mkdir(parents=True, exist_ok=True)
    temporary_path = cache_path.with_suffix(".json.tmp")
    temporary_path.write_text(json.dumps(vectors, separators=(",", ":")), encoding="utf-8")
    temporary_path.replace(cache_path)
    return vectors


def evidence_reciprocal_rank(
    ranked_node_ids: Sequence[str],
    required_node_ids: Sequence[str],
    coverage_by_node: dict[str, tuple[str, ...]] | None = None,
) -> float:
    for rank, node_id in enumerate(ranked_node_ids, 1):
        if any(
            required in ((node_id,) + (coverage_by_node or {}).get(node_id, ()))
            for required in required_node_ids
        ):
            return 1 / rank
    return 0.0


def _variant_result(
    *,
    name: str,
    strategy: ContentStrategy,
    unit_count: int,
    rankings: Sequence[Sequence[str]],
    cases: Sequence[EvaluationCase],
    latencies: Sequence[float],
    complexity_rank: int,
    top_k: int,
    dense_rrf_weight: float | None = None,
    lexical_rrf_weight: float | None = None,
    overlap_rerank_weight: float | None = None,
    coverage_by_node: dict[str, tuple[str, ...]] | None = None,
) -> PilotVariantResult:
    recalls = [
        evidence_recall_at_k(
            retrieved_node_ids=ranking,
            required_node_ids=case.required_evidence_node_ids,
            k=top_k,
            coverage_by_node=coverage_by_node,
        )
        for ranking, case in zip(rankings, cases, strict=True)
    ]
    reciprocal_ranks = [
        evidence_reciprocal_rank(
            ranking[:top_k],
            (*case.required_evidence_node_ids, *case.acceptable_evidence_node_ids),
            coverage_by_node,
        )
        for ranking, case in zip(rankings, cases, strict=True)
    ]
    return PilotVariantResult(
        name=name,
        recall_at_5=sum(recalls) / len(recalls),
        mean_reciprocal_rank=sum(reciprocal_ranks) / len(reciprocal_ranks),
        median_latency_ms=statistics.median(latencies),
        complexity_rank=complexity_rank,
        content_strategy=strategy,
        content_unit_count=unit_count,
        dense_rrf_weight=dense_rrf_weight,
        lexical_rrf_weight=lexical_rrf_weight,
        overlap_rerank_weight=overlap_rerank_weight,
    )


def run_standard_retrieval_pilot(
    *,
    clean_tree_path: Path,
    development_data_path: Path,
    development_manifest_path: Path,
    model_cache_dir: Path,
    dense_model: str = "AITeamVN/Vietnamese_Embedding",
    dense_model_revision: str = "dea33aa1ab339f38d66ae0a40e6c40e0a9249568",
    dense_dimension: int = 1024,
    dense_query_prefix: str = "",
    dense_passage_prefix: str = "",
    dense_max_sequence_length: int = 2048,
    top_k: int = 5,
    candidate_limit: int = 20,
    encoder: DenseEncoder | None = None,
) -> StandardRetrievalPilotReport:
    if candidate_limit < top_k:
        raise ValueError("candidate_limit must be greater than or equal to top_k")
    dataset = load_reviewed_dataset(
        data_path=development_data_path,
        manifest_path=development_manifest_path,
        clean_tree_path=clean_tree_path,
    )
    cases = tuple(case for case in dataset.cases if case.behavior is Behavior.GROUNDED_ANSWER)
    active_encoder = encoder or SentenceTransformerDenseEncoder(
        dense_model,
        revision=dense_model_revision,
        dimension=dense_dimension,
        query_prefix=dense_query_prefix,
        passage_prefix=dense_passage_prefix,
        max_sequence_length=dense_max_sequence_length,
        cache_dir=model_cache_dir,
    )
    results: list[PilotVariantResult] = []
    for strategy in (ContentStrategy.ARTICLE_ONLY, ContentStrategy.LEGAL_CONTENT):
        units = load_content_units(clean_tree_path, strategy)
        texts = tuple(unit.text for unit in units)
        dense_index = DenseIndex(
            units,
            _cached_document_vectors(active_encoder, texts, model_cache_dir / "pilot-vectors"),
        )
        lexical_index = Bm25Index(units)
        rankings: dict[str, list[tuple[str, ...]]] = {
            "dense": [],
            "lexical": [],
            "hybrid_rrf": [],
            "hybrid_weighted_rrf": [],
            "hybrid_token_rerank": [],
        }
        latencies: dict[str, list[float]] = {name: [] for name in rankings}
        for case in cases:
            started = time.perf_counter()
            query_vector = active_encoder.embed_query(case.question)
            encoded_at = time.perf_counter()
            dense = dense_index.search(query_vector, limit=candidate_limit)
            dense_at = time.perf_counter()
            lexical = lexical_index.search(case.question, limit=candidate_limit)
            lexical_at = time.perf_counter()
            fused = reciprocal_rank_fusion(
                {
                    "DENSE": tuple(hit.node_id for hit in dense),
                    "LEXICAL": tuple(hit.node_id for hit in lexical),
                },
                limit=candidate_limit,
            )
            fused_at = time.perf_counter()
            weighted_fused = reciprocal_rank_fusion(
                {
                    "DENSE": tuple(hit.node_id for hit in dense),
                    "LEXICAL": tuple(hit.node_id for hit in lexical),
                },
                method_weights={"DENSE": 1.0, "LEXICAL": 10.0},
                limit=candidate_limit,
            )
            weighted_at = time.perf_counter()
            reranked = token_overlap_rerank(
                case.question,
                weighted_fused,
                units,
                limit=candidate_limit,
                overlap_weight=0.25,
            )
            reranked_at = time.perf_counter()
            rankings["dense"].append(tuple(hit.node_id for hit in dense))
            rankings["lexical"].append(tuple(hit.node_id for hit in lexical))
            rankings["hybrid_rrf"].append(tuple(hit.node_id for hit in fused))
            rankings["hybrid_weighted_rrf"].append(tuple(hit.node_id for hit in weighted_fused))
            rankings["hybrid_token_rerank"].append(tuple(hit.node_id for hit in reranked))
            encoding_ms = (encoded_at - started) * 1000
            latencies["dense"].append(encoding_ms + (dense_at - encoded_at) * 1000)
            latencies["lexical"].append((lexical_at - dense_at) * 1000)
            latencies["hybrid_rrf"].append(encoding_ms + (fused_at - encoded_at) * 1000)
            latencies["hybrid_weighted_rrf"].append(encoding_ms + (weighted_at - encoded_at) * 1000)
            latencies["hybrid_token_rerank"].append(encoding_ms + (reranked_at - encoded_at) * 1000)
        strategy_prefix = strategy.value.casefold()
        for name, complexity, dense_weight, lexical_weight, overlap_weight in (
            ("dense", 2, None, None, None),
            ("lexical", 1, None, None, None),
            ("hybrid_rrf", 3, 1.0, 1.0, None),
            ("hybrid_weighted_rrf", 3, 1.0, 10.0, None),
            ("hybrid_token_rerank", 4, 1.0, 10.0, 0.25),
        ):
            results.append(
                _variant_result(
                    name=f"{strategy_prefix}_{name}",
                    strategy=strategy,
                    unit_count=len(units),
                    coverage_by_node={unit.node_id: unit.covered_node_ids for unit in units},
                    rankings=rankings[name],
                    cases=cases,
                    latencies=latencies[name],
                    complexity_rank=complexity,
                    top_k=top_k,
                    dense_rrf_weight=dense_weight,
                    lexical_rrf_weight=lexical_weight,
                    overlap_rerank_weight=overlap_weight,
                )
            )
    return StandardRetrievalPilotReport(
        clean_tree_sha256=_sha256(clean_tree_path),
        development_data_sha256=_sha256(development_data_path),
        dense_model=active_encoder.model_name,
        lexical_method="in-process BM25 (k1=1.5, b=0.75)",
        qdrant_client_version=version("qdrant-client"),
        fastembed_version=version("fastembed"),
        top_k=top_k,
        candidate_limit=candidate_limit,
        evaluated_case_count=len(cases),
        variants=tuple(results),
        best_observed_variant=select_variant(results),
        selected_variant=select_variant(results, required_name_fragment="hybrid"),
        selection_constraint=(
            "RET-STD-001 requires a Standard RAG baseline that combines dense and lexical retrieval"
        ),
    )


def write_standard_pilot_report(output_path: Path, report: StandardRetrievalPilotReport) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = output_path.with_suffix(output_path.suffix + ".tmp")
    temporary_path.write_text(
        report.model_dump_json(indent=2, by_alias=True) + "\n", encoding="utf-8"
    )
    temporary_path.replace(output_path)


__all__ = [
    "PilotVariantResult",
    "StandardRetrievalPilotReport",
    "evidence_recall_at_k",
    "run_standard_retrieval_pilot",
    "select_variant",
    "write_standard_pilot_report",
]
