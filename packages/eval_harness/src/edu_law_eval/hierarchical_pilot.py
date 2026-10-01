from __future__ import annotations

import hashlib
import inspect
import json
import statistics
import time
from collections import Counter
from enum import StrEnum
from importlib.metadata import version
from pathlib import Path
from typing import Literal, Self

from edu_law_rag.retrieval.content import load_content_units
from edu_law_rag.retrieval.contracts import (
    Evidence,
    RetrievalMethod,
    RetrievalRequest,
    RetrievalTraceStep,
    Retriever,
)
from edu_law_rag.retrieval.legacy_paths import resolve_legacy_artifact
from edu_law_rag.retrieval.ranking import reciprocal_rank_fusion, token_overlap_rerank
from edu_law_rag.retrieval.standard.embeddings import SentenceTransformerDenseEncoder
from edu_law_rag.retrieval.standard.index import (
    create_dense_encoder,
    create_sparse_encoder,
    load_index_config,
)
from pydantic import Field, model_validator
from qdrant_client import QdrantClient

from edu_law_eval.contracts import Behavior, EvaluationModel, EvaluationSplit
from edu_law_eval.dataset import load_reviewed_dataset
from edu_law_eval.legacy_retrieval.hierarchical.graph_traversal import GraphTraverser
from edu_law_eval.legacy_retrieval.hierarchical.retriever import (
    HierarchicalRetriever,
    load_hierarchical_config,
    load_hierarchical_retriever,
)
from edu_law_eval.legacy_retrieval.hierarchical.tree_expansion import TreeExpander
from edu_law_eval.legacy_retrieval.standard import StandardRetriever
from edu_law_eval.pilot import evidence_recall_at_k, evidence_reciprocal_rank


class PilotErrorCategory(StrEnum):
    STANDARD_MISS_RECOVERED = "STANDARD_MISS_RECOVERED"
    HIERARCHICAL_REGRESSION = "HIERARCHICAL_REGRESSION"
    BOTH_MISS = "BOTH_MISS"
    PARTIAL_REQUIRED_EVIDENCE = "PARTIAL_REQUIRED_EVIDENCE"
    UNCHANGED_HIT = "UNCHANGED_HIT"


