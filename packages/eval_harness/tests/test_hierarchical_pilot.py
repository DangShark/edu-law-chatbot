from __future__ import annotations

import asyncio
import hashlib
from pathlib import Path

import pytest
from edu_law_eval.contracts import (
    Behavior,
    EvaluationCase,
    EvaluationSplit,
    ExpectedRoute,
    ReviewStatus,
)
from edu_law_eval.dataset import DatasetManifest
from edu_law_eval.hierarchical_pilot import (
    PilotErrorCategory,
    compare_pilot_reports,
    evaluate_paired_retrieval,
)
from edu_law_rag.retrieval.contracts import (
    Evidence,
    RetrievalMethod,
    RetrievalRequest,
    RetrievalTraceStep,
)

REPO_ROOT = Path(__file__).resolve().parents[3]
CLEAN_TREE = REPO_ROOT / "output/archives/legacy-processed/clean-tree.json"
CORRECT_NODE = "node:vnu_qd_3626_2022:attached_regulation:article_29"
WRONG_NODE = "node:vnu_qd_3626_2022:attached_regulation:article_28"


class FixedRetriever:
    def __init__(self, evidence: tuple[Evidence, ...]) -> None:
        self._evidence = evidence

    async def retrieve(self, request: RetrievalRequest) -> tuple[Evidence, ...]:
        return self._evidence[: request.top_k]


def _evidence(node_id: str, *, traced: bool = True, trace_reason: str | None = None) -> Evidence:
    return Evidence(
        node_id=node_id,
        document_id="vnu_qd_3626_2022",
        text="Nội dung Điều",
        hierarchy_path=("Quy chế", "Điều"),
        page_start=1,
        page_end=1,
        retrieval_methods=(RetrievalMethod.TREE,),
        score=1.0,
        trace=(
            RetrievalTraceStep(
                method=RetrievalMethod.TREE,
                rank=1,
                score=1.0,
                reason=trace_reason or f"mappedNode={node_id}",
            ),
        )
        if traced
        else (),
    )


def _development_fixture(
    tmp_path: Path,
    *,
    split: EvaluationSplit = EvaluationSplit.DEVELOPMENT,
) -> tuple[Path, Path]:
    tmp_path.mkdir(parents=True, exist_ok=True)
    case = EvaluationCase(
        case_id=("dev-paired-001" if split is EvaluationSplit.DEVELOPMENT else "test-paired-001"),
        split=split,
        question="Điều kiện chuyển trường ở đâu?",
        behavior=Behavior.GROUNDED_ANSWER,
        expected_route=ExpectedRoute.HIERARCHICAL_RAG,
        required_evidence_node_ids=(CORRECT_NODE,),
        citation_required=True,
        review_status=ReviewStatus.REVIEWED,
        tags=("structural",),
    )
    data_path = tmp_path / "development.jsonl"
    data_path.write_text(case.model_dump_json(by_alias=True) + "\n", encoding="utf-8")
    manifest = DatasetManifest(
        dataset_id="paired-fixture",
        version="1.0.0",
        split=split,
        data_sha256=hashlib.sha256(data_path.read_bytes()).hexdigest(),
        clean_tree_sha256=hashlib.sha256(CLEAN_TREE.read_bytes()).hexdigest(),
        case_count=1,
        review_status=ReviewStatus.REVIEWED,
        route_counts={"HIERARCHICAL_RAG": 1},
        behavior_counts={"GROUNDED_ANSWER": 1},
    )
    manifest_path = tmp_path / "development.manifest.json"
    manifest_path.write_text(manifest.model_dump_json(by_alias=True) + "\n", encoding="utf-8")
    return data_path, manifest_path


def _run(
    tmp_path: Path,
    *,
    traced: bool = True,
    split: EvaluationSplit = EvaluationSplit.DEVELOPMENT,
    hierarchical_evidence: tuple[Evidence, ...] | None = None,
    lock_v2_artifacts: bool = False,
):
    data_path, manifest_path = _development_fixture(tmp_path, split=split)
    redirects_path = tmp_path / "entity-redirects-v4.json"
    isolate_audit_path = tmp_path / "isolate-audit-final-v4.json"
    if lock_v2_artifacts:
        redirects_path.write_text('{"schemaVersion":"4.0"}\n', encoding="utf-8")
        isolate_audit_path.write_text('{"schemaVersion":"4.0"}\n', encoding="utf-8")
    return asyncio.run(
        evaluate_paired_retrieval(
            standard_retriever=FixedRetriever((_evidence(WRONG_NODE),)),
            hierarchical_retriever=FixedRetriever(
                hierarchical_evidence or (_evidence(CORRECT_NODE, traced=traced),)
            ),
            clean_tree_path=CLEAN_TREE,
            development_data_path=data_path,
            development_manifest_path=manifest_path,
            standard_config_path=REPO_ROOT / "configs/retrieval/standard-v1.yaml",
            hierarchical_config_path=REPO_ROOT / "configs/retrieval/hierarchical-v1.yaml",
            graph_path=REPO_ROOT / "output/archives/legacy-processed/clean-graph.json",
            mapping_path=REPO_ROOT / "output/archives/legacy-processed/entity-tree-mapping.json",
            traversal_config_path=REPO_ROOT / "configs/graph/traversal-v1.yaml",
            tree_expansion_config_path=REPO_ROOT / "configs/retrieval/tree-expansion-v1.yaml",
            index_manifest_path=REPO_ROOT / "data/indexes/standard-v1/manifest.json",
            redirects_path=redirects_path if lock_v2_artifacts else None,
            isolate_audit_path=isolate_audit_path if lock_v2_artifacts else None,
            top_k=5,
        )
    )


