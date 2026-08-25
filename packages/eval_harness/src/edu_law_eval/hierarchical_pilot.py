from __future__ import annotations

import hashlib
import inspect
import json
import statistics
import time
from enum import StrEnum
from importlib.metadata import version
from pathlib import Path

from edu_law_rag.content import load_content_units
from edu_law_rag.contracts import (
    Evidence,
    RetrievalMethod,
    RetrievalRequest,
    RetrievalTraceStep,
    Retriever,
)
from edu_law_rag.embedding import FastEmbedDenseEncoder, FastEmbedSparseEncoder
from edu_law_rag.graph_traversal import GraphTraverser
from edu_law_rag.hierarchical import (
    HierarchicalRetriever,
    load_hierarchical_config,
    load_hierarchical_retriever,
)
from edu_law_rag.indexing import load_index_config
from edu_law_rag.ranking import reciprocal_rank_fusion, token_overlap_rerank
from edu_law_rag.standard import StandardRetriever
from edu_law_rag.tree_expansion import TreeExpander
from pydantic import Field
from qdrant_client import QdrantClient

from edu_law_eval.contracts import Behavior, EvaluationModel, EvaluationSplit
from edu_law_eval.dataset import load_reviewed_dataset
from edu_law_eval.pilot import evidence_recall_at_k


class PilotErrorCategory(StrEnum):
    STANDARD_MISS_RECOVERED = "STANDARD_MISS_RECOVERED"
    HIERARCHICAL_REGRESSION = "HIERARCHICAL_REGRESSION"
    BOTH_MISS = "BOTH_MISS"
    PARTIAL_REQUIRED_EVIDENCE = "PARTIAL_REQUIRED_EVIDENCE"
    UNCHANGED_HIT = "UNCHANGED_HIT"


class EvidenceTraceRecord(EvaluationModel):
    node_id: str = Field(min_length=1)
    document_id: str = Field(min_length=1)
    hierarchy_path: tuple[str, ...] = Field(min_length=1)
    page_start: int = Field(ge=1)
    page_end: int = Field(ge=1)
    retrieval_methods: tuple[RetrievalMethod, ...] = Field(min_length=1)
    score: float
    trace: tuple[RetrievalTraceStep, ...] = Field(min_length=1)


class RetrievalPilotMetrics(EvaluationModel):
    recall_at_k: float = Field(ge=0, le=1)
    mean_reciprocal_rank: float = Field(ge=0, le=1)
    mean_context_reciprocal_rank: float = Field(ge=0, le=1)
    median_latency_ms: float = Field(ge=0)


class PairedRetrievalCaseResult(EvaluationModel):
    case_id: str = Field(min_length=1)
    question: str = Field(min_length=1)
    required_node_ids: tuple[str, ...] = Field(min_length=1)
    standard_evidence: tuple[EvidenceTraceRecord, ...]
    hierarchical_evidence: tuple[EvidenceTraceRecord, ...]
    standard_recall_at_k: float = Field(ge=0, le=1)
    hierarchical_recall_at_k: float = Field(ge=0, le=1)
    standard_reciprocal_rank: float = Field(ge=0, le=1)
    hierarchical_reciprocal_rank: float = Field(ge=0, le=1)
    hierarchical_context_reciprocal_rank: float = Field(ge=0, le=1)
    standard_latency_ms: float = Field(ge=0)
    hierarchical_latency_ms: float = Field(ge=0)
    categories: tuple[PilotErrorCategory, ...] = Field(min_length=1)


