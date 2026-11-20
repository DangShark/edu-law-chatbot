import asyncio
import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from edu_law_eval import retrieval_comparison
from edu_law_eval.benchmark_paths import GOLD_360_V1
from edu_law_eval.retrieval_comparison import summarize_records, visible_context
from edu_law_eval.retrieval_scoring import (
    EvidenceOption,
    EvidenceRequirementGroup,
    score_retrieval_case,
)
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod
from edu_law_rag.retrieval.sources import CitationMetadata
from edu_law_rag.workflow.contracts import WorkflowTrace
from edu_law_rag.workflow.engine import RetrievalRun


class Sources:
    def resolve(self, node_id):
        return CitationMetadata(
            node_id=node_id,
            document_id="doc",
            document_number="1",
            document_title="test",
            hierarchy_path=("Article",),
            excerpt="Hidden threshold",
            canonical_path="test.pdf",
            canonical_page_start=1,
            canonical_page_end=1,
        )


def test_covered_child_not_credited_when_missing_from_selected_text():
    item = Evidence(
        node_id="article",
        document_id="doc",
        text="Visible provision",
        hierarchy_path=("Article",),
        page_start=1,
        page_end=1,
        score=1,
        retrieval_methods=(RetrievalMethod.DENSE,),
        covered_node_ids=("child",),
    )
    units = visible_context((item,), Sources())
    score = score_retrieval_case(
        (EvidenceRequirementGroup(any_of=(EvidenceOption(all_of=("child",)),)),), units
    )
    assert score.recall_at_5 == score.final_context_recall == 0
    assert units[0].covered_node_ids == ()


def test_summary_keeps_empty_wrong_routes_and_marks_errors_incomplete():
    groups = (EvidenceRequirementGroup(any_of=(EvidenceOption(all_of=("expected",)),)),)
    empty_score = score_retrieval_case(groups, ()).model_dump(mode="json", by_alias=True)

    def record(case_id, variant, status, score):
        return {
            "caseId": case_id,
            "variant": variant,
            "status": status,
            "score": score,
            "initialRoute": None,
            "finalRoute": None,
            "escalationReason": None,
            "textBytes": 0,
            "trace": {"providerCallCount": 0},
        }

    summary = summarize_records(
        [
            record("1", "ADAPTIVE", "CLARIFICATION", empty_score),
            record("2", "ADAPTIVE", "ERROR", None),
            record("1", "HIERARCHICAL_RAG_ONLY", "ABSTENTION", empty_score),
            record("2", "HIERARCHICAL_RAG_ONLY", "ABSTENTION", empty_score),
        ],
        2,
    )
    assert summary["variants"]["ADAPTIVE"]["runStatus"] == "INCOMPLETE"
    assert summary["variants"]["ADAPTIVE"]["errorCaseIds"] == ["2"]
    assert summary["variants"]["ADAPTIVE"]["evaluatedCaseCount"] == 1
    assert summary["paired"]["finalContextRecall"]["pairedCaseCount"] == 1


def test_runner_is_question_only_and_resume_retries_only_errors(tmp_path, monkeypatch):
    monkeypatch.setenv("WORKFLOW_LLM_PROVIDER", "QWEN_REMOTE")
    benchmark = tmp_path / "cases.json"
    case = json.loads(
        (
            Path(__file__).resolve().parents[3]
            / "output/archives/benchmark-history-20261006/gold-pilot-200-candidates.json"
        ).read_text(encoding="utf-8")
    )[0]
    benchmark.write_text(json.dumps([case]), encoding="utf-8")
    calls, closed = [], []

    class Workflow:
        async def retrieve(self, question, context, *, request_id, hierarchical_rag_only):
            calls.append((question, context.model_dump(exclude_none=True), hierarchical_rag_only))
            if len(calls) == 2:
                return RetrievalRun(
                    status="ERROR", trace=WorkflowTrace(), error_code="PROVIDER_TIMEOUT"
                )
            return RetrievalRun(status="ABSTENTION", trace=WorkflowTrace())

    monkeypatch.setattr(
        retrieval_comparison,
        "build_workflow_runtime",
        lambda *args: SimpleNamespace(
            workflow=Workflow(), sources=Sources(), close=lambda: closed.append(True)
        ),
    )

    def run(retry=False):
        return asyncio.run(
            retrieval_comparison.run_retrieval_comparison(
                repository_root=tmp_path,
                candidate_path=benchmark,
                output_dir=tmp_path / "tmp/run",
                retry_errors=retry,
            )
        )

    assert run()["variants"]["ADAPTIVE"]["runStatus"] == "INCOMPLETE"
    assert run()["attemptCount"] == 2 and len(calls) == 2
    assert run(True)["variants"]["ADAPTIVE"]["runStatus"] == "COMPLETE"
    assert len(calls) == 3 and calls == [
        (case["question"], {}, True),
        (case["question"], {}, False),
        (case["question"], {}, False),
    ]
    assert len(closed) == 3
    assert len((tmp_path / "tmp/run/cases.jsonl").read_text(encoding="utf-8").splitlines()) == 3
    benchmark.write_text(json.dumps([{**case, "question": "changed"}]), encoding="utf-8")
    with pytest.raises(ValueError, match="Checkpoint inputs/code differ"):
        run()