class EvidenceTraceRecord(EvaluationModel):
    covered_node_ids: tuple[str, ...] = ()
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
    redirects_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    isolate_audit_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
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
    relation_contribution_counts: dict[str, int] = Field(default_factory=dict)
    ambiguity_case_count: int = Field(default=0, ge=0)
    result_signature_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    cases: tuple[PairedRetrievalCaseResult, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_versioned_artifacts(self) -> Self:
        if self.schema_version == "1.0":
            if self.redirects_sha256 is not None or self.isolate_audit_sha256 is not None:
                raise ValueError("pilot schema 1.0 cannot lock v2 artifacts")
        elif self.schema_version == "2.0":
            if self.redirects_sha256 is None or self.isolate_audit_sha256 is None:
                raise ValueError("pilot schema 2.0 requires redirect and isolate audit hashes")
        else:
            raise ValueError("unsupported paired pilot schema version")
        return self


class PairedPilotComparisonReport(EvaluationModel):
    schema_version: str = "1.0"
    status: Literal["PASS", "REVIEW_REQUIRED"]
    baseline_report_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    candidate_report_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    baseline_result_signature_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    candidate_result_signature_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    evaluated_case_count: int = Field(ge=1)
    recall_at_k_delta: float = Field(ge=-1, le=1)
    mean_reciprocal_rank_delta: float = Field(ge=-1, le=1)
    recovered_case_ids: tuple[str, ...]
    regression_case_ids: tuple[str, ...]
    relation_contribution_counts: dict[str, int]
    ambiguity_case_count: int = Field(ge=0)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _implementation_sha256() -> str:
    digest = hashlib.sha256()
    implementations = (
        Evidence,
        SentenceTransformerDenseEncoder,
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


def _snapshot(evidence: tuple[Evidence, ...]) -> tuple[EvidenceTraceRecord, ...]:
    return tuple(
        EvidenceTraceRecord(
            covered_node_ids=item.covered_node_ids,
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


def _trace_fields(reason: str | None) -> dict[str, str]:
    if not reason:
        return {}
    fields: dict[str, str] = {}
    for part in reason.split(";"):
        key, separator, value = part.strip().partition("=")
        if separator and key:
            fields[key] = value
    return fields


def _case_relation_contributions(
    evidence: tuple[EvidenceTraceRecord, ...],
) -> tuple[str, ...]:
    relation_type_by_id: dict[str, str] = {}
    for item in evidence:
        for step in item.trace:
            if step.method is not RetrievalMethod.GRAPH:
                continue
            fields = _trace_fields(step.reason)
            relation_ids = tuple(
                value for value in fields.get("relationPath", "").split(",") if value
            )
            relation_types = tuple(
                value for value in fields.get("relationTypes", "").split(",") if value
            )
            if not relation_ids:
                continue
            if len(relation_ids) != len(relation_types):
                raise ValueError("graph trace relationPath and relationTypes differ")
            for relation_id, relation_type in zip(relation_ids, relation_types, strict=True):
                previous = relation_type_by_id.setdefault(relation_id, relation_type)
                if previous != relation_type:
                    raise ValueError("graph trace relation type is inconsistent")
    return tuple(relation_type_by_id[key] for key in sorted(relation_type_by_id))


def _case_has_ambiguity(evidence: tuple[EvidenceTraceRecord, ...]) -> bool:
    for item in evidence:
        for step in item.trace:
            if step.method is not RetrievalMethod.GRAPH:
                continue
            ambiguity = _trace_fields(step.reason).get("ambiguityEntityIds")
            if ambiguity and ambiguity != "NONE":
                return True
    return False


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
    redirects_path: Path | None = None,
    isolate_audit_path: Path | None = None,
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
    cases = tuple(case for case in dataset.cases if case.behavior is Behavior.GROUNDED_ANSWER)
    if not cases:
        raise ValueError("hierarchical pilot requires at least one grounded case")
    if (redirects_path is None) != (isolate_audit_path is None):
        raise ValueError("R2-v2 pilot requires both redirect and isolate audit artifacts")
    known_nodes = {
        node["nodeId"]
        for document in json.loads(clean_tree_path.read_text(encoding="utf-8"))["documents"]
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
        standard_coverage = {item.node_id: item.covered_node_ids for item in standard_evidence}
        hierarchical_coverage = {
            item.node_id: item.covered_node_ids for item in hierarchical_evidence
        }
        relevant_ids = (*case.required_evidence_node_ids, *case.acceptable_evidence_node_ids)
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
            coverage_by_node=standard_coverage,
        )
        hierarchical_recall = evidence_recall_at_k(
            retrieved_node_ids=hierarchical_ids,
            required_node_ids=case.required_evidence_node_ids,
            k=top_k,
            coverage_by_node=hierarchical_coverage,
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
                standard_reciprocal_rank=evidence_reciprocal_rank(
                    standard_ids, relevant_ids, standard_coverage
                ),
                hierarchical_reciprocal_rank=evidence_reciprocal_rank(
                    hierarchical_relevance_ids, relevant_ids, hierarchical_coverage
                ),
                hierarchical_context_reciprocal_rank=evidence_reciprocal_rank(
                    hierarchical_ids, relevant_ids, hierarchical_coverage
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
    if redirects_path is not None and isolate_audit_path is not None:
        hashes["redirects"] = _sha256(redirects_path)
        hashes["isolateAudit"] = _sha256(isolate_audit_path)
    counts = {
        category.value: sum(category in case.categories for case in paired)
        for category in PilotErrorCategory
    }
    relation_contributions = Counter(
        relation_type
        for case in paired
        for relation_type in _case_relation_contributions(case.hierarchical_evidence)
    )
    return PairedHierarchicalPilotReport(
        schema_version="2.0" if redirects_path is not None else "1.0",
        clean_tree_sha256=hashes["cleanTree"],
        development_data_sha256=hashes["developmentData"],
        development_manifest_sha256=hashes["developmentManifest"],
        standard_config_sha256=hashes["standardConfig"],
        hierarchical_config_sha256=hashes["hierarchicalConfig"],
        graph_sha256=hashes["graph"],
        mapping_sha256=hashes["mapping"],
        redirects_sha256=hashes.get("redirects"),
        isolate_audit_sha256=hashes.get("isolateAudit"),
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
            median_latency_ms=statistics.median(item.standard_latency_ms for item in paired),
        ),
        hierarchical=RetrievalPilotMetrics(
            recall_at_k=(sum(item.hierarchical_recall_at_k for item in paired) / len(paired)),
            mean_reciprocal_rank=(
                sum(item.hierarchical_reciprocal_rank for item in paired) / len(paired)
            ),
            mean_context_reciprocal_rank=(
                sum(item.hierarchical_context_reciprocal_rank for item in paired) / len(paired)
            ),
            median_latency_ms=statistics.median(item.hierarchical_latency_ms for item in paired),
        ),
        category_counts=counts,
        relation_contribution_counts=dict(sorted(relation_contributions.items())),
        ambiguity_case_count=sum(
            _case_has_ambiguity(case.hierarchical_evidence) for case in paired
        ),
        result_signature_sha256=_result_signature(hashes=hashes, top_k=top_k, cases=paired),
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
    redirects_path: Path | None = None,
    isolate_audit_path: Path | None = None,
    top_k: int = 5,
) -> PairedHierarchicalPilotReport:
    standard_config = load_index_config(standard_config_path)
    hierarchical_config = load_hierarchical_config(hierarchical_config_path)

    def resolve(path: Path) -> Path:
        candidate = (path if path.is_absolute() else repository_root / path).resolve()
        return resolve_legacy_artifact(repository_root, candidate)

    bindings = (
        ("graph", graph_path, hierarchical_config.graph_path),
        ("mapping", mapping_path, hierarchical_config.mapping_path),
        ("redirect", redirects_path, hierarchical_config.entity_redirects_path),
        ("Tree", standard_config.clean_tree_path, hierarchical_config.clean_tree_path),
        ("Standard config", standard_config_path, hierarchical_config.standard_config_path),
    )
    for label, supplied, configured in bindings:
        if (supplied is None) != (configured is None) or (
            supplied is not None
            and configured is not None
            and resolve(supplied) != resolve(configured)
        ):
            raise ValueError(f"{label} artifact mismatch between runtime config and report")
    graph_path, mapping_path = resolve(graph_path), resolve(mapping_path)
    redirects_path = resolve(redirects_path) if redirects_path is not None else None
    isolate_audit_path = resolve(isolate_audit_path) if isolate_audit_path is not None else None

    client = QdrantClient(path=str(resolve(standard_config.index_path)))
    try:
        standard = StandardRetriever(
            client=client,
            collection_name=standard_config.collection_name,
            dense_encoder=create_dense_encoder(standard_config, resolve),
            sparse_encoder=create_sparse_encoder(standard_config, resolve),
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
            traversal_config_path=resolve(hierarchical_config.traversal_config_path),
            tree_expansion_config_path=resolve(hierarchical_config.tree_expansion_config_path),
            index_manifest_path=resolve(standard_config.manifest_path),
            redirects_path=redirects_path,
            isolate_audit_path=isolate_audit_path,
            top_k=top_k,
        )
    finally:
        client.close()


def write_hierarchical_pilot_report(path: Path, report: PairedHierarchicalPilotReport) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(report.model_dump_json(indent=2, by_alias=True) + "\n", encoding="utf-8")
    temporary.replace(path)


def compare_pilot_reports(
    *, baseline_path: Path, candidate_path: Path, output_path: Path
) -> PairedPilotComparisonReport:
    baseline = PairedHierarchicalPilotReport.model_validate_json(
        baseline_path.read_text(encoding="utf-8")
    )
    candidate = PairedHierarchicalPilotReport.model_validate_json(
        candidate_path.read_text(encoding="utf-8")
    )
    invariant_pairs = (
        (baseline.clean_tree_sha256, candidate.clean_tree_sha256),
        (baseline.development_data_sha256, candidate.development_data_sha256),
        (
            baseline.development_manifest_sha256,
            candidate.development_manifest_sha256,
        ),
        (baseline.standard_config_sha256, candidate.standard_config_sha256),
        (baseline.index_manifest_sha256, candidate.index_manifest_sha256),
        (str(baseline.top_k), str(candidate.top_k)),
    )
    if any(left != right for left, right in invariant_pairs):
        raise ValueError("pilot comparison behavioral invariants differ")
    baseline_by_id = {case.case_id: case for case in baseline.cases}
    candidate_by_id = {case.case_id: case for case in candidate.cases}
    if set(baseline_by_id) != set(candidate_by_id):
        raise ValueError("pilot comparison case coverage differs")
    recovered = tuple(
        case_id
        for case_id in sorted(baseline_by_id)
        if candidate_by_id[case_id].hierarchical_recall_at_k
        > baseline_by_id[case_id].hierarchical_recall_at_k
    )
    regressed = tuple(
        case_id
        for case_id in sorted(baseline_by_id)
        if candidate_by_id[case_id].hierarchical_recall_at_k
        < baseline_by_id[case_id].hierarchical_recall_at_k
    )
    report = PairedPilotComparisonReport(
        status="REVIEW_REQUIRED" if regressed else "PASS",
        baseline_report_sha256=_sha256(baseline_path),
        candidate_report_sha256=_sha256(candidate_path),
        baseline_result_signature_sha256=baseline.result_signature_sha256,
        candidate_result_signature_sha256=candidate.result_signature_sha256,
        evaluated_case_count=len(baseline_by_id),
        recall_at_k_delta=(candidate.hierarchical.recall_at_k - baseline.hierarchical.recall_at_k),
        mean_reciprocal_rank_delta=(
            candidate.hierarchical.mean_reciprocal_rank - baseline.hierarchical.mean_reciprocal_rank
        ),
        recovered_case_ids=recovered,
        regression_case_ids=regressed,
        relation_contribution_counts=candidate.relation_contribution_counts,
        ambiguity_case_count=candidate.ambiguity_case_count,
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    temporary = output_path.with_suffix(output_path.suffix + ".tmp")
    temporary.write_text(report.model_dump_json(indent=2, by_alias=True) + "\n", encoding="utf-8")
    temporary.replace(output_path)
    return report


__all__ = [
    "EvidenceTraceRecord",
    "PairedHierarchicalPilotReport",
    "PairedPilotComparisonReport",
    "PairedRetrievalCaseResult",
    "PilotErrorCategory",
    "RetrievalPilotMetrics",
    "evaluate_paired_retrieval",
    "compare_pilot_reports",
    "run_local_hierarchical_pilot",
    "write_hierarchical_pilot_report",
]