class PairedHierarchicalPilotReport(EvaluationModel):
    schema_version: str = "1.0"
    clean_tree_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    development_data_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    development_manifest_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    standard_config_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    hierarchical_config_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    graph_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    mapping_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    traversal_config_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    tree_expansion_config_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    index_manifest_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    implementation_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    dependency_versions: dict[str, str]
    evaluated_case_count: int = Field(ge=1)
    top_k: int = Field(ge=1, le=20)
    ordering_policy: str = Field(min_length=1)
    metric_interpretation: str = Field(min_length=1)
    standard: RetrievalPilotMetrics
    hierarchical: RetrievalPilotMetrics
    category_counts: dict[str, int]
    result_signature_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    cases: tuple[PairedRetrievalCaseResult, ...] = Field(min_length=1)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _implementation_sha256() -> str:
    digest = hashlib.sha256()
    implementations = (
        Evidence,
        FastEmbedDenseEncoder,
        GraphTraverser,
        TreeExpander,
        HierarchicalRetriever,
        StandardRetriever,
        load_content_units,
        reciprocal_rank_fusion,
        token_overlap_rerank,
        evidence_recall_at_k,
        load_reviewed_dataset,
        evaluate_paired_retrieval,
    )
    paths: set[Path] = set()
    for implementation in implementations:
        source = inspect.getsourcefile(implementation)
        if source is None:
            raise ValueError(f"cannot resolve source for {implementation}")
        paths.add(Path(source))
    for path in sorted(paths, key=lambda item: (item.name, str(item))):
        digest.update(path.name.encode("utf-8"))
        digest.update(b"\0")
        digest.update(path.read_bytes())
    return digest.hexdigest()


def _reciprocal_rank(retrieved: tuple[str, ...], required: tuple[str, ...]) -> float:
    for rank, node_id in enumerate(retrieved, 1):
        if any(node_id == target or node_id.startswith(target + ":") for target in required):
            return 1 / rank
    return 0.0


def _snapshot(evidence: tuple[Evidence, ...]) -> tuple[EvidenceTraceRecord, ...]:
    return tuple(
        EvidenceTraceRecord(
            node_id=item.node_id,
            document_id=item.document_id,
            hierarchy_path=item.hierarchy_path,
            page_start=item.page_start,
            page_end=item.page_end,
            retrieval_methods=item.retrieval_methods,
            score=item.score,
            trace=item.trace,
        )
        for item in evidence
    )


def _categories(
    standard_recall: float, hierarchical_recall: float
) -> tuple[PilotErrorCategory, ...]:
    result: list[PilotErrorCategory] = []
    if hierarchical_recall > standard_recall:
        result.append(PilotErrorCategory.STANDARD_MISS_RECOVERED)
    elif hierarchical_recall < standard_recall:
        result.append(PilotErrorCategory.HIERARCHICAL_REGRESSION)
    elif hierarchical_recall == 0:
        result.append(PilotErrorCategory.BOTH_MISS)
    else:
        result.append(PilotErrorCategory.UNCHANGED_HIT)
    if 0 < hierarchical_recall < 1:
        result.append(PilotErrorCategory.PARTIAL_REQUIRED_EVIDENCE)
    return tuple(result)