def test_optional_nongrounded_records_are_called_but_never_scored(tmp_path, monkeypatch):
    monkeypatch.setenv("WORKFLOW_LLM_PROVIDER", "QWEN_REMOTE")
    source = Path(__file__).resolve().parents[3] / GOLD_360_V1
    cases = json.loads(source.read_text(encoding="utf-8"))
    grounded = next(c for c in cases if c["caseType"] == "DIRECT")
    nongrounded = next(c for c in cases if c["caseType"] == "INSUFFICIENT_EVIDENCE")
    benchmark = tmp_path / "cases.json"
    benchmark.write_text(json.dumps([grounded, nongrounded]), encoding="utf-8")
    calls = []

    class Workflow:
        async def retrieve(self, question, context, **kwargs):
            calls.append((question, context.model_dump(exclude_none=True)))
            return RetrievalRun(status="ABSTENTION", trace=WorkflowTrace())

    monkeypatch.setattr(retrieval_comparison, "build_workflow_runtime", lambda *args:
                        SimpleNamespace(workflow=Workflow(), sources=Sources(), close=lambda: None))
    report = asyncio.run(retrieval_comparison.run_retrieval_comparison(
        repository_root=tmp_path, candidate_path=benchmark, output_dir=tmp_path / "tmp/run",
        include_hybrid=True, include_non_grounded=True,
    ))
    assert len(calls) == 6 and all(context == {} for _, context in calls)
    assert report["manifest"]["nonGroundedCaseIds"] == [nongrounded["caseId"]]
    for variant in report["variants"].values():
        assert variant["completedCaseCount"] == 2
        assert variant["evaluatedCaseCount"] == 1
    records = [json.loads(line) for line in (tmp_path / "tmp/run/cases.jsonl").read_text(
        encoding="utf-8").splitlines()]
    assert all(r["score"] is None for r in records if r["caseId"] == nongrounded["caseId"])


@pytest.mark.parametrize("mode", ["REQUIREMENT_SUPPORT", "SPAN_SUPPORT"])
def test_fresh_support_records_same_trace_order_and_never_imputes_errors(
    tmp_path, monkeypatch, mode
):
    monkeypatch.setenv("WORKFLOW_LLM_PROVIDER", "QWEN_REMOTE")
    monkeypatch.setenv("HIERARCHICAL_RAG_SUPPORT_MODE", mode)
    source = Path(__file__).resolve().parents[3] / GOLD_360_V1
    case = next(c for c in json.loads(source.read_text(encoding="utf-8"))
                if c["caseType"] == "DIRECT")
    benchmark = tmp_path / "cases.json"
    benchmark.write_text(json.dumps([case]), encoding="utf-8")
    a = Evidence(node_id="a", document_id="doc", text="Hidden threshold",
                 hierarchy_path=("Article",), page_start=1, page_end=1, score=1,
                 retrieval_methods=(RetrievalMethod.DENSE,))
    b = a.model_copy(update={"node_id": "b"})
    calls = []

    class Workflow:
        async def retrieve(self, question, context, **kwargs):
            calls.append(kwargs)
            if not kwargs.get("hierarchical_rag_only") and not kwargs.get("hybrid_only"):
                return RetrievalRun(status="ERROR", trace=WorkflowTrace(),
                                    error_code="INVALID_PROVIDER_RESPONSE")
            return RetrievalRun(status="READY", trace=WorkflowTrace(), evidence=(b, a),
                                diagnostics={"requirementSupport": {
                                    "inputEvidenceIds": ["a", "b"], "status": "APPLIED"}})

    monkeypatch.setattr(retrieval_comparison, "build_workflow_runtime", lambda *args:
                        SimpleNamespace(workflow=Workflow(), sources=Sources(), close=lambda: None))
    report = asyncio.run(retrieval_comparison.run_retrieval_comparison(
        repository_root=tmp_path, candidate_path=benchmark, output_dir=tmp_path / "tmp/run",
        include_hybrid=True, include_support_counterfactual=True,
    ))
    rows = [json.loads(line) for line in (tmp_path / "tmp/run/cases.jsonl").read_text(
        encoding="utf-8").splitlines()]
    assert len(calls) == 3 and report["attemptCount"] == 3
    assert [e["nodeId"] for e in rows[0]["evidence"]] == ["b", "a"]
    assert [e["nodeId"] for e in rows[0]["supportCounterfactual"]["evidence"]] == ["a", "b"]
    assert rows[1]["score"] is None and rows[1]["supportCounterfactual"]["score"] is None
    assert report["supportConfirmation"]["errorCount"] == 1
    assert not report["supportConfirmation"]["gatePassed"]