def test_paired_pilot_records_recovered_miss_and_stable_result_signature(
    tmp_path: Path,
) -> None:
    first = _run(tmp_path / "first")
    second = _run(tmp_path / "second")

    assert first.hierarchical.recall_at_k == 1
    assert first.standard.recall_at_k == 0
    assert PilotErrorCategory.STANDARD_MISS_RECOVERED in first.cases[0].categories
    assert first.cases[0].hierarchical_evidence[0].trace
    assert first.result_signature_sha256 == second.result_signature_sha256


def test_paired_pilot_rejects_hierarchical_evidence_without_trace(
    tmp_path: Path,
) -> None:
    with pytest.raises(ValueError, match="trace"):
        _run(tmp_path, traced=False)


def test_paired_pilot_rejects_benchmark_split(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="DEVELOPMENT"):
        _run(tmp_path, split=EvaluationSplit.BENCHMARK)


def test_paired_pilot_reports_relevance_and_structural_mrr_separately(
    tmp_path: Path,
) -> None:
    structurally_first_wrong = _evidence(WRONG_NODE).model_copy(update={"score": 0.1})
    structurally_second_correct = _evidence(CORRECT_NODE).model_copy(update={"score": 0.9})

    report = _run(
        tmp_path,
        hierarchical_evidence=(
            structurally_first_wrong,
            structurally_second_correct,
        ),
    )

    assert report.hierarchical.mean_reciprocal_rank == 1
    assert report.hierarchical.mean_context_reciprocal_rank == 0.5


def test_paired_pilot_reports_relation_contribution_and_ambiguity(
    tmp_path: Path,
) -> None:
    traced = _evidence(
        CORRECT_NODE,
        trace_reason=(
            "entityId=entity:concept:1; relationPath=relation:regulates:1; "
            "relationTypes=REGULATES; ambiguityEntityIds=entity:concept:1,"
            "entity:concept:2; mappedNode=" + CORRECT_NODE
        ),
    ).model_copy(
        update={
            "trace": (
                RetrievalTraceStep(
                    method=RetrievalMethod.GRAPH,
                    rank=1,
                    score=1.0,
                    reason=(
                        "entityId=entity:concept:1; "
                        "relationPath=relation:regulates:1; "
                        "relationTypes=REGULATES; "
                        "ambiguityEntityIds=entity:concept:1,entity:concept:2; "
                        f"mappedNode={CORRECT_NODE}"
                    ),
                ),
            )
        }
    )

    report = _run(tmp_path, hierarchical_evidence=(traced,))

    assert report.relation_contribution_counts == {"REGULATES": 1}
    assert report.ambiguity_case_count == 1


def test_r2_v2_pilot_locks_redirect_and_isolate_audit_hashes(tmp_path: Path) -> None:
    report = _run(tmp_path, lock_v2_artifacts=True)

    assert report.schema_version == "2.0"
    assert report.redirects_sha256 is not None
    assert report.isolate_audit_sha256 is not None


def test_pilot_comparison_reports_recovery_and_regression_by_case(tmp_path: Path) -> None:
    baseline = _run(tmp_path / "baseline")
    candidate = _run(tmp_path / "candidate", lock_v2_artifacts=True)
    regressed_case = candidate.cases[0].model_copy(update={"hierarchical_recall_at_k": 0.0})
    candidate = candidate.model_copy(
        update={
            "hierarchical": candidate.hierarchical.model_copy(update={"recall_at_k": 0.0}),
            "cases": (regressed_case,),
        }
    )
    baseline_path = tmp_path / "baseline.json"
    candidate_path = tmp_path / "candidate.json"
    output_path = tmp_path / "comparison.json"
    baseline_path.write_text(
        baseline.model_dump_json(indent=2, by_alias=True) + "\n", encoding="utf-8"
    )
    candidate_path.write_text(
        candidate.model_dump_json(indent=2, by_alias=True) + "\n", encoding="utf-8"
    )

    comparison = compare_pilot_reports(
        baseline_path=baseline_path,
        candidate_path=candidate_path,
        output_path=output_path,
    )

    assert comparison.status == "REVIEW_REQUIRED"
    assert comparison.regression_case_ids == (candidate.cases[0].case_id,)
    assert comparison.recovered_case_ids == ()
    assert comparison.recall_at_k_delta == -1.0