def _result_signature(
    *,
    hashes: dict[str, str],
    top_k: int,
    cases: tuple[PairedRetrievalCaseResult, ...],
) -> str:
    stable_cases = []
    for case in cases:
        payload = case.model_dump(mode="json", by_alias=True)
        payload.pop("standardLatencyMs")
        payload.pop("hierarchicalLatencyMs")
        stable_cases.append(payload)
    canonical = json.dumps(
        {"hashes": hashes, "topK": top_k, "cases": stable_cases},
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


async def evaluate_paired_retrieval(
    *,
    standard_retriever: Retriever,
    hierarchical_retriever: Retriever,
    clean_tree_path: Path,
    development_data_path: Path,
    development_manifest_path: Path,
    standard_config_path: Path,
    hierarchical_config_path: Path,
    graph_path: Path,
    mapping_path: Path,
    traversal_config_path: Path,
    tree_expansion_config_path: Path,
    index_manifest_path: Path,
    top_k: int,
) -> PairedHierarchicalPilotReport:
    if not 1 <= top_k <= 20:
        raise ValueError("hierarchical pilot topK must be between 1 and 20")
    dataset = load_reviewed_dataset(
        data_path=development_data_path,
        manifest_path=development_manifest_path,
        clean_tree_path=clean_tree_path,
    )
    if dataset.manifest.split is not EvaluationSplit.DEVELOPMENT:
        raise ValueError("hierarchical pilot only accepts the DEVELOPMENT split")
    cases = tuple(
        case for case in dataset.cases if case.behavior is Behavior.GROUNDED_ANSWER
    )
    if not cases:
        raise ValueError("hierarchical pilot requires at least one grounded case")
    known_nodes = {
        node["nodeId"]
        for document in json.loads(clean_tree_path.read_text(encoding="utf-8"))[
            "documents"
        ]
        for node in document["nodes"]
    }
    results: list[PairedRetrievalCaseResult] = []
    for case in cases:
        request = RetrievalRequest(question=case.question, top_k=top_k)
        started = time.perf_counter()
        standard_evidence = await standard_retriever.retrieve(request)
        standard_latency = (time.perf_counter() - started) * 1000
        started = time.perf_counter()
        hierarchical_evidence = await hierarchical_retriever.retrieve(request)
        hierarchical_latency = (time.perf_counter() - started) * 1000
        if len(hierarchical_evidence) > top_k:
            raise ValueError("hierarchical retriever exceeded requested topK")
        if any(item.node_id not in known_nodes for item in hierarchical_evidence):
            raise ValueError("hierarchical evidence has no supporting clean Tree node")
        if any(not item.trace for item in hierarchical_evidence):
            raise ValueError("every hierarchical evidence item requires a trace")
        standard_ids = tuple(item.node_id for item in standard_evidence)
        hierarchical_ids = tuple(item.node_id for item in hierarchical_evidence)
        hierarchical_relevance_ids = tuple(
            item.node_id
            for item in sorted(
                hierarchical_evidence,
                key=lambda item: (-item.score, item.node_id),
            )
        )
        standard_recall = evidence_recall_at_k(
            retrieved_node_ids=standard_ids,
            required_node_ids=case.required_evidence_node_ids,
            k=top_k,
        )
        hierarchical_recall = evidence_recall_at_k(
            retrieved_node_ids=hierarchical_ids,
            required_node_ids=case.required_evidence_node_ids,
            k=top_k,
        )
        results.append(
            PairedRetrievalCaseResult(
                case_id=case.case_id,
                question=case.question,
                required_node_ids=case.required_evidence_node_ids,
                standard_evidence=_snapshot(standard_evidence),
                hierarchical_evidence=_snapshot(hierarchical_evidence),
                standard_recall_at_k=standard_recall,
                hierarchical_recall_at_k=hierarchical_recall,
                standard_reciprocal_rank=_reciprocal_rank(
                    standard_ids, case.required_evidence_node_ids
                ),
                hierarchical_reciprocal_rank=_reciprocal_rank(
                    hierarchical_relevance_ids, case.required_evidence_node_ids
                ),
                hierarchical_context_reciprocal_rank=_reciprocal_rank(
                    hierarchical_ids, case.required_evidence_node_ids
                ),
                standard_latency_ms=standard_latency,
                hierarchical_latency_ms=hierarchical_latency,
                categories=_categories(standard_recall, hierarchical_recall),
            )
        )
    paired = tuple(results)
    hashes = {
        "cleanTree": _sha256(clean_tree_path),
        "developmentData": _sha256(development_data_path),
        "developmentManifest": _sha256(development_manifest_path),
        "standardConfig": _sha256(standard_config_path),
        "hierarchicalConfig": _sha256(hierarchical_config_path),
        "graph": _sha256(graph_path),
        "mapping": _sha256(mapping_path),
        "traversalConfig": _sha256(traversal_config_path),
        "treeExpansionConfig": _sha256(tree_expansion_config_path),
        "indexManifest": _sha256(index_manifest_path),
        "implementation": _implementation_sha256(),
    }
    counts = {
        category.value: sum(category in case.categories for case in paired)
        for category in PilotErrorCategory
    }
    return PairedHierarchicalPilotReport(
        clean_tree_sha256=hashes["cleanTree"],
        development_data_sha256=hashes["developmentData"],
        development_manifest_sha256=hashes["developmentManifest"],
        standard_config_sha256=hashes["standardConfig"],
        hierarchical_config_sha256=hashes["hierarchicalConfig"],
        graph_sha256=hashes["graph"],
        mapping_sha256=hashes["mapping"],
        traversal_config_sha256=hashes["traversalConfig"],
        tree_expansion_config_sha256=hashes["treeExpansionConfig"],
        index_manifest_sha256=hashes["indexManifest"],
        implementation_sha256=hashes["implementation"],
        dependency_versions={
            "fastembed": version("fastembed"),
            "qdrant-client": version("qdrant-client"),
        },
        evaluated_case_count=len(paired),
        top_k=top_k,
        ordering_policy="DOCUMENT_STRUCTURE_AFTER_FINAL_SELECTION",
        metric_interpretation=(
            "Recall@K measures evidence completeness. meanReciprocalRank compares "
            "relevance-score order; meanContextReciprocalRank audits the final structural "
            "context order required by RET-HIER-007."
        ),
        standard=RetrievalPilotMetrics(
            recall_at_k=sum(item.standard_recall_at_k for item in paired) / len(paired),
            mean_reciprocal_rank=(
                sum(item.standard_reciprocal_rank for item in paired) / len(paired)
            ),
            mean_context_reciprocal_rank=(
                sum(item.standard_reciprocal_rank for item in paired) / len(paired)
            ),
            median_latency_ms=statistics.median(
                item.standard_latency_ms for item in paired
            ),
        ),
        hierarchical=RetrievalPilotMetrics(
            recall_at_k=(
                sum(item.hierarchical_recall_at_k for item in paired) / len(paired)
            ),
            mean_reciprocal_rank=(
                sum(item.hierarchical_reciprocal_rank for item in paired) / len(paired)
            ),
            mean_context_reciprocal_rank=(
                sum(item.hierarchical_context_reciprocal_rank for item in paired)
                / len(paired)
            ),
            median_latency_ms=statistics.median(
                item.hierarchical_latency_ms for item in paired
            ),
        ),
        category_counts=counts,
        result_signature_sha256=_result_signature(
            hashes=hashes, top_k=top_k, cases=paired
        ),
        cases=paired,
    )


async def run_local_hierarchical_pilot(
    *,
    repository_root: Path,
    standard_config_path: Path,
    hierarchical_config_path: Path,
    development_data_path: Path,
    development_manifest_path: Path,
    graph_path: Path,
    mapping_path: Path,
    top_k: int = 5,
) -> PairedHierarchicalPilotReport:
    standard_config = load_index_config(standard_config_path)
    hierarchical_config = load_hierarchical_config(hierarchical_config_path)

    def resolve(path: Path) -> Path:
        return path if path.is_absolute() else repository_root / path

    client = QdrantClient(path=str(resolve(standard_config.index_path)))
    try:
        standard = StandardRetriever(
            client=client,
            collection_name=standard_config.collection_name,
            dense_encoder=FastEmbedDenseEncoder(
                standard_config.dense_model,
                cache_dir=resolve(standard_config.model_cache_path),
            ),
            sparse_encoder=FastEmbedSparseEncoder(
                standard_config.sparse_model,
                cache_dir=resolve(standard_config.model_cache_path),
            ),
            candidate_limit=standard_config.candidate_limit,
            dense_weight=standard_config.dense_rrf_weight,
            lexical_weight=standard_config.lexical_rrf_weight,
        )
        hierarchical = load_hierarchical_retriever(
            repository_root=repository_root,
            config_path=hierarchical_config_path,
            standard_retriever=standard,
        )
        return await evaluate_paired_retrieval(
            standard_retriever=standard,
            hierarchical_retriever=hierarchical,
            clean_tree_path=resolve(standard_config.clean_tree_path),
            development_data_path=development_data_path,
            development_manifest_path=development_manifest_path,
            standard_config_path=standard_config_path,
            hierarchical_config_path=hierarchical_config_path,
            graph_path=graph_path,
            mapping_path=mapping_path,
            traversal_config_path=resolve(
                hierarchical_config.traversal_config_path
            ),
            tree_expansion_config_path=resolve(
                hierarchical_config.tree_expansion_config_path
            ),
            index_manifest_path=resolve(standard_config.manifest_path),
            top_k=top_k,
        )
    finally:
        client.close()


def write_hierarchical_pilot_report(
    path: Path, report: PairedHierarchicalPilotReport
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(
        report.model_dump_json(indent=2, by_alias=True) + "\n", encoding="utf-8"
    )
    temporary.replace(path)


__all__ = [
    "EvidenceTraceRecord",
    "PairedHierarchicalPilotReport",
    "PairedRetrievalCaseResult",
    "PilotErrorCategory",
    "RetrievalPilotMetrics",
    "evaluate_paired_retrieval",
    "run_local_hierarchical_pilot",
    "write_hierarchical_pilot_report",
]
