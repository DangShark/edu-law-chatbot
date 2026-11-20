"""Router-only is a labeled diagnostic, with real routing misses in its denominator."""

from __future__ import annotations

import asyncio
import json
from types import SimpleNamespace

import pytest
from edu_law_eval import retrieval_comparison
from edu_law_eval.retrieval_scoring import (
    EvidenceOption,
    EvidenceRequirementGroup,
    FinalContextUnit,
    score_retrieval_case,
)
from edu_law_rag.workflow.contracts import QuestionContext, WorkflowTrace
from edu_law_rag.workflow.engine import RetrievalRun


def _record(case_id: str, variant: str, *, hit: bool, status: str = "READY") -> dict:
    groups = (EvidenceRequirementGroup(any_of=(EvidenceOption(all_of=("synthetic-proof",)),)),)
    units = (FinalContextUnit(node_id="synthetic-proof", text="Synthetic proof"),) if hit else ()
    return {
        "caseId": case_id,
        "variant": variant,
        "status": status,
        "score": score_retrieval_case(groups, units).model_dump(mode="json", by_alias=True),
        "initialRoute": "GENERAL_LLM" if status == "GENERAL_ANSWER" else "HYBRID_RAG",
        "finalRoute": "GENERAL_LLM" if status == "GENERAL_ANSWER" else "HYBRID_RAG",
        "escalationReason": None,
        "textBytes": 15 if hit else 0,
        "trace": {"providerCallCount": 1, "providerTotalTokens": 10},
    }


def test_router_diagnostic_retains_wrong_general_route_in_paired_denominator() -> None:
    records = [
        _record(case_id, variant, hit=True)
        for case_id in ("synthetic-a", "synthetic-b")
        for variant in ("HIERARCHICAL_RAG_ONLY", "HYBRID_ONLY")
    ]
    records.extend(
        [
            _record("synthetic-a", "ADAPTIVE", hit=False, status="CLARIFICATION"),
            _record("synthetic-b", "ADAPTIVE", hit=False, status="GENERAL_ANSWER"),
            _record("synthetic-a", "ROUTER_ONLY", hit=True),
            _record("synthetic-b", "ROUTER_ONLY", hit=False, status="GENERAL_ANSWER"),
        ]
    )
    summary = retrieval_comparison.summarize_records(
        records, 2, include_hybrid=True, include_router_only=True
    )

    router = summary["variants"]["ROUTER_ONLY"]
    assert router["runStatus"] == "COMPLETE"
    assert router["evaluatedCaseCount"] == 2
    assert router["finalContextRecall"] == 0.5
    assert router["statusCounts"] == {"READY": 1, "GENERAL_ANSWER": 1}
    diagnostic = summary["routerDiagnostic"]
    assert diagnostic["ADAPTIVE"] == {
        "pairedCaseCount": 2,
        "routerOnlyMinusControl": 0.5,
        "routerWins": 1,
        "controlWins": 0,
        "ties": 1,
    }
    for control in ("HIERARCHICAL_RAG_ONLY", "HYBRID_ONLY"):
        assert diagnostic[control] == {
            "pairedCaseCount": 2,
            "routerOnlyMinusControl": -0.5,
            "routerWins": 0,
            "controlWins": 1,
            "ties": 1,
        }


def test_runner_dispatches_router_diagnostic_with_question_only_and_records_policy(
    tmp_path, monkeypatch
) -> None:
    monkeypatch.setenv("WORKFLOW_LLM_PROVIDER", "QWEN_REMOTE")
    benchmark = tmp_path / "synthetic-cases.json"
    benchmark.write_text(
        json.dumps(
            [
                {
                    "caseId": "synthetic-case",
                    "caseType": "SCENARIO_CALCULATION",
                    "candidateStatus": "CANDIDATE_UNREVIEWED",
                    "question": "Synthetic question without a preselected regulation",
                    "userContext": {"providedFacts": ["This metadata must not enter runtime."]},
                    "requiredClaims": [
                        {"claimId": "c", "supportOptions": [{"allOfEvidenceIds": ["proof"]}]}
                    ],
                    "evidence": [{"evidenceId": "proof", "nodeId": "synthetic-proof"}],
                }
            ]
        ),
        encoding="utf-8",
    )
    calls = []
    closed = []

    class Workflow:
        async def retrieve(
            self,
            question: str,
            context: QuestionContext,
            *,
            request_id: str,
            hierarchical_rag_only: bool = False,
            hybrid_only: bool = False,
            router_only: bool = False,
        ) -> RetrievalRun:
            calls.append(
                (
                    question,
                    context.model_dump(exclude_none=True),
                    hierarchical_rag_only,
                    hybrid_only,
                    router_only,
                )
            )
            return RetrievalRun(status="ABSTENTION", trace=WorkflowTrace())

    monkeypatch.setattr(
        retrieval_comparison,
        "build_workflow_runtime",
        lambda *args: SimpleNamespace(
            workflow=Workflow(), sources=object(), close=lambda: closed.append(True)
        ),
    )
    arguments = {
        "repository_root": tmp_path,
        "candidate_path": benchmark,
        "output_dir": tmp_path / "tmp/run",
        "include_hybrid": True,
        "include_router_only": True,
    }
    summary = asyncio.run(retrieval_comparison.run_retrieval_comparison(**arguments))
    assert len(calls) == 4
    assert all(
        call[:2] == ("Synthetic question without a preselected regulation", {}) for call in calls
    )
    assert {call[2:] for call in calls} == {
        (True, False, False),
        (False, False, False),
        (False, True, False),
        (False, False, True),
    }
    assert closed == [True]
    assert summary["variants"]["ROUTER_ONLY"]["runStatus"] == "COMPLETE"
    manifest = json.loads((tmp_path / "tmp/run/manifest.json").read_text(encoding="utf-8"))
    assert "ROUTER_ONLY" in manifest["variants"]
    assert "Diagnostic" in manifest["policy"]["ROUTER_ONLY"]
    assert manifest["context"] == {}
    asyncio.run(retrieval_comparison.run_retrieval_comparison(**arguments))
    assert len(calls) == 4  # All completed variants resume without more inference.
    with pytest.raises(ValueError, match="Checkpoint inputs/code differ"):
        asyncio.run(
            retrieval_comparison.run_retrieval_comparison(
                **{**arguments, "include_router_only": False}
            )
        )
